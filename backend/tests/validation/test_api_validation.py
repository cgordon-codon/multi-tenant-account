"""
API Endpoint Validation Tests

Comprehensive API testing with authentication, authorization, pagination,
CRUD operations, error handling, performance, and multi-tenant isolation.
"""

import pytest
import asyncio
import time
import json
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from conftest import BASE_API_URL


@pytest.mark.api
@pytest.mark.integration
class TestAPIValidation:
    """API endpoint validation test suite."""

    def test_health_endpoint(self, clean_api_client):
        """Test health check endpoint availability."""
        response = clean_api_client.get(f"{BASE_API_URL}/health")
        assert response.status_code == 200
        
        health_data = response.json()
        assert "status" in health_data
        assert health_data["status"] == "healthy"

    def test_api_documentation_endpoint(self, clean_api_client):
        """Test API documentation endpoint."""
        response = clean_api_client.get(f"{BASE_API_URL}/docs")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")

    def test_openapi_schema_endpoint(self, clean_api_client):
        """Test OpenAPI schema endpoint."""
        response = clean_api_client.get(f"{BASE_API_URL}/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        assert "openapi" in schema
        assert "paths" in schema
        assert "components" in schema


@pytest.mark.api
@pytest.mark.auth
class TestAuthentication:
    """API authentication and authorization tests."""

    def test_create_organization_without_auth(self, clean_api_client, test_organization_data):
        """Test organization creation without authentication."""
        response = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=test_organization_data)
        assert response.status_code == 201  # Organization creation is public

    def test_organization_api_credentials_generation(self, clean_api_client, test_organization_data):
        """Test that organizations get valid API credentials."""
        response = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=test_organization_data)
        assert response.status_code == 201
        
        org_data = response.json()
        assert "api_key" in org_data
        assert "api_secret" in org_data
        assert len(org_data["api_key"]) > 0
        assert len(org_data["api_secret"]) > 0
        
        # API key and secret should be different
        assert org_data["api_key"] != org_data["api_secret"]

    def test_protected_endpoint_without_auth(self, clean_api_client, created_organization):
        """Test protected endpoints reject requests without authentication."""
        org_id = created_organization["id"]
        
        # Try to access users without authentication
        response = clean_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
        assert response.status_code == 401

    def test_protected_endpoint_with_invalid_auth(self, clean_api_client, created_organization):
        """Test protected endpoints reject invalid authentication."""
        org_id = created_organization["id"]
        
        # Use invalid credentials
        clean_api_client.headers.update({
            "X-API-Key": "invalid_key",
            "X-API-Secret": "invalid_secret"
        })
        
        response = clean_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
        assert response.status_code == 401

    def test_protected_endpoint_with_valid_auth(self, authenticated_api_client, created_organization):
        """Test protected endpoints accept valid authentication."""
        org_id = created_organization["id"]
        
        response = authenticated_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
        assert response.status_code == 200

    def test_cross_tenant_access_prevention(self, clean_api_client, organization_factory):
        """Test that organizations cannot access each other's data."""
        
        # Create two organizations
        org1_data = organization_factory()
        org2_data = organization_factory()
        
        response1 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org1_data)
        response2 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org2_data)
        
        assert response1.status_code == 201
        assert response2.status_code == 201
        
        org1 = response1.json()
        org2 = response2.json()
        
        # Try to access org2's users with org1's credentials
        clean_api_client.headers.update({
            "X-API-Key": org1["api_key"],
            "X-API-Secret": org1["api_secret"]
        })
        
        response = clean_api_client.get(f"{BASE_API_URL}/orgs/{org2['id']}/users/")
        assert response.status_code == 403  # Should be forbidden

    def test_api_key_rotation(self, clean_api_client, created_organization):
        """Test API key rotation functionality."""
        org_id = created_organization["id"]
        original_key = created_organization["api_key"]
        original_secret = created_organization["api_secret"]
        
        # Use current credentials to rotate keys
        clean_api_client.headers.update({
            "X-API-Key": original_key,
            "X-API-Secret": original_secret
        })
        
        # If rotation endpoint exists
        response = clean_api_client.post(f"{BASE_API_URL}/orgs/{org_id}/rotate-keys/")
        
        if response.status_code == 200:
            new_creds = response.json()
            assert new_creds["api_key"] != original_key
            assert new_creds["api_secret"] != original_secret
            
            # Old credentials should no longer work
            response = clean_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
            assert response.status_code == 401
            
            # New credentials should work
            clean_api_client.headers.update({
                "X-API-Key": new_creds["api_key"],
                "X-API-Secret": new_creds["api_secret"]
            })
            
            response = clean_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
            assert response.status_code == 200


@pytest.mark.api
@pytest.mark.crud
class TestCRUDOperations:
    """CRUD operations testing with realistic data volumes."""

    def test_organization_crud_operations(self, clean_api_client, organization_factory):
        """Test complete CRUD operations for organizations."""
        
        # CREATE
        org_data = organization_factory()
        response = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org_data)
        assert response.status_code == 201
        
        created_org = response.json()
        org_id = created_org["id"]
        assert created_org["name"] == org_data["name"]
        assert created_org["description"] == org_data["description"]
        
        # READ
        response = clean_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/")
        assert response.status_code == 200
        
        retrieved_org = response.json()
        assert retrieved_org["id"] == org_id
        assert retrieved_org["name"] == org_data["name"]
        
        # UPDATE  
        updated_data = {"name": "Updated Organization Name"}
        response = clean_api_client.put(f"{BASE_API_URL}/orgs/{org_id}/", json=updated_data)
        
        if response.status_code == 200:
            updated_org = response.json()
            assert updated_org["name"] == updated_data["name"]
        
        # DELETE
        response = clean_api_client.delete(f"{BASE_API_URL}/orgs/{org_id}/")
        
        if response.status_code in [200, 204]:
            # Verify deletion
            response = clean_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/")
            assert response.status_code == 404

    def test_user_crud_operations(self, authenticated_api_client, created_organization, user_factory):
        """Test complete CRUD operations for users."""
        
        org_id = created_organization["id"]
        
        # CREATE
        user_data = user_factory()
        response = authenticated_api_client.post(
            f"{BASE_API_URL}/orgs/{org_id}/users/", 
            json=user_data
        )
        assert response.status_code == 201
        
        created_user = response.json()
        user_id = created_user["id"]
        assert created_user["email"] == user_data["email"]
        assert created_user["first_name"] == user_data["first_name"]
        
        # READ
        response = authenticated_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/{user_id}/")
        assert response.status_code == 200
        
        retrieved_user = response.json()
        assert retrieved_user["id"] == user_id
        assert retrieved_user["email"] == user_data["email"]
        
        # UPDATE
        updated_data = {"first_name": "UpdatedFirstName"}
        response = authenticated_api_client.put(
            f"{BASE_API_URL}/orgs/{org_id}/users/{user_id}/", 
            json=updated_data
        )
        
        if response.status_code == 200:
            updated_user = response.json()
            assert updated_user["first_name"] == updated_data["first_name"]
        
        # DELETE
        response = authenticated_api_client.delete(f"{BASE_API_URL}/orgs/{org_id}/users/{user_id}/")
        
        if response.status_code in [200, 204]:
            # Verify deletion
            response = authenticated_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/{user_id}/")
            assert response.status_code == 404

    def test_bulk_user_creation(self, authenticated_api_client, created_organization, user_factory):
        """Test bulk user creation with realistic volumes."""
        
        org_id = created_organization["id"]
        
        # Create multiple users
        users_data = [user_factory() for _ in range(10)]
        created_users = []
        
        for user_data in users_data:
            response = authenticated_api_client.post(
                f"{BASE_API_URL}/orgs/{org_id}/users/",
                json=user_data
            )
            assert response.status_code == 201
            created_users.append(response.json())
        
        # Verify all users exist
        response = authenticated_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
        assert response.status_code == 200
        
        all_users = response.json()
        assert len(all_users) >= 10
        
        created_emails = {user["email"] for user in created_users}
        retrieved_emails = {user["email"] for user in all_users}
        
        assert created_emails.issubset(retrieved_emails)

    def test_duplicate_email_prevention(self, authenticated_api_client, created_organization, user_factory):
        """Test prevention of duplicate email addresses within organization."""
        
        org_id = created_organization["id"]
        user_data = user_factory()
        
        # Create first user
        response1 = authenticated_api_client.post(
            f"{BASE_API_URL}/orgs/{org_id}/users/",
            json=user_data
        )
        assert response1.status_code == 201
        
        # Try to create duplicate user
        response2 = authenticated_api_client.post(
            f"{BASE_API_URL}/orgs/{org_id}/users/",
            json=user_data  # Same email
        )
        assert response2.status_code == 400  # Should be rejected


@pytest.mark.api
@pytest.mark.pagination
class TestPagination:
    """API pagination and filtering tests with large datasets."""

    def test_user_list_pagination(self, authenticated_api_client, created_organization, user_factory):
        """Test pagination of user lists."""
        
        org_id = created_organization["id"]
        
        # Create many users for pagination testing
        users_count = 25
        for i in range(users_count):
            user_data = user_factory()
            response = authenticated_api_client.post(
                f"{BASE_API_URL}/orgs/{org_id}/users/",
                json=user_data
            )
            assert response.status_code == 201
        
        # Test default pagination
        response = authenticated_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
        assert response.status_code == 200
        
        users_data = response.json()
        
        # If pagination is implemented, check structure
        if isinstance(users_data, dict) and "items" in users_data:
            assert "total" in users_data
            assert "page" in users_data  
            assert "page_size" in users_data
            assert users_data["total"] >= users_count
        
        # Test pagination parameters
        response = authenticated_api_client.get(
            f"{BASE_API_URL}/orgs/{org_id}/users/?page=1&page_size=10"
        )
        assert response.status_code == 200
        
        page_data = response.json()
        if isinstance(page_data, dict) and "items" in page_data:
            assert len(page_data["items"]) <= 10

    def test_user_filtering(self, authenticated_api_client, created_organization, user_factory):
        """Test user filtering capabilities."""
        
        org_id = created_organization["id"]
        
        # Create users with specific attributes for filtering
        test_users = [
            user_factory(first_name="John", last_name="Doe"),
            user_factory(first_name="Jane", last_name="Smith"),
            user_factory(first_name="John", last_name="Johnson"),
        ]
        
        for user_data in test_users:
            response = authenticated_api_client.post(
                f"{BASE_API_URL}/orgs/{org_id}/users/",
                json=user_data
            )
            assert response.status_code == 201
        
        # Test filtering by first name
        response = authenticated_api_client.get(
            f"{BASE_API_URL}/orgs/{org_id}/users/?first_name=John"
        )
        
        if response.status_code == 200:
            filtered_users = response.json()
            if isinstance(filtered_users, list):
                john_users = [u for u in filtered_users if u["first_name"] == "John"]
                assert len(john_users) >= 2
            elif isinstance(filtered_users, dict) and "items" in filtered_users:
                john_users = [u for u in filtered_users["items"] if u["first_name"] == "John"]
                assert len(john_users) >= 2

    def test_search_functionality(self, authenticated_api_client, created_organization, user_factory):
        """Test search functionality across user fields."""
        
        org_id = created_organization["id"]
        
        # Create user with searchable content
        searchable_user = user_factory(
            first_name="SearchableFirst",
            last_name="SearchableLast",
            email="searchable@example.com"
        )
        
        response = authenticated_api_client.post(
            f"{BASE_API_URL}/orgs/{org_id}/users/",
            json=searchable_user
        )
        assert response.status_code == 201
        
        # Test search by different fields
        search_terms = ["SearchableFirst", "SearchableLast", "searchable@example.com"]
        
        for term in search_terms:
            response = authenticated_api_client.get(
                f"{BASE_API_URL}/orgs/{org_id}/users/?search={term}"
            )
            
            if response.status_code == 200:
                search_results = response.json()
                # Should find at least one matching user
                if isinstance(search_results, list):
                    assert len(search_results) >= 1
                elif isinstance(search_results, dict) and "items" in search_results:
                    assert len(search_results["items"]) >= 1


@pytest.mark.api 
@pytest.mark.error_handling
class TestErrorHandling:
    """API error handling tests with edge cases and invalid data."""

    def test_invalid_organization_id_format(self, clean_api_client):
        """Test handling of invalid organization ID formats."""
        
        invalid_ids = ["invalid", "123", "not-a-uuid"]
        
        for invalid_id in invalid_ids:
            response = clean_api_client.get(f"{BASE_API_URL}/orgs/{invalid_id}/")
            assert response.status_code in [400, 404, 422]  # Bad request or not found

    def test_nonexistent_organization_access(self, clean_api_client):
        """Test handling of requests to nonexistent organizations."""
        
        nonexistent_id = str(uuid.uuid4())
        response = clean_api_client.get(f"{BASE_API_URL}/orgs/{nonexistent_id}/")
        assert response.status_code == 404

    def test_invalid_json_payload(self, clean_api_client):
        """Test handling of invalid JSON payloads."""
        
        # Send malformed JSON
        response = clean_api_client.post(
            f"{BASE_API_URL}/orgs/",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 400

    def test_missing_required_fields(self, clean_api_client):
        """Test handling of missing required fields."""
        
        # Organization without name
        invalid_org = {"description": "Missing name"}
        response = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=invalid_org)
        assert response.status_code == 422  # Validation error

    def test_field_validation_errors(self, authenticated_api_client, created_organization):
        """Test field validation error responses."""
        
        org_id = created_organization["id"]
        
        # User with invalid email
        invalid_user = {
            "email": "not-an-email",
            "password": "password123",
            "first_name": "Test",
            "last_name": "User"
        }
        
        response = authenticated_api_client.post(
            f"{BASE_API_URL}/orgs/{org_id}/users/",
            json=invalid_user
        )
        assert response.status_code == 422
        
        error_data = response.json()
        assert "detail" in error_data or "errors" in error_data

    def test_rate_limiting_error_handling(self, clean_api_client):
        """Test rate limiting error responses."""
        
        # Make many rapid requests to trigger rate limiting
        for i in range(100):
            response = clean_api_client.get(f"{BASE_API_URL}/health")
            
            if response.status_code == 429:  # Too Many Requests
                assert "retry-after" in response.headers.keys() or \
                       "Retry-After" in response.headers.keys()
                break

    def test_unsupported_http_methods(self, clean_api_client, created_organization):
        """Test handling of unsupported HTTP methods."""
        
        org_id = created_organization["id"]
        
        # Try PATCH on endpoint that might not support it
        response = clean_api_client.patch(f"{BASE_API_URL}/orgs/{org_id}/")
        assert response.status_code in [405, 501]  # Method Not Allowed or Not Implemented

    def test_large_payload_handling(self, authenticated_api_client, created_organization):
        """Test handling of oversized payloads."""
        
        org_id = created_organization["id"]
        
        # Create oversized user data
        large_user = {
            "email": "large@example.com",
            "password": "password123",
            "first_name": "x" * 10000,  # Very long name
            "last_name": "Test"
        }
        
        response = authenticated_api_client.post(
            f"{BASE_API_URL}/orgs/{org_id}/users/",
            json=large_user
        )
        assert response.status_code in [400, 413, 422]  # Bad request or payload too large

    def test_concurrent_modification_errors(self, authenticated_api_client, created_organization, created_user):
        """Test handling of concurrent modification scenarios."""
        
        org_id = created_organization["id"]
        user_id = created_user["id"]
        
        # Simulate concurrent modifications
        update_data1 = {"first_name": "Update1"}
        update_data2 = {"first_name": "Update2"}
        
        # Both updates should succeed or one should fail gracefully
        response1 = authenticated_api_client.put(
            f"{BASE_API_URL}/orgs/{org_id}/users/{user_id}/",
            json=update_data1
        )
        response2 = authenticated_api_client.put(
            f"{BASE_API_URL}/orgs/{org_id}/users/{user_id}/",
            json=update_data2
        )
        
        # At least one should succeed
        assert response1.status_code in [200, 409] or response2.status_code in [200, 409]


@pytest.mark.api
@pytest.mark.performance
@pytest.mark.slow
class TestAPIPerformance:
    """API performance tests with concurrent requests and load testing."""

    def test_single_request_performance(self, authenticated_api_client, created_organization, performance_timer):
        """Test single API request performance."""
        
        org_id = created_organization["id"]
        
        performance_timer.start()
        response = authenticated_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
        performance_timer.stop()
        
        assert response.status_code == 200
        performance_timer.assert_faster_than(1.0)  # Should respond within 1 second

    def test_concurrent_read_performance(self, authenticated_api_client, created_organization):
        """Test concurrent read request performance."""
        
        org_id = created_organization["id"]
        
        def make_request():
            session = requests.Session()
            session.headers.update(authenticated_api_client.headers)
            
            start_time = time.time()
            response = session.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
            end_time = time.time()
            
            return {
                "status_code": response.status_code,
                "response_time": end_time - start_time,
                "success": response.status_code == 200
            }
        
        # Run concurrent requests
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request) for _ in range(20)]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_requests = [r for r in results if r["success"]]
        assert len(successful_requests) >= 18  # At least 90% success rate
        
        avg_response_time = sum(r["response_time"] for r in successful_requests) / len(successful_requests)
        assert avg_response_time < 2.0  # Average response time under 2 seconds

    def test_concurrent_write_performance(self, authenticated_api_client, created_organization, user_factory):
        """Test concurrent write request performance."""
        
        org_id = created_organization["id"]
        
        def create_user():
            session = requests.Session()
            session.headers.update(authenticated_api_client.headers)
            
            user_data = user_factory()
            
            start_time = time.time()
            response = session.post(f"{BASE_API_URL}/orgs/{org_id}/users/", json=user_data)
            end_time = time.time()
            
            return {
                "status_code": response.status_code,
                "response_time": end_time - start_time,
                "success": response.status_code == 201
            }
        
        # Run concurrent user creation
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(create_user) for _ in range(10)]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_requests = [r for r in results if r["success"]]
        assert len(successful_requests) >= 8  # At least 80% success rate for writes
        
        avg_response_time = sum(r["response_time"] for r in successful_requests) / len(successful_requests)
        assert avg_response_time < 3.0  # Average response time under 3 seconds

    def test_api_response_size_performance(self, authenticated_api_client, created_organization, user_factory):
        """Test API performance with large response sizes."""
        
        org_id = created_organization["id"]
        
        # Create many users to test large response handling
        for _ in range(50):
            user_data = user_factory()
            authenticated_api_client.post(f"{BASE_API_URL}/orgs/{org_id}/users/", json=user_data)
        
        start_time = time.time()
        response = authenticated_api_client.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
        end_time = time.time()
        
        assert response.status_code == 200
        assert (end_time - start_time) < 2.0  # Should handle large responses quickly
        
        # Verify response size
        response_size = len(response.content)
        assert response_size > 1000  # Should be a substantial response

    def test_connection_reuse_performance(self, authenticated_api_client, created_organization):
        """Test connection reuse performance."""
        
        org_id = created_organization["id"]
        
        # Configure session for connection reuse
        session = requests.Session()
        session.headers.update(authenticated_api_client.headers)
        
        # Add retry strategy
        retry_strategy = Retry(
            total=3,
            backoff_factor=0.1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        response_times = []
        
        # Make multiple requests using the same session
        for _ in range(10):
            start_time = time.time()
            response = session.get(f"{BASE_API_URL}/orgs/{org_id}/users/")
            end_time = time.time()
            
            assert response.status_code == 200
            response_times.append(end_time - start_time)
        
        # First request might be slower due to connection setup
        # Subsequent requests should be faster due to connection reuse
        if len(response_times) > 1:
            avg_initial = response_times[0]
            avg_subsequent = sum(response_times[1:]) / len(response_times[1:])
            
            # Subsequent requests should generally be faster or similar
            # (allowing some tolerance for network variability)
            assert avg_subsequent <= avg_initial * 1.5


@pytest.mark.api
@pytest.mark.security
class TestMultiTenantIsolation:
    """Multi-tenant data isolation validation tests."""

    def test_organization_data_isolation(self, clean_api_client, organization_factory, user_factory):
        """Test complete data isolation between organizations."""
        
        # Create two organizations
        org1_data = organization_factory()
        org2_data = organization_factory()
        
        response1 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org1_data)
        response2 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org2_data)
        
        assert response1.status_code == 201
        assert response2.status_code == 201
        
        org1 = response1.json()
        org2 = response2.json()
        
        # Create users in both organizations
        org1_client = requests.Session()
        org1_client.headers.update({
            "X-API-Key": org1["api_key"],
            "X-API-Secret": org1["api_secret"]
        })
        
        org2_client = requests.Session()
        org2_client.headers.update({
            "X-API-Key": org2["api_key"],
            "X-API-Secret": org2["api_secret"]
        })
        
        # Create users in org1
        org1_users = []
        for _ in range(3):
            user_data = user_factory()
            response = org1_client.post(f"{BASE_API_URL}/orgs/{org1['id']}/users/", json=user_data)
            assert response.status_code == 201
            org1_users.append(response.json())
        
        # Create users in org2
        org2_users = []
        for _ in range(3):
            user_data = user_factory()
            response = org2_client.post(f"{BASE_API_URL}/orgs/{org2['id']}/users/", json=user_data)
            assert response.status_code == 201
            org2_users.append(response.json())
        
        # Verify isolation - org1 should only see its users
        response = org1_client.get(f"{BASE_API_URL}/orgs/{org1['id']}/users/")
        assert response.status_code == 200
        org1_retrieved = response.json()
        
        if isinstance(org1_retrieved, list):
            org1_emails = {user["email"] for user in org1_retrieved}
        else:
            org1_emails = {user["email"] for user in org1_retrieved.get("items", [])}
        
        expected_org1_emails = {user["email"] for user in org1_users}
        assert org1_emails == expected_org1_emails
        
        # Verify isolation - org2 should only see its users
        response = org2_client.get(f"{BASE_API_URL}/orgs/{org2['id']}/users/")
        assert response.status_code == 200
        org2_retrieved = response.json()
        
        if isinstance(org2_retrieved, list):
            org2_emails = {user["email"] for user in org2_retrieved}
        else:
            org2_emails = {user["email"] for user in org2_retrieved.get("items", [])}
        
        expected_org2_emails = {user["email"] for user in org2_users}
        assert org2_emails == expected_org2_emails
        
        # Ensure no cross-contamination
        assert org1_emails.isdisjoint(org2_emails)

    def test_user_access_isolation(self, clean_api_client, organization_factory, user_factory):
        """Test that users cannot be accessed across organizations."""
        
        # Create two organizations with users
        org1_data = organization_factory()
        org2_data = organization_factory()
        
        response1 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org1_data)
        response2 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org2_data)
        
        org1 = response1.json()
        org2 = response2.json()
        
        org1_client = requests.Session()
        org1_client.headers.update({
            "X-API-Key": org1["api_key"],
            "X-API-Secret": org1["api_secret"]
        })
        
        org2_client = requests.Session()
        org2_client.headers.update({
            "X-API-Key": org2["api_key"],
            "X-API-Secret": org2["api_secret"]
        })
        
        # Create user in org2
        user_data = user_factory()
        response = org2_client.post(f"{BASE_API_URL}/orgs/{org2['id']}/users/", json=user_data)
        assert response.status_code == 201
        org2_user = response.json()
        
        # Try to access org2's user with org1's credentials
        response = org1_client.get(f"{BASE_API_URL}/orgs/{org2['id']}/users/{org2_user['id']}/")
        assert response.status_code in [403, 404]  # Should be forbidden or not found
        
        # Try to access org2's user through org1's endpoint
        response = org1_client.get(f"{BASE_API_URL}/orgs/{org1['id']}/users/{org2_user['id']}/")
        assert response.status_code == 404  # Should not be found

    def test_api_key_isolation(self, clean_api_client, organization_factory):
        """Test that API keys are unique and isolated."""
        
        # Create multiple organizations
        organizations = []
        for _ in range(5):
            org_data = organization_factory()
            response = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org_data)
            assert response.status_code == 201
            organizations.append(response.json())
        
        # Collect all API keys and secrets
        api_keys = [org["api_key"] for org in organizations]
        api_secrets = [org["api_secret"] for org in organizations]
        
        # Verify all keys are unique
        assert len(set(api_keys)) == len(api_keys)
        assert len(set(api_secrets)) == len(api_secrets)
        
        # Verify keys and secrets are different
        for org in organizations:
            assert org["api_key"] != org["api_secret"]
        
        # Verify no key appears as another org's secret
        assert set(api_keys).isdisjoint(set(api_secrets))

    def test_cross_tenant_modification_prevention(self, clean_api_client, organization_factory, user_factory):
        """Test prevention of cross-tenant data modification."""
        
        # Create two organizations
        org1_data = organization_factory()
        org2_data = organization_factory()
        
        response1 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org1_data)
        response2 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org2_data)
        
        org1 = response1.json()
        org2 = response2.json()
        
        org1_client = requests.Session()
        org1_client.headers.update({
            "X-API-Key": org1["api_key"],
            "X-API-Secret": org1["api_secret"]
        })
        
        org2_client = requests.Session()
        org2_client.headers.update({
            "X-API-Key": org2["api_key"],
            "X-API-Secret": org2["api_secret"]
        })
        
        # Create user in org2
        user_data = user_factory()
        response = org2_client.post(f"{BASE_API_URL}/orgs/{org2['id']}/users/", json=user_data)
        assert response.status_code == 201
        org2_user = response.json()
        
        # Try to modify org2's user with org1's credentials
        update_data = {"first_name": "Hacked"}
        response = org1_client.put(
            f"{BASE_API_URL}/orgs/{org2['id']}/users/{org2_user['id']}/",
            json=update_data
        )
        assert response.status_code in [403, 404]  # Should be forbidden or not found
        
        # Try to delete org2's user with org1's credentials
        response = org1_client.delete(f"{BASE_API_URL}/orgs/{org2['id']}/users/{org2_user['id']}/")
        assert response.status_code in [403, 404]  # Should be forbidden or not found
        
        # Verify user is unchanged
        response = org2_client.get(f"{BASE_API_URL}/orgs/{org2['id']}/users/{org2_user['id']}/")
        assert response.status_code == 200
        unchanged_user = response.json()
        assert unchanged_user["first_name"] == user_data["first_name"]  # Should be original value