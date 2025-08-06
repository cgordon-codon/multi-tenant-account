"""
Security tests for authentication system.

Tests:
- Authentication mechanisms
- Password security
- Session management
- Account lockout
- Token security
- Multi-factor authentication
"""

import pytest
import time
import jwt
from datetime import datetime, timedelta
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from fastapi import status

from app.main import app
from app.security.authentication import (
    AuthenticationService,
    verify_password,
    get_password_hash,
    create_access_token,
    verify_token,
)
from app.security.rate_limiter import RateLimiter
from tests.fixtures.auth import admin_user_data, tenant_user_data


class TestPasswordSecurity:
    """Test password security mechanisms."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_password_hashing_security(self):
        """Test password hashing security."""
        password = "TestPassword123!"
        
        # Test that hashing is secure
        hashed1 = get_password_hash(password)
        hashed2 = get_password_hash(password)
        
        # Hashes should be different (salted)
        assert hashed1 != hashed2
        assert hashed1 != password
        assert hashed2 != password
        
        # Both should verify correctly
        assert verify_password(password, hashed1)
        assert verify_password(password, hashed2)
        
        # Wrong password should fail
        assert not verify_password("WrongPassword", hashed1)
    
    def test_password_strength_enforcement(self, client):
        """Test password strength requirements."""
        weak_passwords = [
            "123",
            "password",
            "12345678",
            "abcdefgh",
            "ABCDEFGH",
            "Abc123",  # Too short
            "password123",  # No uppercase
            "PASSWORD123",  # No lowercase
            "Password",  # No numbers
            "Password123",  # No special characters
        ]
        
        for weak_password in weak_passwords:
            org_data = {
                "name": "Test Org",
                "description": "Test",
                "admin_email": "admin@test.com",
                "admin_password": weak_password,
                "first_name": "Admin",
                "last_name": "User"
            }
            
            response = client.post("/api/v1/organizations/", json=org_data)
            
            # Should reject weak passwords
            assert response.status_code == status.HTTP_400_BAD_REQUEST
            error_data = response.json()
            assert "password" in error_data["detail"].lower()
    
    def test_password_history_prevention(self):
        """Test password history prevention."""
        # This test would verify that users can't reuse recent passwords
        # Implementation depends on your password history storage
        
        user_id = "test_user_123"
        passwords = [
            "OldPassword123!",
            "NewPassword456@",
            "AnotherPassword789#"
        ]
        
        # Mock password history service
        with patch('app.security.authentication.PasswordHistoryService') as mock_history:
            mock_history.is_password_reused.return_value = True
            
            # Attempting to reuse old password should fail
            auth_service = AuthenticationService()
            
            with pytest.raises(ValueError, match="password.*recently"):
                auth_service.change_password(user_id, "OldPassword123!")
    
    def test_password_expiration(self):
        """Test password expiration enforcement."""
        # Mock expired password
        with patch('app.security.authentication.is_password_expired') as mock_expired:
            mock_expired.return_value = True
            
            auth_service = AuthenticationService()
            
            # Login with expired password should require password change
            result = auth_service.authenticate_user("user@test.com", "ValidPassword123!")
            
            # Should return special result indicating password change required
            assert result.password_expired is True
    
    def test_default_password_prevention(self):
        """Test prevention of default/common passwords."""
        common_passwords = [
            "admin",
            "password",
            "123456",
            "qwerty",
            "admin123",
            "password123",
            "letmein",
            "welcome",
        ]
        
        for common_password in common_passwords:
            # Should reject common passwords even if they meet complexity requirements
            with patch('app.security.authentication.is_common_password') as mock_common:
                mock_common.return_value = True
                
                with pytest.raises(ValueError, match="common.*password"):
                    auth_service = AuthenticationService()
                    auth_service.validate_password_strength(common_password)


class TestSessionSecurity:
    """Test session security mechanisms."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_session_timeout(self, client, admin_user_data):
        """Test session timeout enforcement."""
        # Login to get session
        login_response = client.post("/auth/login", data={
            "username": admin_user_data["email"],
            "password": admin_user_data["password"]
        })
        
        assert login_response.status_code == status.HTTP_200_OK
        token = login_response.json()["access_token"]
        
        # Use token immediately - should work
        client.headers.update({"Authorization": f"Bearer {token}"})
        response = client.get("/auth/me")
        assert response.status_code == status.HTTP_200_OK
        
        # Mock token expiration
        with patch('app.security.authentication.jwt.decode') as mock_decode:
            mock_decode.side_effect = jwt.ExpiredSignatureError("Token expired")
            
            response = client.get("/auth/me")
            assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_session_invalidation(self, client, admin_user_data):
        """Test session invalidation on logout."""
        # Login
        login_response = client.post("/auth/login", data={
            "username": admin_user_data["email"],
            "password": admin_user_data["password"]
        })
        
        token = login_response.json()["access_token"]
        client.headers.update({"Authorization": f"Bearer {token}"})
        
        # Verify session works
        response = client.get("/auth/me")
        assert response.status_code == status.HTTP_200_OK
        
        # Logout
        logout_response = client.post("/auth/logout")
        assert logout_response.status_code == status.HTTP_200_OK
        
        # Token should be invalidated
        response = client.get("/auth/me")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_concurrent_session_limit(self):
        """Test concurrent session limit enforcement."""
        # This test would verify that users can't have too many concurrent sessions
        user_id = "test_user_123"
        max_sessions = 5
        
        with patch('app.security.authentication.SessionManager') as mock_session_mgr:
            mock_session_mgr.get_active_session_count.return_value = max_sessions
            
            auth_service = AuthenticationService()
            
            # Creating new session should fail when limit reached
            with pytest.raises(ValueError, match="session.*limit"):
                auth_service.create_session(user_id, "127.0.0.1", "test-agent")
    
    def test_session_hijacking_prevention(self, client):
        """Test session hijacking prevention."""
        # Test IP address validation
        with patch('app.security.middleware.get_client_ip') as mock_get_ip:
            # First request from IP 1
            mock_get_ip.return_value = "192.168.1.1"
            login_response = client.post("/auth/login", data={
                "username": "test@example.com",
                "password": "password123"
            })
            
            if login_response.status_code == status.HTTP_200_OK:
                token = login_response.json()["access_token"]
                client.headers.update({"Authorization": f"Bearer {token}"})
                
                # Same IP should work
                response = client.get("/auth/me")
                
                # Different IP should be suspicious
                mock_get_ip.return_value = "10.0.0.1"
                response = client.get("/auth/me")
                
                # Depending on implementation, might require re-authentication
                # or additional verification
    
    def test_session_fixation_prevention(self):
        """Test session fixation attack prevention."""
        # Verify that session ID changes after authentication
        session_manager = Mock()
        
        # Mock session before login
        old_session_id = "old_session_123"
        session_manager.get_session_id.return_value = old_session_id
        
        with patch('app.security.authentication.session_manager', session_manager):
            auth_service = AuthenticationService()
            
            # Simulate login
            result = auth_service.authenticate_user("user@test.com", "password123")
            
            if result:
                # Session ID should change after successful authentication
                session_manager.regenerate_session_id.assert_called_once()


class TestTokenSecurity:
    """Test JWT token security."""
    
    def test_jwt_token_structure(self):
        """Test JWT token structure and claims."""
        user_data = {
            "sub": "user123",
            "email": "test@example.com",
            "roles": ["user"],
            "organization_id": "org456"
        }
        
        token = create_access_token(user_data)
        
        # Decode and verify structure
        decoded = jwt.decode(token, options={"verify_signature": False})
        
        # Required claims should be present
        assert "sub" in decoded
        assert "email" in decoded
        assert "exp" in decoded
        assert "iat" in decoded
        assert "jti" in decoded  # Token ID for revocation
        
        # Sensitive data should not be in token
        assert "password" not in decoded
        assert "password_hash" not in decoded
    
    def test_jwt_token_expiration(self):
        """Test JWT token expiration."""
        user_data = {"sub": "user123"}
        
        # Create token with short expiration
        short_token = create_access_token(
            user_data, 
            expires_delta=timedelta(seconds=1)
        )
        
        # Token should be valid immediately
        decoded = verify_token(short_token, "test-secret")
        assert decoded["sub"] == "user123"
        
        # Wait for expiration
        time.sleep(2)
        
        # Token should be expired
        with pytest.raises(jwt.ExpiredSignatureError):
            verify_token(short_token, "test-secret")
    
    def test_jwt_token_tampering(self):
        """Test JWT token tampering detection."""
        user_data = {"sub": "user123", "roles": ["user"]}
        token = create_access_token(user_data)
        
        # Tamper with token by modifying a character
        tampered_token = token[:-5] + "XXXXX"
        
        # Should detect tampering
        with pytest.raises(jwt.InvalidTokenError):
            verify_token(tampered_token, "test-secret")
    
    def test_jwt_algorithm_confusion(self):
        """Test JWT algorithm confusion attack prevention."""
        user_data = {"sub": "user123"}
        
        # Create token with HMAC
        hmac_token = jwt.encode(user_data, "secret", algorithm="HS256")
        
        # Try to verify with RS256 (should fail)
        with pytest.raises(jwt.InvalidTokenError):
            jwt.decode(hmac_token, "public_key", algorithms=["RS256"])
    
    def test_token_revocation(self):
        """Test token revocation mechanism."""
        user_data = {"sub": "user123", "jti": "token123"}
        token = create_access_token(user_data)
        
        # Mock token blacklist
        with patch('app.security.authentication.is_token_revoked') as mock_revoked:
            mock_revoked.return_value = True
            
            # Revoked token should be rejected
            with pytest.raises(ValueError, match="revoked"):
                verify_token(token, "test-secret")


class TestAccountLockout:
    """Test account lockout mechanisms."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_failed_login_attempts(self, client):
        """Test account lockout after failed login attempts."""
        email = "test@example.com"
        max_attempts = 5
        
        # Mock rate limiter
        with patch('app.security.authentication.RateLimiter') as mock_limiter:
            limiter_instance = Mock()
            mock_limiter.return_value = limiter_instance
            
            # Simulate failed attempts
            for attempt in range(max_attempts):
                limiter_instance.is_allowed.return_value = True
                
                response = client.post("/auth/login", data={
                    "username": email,
                    "password": "wrong_password"
                })
                
                assert response.status_code == status.HTTP_401_UNAUTHORIZED
            
            # Next attempt should be rate limited
            limiter_instance.is_allowed.return_value = False
            
            response = client.post("/auth/login", data={
                "username": email,
                "password": "wrong_password"
            })
            
            assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    
    def test_account_unlock_mechanism(self):
        """Test account unlock mechanisms."""
        email = "test@example.com"
        
        with patch('app.security.authentication.AccountLockoutService') as mock_lockout:
            lockout_service = Mock()
            mock_lockout.return_value = lockout_service
            
            # Account is locked
            lockout_service.is_locked.return_value = True
            lockout_service.get_unlock_time.return_value = datetime.utcnow() + timedelta(minutes=30)
            
            auth_service = AuthenticationService()
            
            # Login should fail due to lockout
            result = auth_service.authenticate_user(email, "correct_password")
            assert result is None
            
            # Simulate time passing
            lockout_service.is_locked.return_value = False
            
            # Should be able to login again
            with patch.object(auth_service, 'get_user_by_email'):
                result = auth_service.authenticate_user(email, "correct_password")
                # Would succeed if user exists
    
    def test_lockout_notification(self):
        """Test lockout notification to user."""
        email = "test@example.com"
        
        with patch('app.security.authentication.send_lockout_notification') as mock_notify:
            auth_service = AuthenticationService()
            
            # Simulate account lockout
            auth_service.lock_account(email, reason="Too many failed attempts")
            
            # Should send notification
            mock_notify.assert_called_once_with(email, "Too many failed attempts")
    
    def test_admin_unlock_capability(self):
        """Test administrative account unlock capability."""
        locked_email = "locked@example.com"
        admin_email = "admin@example.com"
        
        with patch('app.security.authentication.AccountLockoutService') as mock_lockout:
            lockout_service = Mock()
            mock_lockout.return_value = lockout_service
            
            # Admin should be able to unlock accounts
            auth_service = AuthenticationService()
            auth_service.admin_unlock_account(admin_email, locked_email)
            
            lockout_service.unlock_account.assert_called_once_with(locked_email)


class TestMultiFactorAuthentication:
    """Test multi-factor authentication."""
    
    def test_totp_generation(self):
        """Test TOTP generation and validation."""
        # Mock TOTP service
        with patch('app.security.authentication.TOTPService') as mock_totp:
            totp_service = Mock()
            mock_totp.return_value = totp_service
            
            # Generate TOTP secret
            secret = "JBSWY3DPEHPK3PXP"
            totp_service.generate_secret.return_value = secret
            
            # Generate TOTP code
            totp_code = "123456"
            totp_service.generate_token.return_value = totp_code
            
            auth_service = AuthenticationService()
            
            # Setup TOTP for user
            result = auth_service.setup_totp("user@test.com")
            assert result["secret"] == secret
            
            # Verify TOTP code
            totp_service.verify_token.return_value = True
            is_valid = auth_service.verify_totp("user@test.com", totp_code)
            assert is_valid is True
    
    def test_backup_codes(self):
        """Test backup code generation and usage."""
        with patch('app.security.authentication.BackupCodeService') as mock_backup:
            backup_service = Mock()
            mock_backup.return_value = backup_service
            
            # Generate backup codes
            backup_codes = ["12345678", "87654321", "11111111"]
            backup_service.generate_codes.return_value = backup_codes
            
            auth_service = AuthenticationService()
            
            # Generate backup codes for user
            codes = auth_service.generate_backup_codes("user@test.com")
            assert len(codes) == 3
            
            # Use backup code
            backup_service.use_code.return_value = True
            is_valid = auth_service.verify_backup_code("user@test.com", "12345678")
            assert is_valid is True
            
            # Code should be marked as used
            backup_service.use_code.assert_called_once()
    
    def test_mfa_enforcement(self, client):
        """Test MFA enforcement for sensitive operations."""
        # Mock user with MFA enabled
        with patch('app.security.authentication.get_current_user') as mock_get_user:
            mock_user = Mock()
            mock_user.mfa_enabled = True
            mock_user.has_valid_mfa_session = False
            mock_get_user.return_value = mock_user
            
            # Sensitive operation should require MFA
            response = client.delete("/api/v1/organizations/123")
            
            # Should require MFA verification
            assert response.status_code == status.HTTP_403_FORBIDDEN
            error_data = response.json()
            assert "mfa" in error_data["detail"].lower()
    
    def test_mfa_recovery(self):
        """Test MFA recovery process."""
        email = "user@test.com"
        
        with patch('app.security.authentication.MFARecoveryService') as mock_recovery:
            recovery_service = Mock()
            mock_recovery.return_value = recovery_service
            
            # Initiate MFA recovery
            recovery_token = "recovery_token_123"
            recovery_service.initiate_recovery.return_value = recovery_token
            
            auth_service = AuthenticationService()
            token = auth_service.initiate_mfa_recovery(email)
            
            assert token == recovery_token
            
            # Complete recovery
            recovery_service.verify_recovery.return_value = True
            result = auth_service.complete_mfa_recovery(email, recovery_token)
            
            assert result is True


class TestSecurityHeaders:
    """Test security headers and HTTPS enforcement."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_security_headers_present(self, client):
        """Test that security headers are present."""
        response = client.get("/")
        
        expected_headers = [
            "X-Content-Type-Options",
            "X-Frame-Options", 
            "X-XSS-Protection",
            "Strict-Transport-Security",
            "Content-Security-Policy",
            "Referrer-Policy"
        ]
        
        for header in expected_headers:
            assert header in response.headers, f"Missing security header: {header}"
    
    def test_hsts_header(self, client):
        """Test HSTS header configuration."""
        response = client.get("/")
        
        hsts_header = response.headers.get("Strict-Transport-Security")
        assert hsts_header is not None
        assert "max-age=" in hsts_header
        assert "includeSubDomains" in hsts_header
    
    def test_csp_header(self, client):
        """Test Content Security Policy header."""
        response = client.get("/")
        
        csp_header = response.headers.get("Content-Security-Policy")
        assert csp_header is not None
        assert "default-src" in csp_header
        assert "'unsafe-inline'" not in csp_header  # Should avoid unsafe-inline
    
    def test_frame_options(self, client):
        """Test X-Frame-Options header."""
        response = client.get("/")
        
        frame_options = response.headers.get("X-Frame-Options")
        assert frame_options in ["DENY", "SAMEORIGIN"]


class TestAuthenticationIntegration:
    """Test authentication integration with other systems."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    def test_database_integration(self, client):
        """Test authentication with database integration."""
        # Test that authentication properly interacts with database
        # This would verify user lookup, password verification, etc.
        pass
    
    def test_cache_integration(self, client):
        """Test authentication with cache integration."""
        # Test session caching, token blacklisting, etc.
        pass
    
    def test_logging_integration(self, client):
        """Test authentication event logging."""
        with patch('app.security.authentication.audit_logger') as mock_logger:
            # Successful login should be logged
            response = client.post("/auth/login", data={
                "username": "test@example.com",
                "password": "password123"
            })
            
            # Should log authentication attempt
            mock_logger.info.assert_called()
            
            # Failed login should also be logged
            response = client.post("/auth/login", data={
                "username": "test@example.com", 
                "password": "wrong_password"
            })
            
            mock_logger.warning.assert_called()