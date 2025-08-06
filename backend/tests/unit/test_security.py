"""
Unit tests for security module components.

Tests:
- Authentication and authorization
- Password hashing and validation
- JWT token handling
- Rate limiting
- Input validation and sanitization
- Security middleware
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import jwt
import bcrypt
from fastapi import HTTPException, status
from fastapi.security import HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware

from app.security.authentication import (
    AuthenticationService,
    verify_password,
    get_password_hash,
    create_access_token,
    verify_token,
)
from app.security.authorization import (
    AuthorizationService,
    check_permissions,
    require_permissions,
    RolePermissionManager,
)
from app.security.rate_limiter import (
    RateLimiter,
    RateLimitExceeded,
    sliding_window_limiter,
    token_bucket_limiter,
)
from app.security.validation import (
    InputValidator,
    SecurityValidator,
    sanitize_input,
    validate_email,
    validate_password_strength,
)
from app.security.middleware import (
    SecurityMiddleware,
    CSRFProtectionMiddleware,
    SecurityHeadersMiddleware,
)
from app.security.encryption import (
    EncryptionService,
    encrypt_sensitive_data,
    decrypt_sensitive_data,
    generate_api_key,
)


class TestAuthentication:
    """Test authentication functionality."""
    
    @pytest.fixture
    def auth_service(self):
        """Create authentication service instance."""
        return AuthenticationService(
            secret_key="test-secret-key",
            algorithm="HS256",
            access_token_expire_minutes=30
        )
    
    def test_password_hashing(self):
        """Test password hashing and verification."""
        password = "TestPassword123!"
        
        # Test hashing
        hashed = get_password_hash(password)
        assert isinstance(hashed, str)
        assert hashed != password
        assert len(hashed) > 50  # bcrypt hashes are typically 60+ chars
        
        # Test verification
        assert verify_password(password, hashed) is True
        assert verify_password("wrong_password", hashed) is False
    
    def test_password_hash_consistency(self):
        """Test that same password produces different hashes."""
        password = "TestPassword123!"
        
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        
        # Hashes should be different (due to salt)
        assert hash1 != hash2
        
        # But both should verify correctly
        assert verify_password(password, hash1)
        assert verify_password(password, hash2)
    
    def test_jwt_token_creation(self, auth_service):
        """Test JWT token creation."""
        user_data = {
            "sub": "user123",
            "email": "test@example.com",
            "is_superuser": False
        }
        
        token = create_access_token(user_data)
        
        assert isinstance(token, str)
        assert len(token) > 100  # JWT tokens are quite long
        
        # Verify token can be decoded
        decoded = jwt.decode(
            token, 
            auth_service.secret_key, 
            algorithms=[auth_service.algorithm]
        )
        
        assert decoded["sub"] == "user123"
        assert decoded["email"] == "test@example.com"
        assert "exp" in decoded
    
    def test_jwt_token_expiration(self, auth_service):
        """Test JWT token expiration."""
        user_data = {"sub": "user123"}
        
        # Create token with short expiration
        short_expire = timedelta(seconds=1)
        token = create_access_token(user_data, expires_delta=short_expire)
        
        # Token should be valid immediately
        decoded = verify_token(token, auth_service.secret_key)
        assert decoded["sub"] == "user123"
        
        # Wait for expiration
        import time
        time.sleep(2)
        
        # Token should now be expired
        with pytest.raises(jwt.ExpiredSignatureError):
            verify_token(token, auth_service.secret_key)
    
    def test_invalid_jwt_token(self, auth_service):
        """Test handling of invalid JWT tokens."""
        # Test malformed token
        with pytest.raises(jwt.DecodeError):
            verify_token("invalid.token.format", auth_service.secret_key)
        
        # Test token with wrong signature
        user_data = {"sub": "user123"}
        token = jwt.encode(user_data, "wrong-secret", algorithm="HS256")
        
        with pytest.raises(jwt.InvalidSignatureError):
            verify_token(token, auth_service.secret_key)
    
    def test_authentication_service_login(self, auth_service):
        """Test authentication service login."""
        # Mock user lookup
        with patch.object(auth_service, 'get_user_by_email') as mock_get_user:
            mock_user = Mock()
            mock_user.id = "user123"
            mock_user.email = "test@example.com"
            mock_user.hashed_password = get_password_hash("correct_password")
            mock_user.is_active = True
            mock_get_user.return_value = mock_user
            
            # Test successful login
            result = auth_service.authenticate_user("test@example.com", "correct_password")
            
            assert result is not None
            assert result.email == "test@example.com"
            
            # Test failed login
            result = auth_service.authenticate_user("test@example.com", "wrong_password")
            assert result is None
    
    def test_account_lockout(self, auth_service):
        """Test account lockout after failed attempts."""
        email = "test@example.com"
        
        # Mock failed attempts
        for _ in range(5):  # Assume 5 is the lockout threshold
            auth_service.record_failed_attempt(email)
        
        # Account should be locked
        assert auth_service.is_account_locked(email) is True
        
        # Should not be able to authenticate even with correct password
        with patch.object(auth_service, 'get_user_by_email') as mock_get_user:
            mock_user = Mock()
            mock_user.email = email
            mock_user.hashed_password = get_password_hash("correct_password")
            mock_get_user.return_value = mock_user
            
            result = auth_service.authenticate_user(email, "correct_password")
            assert result is None


class TestAuthorization:
    """Test authorization functionality."""
    
    @pytest.fixture
    def auth_service(self):
        """Create authorization service instance."""
        return AuthorizationService()
    
    @pytest.fixture
    def role_manager(self):
        """Create role permission manager."""
        return RolePermissionManager()
    
    def test_role_permission_manager(self, role_manager):
        """Test role and permission management."""
        # Add role with permissions
        role_manager.add_role("editor", ["read", "write", "edit"])
        role_manager.add_role("viewer", ["read"])
        
        # Test permission checking
        assert role_manager.has_permission("editor", "read") is True
        assert role_manager.has_permission("editor", "delete") is False
        assert role_manager.has_permission("viewer", "write") is False
        
        # Test getting role permissions
        editor_perms = role_manager.get_role_permissions("editor")
        assert "read" in editor_perms
        assert "write" in editor_perms
        assert "edit" in editor_perms
    
    def test_permission_checking(self, auth_service):
        """Test permission checking functionality."""
        user = Mock()
        user.roles = ["editor"]
        
        with patch.object(auth_service, 'get_user_permissions') as mock_get_perms:
            mock_get_perms.return_value = ["read", "write", "edit"]
            
            # Test required permissions
            assert check_permissions(user, ["read"]) is True
            assert check_permissions(user, ["read", "write"]) is True
            assert check_permissions(user, ["delete"]) is False
    
    def test_require_permissions_decorator(self, auth_service):
        """Test require_permissions decorator."""
        @require_permissions(["admin"])
        def admin_only_function():
            return "admin_content"
        
        # Mock current user with admin permissions
        with patch('app.security.authorization.get_current_user') as mock_get_user:
            mock_user = Mock()
            mock_user.permissions = ["admin"]
            mock_get_user.return_value = mock_user
            
            # Should work with admin permissions
            result = admin_only_function()
            assert result == "admin_content"
    
    def test_hierarchical_permissions(self, role_manager):
        """Test hierarchical permission system."""
        # Set up hierarchy: admin > manager > user
        role_manager.add_role("admin", ["read", "write", "edit", "delete", "manage"])
        role_manager.add_role("manager", ["read", "write", "edit", "manage"])
        role_manager.add_role("user", ["read", "write"])
        
        role_manager.set_role_hierarchy({
            "admin": ["manager", "user"],
            "manager": ["user"]
        })
        
        # Admin should inherit all permissions
        assert role_manager.has_inherited_permission("admin", "read") is True
        assert role_manager.has_inherited_permission("admin", "delete") is True
        
        # Manager should inherit user permissions but not admin
        assert role_manager.has_inherited_permission("manager", "read") is True
        assert role_manager.has_inherited_permission("manager", "delete") is False


class TestRateLimiting:
    """Test rate limiting functionality."""
    
    @pytest.fixture
    def rate_limiter(self):
        """Create rate limiter instance."""
        return RateLimiter(
            requests_per_minute=10,
            requests_per_hour=100,
            requests_per_day=1000
        )
    
    def test_sliding_window_limiter(self):
        """Test sliding window rate limiter."""
        limiter = sliding_window_limiter(max_requests=5, window_seconds=60)
        
        client_id = "test_client"
        
        # Should allow requests within limit
        for _ in range(5):
            assert limiter.is_allowed(client_id) is True
        
        # Should block additional requests
        assert limiter.is_allowed(client_id) is False
    
    def test_token_bucket_limiter(self):
        """Test token bucket rate limiter."""
        limiter = token_bucket_limiter(capacity=10, refill_rate=1, refill_period=1)
        
        client_id = "test_client"
        
        # Should allow requests within capacity
        for _ in range(10):
            assert limiter.consume_token(client_id) is True
        
        # Should block when bucket is empty
        assert limiter.consume_token(client_id) is False
    
    def test_rate_limit_exceeded_exception(self, rate_limiter):
        """Test rate limit exceeded exception."""
        client_id = "test_client"
        
        # Mock rate limiter to always exceed limit
        with patch.object(rate_limiter, 'is_allowed', return_value=False):
            with pytest.raises(RateLimitExceeded) as exc_info:
                rate_limiter.check_rate_limit(client_id)
            
            assert "rate limit exceeded" in str(exc_info.value).lower()
    
    def test_rate_limit_headers(self, rate_limiter):
        """Test rate limit headers generation."""
        client_id = "test_client"
        
        headers = rate_limiter.get_rate_limit_headers(client_id)
        
        assert "X-RateLimit-Limit" in headers
        assert "X-RateLimit-Remaining" in headers
        assert "X-RateLimit-Reset" in headers
    
    def test_different_rate_limit_keys(self, rate_limiter):
        """Test rate limiting with different keys."""
        # Different clients should have separate limits
        client1 = "client1"
        client2 = "client2"
        
        # Both should be allowed initially
        assert rate_limiter.is_allowed(client1) is True
        assert rate_limiter.is_allowed(client2) is True
        
        # Limits should be tracked separately
        for _ in range(10):  # Exhaust client1's limit
            rate_limiter.consume_request(client1)
        
        # Client1 should be blocked, client2 should still be allowed
        assert rate_limiter.is_allowed(client1) is False
        assert rate_limiter.is_allowed(client2) is True


class TestInputValidation:
    """Test input validation and sanitization."""
    
    @pytest.fixture
    def validator(self):
        """Create input validator instance."""
        return InputValidator()
    
    def test_email_validation(self, validator):
        """Test email validation."""
        # Valid emails
        valid_emails = [
            "test@example.com",
            "user.name@domain.co.uk",
            "admin+tag@company.org"
        ]
        
        for email in valid_emails:
            assert validate_email(email) is True
        
        # Invalid emails
        invalid_emails = [
            "invalid-email",
            "@domain.com",
            "user@",
            "user name@domain.com",
            "user@domain",
        ]
        
        for email in invalid_emails:
            assert validate_email(email) is False
    
    def test_password_strength_validation(self, validator):
        """Test password strength validation."""
        # Strong passwords
        strong_passwords = [
            "StrongPassword123!",
            "MySecure@Password456",
            "Complex&Pass789$"
        ]
        
        for password in strong_passwords:
            result = validate_password_strength(password)
            assert result.is_valid is True
            assert result.score >= 0.8
        
        # Weak passwords
        weak_passwords = [
            "123",
            "password",
            "abc123",
            "PASSWORD123"  # No special chars
        ]
        
        for password in weak_passwords:
            result = validate_password_strength(password)
            assert result.is_valid is False
            assert result.score < 0.6
    
    def test_input_sanitization(self, validator):
        """Test input sanitization."""
        # Test HTML sanitization
        html_input = "<script>alert('xss')</script><p>Safe content</p>"
        sanitized = sanitize_input(html_input, allow_html=True)
        
        assert "<script>" not in sanitized
        assert "alert('xss')" not in sanitized
        assert "<p>Safe content</p>" in sanitized
        
        # Test complete HTML removal
        sanitized_no_html = sanitize_input(html_input, allow_html=False)
        assert "<p>" not in sanitized_no_html
        assert "Safe content" in sanitized_no_html
    
    def test_sql_injection_prevention(self, validator):
        """Test SQL injection prevention."""
        malicious_inputs = [
            "'; DROP TABLE users; --",
            "1' OR '1'='1",
            "UNION SELECT * FROM passwords",
        ]
        
        for malicious_input in malicious_inputs:
            sanitized = validator.sanitize_sql_input(malicious_input)
            
            # Should escape or remove dangerous SQL keywords
            assert "DROP TABLE" not in sanitized.upper()
            assert "UNION SELECT" not in sanitized.upper()
            assert "'1'='1'" not in sanitized
    
    def test_xss_prevention(self, validator):
        """Test XSS prevention."""
        xss_payloads = [
            "<script>alert('xss')</script>",
            "<img src=x onerror=alert('xss')>",
            "javascript:alert('xss')",
            "<iframe src='javascript:alert(1)'></iframe>",
        ]
        
        for payload in xss_payloads:
            sanitized = validator.prevent_xss(payload)
            
            assert "<script>" not in sanitized
            assert "javascript:" not in sanitized
            assert "onerror=" not in sanitized
            assert "<iframe" not in sanitized
    
    def test_file_upload_validation(self, validator):
        """Test file upload validation."""
        # Valid file types
        valid_files = [
            {"filename": "document.pdf", "content_type": "application/pdf"},
            {"filename": "image.jpg", "content_type": "image/jpeg"},
            {"filename": "data.csv", "content_type": "text/csv"},
        ]
        
        for file_info in valid_files:
            assert validator.validate_file_upload(file_info) is True
        
        # Invalid file types
        invalid_files = [
            {"filename": "malware.exe", "content_type": "application/octet-stream"},
            {"filename": "script.js", "content_type": "application/javascript"},
            {"filename": "virus.bat", "content_type": "application/x-msdos-program"},
        ]
        
        for file_info in invalid_files:
            assert validator.validate_file_upload(file_info) is False


class TestSecurityMiddleware:
    """Test security middleware functionality."""
    
    @pytest.fixture
    def security_middleware(self):
        """Create security middleware instance."""
        return SecurityMiddleware()
    
    def test_security_headers_middleware(self):
        """Test security headers middleware."""
        middleware = SecurityHeadersMiddleware()
        
        # Mock request and response
        mock_request = Mock()
        mock_response = Mock()
        mock_response.headers = {}
        
        # Process response through middleware
        middleware.add_security_headers(mock_response)
        
        # Check security headers were added
        expected_headers = [
            "X-Content-Type-Options",
            "X-Frame-Options",
            "X-XSS-Protection",
            "Strict-Transport-Security",
            "Content-Security-Policy",
        ]
        
        for header in expected_headers:
            assert header in mock_response.headers
    
    def test_csrf_protection_middleware(self):
        """Test CSRF protection middleware."""
        middleware = CSRFProtectionMiddleware()
        
        # Mock request with CSRF token
        mock_request = Mock()
        mock_request.method = "POST"
        mock_request.headers = {"X-CSRF-Token": "valid_token"}
        mock_request.cookies = {"csrf_token": "valid_token"}
        
        # Should allow request with valid CSRF token
        assert middleware.validate_csrf_token(mock_request) is True
        
        # Mock request without CSRF token
        mock_request.headers = {}
        mock_request.cookies = {}
        
        # Should block request without CSRF token
        assert middleware.validate_csrf_token(mock_request) is False
    
    @patch('app.security.middleware.get_client_ip')
    def test_ip_filtering_middleware(self, mock_get_ip, security_middleware):
        """Test IP filtering middleware."""
        # Configure allowed IPs
        security_middleware.allowed_ips = ["192.168.1.0/24", "10.0.0.1"]
        
        # Test allowed IP
        mock_get_ip.return_value = "192.168.1.100"
        mock_request = Mock()
        
        assert security_middleware.is_ip_allowed(mock_request) is True
        
        # Test blocked IP
        mock_get_ip.return_value = "203.0.113.1"
        
        assert security_middleware.is_ip_allowed(mock_request) is False


class TestEncryption:
    """Test encryption functionality."""
    
    @pytest.fixture
    def encryption_service(self):
        """Create encryption service instance."""
        return EncryptionService(
            encryption_key="test-encryption-key-32-bytes!!"
        )
    
    def test_symmetric_encryption(self, encryption_service):
        """Test symmetric encryption and decryption."""
        plaintext = "sensitive data to encrypt"
        
        # Encrypt data
        encrypted = encrypt_sensitive_data(plaintext, encryption_service.key)
        
        assert encrypted != plaintext
        assert len(encrypted) > len(plaintext)
        
        # Decrypt data
        decrypted = decrypt_sensitive_data(encrypted, encryption_service.key)
        
        assert decrypted == plaintext
    
    def test_api_key_generation(self):
        """Test API key generation."""
        api_key = generate_api_key(length=32)
        
        assert isinstance(api_key, str)
        assert len(api_key) == 64  # Hex encoded, so double the length
        
        # Generate multiple keys - should be unique
        keys = [generate_api_key() for _ in range(10)]
        assert len(set(keys)) == 10  # All unique
    
    def test_password_reset_token(self, encryption_service):
        """Test password reset token generation and validation."""
        user_id = "user123"
        email = "test@example.com"
        
        # Generate reset token
        token = encryption_service.generate_password_reset_token(user_id, email)
        
        assert isinstance(token, str)
        assert len(token) > 50
        
        # Validate token
        validated_data = encryption_service.validate_password_reset_token(token)
        
        assert validated_data["user_id"] == user_id
        assert validated_data["email"] == email
    
    def test_encryption_with_different_keys(self, encryption_service):
        """Test that different keys produce different results."""
        plaintext = "test data"
        key1 = "key1-32-bytes-long-encryption!!"
        key2 = "key2-32-bytes-long-encryption!!"
        
        encrypted1 = encrypt_sensitive_data(plaintext, key1)
        encrypted2 = encrypt_sensitive_data(plaintext, key2)
        
        # Different keys should produce different encrypted data
        assert encrypted1 != encrypted2
        
        # Each key should decrypt its own data correctly
        assert decrypt_sensitive_data(encrypted1, key1) == plaintext
        assert decrypt_sensitive_data(encrypted2, key2) == plaintext
        
        # Wrong key should fail to decrypt
        with pytest.raises(Exception):  # Specific exception depends on implementation
            decrypt_sensitive_data(encrypted1, key2)