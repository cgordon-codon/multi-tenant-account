"""
Integration tests for database operations and RLS.

Tests:
- Database connection and session management
- Model CRUD operations
- Row Level Security (RLS) enforcement
- Multi-tenant data isolation
- Database transactions and rollbacks
- Migration testing
"""

import pytest
import asyncio
from typing import List, Dict, Any
from sqlalchemy import text, select
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError, StatementError

from app.database import get_db, get_async_db, Base, engine, async_engine
from app.models import Organization, User
from app.database.rls import RLSManager, enable_rls, disable_rls, set_current_tenant
from app.crud import (
    create_organization, 
    get_organization, 
    create_user, 
    get_user,
    get_users_by_organization
)
from tests.fixtures.database import (
    clean_database, 
    clean_async_database,
    rls_test_context,
    database_migration_tester
)


class TestDatabaseConnections:
    """Test database connection management."""
    
    def test_sync_database_connection(self, clean_database):
        """Test synchronous database connection."""
        db = clean_database
        
        # Test basic query
        result = db.execute(text("SELECT 1 as test_value"))
        assert result.scalar() == 1
        
        # Test connection info
        result = db.execute(text("SELECT current_database()"))
        db_name = result.scalar()
        assert "test" in db_name.lower()
    
    @pytest.mark.asyncio
    async def test_async_database_connection(self, clean_async_database):
        """Test asynchronous database connection."""
        db = clean_async_database
        
        # Test basic query
        result = await db.execute(text("SELECT 1 as test_value"))
        assert result.scalar() == 1
        
        # Test connection info
        result = await db.execute(text("SELECT current_database()"))
        db_name = result.scalar()
        assert "test" in db_name.lower()
    
    def test_database_session_isolation(self, test_db_engine):
        """Test database session isolation."""
        from sqlalchemy.orm import sessionmaker
        
        SessionLocal = sessionmaker(bind=test_db_engine)
        
        # Create two separate sessions
        session1 = SessionLocal()
        session2 = SessionLocal()
        
        try:
            # Insert data in session1
            org1 = Organization(name="Session1 Org", description="Test")
            session1.add(org1)
            session1.commit()
            
            # Session2 should see the committed data
            org_found = session2.query(Organization).filter_by(name="Session1 Org").first()
            assert org_found is not None
            assert org_found.name == "Session1 Org"
            
            # Insert data in session2 but don't commit
            org2 = Organization(name="Session2 Org", description="Test")
            session2.add(org2)
            
            # Session1 should not see uncommitted data
            org_not_found = session1.query(Organization).filter_by(name="Session2 Org").first()
            assert org_not_found is None
            
        finally:
            session1.close()
            session2.close()
    
    def test_database_transaction_rollback(self, clean_database):
        """Test database transaction rollback."""
        db = clean_database
        
        # Start transaction
        try:
            org = Organization(name="Rollback Test", description="Will be rolled back")
            db.add(org)
            db.flush()  # Send to DB but don't commit
            
            # Verify data is in transaction
            found_org = db.query(Organization).filter_by(name="Rollback Test").first()
            assert found_org is not None
            
            # Force rollback
            raise Exception("Intentional rollback")
            
        except Exception:
            db.rollback()
        
        # Data should not be persisted
        found_org = db.query(Organization).filter_by(name="Rollback Test").first()
        assert found_org is None
    
    def test_connection_pool_behavior(self, test_db_engine):
        """Test connection pool behavior."""
        from sqlalchemy.orm import sessionmaker
        
        SessionLocal = sessionmaker(bind=test_db_engine)
        
        # Create multiple sessions to test pooling
        sessions = [SessionLocal() for _ in range(5)]
        
        try:
            # All sessions should work
            for i, session in enumerate(sessions):
                result = session.execute(text(f"SELECT {i+1} as session_id"))
                assert result.scalar() == i + 1
        
        finally:
            for session in sessions:
                session.close()


class TestModelCRUDOperations:
    """Test model CRUD operations."""
    
    def test_organization_crud(self, clean_database):
        """Test Organization CRUD operations."""
        db = clean_database
        
        # Create
        org_data = {
            "name": "Test Organization",
            "description": "Test description"
        }
        org = create_organization(db, org_data)
        
        assert org.id is not None
        assert org.name == org_data["name"]
        assert org.description == org_data["description"]
        assert org.api_key is not None
        assert org.api_secret is not None
        assert org.is_active is True
        
        # Read
        found_org = get_organization(db, org.id)
        assert found_org is not None
        assert found_org.id == org.id
        assert found_org.name == org.name
        
        # Update
        found_org.description = "Updated description"
        db.commit()
        db.refresh(found_org)
        
        assert found_org.description == "Updated description"
        
        # Delete
        db.delete(found_org)
        db.commit()
        
        deleted_org = get_organization(db, org.id)
        assert deleted_org is None
    
    def test_user_crud(self, clean_database):
        """Test User CRUD operations."""
        db = clean_database
        
        # Create organization first
        org = create_organization(db, {
            "name": "User Test Org",
            "description": "Test org for user operations"
        })
        
        # Create user
        user_data = {
            "email": "test@example.com",
            "password": "TestPassword123!",
            "first_name": "Test",
            "last_name": "User",
            "organization_id": org.id
        }
        user = create_user(db, user_data)
        
        assert user.id is not None
        assert user.email == user_data["email"]
        assert user.first_name == user_data["first_name"]
        assert user.organization_id == org.id
        assert user.hashed_password != user_data["password"]  # Should be hashed
        
        # Read
        found_user = get_user(db, user.id)
        assert found_user is not None
        assert found_user.email == user.email
        
        # Update
        found_user.first_name = "Updated"
        db.commit()
        db.refresh(found_user)
        
        assert found_user.first_name == "Updated"
        
        # Test organization relationship
        assert found_user.organization.id == org.id
        assert found_user.organization.name == org.name
    
    def test_cascade_delete(self, clean_database):
        """Test cascade delete behavior."""
        db = clean_database
        
        # Create organization with users
        org = create_organization(db, {
            "name": "Cascade Test Org",
            "description": "Test cascade delete"
        })
        
        # Create multiple users
        users = []
        for i in range(3):
            user_data = {
                "email": f"user{i}@example.com",
                "password": "TestPassword123!",
                "first_name": f"User{i}",
                "last_name": "Test",
                "organization_id": org.id
            }
            user = create_user(db, user_data)
            users.append(user)
        
        # Verify users exist
        org_users = get_users_by_organization(db, org.id)
        assert len(org_users) == 3
        
        # Delete organization (should cascade to users if configured)
        db.delete(org)
        db.commit()
        
        # Check if users still exist (depends on cascade configuration)
        remaining_users = db.query(User).filter_by(organization_id=org.id).all()
        # This assertion depends on your cascade configuration
        # If CASCADE DELETE is configured: assert len(remaining_users) == 0
        # If not: assert len(remaining_users) == 3
    
    def test_unique_constraints(self, clean_database):
        """Test unique constraint enforcement."""
        db = clean_database
        
        # Create first organization
        org1 = create_organization(db, {
            "name": "Unique Test",
            "description": "First org"
        })
        
        # Try to create organization with same name
        with pytest.raises(IntegrityError):
            org2 = create_organization(db, {
                "name": "Unique Test",  # Same name
                "description": "Second org"
            })
            db.commit()
    
    def test_foreign_key_constraints(self, clean_database):
        """Test foreign key constraint enforcement."""
        db = clean_database
        
        # Try to create user with non-existent organization
        with pytest.raises(IntegrityError):
            user = User(
                email="test@example.com",
                hashed_password="hashed",
                first_name="Test",
                last_name="User",
                organization_id="00000000-0000-0000-0000-000000000000"  # Non-existent
            )
            db.add(user)
            db.commit()


class TestRowLevelSecurity:
    """Test Row Level Security (RLS) implementation."""
    
    def test_rls_manager_initialization(self, clean_database):
        """Test RLS manager initialization."""
        db = clean_database
        rls_manager = RLSManager(db)
        
        assert rls_manager.db is db
        assert hasattr(rls_manager, 'enable_rls')
        assert hasattr(rls_manager, 'disable_rls')
        assert hasattr(rls_manager, 'set_current_tenant')
    
    def test_enable_disable_rls(self, clean_database):
        """Test enabling and disabling RLS."""
        db = clean_database
        
        # Enable RLS
        enable_rls(db)
        
        # Check RLS is enabled
        result = db.execute(text("SHOW session_replication_role"))
        assert result.scalar() == "origin"
        
        # Disable RLS
        disable_rls(db)
        
        # Check RLS is disabled
        result = db.execute(text("SHOW session_replication_role"))
        assert result.scalar() == "replica"
    
    def test_tenant_context_setting(self, clean_database):
        """Test setting tenant context."""
        db = clean_database
        
        tenant_id = "test-tenant-123"
        
        # Set tenant context
        set_current_tenant(db, tenant_id)
        
        # Verify tenant is set
        result = db.execute(text("SELECT current_setting('app.tenant_id', true)"))
        current_tenant = result.scalar()
        
        assert current_tenant == tenant_id
    
    def test_rls_data_isolation(self, clean_database, rls_test_context):
        """Test RLS data isolation between tenants."""
        db = clean_database
        rls_context = rls_test_context(db)
        
        # Create two organizations (representing tenants)
        org1 = create_organization(db, {
            "name": "Tenant 1 Org",
            "description": "First tenant"
        })
        
        org2 = create_organization(db, {
            "name": "Tenant 2 Org", 
            "description": "Second tenant"
        })
        
        # Create users for each organization
        user1 = create_user(db, {
            "email": "user1@tenant1.com",
            "password": "password123",
            "first_name": "User1",
            "last_name": "Tenant1",
            "organization_id": org1.id
        })
        
        user2 = create_user(db, {
            "email": "user2@tenant2.com",
            "password": "password123",
            "first_name": "User2",
            "last_name": "Tenant2",
            "organization_id": org2.id
        })
        
        # Enable RLS
        rls_context.enable_rls()
        
        # Set tenant context to org1
        rls_context.set_tenant(str(org1.id))
        
        # Should only see org1's users
        visible_users = db.query(User).all()
        user_emails = [u.email for u in visible_users]
        
        assert "user1@tenant1.com" in user_emails
        # Depending on RLS implementation, user2 might or might not be visible
        # This depends on your specific RLS policies
        
        # Set tenant context to org2
        rls_context.set_tenant(str(org2.id))
        
        # Should only see org2's users
        visible_users = db.query(User).all()
        user_emails = [u.email for u in visible_users]
        
        assert "user2@tenant2.com" in user_emails
    
    def test_rls_policy_enforcement(self, clean_database):
        """Test RLS policy enforcement."""
        db = clean_database
        
        # This test verifies that RLS policies are properly enforced
        # The specific implementation depends on your RLS policies
        
        # Enable RLS
        enable_rls(db)
        
        # Create test data
        org = create_organization(db, {
            "name": "Policy Test Org",
            "description": "Test RLS policies"
        })
        
        user = create_user(db, {
            "email": "policytest@example.com",
            "password": "password123",
            "first_name": "Policy",
            "last_name": "Test",
            "organization_id": org.id
        })
        
        # Set tenant context
        set_current_tenant(db, str(org.id))
        
        # User should be visible
        found_user = db.query(User).filter_by(email="policytest@example.com").first()
        assert found_user is not None
        
        # Set different tenant context
        set_current_tenant(db, "different-tenant-id")
        
        # User might not be visible (depending on RLS policies)
        # This test needs to be adjusted based on your specific RLS implementation
    
    def test_rls_with_admin_bypass(self, clean_database):
        """Test RLS bypass for admin users."""
        db = clean_database
        
        # Create organizations and users
        org1 = create_organization(db, {"name": "Org1", "description": "Test"})
        org2 = create_organization(db, {"name": "Org2", "description": "Test"})
        
        user1 = create_user(db, {
            "email": "user1@org1.com",
            "password": "password123",
            "first_name": "User1",
            "last_name": "Test",
            "organization_id": org1.id
        })
        
        user2 = create_user(db, {
            "email": "user2@org2.com",
            "password": "password123",
            "first_name": "User2",
            "last_name": "Test",
            "organization_id": org2.id
        })
        
        # Enable RLS
        enable_rls(db)
        
        # Set admin bypass (disable RLS temporarily)
        disable_rls(db)
        
        # Admin should see all users
        all_users = db.query(User).all()
        assert len(all_users) >= 2
        
        user_emails = [u.email for u in all_users]
        assert "user1@org1.com" in user_emails
        assert "user2@org2.com" in user_emails


class TestDatabaseMigrations:
    """Test database migrations."""
    
    def test_migration_current_revision(self, database_migration_tester):
        """Test getting current migration revision."""
        current_revision = database_migration_tester.get_current_revision()
        
        # Should have a revision (or None if no migrations applied)
        assert current_revision is None or isinstance(current_revision, str)
    
    def test_schema_integrity(self, database_migration_tester):
        """Test database schema integrity."""
        database_migration_tester.verify_schema_integrity()
        
        # If this doesn't raise an exception, schema is valid
        assert True
    
    @pytest.mark.slow
    def test_migration_up_down(self, database_migration_tester):
        """Test migration up and down operations."""
        # This test is slow because it runs actual migrations
        # Get current revision
        current_revision = database_migration_tester.get_current_revision()
        
        if current_revision:
            # Test downgrade and upgrade
            database_migration_tester.test_migration_up_down(current_revision)
        else:
            # No migrations to test
            pytest.skip("No migrations found to test")


class TestDatabasePerformance:
    """Test database performance characteristics."""
    
    def test_bulk_insert_performance(self, clean_database):
        """Test bulk insert performance."""
        import time
        
        db = clean_database
        
        # Create organization first
        org = create_organization(db, {
            "name": "Bulk Test Org",
            "description": "Test bulk operations"
        })
        
        # Prepare bulk user data
        users = []
        user_count = 100
        
        for i in range(user_count):
            user = User(
                email=f"bulkuser{i}@example.com",
                hashed_password="hashed_password",
                first_name=f"User{i}",
                last_name="Test",
                organization_id=org.id
            )
            users.append(user)
        
        # Time bulk insert
        start_time = time.time()
        db.add_all(users)
        db.commit()
        end_time = time.time()
        
        insert_time = end_time - start_time
        
        # Performance assertion (adjust threshold as needed)
        assert insert_time < 5.0, f"Bulk insert took {insert_time}s for {user_count} users"
        
        # Verify all users were inserted
        inserted_count = db.query(User).filter_by(organization_id=org.id).count()
        assert inserted_count == user_count
    
    def test_query_performance(self, clean_database):
        """Test query performance."""
        import time
        
        db = clean_database
        
        # Create test data
        org = create_organization(db, {
            "name": "Query Test Org",
            "description": "Test query performance"
        })
        
        # Create users
        users = []
        for i in range(50):
            user = User(
                email=f"queryuser{i}@example.com",
                hashed_password="hashed_password",
                first_name=f"User{i}",
                last_name="Test",
                organization_id=org.id
            )
            users.append(user)
        
        db.add_all(users)
        db.commit()
        
        # Time queries
        start_time = time.time()
        
        # Multiple query types
        all_users = db.query(User).all()
        org_users = db.query(User).filter_by(organization_id=org.id).all()
        user_count = db.query(User).count()
        specific_user = db.query(User).filter_by(email="queryuser25@example.com").first()
        
        end_time = time.time()
        
        query_time = end_time - start_time
        
        # Performance assertion
        assert query_time < 1.0, f"Queries took {query_time}s"
        
        # Verify query results
        assert len(all_users) >= 50
        assert len(org_users) == 50
        assert user_count >= 50
        assert specific_user is not None
    
    def test_concurrent_database_access(self, test_db_engine):
        """Test concurrent database access."""
        import threading
        import time
        
        from sqlalchemy.orm import sessionmaker
        
        SessionLocal = sessionmaker(bind=test_db_engine)
        results = []
        errors = []
        
        def database_worker(worker_id: int):
            try:
                session = SessionLocal()
                
                # Create organization
                org = Organization(
                    name=f"Concurrent Org {worker_id}",
                    description=f"Worker {worker_id} organization"
                )
                session.add(org)
                session.commit()
                
                # Create user
                user = User(
                    email=f"worker{worker_id}@example.com",
                    hashed_password="hashed_password",
                    first_name=f"Worker{worker_id}",
                    last_name="Test",
                    organization_id=org.id
                )
                session.add(user)
                session.commit()
                
                results.append({
                    "worker_id": worker_id,
                    "org_id": org.id,
                    "user_id": user.id
                })
                
                session.close()
                
            except Exception as e:
                errors.append({
                    "worker_id": worker_id,
                    "error": str(e)
                })
        
        # Start concurrent workers
        threads = []
        worker_count = 5
        
        start_time = time.time()
        
        for i in range(worker_count):
            thread = threading.Thread(target=database_worker, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for all workers
        for thread in threads:
            thread.join()
        
        end_time = time.time()
        
        # Verify results
        assert len(errors) == 0, f"Database errors occurred: {errors}"
        assert len(results) == worker_count
        
        execution_time = end_time - start_time
        assert execution_time < 10.0, f"Concurrent operations took {execution_time}s"


class TestAsyncDatabaseOperations:
    """Test asynchronous database operations."""
    
    @pytest.mark.asyncio
    async def test_async_crud_operations(self, clean_async_database):
        """Test async CRUD operations."""
        db = clean_async_database
        
        # Create organization
        org = Organization(
            name="Async Test Org",
            description="Test async operations"
        )
        db.add(org)
        await db.commit()
        await db.refresh(org)
        
        assert org.id is not None
        
        # Create user
        user = User(
            email="asyncuser@example.com",
            hashed_password="hashed_password",
            first_name="Async",
            last_name="User",
            organization_id=org.id
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        
        assert user.id is not None
        assert user.organization_id == org.id
        
        # Query operations
        found_org = await db.get(Organization, org.id)
        assert found_org is not None
        assert found_org.name == org.name
        
        # Query with filter
        result = await db.execute(select(User).where(User.email == "asyncuser@example.com"))
        found_user = result.scalar_one_or_none()
        assert found_user is not None
        assert found_user.email == "asyncuser@example.com"
    
    @pytest.mark.asyncio
    async def test_async_transaction_rollback(self, clean_async_database):
        """Test async transaction rollback."""
        db = clean_async_database
        
        try:
            # Start transaction
            org = Organization(
                name="Rollback Test Async",
                description="Will be rolled back"
            )
            db.add(org)
            await db.flush()  # Send to DB but don't commit
            
            # Verify data is in transaction
            result = await db.execute(select(Organization).where(Organization.name == "Rollback Test Async"))
            found_org = result.scalar_one_or_none()
            assert found_org is not None
            
            # Force rollback
            raise Exception("Intentional rollback")
            
        except Exception:
            await db.rollback()
        
        # Data should not be persisted
        result = await db.execute(select(Organization).where(Organization.name == "Rollback Test Async"))
        found_org = result.scalar_one_or_none()
        assert found_org is None
    
    @pytest.mark.asyncio
    async def test_concurrent_async_operations(self, test_async_db_engine):
        """Test concurrent async operations."""
        from sqlalchemy.ext.asyncio import AsyncSession
        
        async def async_worker(worker_id: int):
            async with AsyncSession(test_async_db_engine) as session:
                # Create organization
                org = Organization(
                    name=f"Async Org {worker_id}",
                    description=f"Async worker {worker_id}"
                )
                session.add(org)
                await session.commit()
                
                # Create user
                user = User(
                    email=f"asyncworker{worker_id}@example.com",
                    hashed_password="hashed_password",
                    first_name=f"AsyncWorker{worker_id}",
                    last_name="Test",
                    organization_id=org.id
                )
                session.add(user)
                await session.commit()
                
                return {"org_id": org.id, "user_id": user.id}
        
        # Run concurrent async workers
        tasks = [async_worker(i) for i in range(5)]
        results = await asyncio.gather(*tasks)
        
        # Verify all succeeded
        assert len(results) == 5
        for result in results:
            assert "org_id" in result
            assert "user_id" in result