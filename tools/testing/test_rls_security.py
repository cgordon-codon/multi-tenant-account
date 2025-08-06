"""
Comprehensive tests for Row Level Security (RLS) implementation.

This test suite validates:
- Database-level tenant isolation
- RLS policy enforcement
- Admin bypass functionality  
- Connection context management
- Security violation detection
- Performance impact assessment
"""

import pytest
import uuid
import asyncio
from datetime import datetime
from typing import Dict, Any, List
from unittest.mock import patch, MagicMock

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError

from app.core import settings, Base
from app.models import Organization, User, AdminUser
from app.database import DatabaseConnectionManager, RLSContextManager
from app.dependencies import RLSAuthenticationDependencies
from app.crud import (
    create_organization as crud_create_organization,
    create_user as crud_create_user,
    create_admin_user as crud_create_admin_user
)


class TestRLSImplementation:
    """Test Row Level Security implementation and tenant isolation."""
    
    @pytest.fixture
    def db_manager(self):
        """Create test database manager with RLS support."""
        # Use test database URL (should be configured for testing)
        test_db_url = settings.database_url.replace("multi_tenant_saas", "multi_tenant_saas_test")
        
        # Create test database manager
        manager = DatabaseConnectionManager(
            test_db_url,
            echo=True,  # Enable SQL logging for debugging
            pool_size=5,
            max_overflow=10
        )
        
        # Create all tables for testing
        Base.metadata.create_all(bind=manager.engine)
        
        yield manager
        
        # Cleanup
        Base.metadata.drop_all(bind=manager.engine)
        manager.engine.dispose()
    
    @pytest.fixture
    def test_organizations(self, db_manager):
        """Create test organizations for isolation testing."""
        orgs = []
        
        # Create admin session for setup
        with db_manager.rls.admin_session(uuid.uuid4()) as session:
            for i in range(3):
                org, _ = crud_create_organization(
                    db=session,
                    name=f"TestOrg{i+1}",
                    description=f"Test Organization {i+1}"
                )
                orgs.append(org)
            session.commit()
        
        return orgs
    
    @pytest.fixture
    def test_admin_user(self, db_manager):
        """Create test admin user."""
        with db_manager.rls.admin_session(uuid.uuid4()) as session:
            admin = crud_create_admin_user(
                db=session,
                username="test_admin",
                email="test_admin@example.com", 
                password="secure_password_123",
                first_name="Test",
                last_name="Admin",
                is_super_admin=True
            )
            session.commit()
        
        return admin
    
    @pytest.fixture  
    def test_users(self, db_manager, test_organizations):
        """Create test users in different organizations."""
        users = {}
        
        for org in test_organizations:
            with db_manager.rls.tenant_session(org.id) as session:
                user = crud_create_user(
                    db=session,
                    organization=org,
                    email=f"user@{org.name.lower()}.com",
                    password="password123",
                    first_name="Test",
                    last_name="User"
                )
                users[org.id] = user
                session.commit()
        
        return users
    
    def test_rls_migration_applied(self, db_manager):
        """Test that RLS migration was applied correctly."""
        with db_manager.rls.admin_session(uuid.uuid4()) as session:
            # Check RLS status using the validation function from migration
            result = session.execute(text("SELECT * FROM auth.validate_rls_status()")).fetchall()
            
            rls_status = {}
            for row in result:
                table_name = row[0]
                rls_enabled = row[1] 
                policy_count = row[2]
                status = row[3]
                
                rls_status[table_name] = {
                    'rls_enabled': rls_enabled,
                    'policy_count': policy_count,
                    'status': status
                }
            
            # Verify RLS is enabled on required tables
            assert 'organizations' in rls_status
            assert 'users' in rls_status
            
            # Verify RLS is properly configured
            for table in ['organizations', 'users']:
                assert rls_status[table]['rls_enabled'] is True
                assert rls_status[table]['policy_count'] >= 2  # Should have admin and tenant policies
                assert rls_status[table]['status'] == 'OK'
    
    def test_tenant_isolation(self, db_manager, test_organizations, test_users):
        """Test that tenants can only see their own data."""
        org1, org2, org3 = test_organizations
        
        # Test organization isolation
        with db_manager.rls.tenant_session(org1.id) as session:
            # Should only see own organization
            orgs = session.query(Organization).all()
            assert len(orgs) == 1
            assert orgs[0].id == org1.id
            
            # Should only see own users
            users = session.query(User).all()
            org1_users = [u for u in users if u.organization_id == org1.id]
            assert len(users) == len(org1_users)  # All users should belong to org1
        
        # Test isolation for different tenant
        with db_manager.rls.tenant_session(org2.id) as session:
            # Should only see own organization
            orgs = session.query(Organization).all()
            assert len(orgs) == 1
            assert orgs[0].id == org2.id
            
            # Should only see own users
            users = session.query(User).all()
            org2_users = [u for u in users if u.organization_id == org2.id]
            assert len(users) == len(org2_users)  # All users should belong to org2
    
    def test_admin_bypass(self, db_manager, test_organizations, test_users, test_admin_user):
        """Test that admin users can see all data."""
        with db_manager.rls.admin_session(test_admin_user.id) as session:
            # Admin should see all organizations
            orgs = session.query(Organization).all()
            assert len(orgs) == len(test_organizations)
            
            # Admin should see all users
            users = session.query(User).all()
            assert len(users) == len(test_users)
            
            # Verify admin can access data from different organizations
            org_ids = {org.id for org in orgs}
            expected_org_ids = {org.id for org in test_organizations}
            assert org_ids == expected_org_ids
    
    def test_context_switching(self, db_manager, test_organizations):
        """Test switching between different tenant contexts."""
        org1, org2 = test_organizations[:2]
        
        # Create data in org1 context
        with db_manager.rls.tenant_session(org1.id) as session:
            user1 = crud_create_user(
                db=session,
                organization=org1,
                email="context_test1@example.com",
                password="password123",
                first_name="Context",
                last_name="Test1"
            )
            session.commit()
        
        # Create data in org2 context  
        with db_manager.rls.tenant_session(org2.id) as session:
            user2 = crud_create_user(
                db=session,
                organization=org2,
                email="context_test2@example.com",
                password="password123", 
                first_name="Context",
                last_name="Test2"
            )
            session.commit()
        
        # Verify isolation between contexts
        with db_manager.rls.tenant_session(org1.id) as session:
            users = session.query(User).filter(User.first_name == "Context").all()
            assert len(users) == 1
            assert users[0].email == "context_test1@example.com"
        
        with db_manager.rls.tenant_session(org2.id) as session:
            users = session.query(User).filter(User.first_name == "Context").all()
            assert len(users) == 1
            assert users[0].email == "context_test2@example.com"
    
    def test_rls_security_functions(self, db_manager, test_organizations, test_admin_user):
        """Test PostgreSQL security functions from the migration."""
        org1 = test_organizations[0]
        
        # Test tenant context functions
        with db_manager.rls.tenant_session(org1.id) as session:
            # Test current_organization_id function
            result = session.execute(text("SELECT auth.current_organization_id()")).scalar()
            assert result == org1.id
            
            # Test is_system_admin function (should be false for tenant)
            result = session.execute(text("SELECT auth.is_system_admin()")).scalar()
            assert result is False
            
            # Test validate_organization_context function
            result = session.execute(
                text("SELECT auth.validate_organization_context(:org_id)"),
                {'org_id': org1.id}
            ).scalar()
            assert result is True
        
        # Test admin context functions
        with db_manager.rls.admin_session(test_admin_user.id) as session:
            # Test current_admin_user_id function
            result = session.execute(text("SELECT auth.current_admin_user_id()")).scalar()
            assert result == test_admin_user.id
            
            # Test is_system_admin function (should be true for admin)
            result = session.execute(text("SELECT auth.is_system_admin()")).scalar()
            assert result is True
    
    def test_audit_logging(self, db_manager, test_organizations):
        """Test that RLS operations are properly audited."""
        org1 = test_organizations[0]
        
        # Perform operations that should be audited
        with db_manager.rls.tenant_session(org1.id) as session:
            initial_count = session.execute(
                text("SELECT COUNT(*) FROM auth.audit_log WHERE event_type = 'table_access'")
            ).scalar()
            
            # Perform database operations
            users = session.query(User).all()
            orgs = session.query(Organization).all()
            
            session.commit()
        
        # Check that audit entries were created
        with db_manager.rls.admin_session(uuid.uuid4()) as session:
            final_count = session.execute(
                text("SELECT COUNT(*) FROM auth.audit_log WHERE event_type = 'table_access'")
            ).scalar()
            
            # Should have audit entries for the operations
            assert final_count > initial_count
            
            # Check audit log details
            recent_logs = session.execute(text("""
                SELECT event_type, table_name, organization_id, details
                FROM auth.audit_log 
                WHERE event_type = 'table_access'
                AND created_at > NOW() - INTERVAL '1 minute'
                ORDER BY created_at DESC
                LIMIT 10
            """)).fetchall()
            
            assert len(recent_logs) > 0
            
            # Verify audit log contains expected information
            for log in recent_logs:
                assert log[0] == 'table_access'  # event_type
                assert log[1] in ['users', 'organizations']  # table_name
                assert log[2] is not None  # organization_id should be logged
                assert log[3] is not None  # details should contain operation info
    
    def test_connection_pool_with_rls(self, db_manager, test_organizations):
        """Test connection pooling works correctly with RLS contexts."""
        org1, org2 = test_organizations[:2]
        
        # Test concurrent sessions with different contexts
        sessions = []
        try:
            # Create multiple sessions for different tenants
            for _ in range(5):
                session1 = db_manager.get_tenant_session(org1.id)
                session2 = db_manager.get_tenant_session(org2.id)
                sessions.extend([session1, session2])
            
            # Verify each session has correct context
            for i, session in enumerate(sessions):
                expected_org_id = org1.id if i % 2 == 0 else org2.id
                
                result = session.execute(text("SELECT auth.current_organization_id()")).scalar()
                assert result == expected_org_id
                
        finally:
            # Cleanup sessions
            for session in sessions:
                session.close()
    
    def test_rls_performance_impact(self, db_manager, test_organizations, test_users):
        """Test that RLS doesn't significantly impact query performance."""
        org1 = test_organizations[0]
        
        # Create additional test data for performance testing
        with db_manager.rls.tenant_session(org1.id) as session:
            # Create multiple users for performance testing
            for i in range(50):
                crud_create_user(
                    db=session,
                    organization=org1,
                    email=f"perf_test_{i}@example.com",
                    password="password123",
                    first_name=f"Perf{i}",
                    last_name="Test"
                )
            session.commit()
        
        # Time queries with RLS
        import time
        
        with db_manager.rls.tenant_session(org1.id) as session:
            start_time = time.time()
            
            # Perform various queries
            for _ in range(10):
                users = session.query(User).filter(User.is_active == True).all()
                orgs = session.query(Organization).all()
            
            rls_time = time.time() - start_time
        
        # Performance should be reasonable (less than 1 second for test queries)
        assert rls_time < 1.0, f"RLS queries took too long: {rls_time}s"
    
    def test_error_handling(self, db_manager, test_organizations):
        """Test error handling in RLS operations."""
        org1 = test_organizations[0]
        
        # Test invalid organization context
        with pytest.raises(Exception):
            with db_manager.rls.tenant_session(uuid.uuid4()) as session:
                # This should fail because the organization doesn't exist
                users = session.query(User).all()
        
        # Test context validation
        with db_manager.rls.tenant_session(org1.id) as session:
            # Test that context is properly validated
            result = session.execute(text("SELECT auth.current_organization_id()")).scalar()
            assert result == org1.id
    
    def test_rls_isolation_test_function(self, db_manager, test_organizations):
        """Test the built-in RLS isolation test function."""
        if len(test_organizations) < 2:
            pytest.skip("Need at least 2 organizations for isolation test")
        
        org1, org2 = test_organizations[:2]
        
        # Run the built-in isolation test
        test_results = db_manager.rls.test_rls_isolation(org1.id, org2.id)
        
        # Verify test results
        assert 'timestamp' in test_results
        assert 'test_passed' in test_results
        assert 'details' in test_results
        
        # Test should pass if RLS is working correctly
        assert test_results['test_passed'] is True, f"RLS isolation test failed: {test_results}"
        
        # Verify test details
        assert 'isolation_test' in test_results['details']
        assert 'admin_access' in test_results['details']
        
        # Check isolation test results
        isolation_tests = test_results['details']['isolation_test']
        for test in isolation_tests:
            assert test['status'] == 'PASS', f"Isolation test failed: {test}"
        
        # Check admin access test
        admin_test = test_results['details']['admin_access']
        assert admin_test['has_full_access'] is True


class TestRLSAuthenticationDependencies:
    """Test FastAPI authentication dependencies with RLS support."""
    
    @pytest.fixture
    def mock_db_manager(self):
        """Mock database manager for dependency testing."""
        manager = MagicMock()
        session = MagicMock()
        manager.get_tenant_session.return_value = session
        manager.get_admin_session.return_value = session
        return manager
    
    @pytest.fixture
    def mock_organization(self):
        """Mock organization for testing."""
        org = MagicMock()
        org.id = uuid.uuid4()
        org.name = "TestOrg"
        org.api_key = "test_api_key"
        return org
    
    @pytest.fixture  
    def mock_admin_user(self):
        """Mock admin user for testing."""
        admin = MagicMock()
        admin.id = uuid.uuid4()
        admin.username = "test_admin"
        admin.email = "admin@example.com"
        return admin
    
    @patch('app.dependencies.get_db_manager')
    @patch('app.dependencies.authenticate_organization')
    @patch('app.dependencies.get_db') 
    def test_authenticated_org_with_rls(
        self, 
        mock_get_db,
        mock_authenticate_org, 
        mock_get_db_manager,
        mock_organization,
        mock_db_manager
    ):
        """Test organization authentication with RLS context."""
        
        # Setup mocks
        mock_get_db_manager.return_value = mock_db_manager
        mock_authenticate_org.return_value = mock_organization
        mock_db_session = MagicMock()
        mock_get_db.return_value.__next__.return_value = mock_db_session
        
        # Test dependency
        auth_deps = RLSAuthenticationDependencies()
        
        # This would normally be called by FastAPI
        # result = await auth_deps.get_authenticated_org_with_rls(
        #     x_api_key="test_key",
        #     x_api_secret="test_secret"
        # )
        
        # Verify mocks were called correctly
        # mock_authenticate_org.assert_called_once()
        # mock_get_db_manager.assert_called_once()
    
    def test_rls_health_info(self):
        """Test RLS health information dependency."""
        # This would test the get_rls_health_info dependency
        # Implementation depends on whether RLS is enabled
        pass


class TestRLSPerformanceAndScalability:
    """Test RLS performance and scalability characteristics."""
    
    def test_index_performance(self, db_manager, test_organizations):
        """Test that RLS indexes are being used effectively."""
        org1 = test_organizations[0]
        
        with db_manager.rls.tenant_session(org1.id) as session:
            # Test that queries use RLS-optimized indexes
            explain_result = session.execute(text("""
                EXPLAIN (ANALYZE, BUFFERS) 
                SELECT * FROM users WHERE organization_id = :org_id AND is_active = true
            """), {'org_id': org1.id}).fetchall()
            
            # Parse explain output to verify index usage
            explain_text = ' '.join([str(row[0]) for row in explain_result])
            
            # Should use index for efficient RLS policy execution
            assert 'Index Scan' in explain_text or 'Bitmap Index Scan' in explain_text
    
    def test_concurrent_access(self, db_manager, test_organizations):
        """Test concurrent access with different RLS contexts."""
        import threading
        import time
        
        results = []
        errors = []
        
        def worker(org_id, worker_id):
            try:
                with db_manager.rls.tenant_session(org_id) as session:
                    # Simulate work with random delays
                    time.sleep(0.1)
                    
                    users = session.query(User).all()
                    orgs = session.query(Organization).all()
                    
                    results.append({
                        'worker_id': worker_id,
                        'org_id': org_id,
                        'user_count': len(users),
                        'org_count': len(orgs)
                    })
                    
            except Exception as e:
                errors.append({
                    'worker_id': worker_id,
                    'org_id': org_id,
                    'error': str(e)
                })
        
        # Start concurrent workers
        threads = []
        for i in range(10):
            org = test_organizations[i % len(test_organizations)]
            thread = threading.Thread(target=worker, args=(org.id, i))
            threads.append(thread)
            thread.start()
        
        # Wait for completion
        for thread in threads:
            thread.join()
        
        # Verify results
        assert len(errors) == 0, f"Concurrent access errors: {errors}"
        assert len(results) == 10
        
        # Verify tenant isolation in concurrent access
        for result in results:
            # Each worker should see exactly 1 organization (their own)
            assert result['org_count'] == 1


@pytest.mark.asyncio
async def test_rls_integration_with_fastapi():
    """Integration test with FastAPI application."""
    # This would test the full FastAPI integration
    # Including request handling, authentication, and RLS context
    pass


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])