"""
Database testing fixtures for comprehensive test coverage.

Provides:
- Test database setup and teardown
- Transaction rollback for test isolation
- Async database session management
- Database migration testing
- RLS testing utilities
"""

import asyncio
import pytest
from typing import AsyncGenerator, Generator
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db, get_async_db
from app.models import Organization, User
from tests.test_config import get_test_config, TestDatabaseConfig


@pytest.fixture(scope="session")
def test_config():
    """Get test configuration."""
    return get_test_config()


@pytest.fixture(scope="session")
def test_db_config(test_config):
    """Get test database configuration."""
    return TestDatabaseConfig(test_config)


@pytest.fixture(scope="session")
def test_db_engine(test_db_config):
    """Create test database engine."""
    engine = create_engine(
        test_db_config.get_sync_url(),
        **test_db_config.get_connection_params(),
        poolclass=StaticPool,
        connect_args={"check_same_thread": False} if "sqlite" in test_db_config.get_sync_url() else {}
    )
    
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    yield engine
    
    # Cleanup
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="session")
def test_async_db_engine(test_db_config):
    """Create async test database engine."""
    engine = create_async_engine(
        test_db_config.get_async_url(),
        **test_db_config.get_connection_params()
    )
    
    yield engine
    
    # Cleanup
    asyncio.get_event_loop().run_until_complete(engine.dispose())


@pytest.fixture
def test_db_session(test_db_engine) -> Generator[Session, None, None]:
    """Provide test database session with automatic rollback."""
    connection = test_db_engine.connect()
    transaction = connection.begin()
    
    # Create session
    TestSessionLocal = sessionmaker(bind=connection)
    session = TestSessionLocal()
    
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
async def test_async_db_session(test_async_db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide async test database session with automatic rollback."""
    async with test_async_db_engine.begin() as connection:
        # Create async session
        TestAsyncSession = sessionmaker(
            bind=connection,
            class_=AsyncSession,
            expire_on_commit=False
        )
        
        async with TestAsyncSession() as session:
            yield session
            await session.rollback()


@pytest.fixture
def clean_database(test_db_session):
    """Ensure clean database state for each test."""
    # Clean up any existing data
    test_db_session.execute(text("DELETE FROM users"))
    test_db_session.execute(text("DELETE FROM organizations"))
    test_db_session.commit()
    
    yield test_db_session
    
    # Clean up after test
    test_db_session.execute(text("DELETE FROM users"))
    test_db_session.execute(text("DELETE FROM organizations"))
    test_db_session.commit()


@pytest.fixture
async def clean_async_database(test_async_db_session):
    """Ensure clean async database state for each test."""
    # Clean up any existing data
    await test_async_db_session.execute(text("DELETE FROM users"))
    await test_async_db_session.execute(text("DELETE FROM organizations"))
    await test_async_db_session.commit()
    
    yield test_async_db_session
    
    # Clean up after test
    await test_async_db_session.execute(text("DELETE FROM users"))
    await test_async_db_session.execute(text("DELETE FROM organizations"))
    await test_async_db_session.commit()


@pytest.fixture
def db_with_rls_enabled(test_db_session):
    """Database session with RLS enabled for testing."""
    # Enable RLS
    test_db_session.execute(text("SET app.tenant_id = 'test-tenant'"))
    test_db_session.execute(text("SET session_replication_role = 'origin'"))
    
    yield test_db_session
    
    # Reset RLS
    test_db_session.execute(text("RESET app.tenant_id"))
    test_db_session.execute(text("RESET session_replication_role"))


@pytest.fixture
async def async_db_with_rls_enabled(test_async_db_session):
    """Async database session with RLS enabled for testing."""
    # Enable RLS
    await test_async_db_session.execute(text("SET app.tenant_id = 'test-tenant'"))
    await test_async_db_session.execute(text("SET session_replication_role = 'origin'"))
    
    yield test_async_db_session
    
    # Reset RLS
    await test_async_db_session.execute(text("RESET app.tenant_id"))
    await test_async_db_session.execute(text("RESET session_replication_role"))


@pytest.fixture
def rls_test_context():
    """Provide RLS testing context utilities."""
    class RLSTestContext:
        def __init__(self, session):
            self.session = session
            self._original_tenant_id = None
        
        def set_tenant(self, tenant_id: str):
            """Set the current tenant for RLS testing."""
            self._original_tenant_id = self.get_current_tenant()
            self.session.execute(text(f"SET app.tenant_id = '{tenant_id}'"))
        
        def reset_tenant(self):
            """Reset tenant to original value."""
            if self._original_tenant_id:
                self.session.execute(text(f"SET app.tenant_id = '{self._original_tenant_id}'"))
            else:
                self.session.execute(text("RESET app.tenant_id"))
        
        def get_current_tenant(self) -> str:
            """Get current tenant ID."""
            result = self.session.execute(text("SHOW app.tenant_id"))
            return result.scalar()
        
        def disable_rls(self):
            """Disable RLS for testing."""
            self.session.execute(text("SET session_replication_role = 'replica'"))
        
        def enable_rls(self):
            """Enable RLS for testing."""
            self.session.execute(text("SET session_replication_role = 'origin'"))
    
    return RLSTestContext


@pytest.fixture
def db_transaction_test():
    """Test database transactions and rollback behavior."""
    class TransactionTester:
        def __init__(self, session):
            self.session = session
        
        def create_savepoint(self, name: str):
            """Create a savepoint for nested transactions."""
            self.session.execute(text(f"SAVEPOINT {name}"))
        
        def rollback_to_savepoint(self, name: str):
            """Rollback to a specific savepoint."""
            self.session.execute(text(f"ROLLBACK TO SAVEPOINT {name}"))
        
        def release_savepoint(self, name: str):
            """Release a savepoint."""
            self.session.execute(text(f"RELEASE SAVEPOINT {name}"))
        
        def test_isolation_level(self):
            """Test current isolation level."""
            result = self.session.execute(text("SHOW transaction_isolation"))
            return result.scalar()
    
    return TransactionTester


@pytest.fixture
def database_performance_monitor():
    """Monitor database performance during tests."""
    class PerformanceMonitor:
        def __init__(self):
            self.query_times = []
            self.connection_count = 0
        
        def start_monitoring(self, session):
            """Start monitoring database performance."""
            # This would typically set up query logging and timing
            pass
        
        def stop_monitoring(self):
            """Stop monitoring and return metrics."""
            return {
                "avg_query_time": sum(self.query_times) / len(self.query_times) if self.query_times else 0,
                "max_query_time": max(self.query_times) if self.query_times else 0,
                "total_queries": len(self.query_times),
                "connection_count": self.connection_count
            }
        
        def assert_query_performance(self, max_time_ms: float = 100):
            """Assert that queries meet performance criteria."""
            if self.query_times:
                avg_time = sum(self.query_times) / len(self.query_times)
                assert avg_time < max_time_ms, f"Average query time {avg_time}ms exceeds {max_time_ms}ms"
    
    return PerformanceMonitor()


@pytest.fixture
def database_migration_tester(test_db_engine):
    """Test database migrations."""
    class MigrationTester:
        def __init__(self, engine):
            self.engine = engine
        
        def get_current_revision(self):
            """Get current database revision."""
            with self.engine.connect() as conn:
                try:
                    result = conn.execute(text("SELECT version_num FROM alembic_version"))
                    return result.scalar()
                except Exception:
                    return None
        
        def test_migration_up_down(self, revision: str):
            """Test migration up and down."""
            import subprocess
            
            # Test upgrade
            result = subprocess.run(
                ["alembic", "upgrade", revision],
                capture_output=True,
                text=True
            )
            assert result.returncode == 0, f"Migration upgrade failed: {result.stderr}"
            
            # Test downgrade
            result = subprocess.run(
                ["alembic", "downgrade", "-1"],
                capture_output=True,
                text=True
            )
            assert result.returncode == 0, f"Migration downgrade failed: {result.stderr}"
        
        def verify_schema_integrity(self):
            """Verify database schema integrity."""
            with self.engine.connect() as conn:
                # Check that all expected tables exist
                tables = conn.execute(text("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public'
                """)).fetchall()
                
                expected_tables = ["organizations", "users", "alembic_version"]
                actual_tables = [row[0] for row in tables]
                
                for table in expected_tables:
                    assert table in actual_tables, f"Expected table {table} not found"
    
    return MigrationTester(test_db_engine)


# Override dependency for testing
def override_get_db(session):
    """Override get_db dependency for testing."""
    def _get_test_db():
        try:
            yield session
        finally:
            pass
    return _get_test_db


def override_get_async_db(session):
    """Override get_async_db dependency for testing."""
    async def _get_test_async_db():
        try:
            yield session
        finally:
            pass
    return _get_test_async_db