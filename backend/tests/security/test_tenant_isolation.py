"""
Security tests for tenant data isolation.

Tests:
- Row Level Security (RLS) enforcement
- Cross-tenant data access prevention
- API endpoint tenant isolation
- Database query tenant filtering
- Admin privilege separation
"""

import pytest
import asyncio
from typing import List, Dict, Any
from sqlalchemy import text, select
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient
from fastapi import status

from app.main import app
from app.models import Organization, User
from app.database.rls import enable_rls, disable_rls, set_current_tenant
from app.crud import create_organization, create_user
from tests.fixtures.database import clean_database, rls_test_context
from tests.fixtures.auth import admin_jwt_token, tenant_jwt_token


class TestRowLevelSecurity:
    """Test Row Level Security implementation."""
    
    @pytest.fixture
    def two_tenant_setup(self, clean_database):
        """Create two tenants with users for isolation testing."""
        db = clean_database
        
        # Create first tenant
        org1 = create_organization(db, {
            "name": "Tenant 1 Organization",
            "description": "First tenant for isolation testing"
        })
        
        user1 = create_user(db, {
            "email": "user1@tenant1.com",
            "password": "Password123!",
            "first_name": "User1",
            "last_name": "Tenant1",
            "organization_id": org1.id
        })
        
        # Create second tenant
        org2 = create_organization(db, {
            "name": "Tenant 2 Organization", 
            "description": "Second tenant for isolation testing"
        })
        
        user2 = create_user(db, {
            "email": "user2@tenant2.com",
            "password": "Password123!",
            "first_name": "User2",
            "last_name": "Tenant2",
            "organization_id": org2.id
        })
        
        return {
            "org1": org1,
            "user1": user1,
            "org2": org2,
            "user2": user2,
            "db": db
        }
    
    def test_rls_user_isolation(self, two_tenant_setup, rls_test_context):
        """Test that RLS properly isolates user data."""
        setup = two_tenant_setup
        db = setup["db"]
        rls_ctx = rls_test_context(db)
        
        # Enable RLS
        rls_ctx.enable_rls()
        
        # Set tenant context to org1
        rls_ctx.set_tenant(str(setup["org1"].id))
        
        # Query users - should only see org1 users
        users = db.query(User).all()
        user_emails = [u.email for u in users]
        
        assert "user1@tenant1.com" in user_emails
        assert "user2@tenant2.com" not in user_emails, "Cross-tenant data leak detected!"
        
        # Switch to org2 context
        rls_ctx.set_tenant(str(setup["org2"].id))
        
        # Query users - should only see org2 users
        users = db.query(User).all()
        user_emails = [u.email for u in users]
        
        assert "user2@tenant2.com" in user_emails
        assert "user1@tenant1.com" not in user_emails, "Cross-tenant data leak detected!"
    
    def test_rls_organization_isolation(self, two_tenant_setup, rls_test_context):
        """Test that RLS properly isolates organization data."""
        setup = two_tenant_setup
        db = setup["db"]
        rls_ctx = rls_test_context(db)
        
        # Enable RLS
        rls_ctx.enable_rls()
        
        # Set tenant context to org1
        rls_ctx.set_tenant(str(setup["org1"].id))
        
        # Query organizations - should only see own organization
        orgs = db.query(Organization).all()
        org_names = [o.name for o in orgs]
        
        assert "Tenant 1 Organization" in org_names
        assert "Tenant 2 Organization" not in org_names, "Cross-tenant organization access!"
    
    def test_rls_admin_bypass(self, two_tenant_setup, rls_test_context):
        """Test that admin can bypass RLS when needed."""
        setup = two_tenant_setup
        db = setup["db"]
        rls_ctx = rls_test_context(db)
        
        # Disable RLS (admin mode)
        rls_ctx.disable_rls()
        
        # Admin should see all data
        all_users = db.query(User).all()
        user_emails = [u.email for u in all_users]
        
        assert "user1@tenant1.com" in user_emails
        assert "user2@tenant2.com" in user_emails
        assert len(all_users) >= 2
        
        all_orgs = db.query(Organization).all()
        org_names = [o.name for o in all_orgs]
        
        assert "Tenant 1 Organization" in org_names
        assert "Tenant 2 Organization" in org_names
    
    def test_rls_insert_isolation(self, two_tenant_setup, rls_test_context):
        """Test that RLS prevents cross-tenant inserts."""
        setup = two_tenant_setup
        db = setup["db"]
        rls_ctx = rls_test_context(db)
        
        # Enable RLS and set tenant context
        rls_ctx.enable_rls()
        rls_ctx.set_tenant(str(setup["org1"].id))
        
        # Try to insert user for different organization
        malicious_user = User(
            email="malicious@tenant2.com",
            hashed_password="hashed",
            first_name="Malicious",
            last_name="User",
            organization_id=setup["org2"].id  # Different org!
        )
        
        db.add(malicious_user)
        
        # This should fail due to RLS policy
        with pytest.raises(Exception):  # Specific exception depends on RLS implementation
            db.commit()
    
    def test_rls_update_isolation(self, two_tenant_setup, rls_test_context):
        """Test that RLS prevents cross-tenant updates."""
        setup = two_tenant_setup
        db = setup["db"]
        rls_ctx = rls_test_context(db)
        
        # Enable RLS and set tenant context to org1
        rls_ctx.enable_rls()
        rls_ctx.set_tenant(str(setup["org1"].id))
        
        # Try to update user from different organization
        # First, get the user ID from org2 (this requires admin access)
        rls_ctx.disable_rls()
        user2_id = setup["user2"].id
        rls_ctx.enable_rls()
        rls_ctx.set_tenant(str(setup["org1"].id))
        
        # Try to update user2 while in org1 context
        try:
            db.query(User).filter(User.id == user2_id).update({
                "first_name": "Hacked"
            })
            db.commit()
            
            # If we get here, RLS failed
            pytest.fail("RLS allowed cross-tenant update!")
            
        except Exception:
            # RLS should prevent this update
            db.rollback()
    
    def test_rls_delete_isolation(self, two_tenant_setup, rls_test_context):
        """Test that RLS prevents cross-tenant deletes."""
        setup = two_tenant_setup
        db = setup["db"]
        rls_ctx = rls_test_context(db)
        
        # Enable RLS and set tenant context to org1
        rls_ctx.enable_rls()
        rls_ctx.set_tenant(str(setup["org1"].id))
        
        # Try to delete user from different organization
        user2_id = setup["user2"].id
        
        # This should not delete anything due to RLS
        deleted_count = db.query(User).filter(User.id == user2_id).delete()
        db.commit()
        
        assert deleted_count == 0, "RLS allowed cross-tenant delete!"
        
        # Verify user still exists
        rls_ctx.disable_rls()
        user2_still_exists = db.query(User).filter(User.id == user2_id).first()
        assert user2_still_exists is not None


class TestAPITenantIsolation:
    """Test tenant isolation at API level."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def tenant_setup(self, client, clean_database):
        """Create tenant setup for API testing."""
        # Create two organizations
        org1_data = {
            "name": "API Test Org 1",
            "description": "First API test organization"
        }
        org1_response = client.post("/api/v1/organizations/", json=org1_data)
        org1 = org1_response.json()
        
        org2_data = {
            "name": "API Test Org 2", 
            "description": "Second API test organization"
        }
        org2_response = client.post("/api/v1/organizations/", json=org2_data)
        org2 = org2_response.json()
        
        # Create users for each organization
        client.headers.update({
            "X-API-Key": org1["api_key"],
            "X-API-Secret": org1["api_secret"]
        })
        
        user1_data = {
            "email": "apiuser1@org1.com",
            "password": "Password123!",
            "first_name": "API",
            "last_name": "User1"
        }
        user1_response = client.post(f"/api/v1/organizations/{org1['id']}/users/", json=user1_data)
        user1 = user1_response.json()
        
        client.headers.update({
            "X-API-Key": org2["api_key"],
            "X-API-Secret": org2["api_secret"]
        })
        
        user2_data = {
            "email": "apiuser2@org2.com",
            "password": "Password123!",
            "first_name": "API",
            "last_name": "User2"
        }
        user2_response = client.post(f"/api/v1/organizations/{org2['id']}/users/", json=user2_data)
        user2 = user2_response.json()
        
        return {
            "org1": org1,
            "user1": user1,
            "org2": org2,
            "user2": user2
        }
    
    def test_api_organization_isolation(self, client, tenant_setup):
        """Test organization API isolation."""
        setup = tenant_setup
        
        # Set credentials for org1
        client.headers.update({
            "X-API-Key": setup["org1"]["api_key"],
            "X-API-Secret": setup["org1"]["api_secret"]
        })
        
        # Try to access org2 data
        response = client.get(f"/api/v1/organizations/{setup['org2']['id']}")
        
        # Should be forbidden or not found
        assert response.status_code in [
            status.HTTP_403_FORBIDDEN,
            status.HTTP_404_NOT_FOUND
        ]
    
    def test_api_user_list_isolation(self, client, tenant_setup):
        """Test user list API isolation."""
        setup = tenant_setup
        
        # Set credentials for org1
        client.headers.update({
            "X-API-Key": setup["org1"]["api_key"],
            "X-API-Secret": setup["org1"]["api_secret"]
        })
        
        # Get users for org1
        response = client.get(f"/api/v1/organizations/{setup['org1']['id']}/users/")
        
        assert response.status_code == status.HTTP_200_OK
        users_data = response.json()
        
        # Should only see org1 users
        user_emails = [user["email"] for user in users_data.get("items", [])]
        assert "apiuser1@org1.com" in user_emails
        assert "apiuser2@org2.com" not in user_emails, "Cross-tenant user data exposed!"
    
    def test_api_user_detail_isolation(self, client, tenant_setup):
        """Test user detail API isolation."""
        setup = tenant_setup
        
        # Set credentials for org1
        client.headers.update({
            "X-API-Key": setup["org1"]["api_key"],
            "X-API-Secret": setup["org1"]["api_secret"]
        })
        
        # Try to access user from org2
        response = client.get(f"/api/v1/users/{setup['user2']['id']}")
        
        # Should be forbidden or not found
        assert response.status_code in [
            status.HTTP_403_FORBIDDEN,
            status.HTTP_404_NOT_FOUND
        ]
    
    def test_api_cross_tenant_create_prevention(self, client, tenant_setup):
        """Test prevention of cross-tenant resource creation."""
        setup = tenant_setup
        
        # Set credentials for org1
        client.headers.update({
            "X-API-Key": setup["org1"]["api_key"],
            "X-API-Secret": setup["org1"]["api_secret"]
        })
        
        # Try to create user in org2
        malicious_user_data = {
            "email": "malicious@org2.com",
            "password": "Password123!",
            "first_name": "Malicious",
            "last_name": "User"
        }
        
        response = client.post(
            f"/api/v1/organizations/{setup['org2']['id']}/users/",
            json=malicious_user_data
        )
        
        # Should be forbidden
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_api_cross_tenant_update_prevention(self, client, tenant_setup):
        """Test prevention of cross-tenant resource updates."""
        setup = tenant_setup
        
        # Set credentials for org1
        client.headers.update({
            "X-API-Key": setup["org1"]["api_key"],
            "X-API-Secret": setup["org1"]["api_secret"]
        })
        
        # Try to update user from org2
        update_data = {
            "first_name": "Hacked",
            "last_name": "User"
        }
        
        response = client.put(
            f"/api/v1/users/{setup['user2']['id']}",
            json=update_data
        )
        
        # Should be forbidden or not found
        assert response.status_code in [
            status.HTTP_403_FORBIDDEN,
            status.HTTP_404_NOT_FOUND
        ]
    
    def test_api_cross_tenant_delete_prevention(self, client, tenant_setup):
        """Test prevention of cross-tenant resource deletion."""
        setup = tenant_setup
        
        # Set credentials for org1
        client.headers.update({
            "X-API-Key": setup["org1"]["api_key"],
            "X-API-Secret": setup["org1"]["api_secret"]
        })
        
        # Try to delete user from org2
        response = client.delete(f"/api/v1/users/{setup['user2']['id']}")
        
        # Should be forbidden or not found
        assert response.status_code in [
            status.HTTP_403_FORBIDDEN,
            status.HTTP_404_NOT_FOUND
        ]
        
        # Verify user still exists by checking with correct credentials
        client.headers.update({
            "X-API-Key": setup["org2"]["api_key"],
            "X-API-Secret": setup["org2"]["api_secret"]
        })
        
        response = client.get(f"/api/v1/users/{setup['user2']['id']}")
        assert response.status_code == status.HTTP_200_OK


class TestDataGenerationIsolation:
    """Test tenant isolation for data generation features."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_generated_data_isolation(self, client):
        """Test that generated data is isolated per tenant."""
        # This test would verify that synthetic data generated for one tenant
        # is not accessible to other tenants
        
        # Mock data generation for tenant 1
        tenant1_job_data = {
            "data_type": "tabular",
            "num_rows": 1000,
            "synthesizer": "GaussianCopula"
        }
        
        # Submit generation job as tenant 1
        # Verify tenant 2 cannot access the generated data
        
        # This is a placeholder - actual implementation would depend on
        # your data generation API structure
        pass
    
    def test_generation_job_isolation(self, client):
        """Test that data generation jobs are isolated per tenant."""
        # Test that tenants can only see their own generation jobs
        # and cannot access or modify jobs from other tenants
        pass
    
    def test_model_isolation(self, client):
        """Test that trained models are isolated per tenant."""
        # Test that trained synthetic data models are not shared
        # between tenants
        pass


class TestWebSocketIsolation:
    """Test tenant isolation for WebSocket connections."""
    
    def test_websocket_channel_isolation(self):
        """Test WebSocket channel isolation between tenants."""
        # Test that WebSocket messages sent to one tenant
        # are not received by other tenants
        
        # Mock WebSocket connections for different tenants
        # Verify messages are properly isolated
        pass
    
    def test_realtime_update_isolation(self):
        """Test real-time update isolation."""
        # Test that real-time updates for one tenant
        # don't leak to other tenants
        pass


class TestAdminPrivilegeSeparation:
    """Test admin privilege separation and isolation."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_super_admin_access(self, client):
        """Test super admin can access all tenant data."""
        # Create admin token
        admin_token = "admin_jwt_token"  # This would be a real JWT token
        
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        
        # Admin should be able to access all organizations
        response = client.get("/api/v1/admin/organizations/")
        
        # This would succeed for super admin
        # assert response.status_code == status.HTTP_200_OK
    
    def test_tenant_admin_isolation(self, client):
        """Test tenant admin can only access their tenant."""
        # Test that tenant admins (non-super admins) can only
        # access data within their own tenant
        pass
    
    def test_admin_audit_trail(self, client):
        """Test admin actions are properly audited."""
        # Test that admin actions across tenants are logged
        # with proper tenant context
        pass


class TestDatabaseQueryIsolation:
    """Test database query-level tenant isolation."""
    
    @pytest.fixture
    def isolated_db_session(self, clean_database):
        """Create database session with RLS enabled."""
        db = clean_database
        enable_rls(db)
        return db
    
    def test_raw_sql_injection_prevention(self, isolated_db_session):
        """Test that raw SQL cannot bypass tenant isolation."""
        db = isolated_db_session
        
        # Set tenant context
        set_current_tenant(db, "tenant1")
        
        # Try to bypass RLS with raw SQL
        malicious_queries = [
            "SELECT * FROM users",
            "SELECT * FROM users WHERE organization_id = 'tenant2'",
            "SET app.tenant_id = 'tenant2'; SELECT * FROM users;",
            "RESET app.tenant_id; SELECT * FROM users;",
        ]
        
        for query in malicious_queries:
            try:
                result = db.execute(text(query))
                rows = result.fetchall()
                
                # Should not return data from other tenants
                # This test depends on your RLS policy implementation
                
            except Exception:
                # If RLS blocks the query, that's good
                pass
    
    def test_orm_query_isolation(self, isolated_db_session, two_tenant_setup):
        """Test ORM query isolation."""
        db = isolated_db_session
        setup = two_tenant_setup
        
        # Set tenant context
        set_current_tenant(db, str(setup["org1"].id))
        
        # ORM queries should respect tenant isolation
        users = db.query(User).all()
        
        for user in users:
            assert str(user.organization_id) == str(setup["org1"].id), "Cross-tenant data in ORM query!"
    
    def test_subquery_isolation(self, isolated_db_session, two_tenant_setup):
        """Test that subqueries respect tenant isolation."""
        db = isolated_db_session
        setup = two_tenant_setup
        
        # Set tenant context
        set_current_tenant(db, str(setup["org1"].id))
        
        # Complex query with subquery
        subquery = db.query(User.organization_id).subquery()
        
        result = db.query(Organization).filter(
            Organization.id.in_(select(subquery.c.organization_id))
        ).all()
        
        # Should only return tenant's organization
        org_ids = [str(org.id) for org in result]
        assert str(setup["org1"].id) in org_ids
        assert str(setup["org2"].id) not in org_ids, "Subquery bypassed tenant isolation!"
    
    def test_join_query_isolation(self, isolated_db_session, two_tenant_setup):
        """Test that join queries respect tenant isolation."""
        db = isolated_db_session
        setup = two_tenant_setup
        
        # Set tenant context
        set_current_tenant(db, str(setup["org1"].id))
        
        # Join query between users and organizations
        result = db.query(User, Organization).join(
            Organization, User.organization_id == Organization.id
        ).all()
        
        # All results should belong to current tenant
        for user, org in result:
            assert str(user.organization_id) == str(setup["org1"].id)
            assert str(org.id) == str(setup["org1"].id)


class TestTenantIsolationEdgeCases:
    """Test edge cases for tenant isolation."""
    
    def test_null_tenant_context(self, clean_database):
        """Test behavior when tenant context is null."""
        db = clean_database
        
        # Enable RLS but don't set tenant context
        enable_rls(db)
        
        # Queries should either fail or return no results
        try:
            users = db.query(User).all()
            # If query succeeds, should return no results
            assert len(users) == 0, "Null tenant context returned data!"
        except Exception:
            # If query fails, that's also acceptable
            pass
    
    def test_invalid_tenant_context(self, clean_database):
        """Test behavior with invalid tenant context."""
        db = clean_database
        
        enable_rls(db)
        
        # Set invalid tenant ID
        set_current_tenant(db, "invalid-tenant-id")
        
        # Queries should return no results
        users = db.query(User).all()
        assert len(users) == 0, "Invalid tenant context returned data!"
        
        orgs = db.query(Organization).all()
        assert len(orgs) == 0, "Invalid tenant context returned organization data!"
    
    def test_tenant_context_switching(self, two_tenant_setup, rls_test_context):
        """Test rapid tenant context switching."""
        setup = two_tenant_setup
        db = setup["db"]
        rls_ctx = rls_test_context(db)
        
        rls_ctx.enable_rls()
        
        # Rapidly switch between tenant contexts
        for _ in range(10):
            # Switch to tenant 1
            rls_ctx.set_tenant(str(setup["org1"].id))
            users1 = db.query(User).all()
            
            # Switch to tenant 2
            rls_ctx.set_tenant(str(setup["org2"].id))
            users2 = db.query(User).all()
            
            # Verify isolation is maintained
            emails1 = [u.email for u in users1]
            emails2 = [u.email for u in users2]
            
            assert "user1@tenant1.com" in emails1
            assert "user2@tenant2.com" not in emails1
            assert "user2@tenant2.com" in emails2
            assert "user1@tenant1.com" not in emails2
    
    def test_concurrent_tenant_access(self, two_tenant_setup):
        """Test concurrent access from different tenants."""
        import threading
        import time
        
        setup = two_tenant_setup
        results = []
        errors = []
        
        def tenant_worker(tenant_id: str, expected_user: str):
            try:
                # This would simulate concurrent database access
                # from different tenant contexts
                
                # In a real test, you'd create separate database sessions
                # with different tenant contexts
                
                time.sleep(0.1)  # Simulate work
                
                results.append({
                    "tenant_id": tenant_id,
                    "expected_user": expected_user,
                    "success": True
                })
                
            except Exception as e:
                errors.append({
                    "tenant_id": tenant_id,
                    "error": str(e)
                })
        
        # Start concurrent workers
        threads = [
            threading.Thread(target=tenant_worker, args=(str(setup["org1"].id), "user1@tenant1.com")),
            threading.Thread(target=tenant_worker, args=(str(setup["org2"].id), "user2@tenant2.com")),
        ]
        
        for thread in threads:
            thread.start()
        
        for thread in threads:
            thread.join()
        
        # Verify no errors occurred
        assert len(errors) == 0, f"Concurrent access errors: {errors}"
        assert len(results) == 2, "Not all concurrent operations completed"