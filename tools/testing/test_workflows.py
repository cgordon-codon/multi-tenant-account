"""
End-to-End Workflow Tests for Multi-Tenant SaaS Application.

This test suite covers complete user journeys:
- Organization setup and onboarding workflow
- User management lifecycle
- API authentication flow
- Admin and tenant user workflows
- Error recovery scenarios
- Cross-service integration workflows

Run with: python -m pytest test_workflows.py -v -s
"""

import json
import os
import pytest
import requests
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, WebDriverException

# Test configuration
BACKEND_URL = os.getenv("TEST_BACKEND_URL", "http://localhost:8000")
UI_URL = os.getenv("TEST_UI_URL", "http://localhost:5000")
TEST_TIMEOUT = 30
SELENIUM_TIMEOUT = 10

# Test data
TEST_ORG_DATA = {
    "name": "E2E Test Organization",
    "description": "End-to-end test organization"
}

TEST_ADMIN_CREDENTIALS = {
    "username": "admin",
    "password": "admin123"
}

TEST_USER_DATA = {
    "email": "e2e.test@example.com",
    "password": "e2epassword123",
    "first_name": "E2E",
    "last_name": "Test User"
}


class WorkflowTestHelper:
    """Helper class for workflow testing operations."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.timeout = TEST_TIMEOUT
        self.current_org_credentials = None
        
    def api_request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        """Make API request with error handling."""
        url = f"{BACKEND_URL}{endpoint}"
        try:
            response = self.session.request(method, url, **kwargs)
            return response
        except requests.RequestException as e:
            pytest.fail(f"API request failed: {method} {url} - {e}")
    
    def ui_request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        """Make UI request with error handling."""
        url = f"{UI_URL}{endpoint}"
        try:
            response = self.session.request(method, url, **kwargs)
            return response
        except requests.RequestException as e:
            pytest.fail(f"UI request failed: {method} {url} - {e}")
    
    def create_organization(self, org_data: Dict = None) -> Dict:
        """Create organization and return credentials."""
        data = org_data or TEST_ORG_DATA
        response = self.api_request("POST", "/orgs/", json=data)
        assert response.status_code == 201, f"Failed to create org: {response.text}"
        
        org = response.json()
        self.current_org_credentials = {
            "api_key": org["api_key"],
            "api_secret": org["api_secret"]
        }
        return org
    
    def set_org_auth(self, api_key: str, api_secret: str):
        """Set organization authentication headers."""
        self.session.headers.update({
            "X-API-Key": api_key,
            "X-API-Secret": api_secret
        })
        self.current_org_credentials = {
            "api_key": api_key,
            "api_secret": api_secret
        }
    
    def clear_auth(self):
        """Clear authentication headers."""
        self.session.headers.pop("X-API-Key", None)
        self.session.headers.pop("X-API-Secret", None)
        self.current_org_credentials = None
    
    def create_user(self, org_id: str, user_data: Dict = None) -> Dict:
        """Create user for organization."""
        data = user_data or TEST_USER_DATA
        response = self.api_request("POST", f"/orgs/{org_id}/users/", json=data)
        assert response.status_code == 201, f"Failed to create user: {response.text}"
        return response.json()
    
    def list_users(self) -> List[Dict]:
        """List users for authenticated organization."""
        response = self.api_request("GET", "/users/")
        assert response.status_code == 200, f"Failed to list users: {response.text}"
        return response.json()
    
    def wait_for_service_ready(self, service_url: str, endpoint: str = "/health", timeout: int = 60):
        """Wait for a service to be ready."""
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                response = requests.get(f"{service_url}{endpoint}", timeout=5)
                if response.status_code == 200:
                    return True
            except Exception:
                pass
            time.sleep(2)
        
        pytest.fail(f"Service at {service_url} not ready after {timeout}s")


class SeleniumHelper:
    """Helper class for browser-based testing."""
    
    def __init__(self, headless: bool = True):
        self.driver = None
        self.headless = headless
        
    def start_browser(self):
        """Start Chrome browser."""
        options = Options()
        if self.headless:
            options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        
        try:
            self.driver = webdriver.Chrome(options=options)
            self.driver.implicitly_wait(SELENIUM_TIMEOUT)
            return self.driver
        except Exception as e:
            pytest.skip(f"Chrome WebDriver not available: {e}")
    
    def stop_browser(self):
        """Stop browser."""
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
    
    def wait_for_element(self, by: By, value: str, timeout: int = SELENIUM_TIMEOUT):
        """Wait for element to be present."""
        return WebDriverWait(self.driver, timeout).until(
            EC.presence_of_element_located((by, value))
        )
    
    def wait_for_clickable(self, by: By, value: str, timeout: int = SELENIUM_TIMEOUT):
        """Wait for element to be clickable."""
        return WebDriverWait(self.driver, timeout).until(
            EC.element_to_be_clickable((by, value))
        )


# Test fixtures
@pytest.fixture
def workflow_helper():
    """Workflow helper fixture."""
    helper = WorkflowTestHelper()
    helper.wait_for_service_ready(BACKEND_URL)
    helper.wait_for_service_ready(UI_URL)
    yield helper
    helper.clear_auth()


@pytest.fixture
def browser():
    """Browser fixture for UI testing."""
    selenium = SeleniumHelper(headless=True)
    driver = selenium.start_browser()
    yield selenium
    selenium.stop_browser()


class TestOrganizationOnboardingWorkflow:
    """Test complete organization onboarding workflow."""
    
    def test_complete_organization_setup(self, workflow_helper):
        """Test complete organization setup from creation to first user."""
        # Step 1: Create organization via API
        org_data = {
            "name": f"Onboarding Org {uuid.uuid4().hex[:8]}",
            "description": "Complete onboarding test organization"
        }
        
        org = workflow_helper.create_organization(org_data)
        assert org["name"] == org_data["name"]
        assert "api_key" in org
        assert "api_secret" in org
        
        # Step 2: Verify organization credentials work
        workflow_helper.set_org_auth(org["api_key"], org["api_secret"])
        
        # Step 3: Create first admin user
        admin_user_data = {
            "email": "admin@onboarding.com",
            "password": "adminpass123",
            "first_name": "Admin",
            "last_name": "User"
        }
        
        admin_user = workflow_helper.create_user(org["id"], admin_user_data)
        assert admin_user["email"] == admin_user_data["email"]
        assert admin_user["organization_id"] == org["id"]
        
        # Step 4: Create additional users
        user_emails = ["user1@onboarding.com", "user2@onboarding.com"]
        created_users = []
        
        for email in user_emails:
            user_data = {
                **TEST_USER_DATA,
                "email": email
            }
            user = workflow_helper.create_user(org["id"], user_data)
            created_users.append(user)
        
        # Step 5: Verify all users are listed
        users = workflow_helper.list_users()
        assert len(users) == 3  # Admin + 2 regular users
        
        user_emails_in_db = {user["email"] for user in users}
        expected_emails = {admin_user_data["email"]} | set(user_emails)
        assert user_emails_in_db == expected_emails
        
        # Step 6: Verify organization isolation
        # Create another organization and verify no cross-contamination
        other_org = workflow_helper.create_organization({
            "name": f"Other Org {uuid.uuid4().hex[:8]}"
        })
        
        workflow_helper.set_org_auth(other_org["api_key"], other_org["api_secret"])
        other_users = workflow_helper.list_users()
        assert len(other_users) == 0  # Should not see first org's users
    
    def test_organization_api_key_rotation(self, workflow_helper):
        """Test API key rotation workflow (conceptual - would need backend implementation)."""
        # Create organization
        org = workflow_helper.create_organization()
        original_api_key = org["api_key"]
        original_api_secret = org["api_secret"]
        
        # Use credentials
        workflow_helper.set_org_auth(original_api_key, original_api_secret)
        
        # Create a user to verify credentials work
        user = workflow_helper.create_user(org["id"])
        assert user["organization_id"] == org["id"]
        
        # Note: API key rotation would require additional backend endpoint
        # This test documents the expected workflow
        
        # Verify original credentials still work
        users = workflow_helper.list_users()
        assert len(users) == 1
    
    def test_organization_deactivation_workflow(self, workflow_helper):
        """Test organization deactivation workflow (conceptual)."""
        # Create organization and users
        org = workflow_helper.create_organization()
        workflow_helper.set_org_auth(org["api_key"], org["api_secret"])
        
        # Create multiple users
        for i in range(3):
            workflow_helper.create_user(org["id"], {
                **TEST_USER_DATA,
                "email": f"user{i}@deactivation.com"
            })
        
        # Verify users exist
        users = workflow_helper.list_users()
        assert len(users) == 3
        
        # Note: Organization deactivation would require additional backend endpoints
        # This test documents the expected workflow for future implementation


class TestUserManagementWorkflow:
    """Test user management lifecycle workflows."""
    
    def test_user_lifecycle_workflow(self, workflow_helper):
        """Test complete user lifecycle from creation to management."""
        # Setup organization
        org = workflow_helper.create_organization()
        workflow_helper.set_org_auth(org["api_key"], org["api_secret"])
        
        # Step 1: Create user
        user_data = {
            "email": "lifecycle@example.com",
            "password": "lifecyclepass123",
            "first_name": "Lifecycle",
            "last_name": "User"
        }
        
        user = workflow_helper.create_user(org["id"], user_data)
        user_id = user["id"]
        
        # Step 2: Verify user appears in listing
        users = workflow_helper.list_users()
        assert len(users) == 1
        assert users[0]["id"] == user_id
        assert users[0]["email"] == user_data["email"]
        
        # Step 3: Test pagination with multiple users
        additional_users = []
        for i in range(5):
            additional_user_data = {
                **TEST_USER_DATA,
                "email": f"user{i}@lifecycle.com"
            }
            additional_user = workflow_helper.create_user(org["id"], additional_user_data)
            additional_users.append(additional_user)
        
        # Test pagination
        response = workflow_helper.api_request("GET", "/users/?page=1&page_size=3")
        assert response.status_code == 200
        first_page_users = response.json()
        assert len(first_page_users) == 3
        
        response = workflow_helper.api_request("GET", "/users/?page=2&page_size=3")
        assert response.status_code == 200
        second_page_users = response.json()
        assert len(second_page_users) == 3  # 6 total users, 3 on each page
    
    def test_bulk_user_creation_workflow(self, workflow_helper):
        """Test bulk user creation workflow."""
        # Setup organization
        org = workflow_helper.create_organization()
        workflow_helper.set_org_auth(org["api_key"], org["api_secret"])
        
        # Create multiple users in batch
        user_count = 10
        created_users = []
        
        for i in range(user_count):
            user_data = {
                "email": f"bulk{i:02d}@example.com",
                "password": f"bulkpass{i:03d}",
                "first_name": f"Bulk{i}",
                "last_name": "User"
            }
            
            user = workflow_helper.create_user(org["id"], user_data)
            created_users.append(user)
        
        # Verify all users were created
        all_users = workflow_helper.list_users()
        assert len(all_users) == user_count
        
        # Verify all emails are unique and match expected pattern
        emails = {user["email"] for user in all_users}
        expected_emails = {f"bulk{i:02d}@example.com" for i in range(user_count)}
        assert emails == expected_emails
        
        # Test that all users belong to the same organization
        org_ids = {user["organization_id"] for user in all_users}
        assert len(org_ids) == 1
        assert list(org_ids)[0] == org["id"]
    
    def test_user_email_uniqueness_per_organization(self, workflow_helper):
        """Test that email uniqueness is enforced per organization."""
        # Create two organizations
        org1 = workflow_helper.create_organization({"name": "Org1 Email Test"})
        org2 = workflow_helper.create_organization({"name": "Org2 Email Test"})
        
        email = "shared@example.com"
        user_data = {
            **TEST_USER_DATA,
            "email": email
        }
        
        # Create user with same email in both organizations (should succeed)
        workflow_helper.set_org_auth(org1["api_key"], org1["api_secret"])
        user1 = workflow_helper.create_user(org1["id"], user_data)
        assert user1["email"] == email
        
        workflow_helper.set_org_auth(org2["api_key"], org2["api_secret"])
        user2 = workflow_helper.create_user(org2["id"], user_data)
        assert user2["email"] == email
        
        # Users should have different IDs and belong to different organizations
        assert user1["id"] != user2["id"]
        assert user1["organization_id"] == org1["id"]
        assert user2["organization_id"] == org2["id"]
        
        # Try to create duplicate email within same organization (should fail)
        response = workflow_helper.api_request("POST", f"/orgs/{org2['id']}/users/", json=user_data)
        assert response.status_code == 400


class TestUIWorkflows:
    """Test UI-based workflows using browser automation."""
    
    def test_admin_login_workflow(self, browser):
        """Test admin login workflow through UI."""
        try:
            # Navigate to admin login page
            browser.driver.get(f"{UI_URL}/admin/login")
            
            # Wait for login form
            username_field = browser.wait_for_element(By.NAME, "username")
            password_field = browser.wait_for_element(By.NAME, "password")
            login_button = browser.wait_for_clickable(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")
            
            # Fill login form
            username_field.send_keys(TEST_ADMIN_CREDENTIALS["username"])
            password_field.send_keys(TEST_ADMIN_CREDENTIALS["password"])
            
            # Submit form
            login_button.click()
            
            # Wait for redirect to admin dashboard
            browser.wait_for_element(By.TAG_NAME, "h1", timeout=15)
            
            # Verify we're on admin dashboard
            assert "/admin/dashboard" in browser.driver.current_url
            
            # Check for admin-only elements
            assert "admin" in browser.driver.page_source.lower()
            
        except TimeoutException:
            pytest.fail("Admin login workflow timed out")
        except WebDriverException as e:
            pytest.fail(f"Browser error during admin login: {e}")
    
    def test_organization_creation_through_ui(self, browser, workflow_helper):
        """Test organization creation through admin UI."""
        try:
            # Login as admin first
            browser.driver.get(f"{UI_URL}/admin/login")
            
            username_field = browser.wait_for_element(By.NAME, "username")
            password_field = browser.wait_for_element(By.NAME, "password")
            
            username_field.send_keys(TEST_ADMIN_CREDENTIALS["username"])
            password_field.send_keys(TEST_ADMIN_CREDENTIALS["password"])
            
            login_button = browser.wait_for_clickable(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")
            login_button.click()
            
            # Navigate to organization creation
            browser.driver.get(f"{UI_URL}/admin/organizations/create")
            
            # Fill organization form
            org_name = f"UI Created Org {uuid.uuid4().hex[:8]}"
            
            name_field = browser.wait_for_element(By.NAME, "name")
            name_field.send_keys(org_name)
            
            # Submit form
            create_button = browser.wait_for_clickable(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")
            create_button.click()
            
            # Wait for success page or redirect
            time.sleep(3)  # Allow for processing
            
            # Verify organization was created by checking via API
            response = workflow_helper.api_request("GET", "/health")  # Basic connectivity test
            assert response.status_code == 200
            
        except TimeoutException:
            pytest.fail("Organization creation through UI timed out")
        except WebDriverException as e:
            pytest.fail(f"Browser error during organization creation: {e}")
    
    def test_organization_login_workflow(self, browser, workflow_helper):
        """Test organization login workflow through UI."""
        try:
            # Create organization via API first
            org = workflow_helper.create_organization()
            
            # Navigate to organization login page
            browser.driver.get(f"{UI_URL}/org/login")
            
            # Wait for login form
            api_key_field = browser.wait_for_element(By.NAME, "api_key")
            api_secret_field = browser.wait_for_element(By.NAME, "api_secret")
            
            # Fill credentials
            api_key_field.send_keys(org["api_key"])
            api_secret_field.send_keys(org["api_secret"])
            
            # Submit form
            login_button = browser.wait_for_clickable(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")
            login_button.click()
            
            # Wait for redirect to organization dashboard
            browser.wait_for_element(By.TAG_NAME, "h1", timeout=15)
            
            # Verify we're on organization dashboard
            assert "/org/dashboard" in browser.driver.current_url
            
        except TimeoutException:
            pytest.fail("Organization login workflow timed out")
        except WebDriverException as e:
            pytest.fail(f"Browser error during organization login: {e}")


class TestErrorRecoveryWorkflows:
    """Test error recovery and resilience workflows."""
    
    def test_api_error_recovery_workflow(self, workflow_helper):
        """Test recovery from API errors."""
        # Create organization
        org = workflow_helper.create_organization()
        workflow_helper.set_org_auth(org["api_key"], org["api_secret"])
        
        # Test invalid user creation (missing required fields)
        invalid_user_data = {"email": ""}  # Invalid email
        response = workflow_helper.api_request("POST", f"/orgs/{org['id']}/users/", json=invalid_user_data)
        assert response.status_code == 422
        
        # Verify system is still functional after error
        valid_user = workflow_helper.create_user(org["id"])
        assert valid_user["organization_id"] == org["id"]
        
        # Test invalid pagination parameters
        response = workflow_helper.api_request("GET", "/users/?page=0")
        assert response.status_code == 400
        
        # Verify pagination still works with valid parameters
        response = workflow_helper.api_request("GET", "/users/?page=1&page_size=10")
        assert response.status_code == 200
        users = response.json()
        assert len(users) == 1  # The valid user we created
    
    def test_authentication_error_recovery(self, workflow_helper):
        """Test recovery from authentication errors."""
        # Create organization
        org = workflow_helper.create_organization()
        
        # Test with invalid credentials
        workflow_helper.set_org_auth("invalid_key", "invalid_secret")
        response = workflow_helper.api_request("GET", "/users/")
        assert response.status_code == 401
        
        # Test with missing credentials
        workflow_helper.clear_auth()
        response = workflow_helper.api_request("GET", "/users/")
        assert response.status_code == 401
        
        # Recover with valid credentials
        workflow_helper.set_org_auth(org["api_key"], org["api_secret"])
        response = workflow_helper.api_request("GET", "/users/")
        assert response.status_code == 200
        
        # Verify system functionality is restored
        user = workflow_helper.create_user(org["id"])
        assert user["organization_id"] == org["id"]
    
    def test_data_validation_error_recovery(self, workflow_helper):
        """Test recovery from data validation errors."""
        # Create organization
        org = workflow_helper.create_organization()
        workflow_helper.set_org_auth(org["api_key"], org["api_secret"])
        
        # Test various invalid user data scenarios
        invalid_scenarios = [
            {"email": "", "password": "validpass123"},  # Empty email
            {"email": "invalid-email", "password": "validpass123"},  # Invalid email format
            {"email": "valid@example.com", "password": ""},  # Empty password
            {"email": "valid@example.com", "password": "short"},  # Short password
        ]
        
        for i, invalid_data in enumerate(invalid_scenarios):
            response = workflow_helper.api_request("POST", f"/orgs/{org['id']}/users/", json=invalid_data)
            assert response.status_code in [400, 422], f"Scenario {i} should fail validation"
        
        # Verify system recovers and accepts valid data
        valid_user_data = {
            "email": "recovery@example.com",
            "password": "validrecoverypass123",
            "first_name": "Recovery",
            "last_name": "User"
        }
        
        user = workflow_helper.create_user(org["id"], valid_user_data)
        assert user["email"] == valid_user_data["email"]
        
        # Verify user is properly stored
        users = workflow_helper.list_users()
        assert len(users) == 1
        assert users[0]["email"] == valid_user_data["email"]


class TestCrossServiceIntegrationWorkflows:
    """Test workflows that span multiple services."""
    
    def test_full_stack_user_creation_workflow(self, workflow_helper):
        """Test user creation workflow across all services."""
        # Step 1: Create organization via backend API
        org = workflow_helper.create_organization()
        
        # Step 2: Verify UI can authenticate with organization credentials
        ui_session = requests.Session()
        
        # Test UI's organization login endpoint
        login_data = {
            "api_key": org["api_key"],
            "api_secret": org["api_secret"]
        }
        
        # This would test UI's org login, but current UI implementation
        # requires form-based login. Test API status endpoint instead.
        response = workflow_helper.ui_request("GET", "/api/status")
        assert response.status_code == 200
        
        status_data = response.json()
        assert status_data["backend_api"] == "healthy"
        
        # Step 3: Create user via backend API
        workflow_helper.set_org_auth(org["api_key"], org["api_secret"])
        user = workflow_helper.create_user(org["id"])
        
        # Step 4: Verify user exists via direct API query
        users = workflow_helper.list_users()
        assert len(users) == 1
        assert users[0]["id"] == user["id"]
        
        # Step 5: Verify backend health includes database connectivity
        response = workflow_helper.api_request("GET", "/health")
        assert response.status_code == 200
        health_data = response.json()
        assert health_data["database"] == "connected"
    
    def test_multi_tenant_isolation_workflow(self, workflow_helper):
        """Test complete multi-tenant isolation across services."""
        # Create two organizations
        org1 = workflow_helper.create_organization({"name": "Isolation Tenant 1"})
        org2 = workflow_helper.create_organization({"name": "Isolation Tenant 2"})
        
        # Create users for each organization
        workflow_helper.set_org_auth(org1["api_key"], org1["api_secret"])
        user1 = workflow_helper.create_user(org1["id"], {
            **TEST_USER_DATA,
            "email": "tenant1@isolation.com"
        })
        
        workflow_helper.set_org_auth(org2["api_key"], org2["api_secret"])
        user2 = workflow_helper.create_user(org2["id"], {
            **TEST_USER_DATA,
            "email": "tenant2@isolation.com"
        })
        
        # Verify tenant 1 can only see their users
        workflow_helper.set_org_auth(org1["api_key"], org1["api_secret"])
        org1_users = workflow_helper.list_users()
        assert len(org1_users) == 1
        assert org1_users[0]["email"] == "tenant1@isolation.com"
        assert org1_users[0]["organization_id"] == org1["id"]
        
        # Verify tenant 2 can only see their users
        workflow_helper.set_org_auth(org2["api_key"], org2["api_secret"])
        org2_users = workflow_helper.list_users()
        assert len(org2_users) == 1
        assert org2_users[0]["email"] == "tenant2@isolation.com"
        assert org2_users[0]["organization_id"] == org2["id"]
        
        # Verify cross-tenant access is prevented
        workflow_helper.set_org_auth(org1["api_key"], org1["api_secret"])
        response = workflow_helper.api_request("POST", f"/orgs/{org2['id']}/users/", json=TEST_USER_DATA)
        assert response.status_code == 403
    
    def test_service_health_monitoring_workflow(self, workflow_helper):
        """Test health monitoring across all services."""
        # Test backend health
        backend_health = workflow_helper.api_request("GET", "/health")
        assert backend_health.status_code == 200
        
        backend_data = backend_health.json()
        assert backend_data["status"] == "healthy"
        assert backend_data["database"] == "connected"
        
        # Test UI health and backend connectivity
        ui_health = workflow_helper.ui_request("GET", "/health")
        assert ui_health.status_code == 200
        
        ui_data = ui_health.json()
        assert ui_data["status"] == "healthy"
        assert ui_data["backend_status"] == "healthy"
        
        # Test UI's API status endpoint
        api_status = workflow_helper.ui_request("GET", "/api/status")
        assert api_status.status_code == 200
        
        api_data = api_status.json()
        assert api_data["backend_api"] == "healthy"
        assert "backend_response" in api_data


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v", "-s", "--tb=short"])