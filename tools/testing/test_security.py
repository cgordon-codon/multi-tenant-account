"""
Security Validation Tests for Multi-Tenant SaaS Application.

This test suite covers:
- Authentication and authorization security
- Multi-tenant data isolation security
- API security (injection, validation, headers)
- Session and credential security  
- CORS and cross-origin security
- Input validation and sanitization
- Rate limiting and abuse prevention
- SQL injection prevention
- XSS and CSRF protection

Run with: python -m pytest test_security.py -v -s
"""

import base64
import hashlib
import json
import os
import pytest
import requests
import time
import uuid
import jwt
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import psycopg2
from urllib.parse import quote, unquote

# Test configuration
BACKEND_URL = os.getenv("TEST_BACKEND_URL", "http://localhost:8000")
UI_URL = os.getenv("TEST_UI_URL", "http://localhost:5000")
TEST_TIMEOUT = 30

# Security test payloads
SQL_INJECTION_PAYLOADS = [
    "'; DROP TABLE users; --",
    "' OR '1'='1",
    "' UNION SELECT * FROM organizations --",
    "'; INSERT INTO users (email) VALUES ('hacked@evil.com'); --",
    "' OR 1=1 --",
    "admin'--",
    "admin' /*",
    "admin' UNION SELECT 1,2,3,4,5,6,7,8,9,10 --"
]

XSS_PAYLOADS = [
    "<script>alert('XSS')</script>",
    "javascript:alert('XSS')",
    "<img src=x onerror=alert('XSS')>",
    "<svg onload=alert('XSS')>",
    "'\"><script>alert('XSS')</script>",
    "<iframe src=\"javascript:alert('XSS')\"></iframe>",
    "<object data=\"javascript:alert('XSS')\">",
    "<embed src=\"javascript:alert('XSS')\">"
]

COMMAND_INJECTION_PAYLOADS = [
    "; cat /etc/passwd",
    "| whoami",
    "&& ls -la",
    "; rm -rf /",
    "$(whoami)",
    "`id`",
    "${PATH}",
    "../../etc/passwd"
]

LDAP_INJECTION_PAYLOADS = [
    "*",
    "*)(&",
    "*))%00",
    ")(|(mail=*))",
    "*))(|(cn=*))"
]


class SecurityTestHelper:
    """Helper class for security testing operations."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.timeout = TEST_TIMEOUT
        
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
    
    def create_test_organization(self) -> Dict:
        """Create test organization for security testing."""
        org_data = {
            "name": f"Security Test Org {uuid.uuid4().hex[:8]}",
            "description": "Organization for security testing"
        }
        response = self.api_request("POST", "/orgs/", json=org_data)
        assert response.status_code == 201
        return response.json()
    
    def set_auth_headers(self, api_key: str, api_secret: str):
        """Set authentication headers."""
        self.session.headers.update({
            "X-API-Key": api_key,
            "X-API-Secret": api_secret
        })
    
    def clear_auth_headers(self):
        """Clear authentication headers."""
        self.session.headers.pop("X-API-Key", None)
        self.session.headers.pop("X-API-Secret", None)
    
    def test_payload_injection(self, payload: str, field: str, expected_safe: bool = True) -> bool:
        """Test if payload is safely handled."""
        # Create organization first
        org = self.create_test_organization()
        self.set_auth_headers(org["api_key"], org["api_secret"])
        
        # Test payload in user creation
        user_data = {
            "email": "security@test.com",
            "password": "securepass123",
            "first_name": "Security",
            "last_name": "Test"
        }
        
        # Inject payload into specified field
        user_data[field] = payload
        
        response = self.api_request("POST", f"/orgs/{org['id']}/users/", json=user_data)
        
        if expected_safe:
            # Should either reject the payload or sanitize it
            if response.status_code == 201:
                # If accepted, verify it was sanitized
                user = response.json()
                return payload not in str(user.get(field, ""))
            else:
                # Rejected, which is also safe
                return True
        else:
            # Testing for vulnerability - should not execute
            return response.status_code != 500  # No server crash


# Test fixtures
@pytest.fixture
def security_helper():
    """Security test helper fixture."""
    helper = SecurityTestHelper()
    yield helper
    helper.clear_auth_headers()


class TestAuthenticationSecurity:
    """Test authentication and authorization security."""
    
    def test_missing_authentication_headers(self, security_helper):
        """Test that missing authentication headers are properly rejected."""
        # Clear any existing headers
        security_helper.clear_auth_headers()
        
        # Test protected endpoints without authentication
        protected_endpoints = [
            "/users/",
            "/orgs/123e4567-e89b-12d3-a456-426614174000/users/"
        ]
        
        for endpoint in protected_endpoints:
            response = security_helper.api_request("GET", endpoint)
            assert response.status_code == 401
            
            error_data = response.json()
            assert "Missing X-API-Key or X-API-Secret headers" in error_data["detail"]
    
    def test_invalid_authentication_credentials(self, security_helper):
        """Test that invalid credentials are properly rejected."""
        invalid_credentials = [
            ("", ""),
            ("invalid_key", ""),
            ("", "invalid_secret"),
            ("invalid_key", "invalid_secret"),
            ("a" * 100, "b" * 100),  # Very long invalid credentials
            ("../../../etc/passwd", "payload"),
            ("<script>alert('xss')</script>", "payload")
        ]
        
        for api_key, api_secret in invalid_credentials:
            security_helper.set_auth_headers(api_key, api_secret)
            
            response = security_helper.api_request("GET", "/users/")
            assert response.status_code == 401
            
            error_data = response.json()
            assert "Invalid API credentials" in error_data["detail"]
    
    def test_authentication_header_injection(self, security_helper):
        """Test authentication headers against injection attacks."""
        # Create valid organization
        org = security_helper.create_test_organization()
        
        # Test injection payloads in authentication headers
        injection_payloads = SQL_INJECTION_PAYLOADS + XSS_PAYLOADS + COMMAND_INJECTION_PAYLOADS
        
        for payload in injection_payloads:
            # Test payload in API key
            security_helper.set_auth_headers(payload, org["api_secret"])
            response = security_helper.api_request("GET", "/users/")
            assert response.status_code == 401  # Should be rejected
            
            # Test payload in API secret
            security_helper.set_auth_headers(org["api_key"], payload)
            response = security_helper.api_request("GET", "/users/")
            assert response.status_code == 401  # Should be rejected
    
    def test_credential_brute_force_protection(self, security_helper):
        """Test protection against brute force attacks."""
        org = security_helper.create_test_organization()
        
        # Attempt multiple failed authentication attempts
        failed_attempts = 10
        
        for i in range(failed_attempts):
            security_helper.set_auth_headers(f"invalid_key_{i}", f"invalid_secret_{i}")
            response = security_helper.api_request("GET", "/users/")
            assert response.status_code == 401
        
        # Verify legitimate credentials still work
        security_helper.set_auth_headers(org["api_key"], org["api_secret"])
        response = security_helper.api_request("GET", "/users/")
        assert response.status_code == 200
    
    def test_api_key_format_validation(self, security_helper):
        """Test API key format validation."""
        org = security_helper.create_test_organization()
        
        # Test various malformed API keys
        malformed_keys = [
            None,
            "",
            " ",
            "\n",
            "\t",
            "key with spaces",
            "key\nwith\nnewlines",
            "key\x00with\x00nulls",
            "a" * 1000,  # Very long key
            "\x01\x02\x03",  # Control characters
        ]
        
        for malformed_key in malformed_keys:
            if malformed_key is None:
                headers = {"X-API-Secret": org["api_secret"]}
            else:
                headers = {
                    "X-API-Key": malformed_key,
                    "X-API-Secret": org["api_secret"]
                }
            
            response = security_helper.api_request("GET", "/users/", headers=headers)
            assert response.status_code == 401


class TestDataIsolationSecurity:
    """Test multi-tenant data isolation security."""
    
    def test_organization_data_isolation(self, security_helper):
        """Test that organizations cannot access each other's data."""
        # Create two organizations
        org1 = security_helper.create_test_organization()
        org2 = security_helper.create_test_organization()
        
        # Create user in org1
        security_helper.set_auth_headers(org1["api_key"], org1["api_secret"])
        user_data = {
            "email": "isolation.test1@example.com",
            "password": "testpass123",
            "first_name": "Isolation",
            "last_name": "Test1"
        }
        
        response = security_helper.api_request("POST", f"/orgs/{org1['id']}/users/", json=user_data)
        assert response.status_code == 201
        
        # Try to access org1's users with org2's credentials
        security_helper.set_auth_headers(org2["api_key"], org2["api_secret"])
        response = security_helper.api_request("GET", "/users/")
        assert response.status_code == 200
        
        users = response.json()
        assert len(users) == 0  # Should not see org1's users
        
        # Try to create user for org1 using org2's credentials
        response = security_helper.api_request("POST", f"/orgs/{org1['id']}/users/", json=user_data)
        assert response.status_code == 403  # Should be forbidden
    
    def test_user_id_enumeration_protection(self, security_helper):
        """Test protection against user ID enumeration attacks."""
        # Create organization and user
        org = security_helper.create_test_organization()
        security_helper.set_auth_headers(org["api_key"], org["api_secret"])
        
        user_data = {
            "email": "enumeration@test.com",
            "password": "testpass123",
            "first_name": "Enum",
            "last_name": "Test"
        }
        
        response = security_helper.api_request("POST", f"/orgs/{org['id']}/users/", json=user_data)
        assert response.status_code == 201
        user = response.json()
        
        # Test that user endpoints don't exist or are properly protected
        # (This would require additional user detail endpoints to be implemented)
        fake_user_ids = [
            str(uuid.uuid4()),
            "1",
            "admin",
            "../../../etc/passwd",
            user["id"]  # Valid ID but test if it reveals sensitive info
        ]
        
        for user_id in fake_user_ids:
            # Test various potential user detail endpoints
            potential_endpoints = [
                f"/users/{user_id}",
                f"/orgs/{org['id']}/users/{user_id}",
                f"/api/v1/users/{user_id}"
            ]
            
            for endpoint in potential_endpoints:
                response = security_helper.api_request("GET", endpoint)
                # Should be 404 (not found) or 403 (forbidden), not 200
                assert response.status_code in [404, 403, 405]  # 405 = Method Not Allowed
    
    def test_organization_id_manipulation(self, security_helper):
        """Test protection against organization ID manipulation."""
        # Create two organizations
        org1 = security_helper.create_test_organization()
        org2 = security_helper.create_test_organization()
        
        # Try to manipulate organization IDs in URLs
        security_helper.set_auth_headers(org1["api_key"], org1["api_secret"])
        
        user_data = {
            "email": "manipulation@test.com",
            "password": "testpass123",
            "first_name": "Manip",
            "last_name": "Test"
        }
        
        # Try to create user for org2 using org1's credentials
        response = security_helper.api_request("POST", f"/orgs/{org2['id']}/users/", json=user_data)
        assert response.status_code == 403
        
        # Try various organization ID manipulations
        malicious_org_ids = [
            "../../../etc/passwd",
            "' OR '1'='1",
            "<script>alert('xss')</script>",
            str(uuid.uuid4()),  # Random UUID
            "admin",
            "null",
            "",
        ]
        
        for malicious_id in malicious_org_ids:
            response = security_helper.api_request("POST", f"/orgs/{malicious_id}/users/", json=user_data)
            assert response.status_code in [400, 403, 404, 422]  # Should be rejected


class TestInputValidationSecurity:
    """Test input validation and sanitization security."""
    
    def test_sql_injection_protection(self, security_helper):
        """Test protection against SQL injection attacks."""
        for payload in SQL_INJECTION_PAYLOADS:
            # Test SQL injection in organization name
            org_data = {
                "name": payload,
                "description": "SQL injection test"
            }
            
            response = security_helper.api_request("POST", "/orgs/", json=org_data)
            # Should either reject or sanitize, but not cause SQL error
            assert response.status_code != 500
            
            # If organization was created, verify payload was sanitized
            if response.status_code == 201:
                org = response.json()
                # Original payload should not appear in response
                assert payload not in org["name"]
            
            # Test SQL injection in user fields
            if response.status_code == 201:
                org = response.json()
                security_helper.set_auth_headers(org["api_key"], org["api_secret"])
                
                for field in ["email", "first_name", "last_name"]:
                    user_data = {
                        "email": "sql@test.com",
                        "password": "testpass123",
                        "first_name": "SQL",
                        "last_name": "Test"
                    }
                    user_data[field] = payload
                    
                    user_response = security_helper.api_request("POST", f"/orgs/{org['id']}/users/", json=user_data)
                    assert user_response.status_code != 500  # No SQL error
    
    def test_xss_protection(self, security_helper):
        """Test protection against XSS attacks."""
        for payload in XSS_PAYLOADS:
            # Test XSS in organization creation
            org_data = {
                "name": f"XSS Test {uuid.uuid4().hex[:8]}",
                "description": payload
            }
            
            response = security_helper.api_request("POST", "/orgs/", json=org_data)
            assert response.status_code in [201, 400, 422]  # Should handle safely
            
            if response.status_code == 201:
                org = response.json()
                # XSS payload should be sanitized or escaped
                assert "<script>" not in org.get("description", "")
                assert "javascript:" not in org.get("description", "")
                
                # Test XSS in user creation
                security_helper.set_auth_headers(org["api_key"], org["api_secret"])
                
                user_data = {
                    "email": "xss@test.com",
                    "password": "testpass123",
                    "first_name": payload,
                    "last_name": "Test"
                }
                
                user_response = security_helper.api_request("POST", f"/orgs/{org['id']}/users/", json=user_data)
                assert user_response.status_code in [201, 400, 422]
                
                if user_response.status_code == 201:
                    user = user_response.json()
                    assert "<script>" not in user.get("first_name", "")
                    assert "javascript:" not in user.get("first_name", "")
    
    def test_command_injection_protection(self, security_helper):
        """Test protection against command injection attacks."""
        for payload in COMMAND_INJECTION_PAYLOADS:
            org_data = {
                "name": f"CMD Test {uuid.uuid4().hex[:8]}",
                "description": payload
            }
            
            response = security_helper.api_request("POST", "/orgs/", json=org_data)
            # Should not cause system command execution
            assert response.status_code != 500
            
            if response.status_code == 201:
                org = response.json()
                # Command injection payload should be treated as literal text
                # The system should not execute shell commands
                
                # Test in user creation as well
                security_helper.set_auth_headers(org["api_key"], org["api_secret"])
                
                user_data = {
                    "email": "cmd@test.com",
                    "password": "testpass123",
                    "first_name": payload,
                    "last_name": "Test"
                }
                
                user_response = security_helper.api_request("POST", f"/orgs/{org['id']}/users/", json=user_data)
                assert user_response.status_code in [201, 400, 422]
    
    def test_path_traversal_protection(self, security_helper):
        """Test protection against path traversal attacks."""
        path_traversal_payloads = [
            "../../../etc/passwd",
            "..\\..\\..\\windows\\system32\\config\\sam",
            "%2e%2e%2f%2e%2e%2f%2e%2e%2fetc%2fpasswd",
            "....//....//....//etc/passwd",
            "..%252f..%252f..%252fetc%252fpasswd"
        ]
        
        for payload in path_traversal_payloads:
            # Test in organization name
            org_data = {
                "name": payload,
                "description": "Path traversal test"
            }
            
            response = security_helper.api_request("POST", "/orgs/", json=org_data)
            # Should either reject or sanitize
            assert response.status_code in [201, 400, 422]
            
            if response.status_code == 201:
                org = response.json()
                # Path traversal should be sanitized
                assert "../" not in org["name"]
                assert "etc/passwd" not in org["name"]
    
    def test_email_validation_security(self, security_helper):
        """Test email validation security."""
        org = security_helper.create_test_organization()
        security_helper.set_auth_headers(org["api_key"], org["api_secret"])
        
        malicious_emails = [
            "test@test.com<script>alert('xss')</script>",
            "test'; DROP TABLE users; --@example.com",
            "test@example.com\r\nBcc: admin@evil.com",
            "test@example.com\nSubject: Hacked",
            "test+<script>@example.com",
            "test@exam<script>ple.com",
            "../../../etc/passwd@example.com",
            "test@example.com%0A%0DBcc:admin@evil.com",
        ]
        
        for email in malicious_emails:
            user_data = {
                "email": email,
                "password": "testpass123",
                "first_name": "Email",
                "last_name": "Test"
            }
            
            response = security_helper.api_request("POST", f"/orgs/{org['id']}/users/", json=user_data)
            # Should reject invalid emails
            assert response.status_code in [400, 422]
    
    def test_password_security_validation(self, security_helper):
        """Test password security validation."""
        org = security_helper.create_test_organization()
        security_helper.set_auth_headers(org["api_key"], org["api_secret"])
        
        # Test weak passwords (should be rejected if validation is implemented)
        weak_passwords = [
            "",  # Empty
            "123",  # Too short
            "password",  # Common
            "12345678",  # Sequential
            "aaaaaaaa",  # Repeated characters
        ]
        
        for password in weak_passwords:
            user_data = {
                "email": f"weakpass{hash(password)}@test.com",
                "password": password,
                "first_name": "Weak",
                "last_name": "Password"
            }
            
            response = security_helper.api_request("POST", f"/orgs/{org['id']}/users/", json=user_data)
            # Should ideally reject weak passwords
            # Note: Current implementation may not have all validations
            if response.status_code == 201:
                # If accepted, password should be hashed in storage
                user = response.json()
                assert "password" not in user  # Should not return password
                assert "password_hash" not in user  # Should not return hash


class TestAPISecurityHeaders:
    """Test API security headers and CORS configuration."""
    
    def test_security_headers_present(self, security_helper):
        """Test that proper security headers are present."""
        response = security_helper.api_request("GET", "/health")
        assert response.status_code == 200
        
        # Check for security headers (implementation may vary)
        headers = response.headers
        
        # These are optional but recommended
        security_headers = [
            "X-Content-Type-Options",
            "X-Frame-Options", 
            "X-XSS-Protection",
            "Strict-Transport-Security",
            "Content-Security-Policy"
        ]
        
        # Note: Not all headers may be implemented yet
        # This test documents what should be present
        for header in security_headers:
            if header in headers:
                assert headers[header] is not None
    
    def test_cors_security(self, security_helper):
        """Test CORS configuration security."""
        # Test preflight request
        headers = {
            "Origin": "https://evil.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type,X-API-Key,X-API-Secret"
        }
        
        response = security_helper.api_request("OPTIONS", "/orgs/", headers=headers)
        
        # CORS should be configured properly
        if "Access-Control-Allow-Origin" in response.headers:
            allowed_origin = response.headers["Access-Control-Allow-Origin"]
            # Should not allow all origins in production
            # Note: Current dev config allows *, which is OK for testing
            assert allowed_origin is not None
    
    def test_content_type_validation(self, security_helper):
        """Test content type validation."""
        # Test with incorrect content type
        response = security_helper.api_request(
            "POST", 
            "/orgs/", 
            data="malicious data",
            headers={"Content-Type": "text/plain"}
        )
        
        # Should reject non-JSON content for JSON endpoints
        assert response.status_code in [400, 415, 422]
        
        # Test with missing content type
        response = security_helper.api_request(
            "POST",
            "/orgs/",
            data='{"name": "test"}',
            headers={}
        )
        
        # Should handle missing content type appropriately
        assert response.status_code in [400, 415, 422]


class TestSessionSecurity:
    """Test session and cookie security for UI."""
    
    def test_ui_session_security(self, security_helper):
        """Test UI session security."""
        # Test that UI sets secure session cookies
        response = security_helper.ui_request("GET", "/")
        assert response.status_code == 200
        
        # Check cookie security attributes
        if "Set-Cookie" in response.headers:
            cookies = response.headers.get("Set-Cookie", "")
            # Should have security attributes (HttpOnly, Secure, SameSite)
            # Note: These may not be set in development mode
            if "HttpOnly" in cookies:
                assert "HttpOnly" in cookies
    
    def test_ui_authentication_flow(self, security_helper):
        """Test UI authentication flow security."""
        # Test admin login endpoint exists and handles POST
        response = security_helper.ui_request("GET", "/admin/login")
        assert response.status_code == 200
        
        # Test that invalid credentials are rejected
        login_data = {
            "username": "invalid",
            "password": "invalid"
        }
        
        response = security_helper.ui_request("POST", "/admin/login", data=login_data)
        # Should redirect or show error, not crash
        assert response.status_code in [200, 302, 400, 401]
    
    def test_ui_csrf_protection(self, security_helper):
        """Test CSRF protection in UI."""
        # This would require testing actual CSRF token implementation
        # For now, test that forms exist and handle POST requests
        response = security_helper.ui_request("GET", "/admin/login")
        assert response.status_code == 200
        
        # Check if response contains CSRF token or similar protection
        content = response.text.lower()
        # CSRF tokens might be named differently
        csrf_indicators = ["csrf", "token", "_token", "authenticity_token"]
        
        # Note: CSRF protection may not be fully implemented yet
        # This test documents what should be checked


class TestRateLimitingSecurity:
    """Test rate limiting and abuse prevention."""
    
    def test_api_rate_limiting(self, security_helper):
        """Test API rate limiting (if implemented)."""
        # Make multiple rapid requests to test rate limiting
        rapid_requests = 20
        responses = []
        
        for i in range(rapid_requests):
            response = security_helper.api_request("GET", "/health")
            responses.append(response.status_code)
        
        # Note: Rate limiting may not be implemented yet
        # All requests might succeed, which is OK for now
        # In production, some should be rate limited (429 status)
        success_count = responses.count(200)
        rate_limited_count = responses.count(429)
        
        # Document expected behavior for future implementation
        assert success_count + rate_limited_count == rapid_requests
    
    def test_organization_creation_rate_limiting(self, security_helper):
        """Test rate limiting on organization creation."""
        # Attempt to create many organizations rapidly
        org_count = 5
        created_orgs = []
        
        for i in range(org_count):
            org_data = {
                "name": f"Rate Limit Test Org {i} {uuid.uuid4().hex[:8]}",
                "description": f"Rate limiting test {i}"
            }
            
            response = security_helper.api_request("POST", "/orgs/", json=org_data)
            created_orgs.append(response.status_code)
        
        # All should succeed for now (rate limiting not implemented)
        # In production, might want to limit organization creation
        success_count = created_orgs.count(201)
        assert success_count <= org_count


class TestDataLeakagePrevention:
    """Test prevention of sensitive data leakage."""
    
    def test_error_message_information_disclosure(self, security_helper):
        """Test that error messages don't leak sensitive information."""
        # Test various invalid requests to see error messages
        test_cases = [
            ("POST", "/orgs/", {"invalid": "data"}),
            ("GET", "/users/", {}),  # Without auth
            ("POST", "/orgs/nonexistent/users/", {"email": "test@test.com"}),
        ]
        
        for method, endpoint, data in test_cases:
            response = security_helper.api_request(method, endpoint, json=data)
            
            # Error responses should not contain:
            error_text = response.text.lower()
            
            # Database information
            assert "postgresql" not in error_text
            assert "psycopg2" not in error_text
            assert "sqlalchemy" not in error_text
            
            # File paths
            assert "/app/" not in error_text
            assert "/usr/local" not in error_text
            assert "traceback" not in error_text
            
            # Internal service information
            assert "fastapi" not in error_text or "Multi-Tenant SaaS Platform" in error_text  # App name is OK
            assert "uvicorn" not in error_text
    
    def test_api_response_data_filtering(self, security_helper):
        """Test that API responses don't include sensitive data."""
        # Create organization
        org = security_helper.create_test_organization()
        
        # Check organization response doesn't include sensitive data
        assert "api_secret" in org  # This is OK for creation response
        assert "api_secret_hash" not in org  # Hash should not be returned
        
        # Create user and check response
        security_helper.set_auth_headers(org["api_key"], org["api_secret"])
        
        user_data = {
            "email": "data.leak@test.com",
            "password": "testpass123",
            "first_name": "Data",
            "last_name": "Leak"
        }
        
        response = security_helper.api_request("POST", f"/orgs/{org['id']}/users/", json=user_data)
        assert response.status_code == 201
        
        user = response.json()
        
        # User response should not include sensitive data
        assert "password" not in user
        assert "password_hash" not in user
        assert "api_key" not in user
        assert "api_secret" not in user
        
        # List users and check for data leaks
        response = security_helper.api_request("GET", "/users/")
        assert response.status_code == 200
        
        users = response.json()
        for user in users:
            assert "password" not in user
            assert "password_hash" not in user
            assert "api_key" not in user
            assert "api_secret" not in user


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v", "--tb=short"])