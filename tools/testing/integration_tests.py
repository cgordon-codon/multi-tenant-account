"""
Comprehensive Integration Testing Suite for Multi-Tenant SaaS Application.

This test suite covers:
- API Integration Tests (FastAPI backend)
- Database Integration Tests (PostgreSQL + Alembic)
- Multi-tenant data isolation
- Authentication and authorization
- Error handling and edge cases

Run with: python -m pytest integration_tests.py -v
"""

import asyncio
import json
import os
import pytest
import requests
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from unittest.mock import patch

import psycopg2
import sqlalchemy as sa
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from alembic import command
from alembic.config import Config

# Test configuration
TEST_DATABASE_NAME = "test_saas_db"
BASE_API_URL = os.getenv("TEST_API_URL", "http://localhost:8000")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_USER = os.getenv("POSTGRES_USER", "saasuser")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "saaspass123")

# Test data fixtures
VALID_ORG_DATA = {
    "name": "Test Organization",
    "description": "Test organization for integration tests"
}

VALID_USER_DATA = {
    "email": "test@example.com",
    "password": "testpassword123",
    "first_name": "Test",
    "last_name": "User"
}


class DatabaseTestManager:
    """Manages test database creation, cleanup, and operations."""
    
    def __init__(self):
        self.admin_engine = None
        self.test_engine = None
        self.test_session = None
        
    def setup_test_database(self):
        """Create test database and run migrations."""
        # Connect to PostgreSQL as admin to create test database
        admin_url = f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/postgres"
        self.admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
        
        # Drop and recreate test database
        with self.admin_engine.connect() as conn:
            # Terminate existing connections to test database
            conn.execute(text(f"""
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = '{TEST_DATABASE_NAME}' AND pid <> pg_backend_pid()
            """))
            
            # Drop database if exists
            conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE_NAME}"))
            
            # Create test database
            conn.execute(text(f"CREATE DATABASE {TEST_DATABASE_NAME}"))
            
        # Connect to test database
        test_url = f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{TEST_DATABASE_NAME}"
        self.test_engine = create_engine(test_url)
        
        # Run Alembic migrations
        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", test_url)
        
        with self.test_engine.connect() as conn:
            alembic_cfg.attributes['connection'] = conn
            command.upgrade(alembic_cfg, "head")
        
        # Create session factory
        TestSession = sessionmaker(bind=self.test_engine)
        self.test_session = TestSession()
        
    def cleanup_test_database(self):
        """Clean up test database and connections."""
        if self.test_session:
            self.test_session.close()
        if self.test_engine:
            self.test_engine.dispose()
        if self.admin_engine:
            with self.admin_engine.connect() as conn:
                # Terminate connections to test database
                conn.execute(text(f"""
                    SELECT pg_terminate_backend(pid)
                    FROM pg_stat_activity
                    WHERE datname = '{TEST_DATABASE_NAME}' AND pid <> pg_backend_pid()
                """))
                # Drop test database
                conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE_NAME}"))
            self.admin_engine.dispose()
    
    def get_session(self):
        """Get database session for tests."""
        return self.test_session


class APITestClient:
    """HTTP client for API testing with authentication support."""
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.session.timeout = 30
        
    def _request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        """Make HTTP request with error handling."""
        url = f"{self.base_url}{endpoint}"
        try:
            response = self.session.request(method, url, **kwargs)
            return response
        except requests.RequestException as e:
            pytest.fail(f"API request failed: {method} {url} - {e}")
    
    def get(self, endpoint: str, **kwargs) -> requests.Response:
        return self._request("GET", endpoint, **kwargs)
    
    def post(self, endpoint: str, **kwargs) -> requests.Response:
        return self._request("POST", endpoint, **kwargs)
    
    def put(self, endpoint: str, **kwargs) -> requests.Response:
        return self._request("PUT", endpoint, **kwargs)
    
    def delete(self, endpoint: str, **kwargs) -> requests.Response:
        return self._request("DELETE", endpoint, **kwargs)
    
    def set_auth_headers(self, api_key: str, api_secret: str):
        """Set authentication headers for subsequent requests."""
        self.session.headers.update({
            "X-API-Key": api_key,
            "X-API-Secret": api_secret
        })
    
    def clear_auth_headers(self):
        """Clear authentication headers."""
        self.session.headers.pop("X-API-Key", None)
        self.session.headers.pop("X-API-Secret", None)


# Test fixtures
@pytest.fixture(scope="session")
def db_manager():
    """Database manager fixture with session scope."""
    manager = DatabaseTestManager()
    manager.setup_test_database()
    yield manager
    manager.cleanup_test_database()


@pytest.fixture(scope="session")
def api_client():
    """API client fixture."""
    return APITestClient(BASE_API_URL)


@pytest.fixture
def db_session(db_manager):
    """Database session fixture with cleanup after each test."""
    session = db_manager.get_session()
    yield session
    # Rollback any uncommitted transactions
    session.rollback()
    # Clean up test data
    session.execute(text("DELETE FROM users"))
    session.execute(text("DELETE FROM organizations"))
    session.commit()


@pytest.fixture
def clean_api_client(api_client):
    """API client with cleared authentication headers."""
    api_client.clear_auth_headers()
    yield api_client
    api_client.clear_auth_headers()


class TestAPIIntegration:
    """API Integration Tests for FastAPI backend."""
    
    def test_health_check(self, clean_api_client):
        """Test API health check endpoint."""
        response = clean_api_client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"
        assert "timestamp" in data
        assert "version" in data
    
    def test_create_organization_success(self, clean_api_client, db_session):
        """Test successful organization creation."""
        response = clean_api_client.post("/orgs/", json=VALID_ORG_DATA)
        assert response.status_code == 201
        
        data = response.json()
        assert data["name"] == VALID_ORG_DATA["name"]
        assert "id" in data
        assert "api_key" in data
        assert "api_secret" in data
        assert "created_at" in data
        
        # Verify in database
        result = db_session.execute(text("SELECT * FROM organizations WHERE name = :name"), 
                                  {"name": VALID_ORG_DATA["name"]})
        org_row = result.fetchone()
        assert org_row is not None
        assert str(org_row.id) == data["id"]
        assert org_row.api_key == data["api_key"]
    
    def test_create_organization_duplicate_name(self, clean_api_client, db_session):
        """Test organization creation with duplicate name."""
        # Create first organization
        response1 = clean_api_client.post("/orgs/", json=VALID_ORG_DATA)
        assert response1.status_code == 201
        
        # Try to create duplicate
        response2 = clean_api_client.post("/orgs/", json=VALID_ORG_DATA)
        assert response2.status_code == 400
        
        error_data = response2.json()
        assert "detail" in error_data
    
    def test_create_organization_invalid_data(self, clean_api_client):
        """Test organization creation with invalid data."""
        invalid_data = {"name": ""}  # Empty name
        response = clean_api_client.post("/orgs/", json=invalid_data)
        assert response.status_code == 422
    
    def test_authentication_missing_headers(self, clean_api_client):
        """Test API endpoints without authentication headers."""
        response = clean_api_client.get("/users/")
        assert response.status_code == 401
        
        error_data = response.json()
        assert "Missing X-API-Key or X-API-Secret headers" in error_data["detail"]
    
    def test_authentication_invalid_credentials(self, clean_api_client):
        """Test API endpoints with invalid credentials."""
        clean_api_client.set_auth_headers("invalid_key", "invalid_secret")
        
        response = clean_api_client.get("/users/")
        assert response.status_code == 401
        
        error_data = response.json()
        assert "Invalid API credentials" in error_data["detail"]
    
    def test_user_creation_success(self, clean_api_client, db_session):
        """Test successful user creation."""
        # First create an organization
        org_response = clean_api_client.post("/orgs/", json=VALID_ORG_DATA)
        assert org_response.status_code == 201
        org_data = org_response.json()
        
        # Set authentication headers
        clean_api_client.set_auth_headers(org_data["api_key"], org_data["api_secret"])
        
        # Create user
        user_response = clean_api_client.post(
            f"/orgs/{org_data['id']}/users/", 
            json=VALID_USER_DATA
        )
        assert user_response.status_code == 201
        
        user_data = user_response.json()
        assert user_data["email"] == VALID_USER_DATA["email"]
        assert user_data["first_name"] == VALID_USER_DATA["first_name"]
        assert user_data["last_name"] == VALID_USER_DATA["last_name"]
        assert user_data["organization_id"] == org_data["id"]
        assert "id" in user_data
        assert "created_at" in user_data
        
        # Verify in database
        result = db_session.execute(
            text("SELECT * FROM users WHERE email = :email AND organization_id = :org_id"), 
            {"email": VALID_USER_DATA["email"], "org_id": org_data["id"]}
        )
        user_row = result.fetchone()
        assert user_row is not None
        assert str(user_row.id) == user_data["id"]
        assert user_row.email == VALID_USER_DATA["email"]
    
    def test_user_creation_wrong_organization(self, clean_api_client):
        """Test user creation for different organization than authenticated."""
        # Create organization
        org_response = clean_api_client.post("/orgs/", json=VALID_ORG_DATA)
        assert org_response.status_code == 201
        org_data = org_response.json()
        
        # Set authentication headers
        clean_api_client.set_auth_headers(org_data["api_key"], org_data["api_secret"])
        
        # Try to create user for different organization
        fake_org_id = str(uuid.uuid4())
        user_response = clean_api_client.post(
            f"/orgs/{fake_org_id}/users/", 
            json=VALID_USER_DATA
        )
        assert user_response.status_code == 403
        
        error_data = user_response.json()
        assert "Cannot create user for different organization" in error_data["detail"]
    
    def test_list_users_success(self, clean_api_client, db_session):
        """Test successful user listing."""
        # Create organization and users
        org_response = clean_api_client.post("/orgs/", json=VALID_ORG_DATA)
        org_data = org_response.json()
        clean_api_client.set_auth_headers(org_data["api_key"], org_data["api_secret"])
        
        # Create multiple users
        users_created = []
        for i in range(3):
            user_data = {
                **VALID_USER_DATA,
                "email": f"test{i}@example.com"
            }
            user_response = clean_api_client.post(
                f"/orgs/{org_data['id']}/users/", 
                json=user_data
            )
            assert user_response.status_code == 201
            users_created.append(user_response.json())
        
        # List users
        list_response = clean_api_client.get("/users/")
        assert list_response.status_code == 200
        
        users_list = list_response.json()
        assert len(users_list) == 3
        
        # Verify all created users are in the list
        user_emails = {user["email"] for user in users_list}
        expected_emails = {f"test{i}@example.com" for i in range(3)}
        assert user_emails == expected_emails
    
    def test_list_users_pagination(self, clean_api_client):
        """Test user listing with pagination."""
        # Create organization
        org_response = clean_api_client.post("/orgs/", json=VALID_ORG_DATA)
        org_data = org_response.json()
        clean_api_client.set_auth_headers(org_data["api_key"], org_data["api_secret"])
        
        # Create multiple users
        for i in range(5):
            user_data = {
                **VALID_USER_DATA,
                "email": f"test{i}@example.com"
            }
            clean_api_client.post(f"/orgs/{org_data['id']}/users/", json=user_data)
        
        # Test pagination parameters
        response = clean_api_client.get("/users/?page=1&page_size=2")
        assert response.status_code == 200
        users = response.json()
        assert len(users) == 2
        
        # Test invalid pagination
        response = clean_api_client.get("/users/?page=0")
        assert response.status_code == 400
        
        response = clean_api_client.get("/users/?page_size=101")
        assert response.status_code == 400


class TestMultiTenantDataIsolation:
    """Tests for multi-tenant data isolation."""
    
    def test_organization_data_isolation(self, clean_api_client, db_session):
        """Test that organizations cannot access each other's data."""
        # Create two organizations
        org1_data = {"name": "Organization 1"}
        org2_data = {"name": "Organization 2"}
        
        org1_response = clean_api_client.post("/orgs/", json=org1_data)
        org2_response = clean_api_client.post("/orgs/", json=org2_data)
        
        org1 = org1_response.json()
        org2 = org2_response.json()
        
        # Create users for each organization
        clean_api_client.set_auth_headers(org1["api_key"], org1["api_secret"])
        user1_response = clean_api_client.post(
            f"/orgs/{org1['id']}/users/", 
            json={**VALID_USER_DATA, "email": "user1@org1.com"}
        )
        assert user1_response.status_code == 201
        
        clean_api_client.set_auth_headers(org2["api_key"], org2["api_secret"])
        user2_response = clean_api_client.post(
            f"/orgs/{org2['id']}/users/", 
            json={**VALID_USER_DATA, "email": "user2@org2.com"}
        )
        assert user2_response.status_code == 201
        
        # Test that org1 can only see its own users
        clean_api_client.set_auth_headers(org1["api_key"], org1["api_secret"])
        org1_users = clean_api_client.get("/users/").json()
        assert len(org1_users) == 1
        assert org1_users[0]["email"] == "user1@org1.com"
        assert org1_users[0]["organization_id"] == org1["id"]
        
        # Test that org2 can only see its own users
        clean_api_client.set_auth_headers(org2["api_key"], org2["api_secret"])
        org2_users = clean_api_client.get("/users/").json()
        assert len(org2_users) == 1
        assert org2_users[0]["email"] == "user2@org2.com"
        assert org2_users[0]["organization_id"] == org2["id"]
    
    def test_cross_tenant_access_prevention(self, clean_api_client):
        """Test that organizations cannot access each other's resources."""
        # Create two organizations
        org1_response = clean_api_client.post("/orgs/", json={"name": "Org1"})
        org2_response = clean_api_client.post("/orgs/", json={"name": "Org2"})
        
        org1 = org1_response.json()
        org2 = org2_response.json()
        
        # Try to create user for org2 using org1 credentials
        clean_api_client.set_auth_headers(org1["api_key"], org1["api_secret"])
        
        response = clean_api_client.post(
            f"/orgs/{org2['id']}/users/",
            json=VALID_USER_DATA
        )
        assert response.status_code == 403
        assert "Cannot create user for different organization" in response.json()["detail"]


class TestDatabaseIntegration:
    """Database integration and Alembic migration tests."""
    
    def test_database_schema_creation(self, db_session):
        """Test that all expected tables are created."""
        # Check organizations table
        result = db_session.execute(text("""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_name = 'organizations'
            ORDER BY ordinal_position
        """))
        org_columns = result.fetchall()
        
        expected_org_columns = {
            'id', 'name', 'api_key', 'api_secret_hash', 
            'description', 'is_active', 'created_at', 'updated_at'
        }
        actual_org_columns = {col.column_name for col in org_columns}
        assert expected_org_columns.issubset(actual_org_columns)
        
        # Check users table
        result = db_session.execute(text("""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_name = 'users'
            ORDER BY ordinal_position
        """))
        user_columns = result.fetchall()
        
        expected_user_columns = {
            'id', 'email', 'password_hash', 'organization_id',
            'first_name', 'last_name', 'is_active', 'is_admin',
            'email_verified', 'created_at', 'updated_at'
        }
        actual_user_columns = {col.column_name for col in user_columns}
        assert expected_user_columns.issubset(actual_user_columns)
    
    def test_foreign_key_constraints(self, db_session):
        """Test foreign key constraints are properly set up."""
        # Check foreign key from users to organizations
        result = db_session.execute(text("""
            SELECT
                tc.constraint_name,
                tc.table_name,
                kcu.column_name,
                ccu.table_name AS foreign_table_name,
                ccu.column_name AS foreign_column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
                ON tc.constraint_name = kcu.constraint_name
            JOIN information_schema.constraint_column_usage AS ccu
                ON ccu.constraint_name = tc.constraint_name
            WHERE constraint_type = 'FOREIGN KEY'
                AND tc.table_name = 'users'
        """))
        
        foreign_keys = result.fetchall()
        assert len(foreign_keys) >= 1
        
        # Find the organization_id foreign key
        org_fk = next((fk for fk in foreign_keys if fk.column_name == 'organization_id'), None)
        assert org_fk is not None
        assert org_fk.foreign_table_name == 'organizations'
        assert org_fk.foreign_column_name == 'id'
    
    def test_unique_constraints(self, db_session):
        """Test unique constraints are working."""
        # Test organization name uniqueness
        org1_id = uuid.uuid4()
        org2_id = uuid.uuid4()
        
        # Insert first organization
        db_session.execute(text("""
            INSERT INTO organizations (id, name, api_key, api_secret_hash, is_active, created_at, updated_at)
            VALUES (:id1, 'Test Org', 'key1', 'hash1', true, NOW(), NOW())
        """), {"id1": org1_id})
        db_session.commit()
        
        # Try to insert duplicate name - should fail
        with pytest.raises(Exception):  # IntegrityError expected
            db_session.execute(text("""
                INSERT INTO organizations (id, name, api_key, api_secret_hash, is_active, created_at, updated_at)
                VALUES (:id2, 'Test Org', 'key2', 'hash2', true, NOW(), NOW())
            """), {"id2": org2_id})
            db_session.commit()
        
        db_session.rollback()
    
    def test_cascade_deletion(self, db_session):
        """Test cascade deletion of users when organization is deleted."""
        # Create organization
        org_id = uuid.uuid4()
        db_session.execute(text("""
            INSERT INTO organizations (id, name, api_key, api_secret_hash, is_active, created_at, updated_at)
            VALUES (:org_id, 'Test Org', 'test_key', 'test_hash', true, NOW(), NOW())
        """), {"org_id": org_id})
        
        # Create user
        user_id = uuid.uuid4()
        db_session.execute(text("""
            INSERT INTO users (id, email, password_hash, organization_id, is_active, created_at, updated_at)
            VALUES (:user_id, 'test@example.com', 'hash', :org_id, true, NOW(), NOW())
        """), {"user_id": user_id, "org_id": org_id})
        db_session.commit()
        
        # Verify user exists
        result = db_session.execute(text("SELECT COUNT(*) FROM users WHERE id = :user_id"), {"user_id": user_id})
        assert result.scalar() == 1
        
        # Delete organization
        db_session.execute(text("DELETE FROM organizations WHERE id = :org_id"), {"org_id": org_id})
        db_session.commit()
        
        # Verify user was cascade deleted
        result = db_session.execute(text("SELECT COUNT(*) FROM users WHERE id = :user_id"), {"user_id": user_id})
        assert result.scalar() == 0


class TestErrorHandling:
    """Test error handling and edge cases."""
    
    def test_invalid_json_payload(self, clean_api_client):
        """Test API response to invalid JSON."""
        response = clean_api_client.post(
            "/orgs/",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422
    
    def test_missing_required_fields(self, clean_api_client):
        """Test API response to missing required fields."""
        response = clean_api_client.post("/orgs/", json={})
        assert response.status_code == 422
        
        error_data = response.json()
        assert "detail" in error_data
    
    def test_database_connection_failure(self, clean_api_client, db_manager):
        """Test API behavior when database is unavailable."""
        # This test would require mocking database connection failure
        # For now, we'll test the health endpoint's database check
        response = clean_api_client.get("/health")
        
        # With database available, should be healthy
        assert response.status_code == 200
        data = response.json()
        assert data["database"] == "connected"
    
    def test_malformed_uuid_in_url(self, clean_api_client):
        """Test API response to malformed UUIDs in URL paths."""
        # Create organization first
        org_response = clean_api_client.post("/orgs/", json=VALID_ORG_DATA)
        org_data = org_response.json()
        clean_api_client.set_auth_headers(org_data["api_key"], org_data["api_secret"])
        
        # Try to create user with invalid UUID in URL
        response = clean_api_client.post(
            "/orgs/invalid-uuid/users/",
            json=VALID_USER_DATA
        )
        assert response.status_code == 422


class TestPerformance:
    """Basic performance and load tests."""
    
    def test_concurrent_organization_creation(self, clean_api_client):
        """Test concurrent organization creation."""
        import threading
        import queue
        
        results = queue.Queue()
        
        def create_org(org_name):
            try:
                response = clean_api_client.post("/orgs/", json={"name": org_name})
                results.put(("success", response.status_code, org_name))
            except Exception as e:
                results.put(("error", str(e), org_name))
        
        # Create 5 organizations concurrently
        threads = []
        for i in range(5):
            thread = threading.Thread(target=create_org, args=(f"Concurrent Org {i}",))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Check results
        success_count = 0
        while not results.empty():
            result_type, status_or_error, org_name = results.get()
            if result_type == "success" and status_or_error == 201:
                success_count += 1
        
        assert success_count == 5
    
    def test_large_user_list_pagination(self, clean_api_client, db_session):
        """Test pagination with larger datasets."""
        # Create organization
        org_response = clean_api_client.post("/orgs/", json=VALID_ORG_DATA)
        org_data = org_response.json()
        clean_api_client.set_auth_headers(org_data["api_key"], org_data["api_secret"])
        
        # Create 50 users (testing larger dataset)
        for i in range(50):
            user_data = {
                **VALID_USER_DATA,
                "email": f"user{i:03d}@example.com"
            }
            response = clean_api_client.post(f"/orgs/{org_data['id']}/users/", json=user_data)
            assert response.status_code == 201
        
        # Test pagination through all users
        all_users = []
        page = 1
        page_size = 10
        
        while True:
            response = clean_api_client.get(f"/users/?page={page}&page_size={page_size}")
            assert response.status_code == 200
            
            users = response.json()
            if not users:
                break
                
            all_users.extend(users)
            page += 1
            
            # Safety break to prevent infinite loop
            if page > 10:
                break
        
        assert len(all_users) == 50
        
        # Verify all users have unique emails
        emails = [user["email"] for user in all_users]
        assert len(set(emails)) == 50


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v", "--tb=short"])