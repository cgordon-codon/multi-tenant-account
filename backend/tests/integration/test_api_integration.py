"""
Integration tests for API endpoints and system integration.

Tests:
- FastAPI + FastUI integration
- API endpoint functionality
- Request/response handling
- Authentication integration
- Error handling and status codes
"""

import pytest
import asyncio
import json
from typing import Dict, Any
from fastapi.testclient import TestClient
from fastapi import status
import httpx

from app.main import app
from app.models import Organization, User
from app.schemas import OrganizationCreate, UserCreate
from tests.fixtures.auth import admin_jwt_token, tenant_jwt_token
from tests.fixtures.database import clean_database


class TestAPIBasics:
    """Test basic API functionality."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_health_endpoint(self, client):
        """Test health check endpoint."""
        response = client.get("/health")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "version" in data
    
    def test_root_endpoint(self, client):
        """Test root endpoint."""
        response = client.get("/")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "message" in data
        assert "api_version" in data
    
    def test_openapi_docs(self, client):
        """Test OpenAPI documentation endpoint."""
        response = client.get("/docs")
        assert response.status_code == status.HTTP_200_OK
        
        response = client.get("/openapi.json")
        assert response.status_code == status.HTTP_200_OK
        openapi_data = response.json()
        assert "openapi" in openapi_data
        assert "info" in openapi_data
    
    def test_cors_headers(self, client):
        """Test CORS headers are present."""
        response = client.options("/", headers={"Origin": "http://localhost:3000"})
        
        # Should have CORS headers
        assert "access-control-allow-origin" in response.headers
        assert "access-control-allow-methods" in response.headers


class TestOrganizationAPI:
    """Test organization API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def org_data(self):
        """Organization test data."""
        return {
            "name": "Test Organization",
            "description": "Test organization for integration tests"
        }
    
    def test_create_organization(self, client, clean_database, org_data):
        """Test organization creation."""
        response = client.post("/api/v1/organizations/", json=org_data)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == org_data["name"]
        assert data["description"] == org_data["description"]
        assert "id" in data
        assert "api_key" in data
        assert "api_secret" in data
        assert data["is_active"] is True
    
    def test_create_organization_duplicate_name(self, client, clean_database, org_data):
        """Test creating organization with duplicate name."""
        # Create first organization
        response1 = client.post("/api/v1/organizations/", json=org_data)
        assert response1.status_code == status.HTTP_201_CREATED
        
        # Try to create duplicate
        response2 = client.post("/api/v1/organizations/", json=org_data)
        assert response2.status_code == status.HTTP_400_BAD_REQUEST
        
        error_data = response2.json()
        assert "already exists" in error_data["detail"].lower()
    
    def test_get_organization(self, client, clean_database, org_data):
        """Test getting organization by ID."""
        # Create organization
        create_response = client.post("/api/v1/organizations/", json=org_data)
        org_id = create_response.json()["id"]
        
        # Get organization
        response = client.get(f"/api/v1/organizations/{org_id}")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == org_id
        assert data["name"] == org_data["name"]
    
    def test_get_nonexistent_organization(self, client):
        """Test getting non-existent organization."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = client.get(f"/api/v1/organizations/{fake_id}")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
    
    def test_list_organizations(self, client, clean_database, org_data):
        """Test listing organizations."""
        # Create multiple organizations
        org_names = ["Org 1", "Org 2", "Org 3"]
        created_orgs = []
        
        for name in org_names:
            data = {**org_data, "name": name}
            response = client.post("/api/v1/organizations/", json=data)
            created_orgs.append(response.json())
        
        # List organizations
        response = client.get("/api/v1/organizations/")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert len(data["items"]) == len(org_names)
        
        # Check pagination metadata
        assert "total" in data
        assert "page" in data
        assert "size" in data
    
    def test_update_organization(self, client, clean_database, org_data):
        """Test updating organization."""
        # Create organization
        create_response = client.post("/api/v1/organizations/", json=org_data)
        org_id = create_response.json()["id"]
        
        # Update organization
        update_data = {
            "name": "Updated Organization Name",
            "description": "Updated description"
        }
        
        response = client.put(f"/api/v1/organizations/{org_id}", json=update_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == update_data["name"]
        assert data["description"] == update_data["description"]
    
    def test_delete_organization(self, client, clean_database, org_data):
        """Test deleting organization."""
        # Create organization
        create_response = client.post("/api/v1/organizations/", json=org_data)
        org_id = create_response.json()["id"]
        
        # Delete organization
        response = client.delete(f"/api/v1/organizations/{org_id}")
        
        assert response.status_code == status.HTTP_204_NO_CONTENT
        
        # Verify organization is deleted
        get_response = client.get(f"/api/v1/organizations/{org_id}")
        assert get_response.status_code == status.HTTP_404_NOT_FOUND


class TestUserAPI:
    """Test user API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def organization(self, client, clean_database):
        """Create test organization."""
        org_data = {
            "name": "Test Org for Users",
            "description": "Test organization"
        }
        response = client.post("/api/v1/organizations/", json=org_data)
        return response.json()
    
    @pytest.fixture
    def user_data(self):
        """User test data."""
        return {
            "email": "testuser@example.com",
            "password": "StrongPassword123!",
            "first_name": "Test",
            "last_name": "User"
        }
    
    def test_create_user(self, client, organization, user_data):
        """Test user creation."""
        # Set API credentials
        client.headers.update({
            "X-API-Key": organization["api_key"],
            "X-API-Secret": organization["api_secret"]
        })
        
        response = client.post(
            f"/api/v1/organizations/{organization['id']}/users/",
            json=user_data
        )
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["email"] == user_data["email"]
        assert data["first_name"] == user_data["first_name"]
        assert data["last_name"] == user_data["last_name"]
        assert "password" not in data  # Password should not be returned
        assert data["organization_id"] == organization["id"]
    
    def test_create_user_without_auth(self, client, organization, user_data):
        """Test user creation without authentication."""
        response = client.post(
            f"/api/v1/organizations/{organization['id']}/users/",
            json=user_data
        )
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_create_user_duplicate_email(self, client, organization, user_data):
        """Test creating user with duplicate email."""
        # Set API credentials
        client.headers.update({
            "X-API-Key": organization["api_key"],
            "X-API-Secret": organization["api_secret"]
        })
        
        # Create first user
        response1 = client.post(
            f"/api/v1/organizations/{organization['id']}/users/",
            json=user_data
        )
        assert response1.status_code == status.HTTP_201_CREATED
        
        # Try to create duplicate
        response2 = client.post(
            f"/api/v1/organizations/{organization['id']}/users/",
            json=user_data
        )
        assert response2.status_code == status.HTTP_400_BAD_REQUEST
    
    def test_get_user(self, client, organization, user_data):
        """Test getting user by ID."""
        # Set API credentials
        client.headers.update({
            "X-API-Key": organization["api_key"],
            "X-API-Secret": organization["api_secret"]
        })
        
        # Create user
        create_response = client.post(
            f"/api/v1/organizations/{organization['id']}/users/",
            json=user_data
        )
        user_id = create_response.json()["id"]
        
        # Get user
        response = client.get(f"/api/v1/users/{user_id}")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == user_id
        assert data["email"] == user_data["email"]
    
    def test_list_organization_users(self, client, organization, user_data):
        """Test listing users in organization."""
        # Set API credentials
        client.headers.update({
            "X-API-Key": organization["api_key"],
            "X-API-Secret": organization["api_secret"]
        })
        
        # Create multiple users
        user_emails = ["user1@example.com", "user2@example.com", "user3@example.com"]
        
        for email in user_emails:
            data = {**user_data, "email": email}
            client.post(
                f"/api/v1/organizations/{organization['id']}/users/",
                json=data
            )
        
        # List users
        response = client.get(f"/api/v1/organizations/{organization['id']}/users/")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert len(data["items"]) == len(user_emails)


class TestAuthenticationAPI:
    """Test authentication API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def test_user(self, client, clean_database):
        """Create test user for authentication."""
        # Create organization first
        org_data = {
            "name": "Auth Test Org",
            "description": "Test organization for auth"
        }
        org_response = client.post("/api/v1/organizations/", json=org_data)
        organization = org_response.json()
        
        # Create user
        user_data = {
            "email": "authtest@example.com",
            "password": "TestPassword123!",
            "first_name": "Auth",
            "last_name": "Test"
        }
        
        client.headers.update({
            "X-API-Key": organization["api_key"],
            "X-API-Secret": organization["api_secret"]
        })
        
        user_response = client.post(
            f"/api/v1/organizations/{organization['id']}/users/",
            json=user_data
        )
        
        user = user_response.json()
        user["password"] = user_data["password"]  # Store original password
        return user
    
    def test_login_success(self, client, test_user):
        """Test successful login."""
        login_data = {
            "username": test_user["email"],
            "password": test_user["password"]
        }
        
        response = client.post("/auth/login", data=login_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
    
    def test_login_invalid_credentials(self, client, test_user):
        """Test login with invalid credentials."""
        login_data = {
            "username": test_user["email"],
            "password": "wrong_password"
        }
        
        response = client.post("/auth/login", data=login_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        data = response.json()
        assert "invalid credentials" in data["detail"].lower()
    
    def test_login_nonexistent_user(self, client):
        """Test login with non-existent user."""
        login_data = {
            "username": "nonexistent@example.com",
            "password": "password123"
        }
        
        response = client.post("/auth/login", data=login_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_get_current_user(self, client, test_user):
        """Test getting current authenticated user."""
        # Login first
        login_data = {
            "username": test_user["email"],
            "password": test_user["password"]
        }
        
        login_response = client.post("/auth/login", data=login_data)
        token = login_response.json()["access_token"]
        
        # Get current user
        client.headers.update({"Authorization": f"Bearer {token}"})
        response = client.get("/auth/me")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["email"] == test_user["email"]
        assert "password" not in data
    
    def test_refresh_token(self, client, test_user):
        """Test token refresh."""
        # Login first
        login_data = {
            "username": test_user["email"],
            "password": test_user["password"]
        }
        
        login_response = client.post("/auth/login", data=login_data)
        refresh_token = login_response.json()["refresh_token"]
        
        # Refresh token
        refresh_data = {"refresh_token": refresh_token}
        response = client.post("/auth/refresh", json=refresh_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
    
    def test_logout(self, client, test_user):
        """Test user logout."""
        # Login first
        login_data = {
            "username": test_user["email"],
            "password": test_user["password"]
        }
        
        login_response = client.post("/auth/login", data=login_data)
        token = login_response.json()["access_token"]
        
        # Logout
        client.headers.update({"Authorization": f"Bearer {token}"})
        response = client.post("/auth/logout")
        
        assert response.status_code == status.HTTP_200_OK
        
        # Verify token is invalidated
        response = client.get("/auth/me")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestFastUIIntegration:
    """Test FastUI integration with API."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_fastui_root(self, client):
        """Test FastUI root endpoint."""
        response = client.get("/ui/")
        
        assert response.status_code == status.HTTP_200_OK
        # Should return FastUI components
        content_type = response.headers.get("content-type", "")
        assert "application/json" in content_type or "text/html" in content_type
    
    def test_fastui_admin_dashboard(self, client):
        """Test FastUI admin dashboard."""
        # This might require authentication
        response = client.get("/ui/admin/")
        
        # Should either return content or redirect to login
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_302_FOUND, status.HTTP_401_UNAUTHORIZED]
    
    def test_fastui_tenant_dashboard(self, client):
        """Test FastUI tenant dashboard."""
        response = client.get("/ui/tenant/")
        
        # Should either return content or redirect to login
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_302_FOUND, status.HTTP_401_UNAUTHORIZED]
    
    def test_fastui_api_endpoint(self, client):
        """Test FastUI API endpoints."""
        response = client.get("/api/fastui/components")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        # Should return FastUI components structure
        assert isinstance(data, list) or "components" in data


class TestErrorHandling:
    """Test API error handling."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_404_error(self, client):
        """Test 404 error handling."""
        response = client.get("/nonexistent/endpoint")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "detail" in data
    
    def test_405_method_not_allowed(self, client):
        """Test 405 method not allowed."""
        response = client.put("/health")  # Health endpoint only supports GET
        
        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
        data = response.json()
        assert "detail" in data
    
    def test_422_validation_error(self, client):
        """Test 422 validation error."""
        invalid_org_data = {
            "name": "",  # Empty name should fail validation
            "description": "Test"
        }
        
        response = client.post("/api/v1/organizations/", json=invalid_org_data)
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        data = response.json()
        assert "detail" in data
        assert isinstance(data["detail"], list)
    
    def test_500_internal_server_error(self, client):
        """Test 500 internal server error handling."""
        # This is hard to test without actually causing an error
        # In a real application, you might have a test endpoint that raises an exception
        pass


class TestRateLimiting:
    """Test API rate limiting."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_rate_limiting_headers(self, client):
        """Test rate limiting headers are present."""
        response = client.get("/health")
        
        # Check for rate limiting headers
        rate_limit_headers = [
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset"
        ]
        
        # Not all endpoints may have rate limiting, so this is optional
        for header in rate_limit_headers:
            if header in response.headers:
                assert response.headers[header].isdigit()
    
    @pytest.mark.slow
    def test_rate_limit_exceeded(self, client):
        """Test rate limit exceeded scenario."""
        # This test is marked as slow because it needs to make many requests
        endpoint = "/health"
        
        # Make many requests quickly
        responses = []
        for _ in range(100):  # Adjust based on your rate limit
            response = client.get(endpoint)
            responses.append(response)
        
        # At least some should succeed
        success_count = sum(1 for r in responses if r.status_code == status.HTTP_200_OK)
        assert success_count > 0
        
        # If rate limiting is active, some might be limited
        limited_count = sum(1 for r in responses if r.status_code == status.HTTP_429_TOO_MANY_REQUESTS)
        
        # This depends on your rate limiting configuration
        # The test just ensures the endpoint doesn't completely break under load


class TestAsyncEndpoints:
    """Test asynchronous endpoint behavior."""
    
    @pytest.fixture
    def async_client(self):
        """Create async test client."""
        return httpx.AsyncClient(app=app, base_url="http://test")
    
    @pytest.mark.asyncio
    async def test_async_health_check(self, async_client):
        """Test async health check endpoint."""
        response = await async_client.get("/health")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "healthy"
    
    @pytest.mark.asyncio
    async def test_concurrent_requests(self, async_client):
        """Test handling concurrent requests."""
        # Make multiple concurrent requests
        tasks = []
        for _ in range(10):
            task = async_client.get("/health")
            tasks.append(task)
        
        responses = await asyncio.gather(*tasks)
        
        # All should succeed
        for response in responses:
            assert response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_async_database_operations(self, async_client):
        """Test async database operations."""
        org_data = {
            "name": "Async Test Org",
            "description": "Test organization for async operations"
        }
        
        # Test async create
        response = await async_client.post("/api/v1/organizations/", json=org_data)
        
        assert response.status_code == status.HTTP_201_CREATED
        org_id = response.json()["id"]
        
        # Test async get
        response = await async_client.get(f"/api/v1/organizations/{org_id}")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == org_data["name"]