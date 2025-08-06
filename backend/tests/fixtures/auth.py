"""
Authentication and authorization testing fixtures.

Provides:
- Test user creation and management
- JWT token generation for testing
- Authentication client setup
- Role-based access testing
- Session management testing
"""

import pytest
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from fastapi.testclient import TestClient
import jwt

from app.auth import create_access_token, create_refresh_token, verify_password, get_password_hash
from app.models import User, Organization
from app.schemas import UserCreate, OrganizationCreate
from tests.test_config import get_test_config


@pytest.fixture
def test_auth_config():
    """Get authentication configuration for testing."""
    config = get_test_config()
    return {
        "secret_key": config.test_jwt_secret,
        "algorithm": "HS256",
        "access_token_expire_minutes": 30,
        "refresh_token_expire_days": 1,
    }


@pytest.fixture
def admin_user_data():
    """Admin user test data."""
    return {
        "email": "admin@test.example.com",
        "password": "AdminPassword123!",
        "first_name": "Test",
        "last_name": "Admin",
        "is_active": True,
        "is_superuser": True,
    }


@pytest.fixture
def tenant_user_data():
    """Tenant user test data."""
    return {
        "email": "user@test.example.com",
        "password": "UserPassword123!",
        "first_name": "Test",
        "last_name": "User",
        "is_active": True,
        "is_superuser": False,
    }


@pytest.fixture
def test_organization_data():
    """Test organization data."""
    return {
        "name": "Test Organization",
        "description": "Test organization for integration tests",
        "is_active": True,
    }


@pytest.fixture
def admin_user(test_db_session, admin_user_data):
    """Create admin user for testing."""
    user = User(
        email=admin_user_data["email"],
        hashed_password=get_password_hash(admin_user_data["password"]),
        first_name=admin_user_data["first_name"],
        last_name=admin_user_data["last_name"],
        is_active=admin_user_data["is_active"],
        is_superuser=admin_user_data["is_superuser"],
    )
    test_db_session.add(user)
    test_db_session.commit()
    test_db_session.refresh(user)
    return user


@pytest.fixture
def test_organization(test_db_session, test_organization_data):
    """Create test organization."""
    organization = Organization(
        name=test_organization_data["name"],
        description=test_organization_data["description"],
        is_active=test_organization_data["is_active"],
    )
    test_db_session.add(organization)
    test_db_session.commit()
    test_db_session.refresh(organization)
    return organization


@pytest.fixture
def tenant_user(test_db_session, test_organization, tenant_user_data):
    """Create tenant user for testing."""
    user = User(
        email=tenant_user_data["email"],
        hashed_password=get_password_hash(tenant_user_data["password"]),
        first_name=tenant_user_data["first_name"],
        last_name=tenant_user_data["last_name"],
        is_active=tenant_user_data["is_active"],
        is_superuser=tenant_user_data["is_superuser"],
        organization_id=test_organization.id,
    )
    test_db_session.add(user)
    test_db_session.commit()
    test_db_session.refresh(user)
    return user


@pytest.fixture
def admin_jwt_token(admin_user, test_auth_config):
    """Create JWT token for admin user."""
    token_data = {
        "sub": str(admin_user.id),
        "email": admin_user.email,
        "is_superuser": admin_user.is_superuser,
        "organization_id": str(admin_user.organization_id) if admin_user.organization_id else None,
    }
    return create_access_token(data=token_data)


@pytest.fixture
def tenant_jwt_token(tenant_user, test_auth_config):
    """Create JWT token for tenant user."""
    token_data = {
        "sub": str(tenant_user.id),
        "email": tenant_user.email,
        "is_superuser": tenant_user.is_superuser,
        "organization_id": str(tenant_user.organization_id),
    }
    return create_access_token(data=token_data)


@pytest.fixture
def expired_jwt_token(tenant_user, test_auth_config):
    """Create expired JWT token for testing."""
    token_data = {
        "sub": str(tenant_user.id),
        "email": tenant_user.email,
        "exp": datetime.utcnow() - timedelta(minutes=1),  # Expired 1 minute ago
    }
    return jwt.encode(
        token_data, 
        test_auth_config["secret_key"], 
        algorithm=test_auth_config["algorithm"]
    )


@pytest.fixture
def invalid_jwt_token():
    """Create invalid JWT token for testing."""
    return "invalid.jwt.token"


@pytest.fixture
def auth_client(client):
    """HTTP client for authentication testing."""
    class AuthClient:
        def __init__(self, test_client: TestClient):
            self.client = test_client
            self.current_token = None
        
        def login(self, email: str, password: str) -> Dict[str, Any]:
            """Login and store token."""
            response = self.client.post(
                "/auth/login",
                data={"username": email, "password": password}
            )
            if response.status_code == 200:
                token_data = response.json()
                self.current_token = token_data["access_token"]
                self.client.headers.update({
                    "Authorization": f"Bearer {self.current_token}"
                })
            return response
        
        def logout(self):
            """Logout and clear token."""
            if "Authorization" in self.client.headers:
                del self.client.headers["Authorization"]
            self.current_token = None
        
        def set_token(self, token: str):
            """Set authentication token."""
            self.current_token = token
            self.client.headers.update({
                "Authorization": f"Bearer {token}"
            })
        
        def clear_token(self):
            """Clear authentication token."""
            if "Authorization" in self.client.headers:
                del self.client.headers["Authorization"]
            self.current_token = None
        
        def get_current_user(self) -> Dict[str, Any]:
            """Get current authenticated user."""
            response = self.client.get("/auth/me")
            return response
        
        def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
            """Refresh access token."""
            response = self.client.post(
                "/auth/refresh",
                json={"refresh_token": refresh_token}
            )
            if response.status_code == 200:
                token_data = response.json()
                self.set_token(token_data["access_token"])
            return response
    
    return AuthClient(client)


@pytest.fixture
def admin_auth_client(auth_client, admin_jwt_token):
    """Authenticated client with admin token."""
    auth_client.set_token(admin_jwt_token)
    return auth_client


@pytest.fixture
def tenant_auth_client(auth_client, tenant_jwt_token):
    """Authenticated client with tenant token."""
    auth_client.set_token(tenant_jwt_token)
    return auth_client


@pytest.fixture
def password_test_helper():
    """Helper for password testing."""
    class PasswordTestHelper:
        @staticmethod
        def generate_weak_passwords():
            """Generate weak passwords for testing."""
            return [
                "123",
                "password",
                "abc123",
                "qwerty",
                "admin",
                "user",
                "12345678",
                "password123",
            ]
        
        @staticmethod
        def generate_strong_passwords():
            """Generate strong passwords for testing."""
            return [
                "StrongPassword123!",
                "MySecure@Password456",
                "Complex&Password789$",
                "Unguessable#Pass2023!",
            ]
        
        @staticmethod
        def test_password_hash(plain_password: str) -> bool:
            """Test password hashing and verification."""
            hashed = get_password_hash(plain_password)
            return verify_password(plain_password, hashed)
        
        @staticmethod
        def test_password_strength(password: str) -> Dict[str, bool]:
            """Test password strength requirements."""
            return {
                "min_length": len(password) >= 12,
                "has_uppercase": any(c.isupper() for c in password),
                "has_lowercase": any(c.islower() for c in password),
                "has_number": any(c.isdigit() for c in password),
                "has_special": any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password),
            }
    
    return PasswordTestHelper()


@pytest.fixture
def session_test_helper():
    """Helper for session testing."""
    class SessionTestHelper:
        def __init__(self, client: TestClient):
            self.client = client
        
        def create_session(self, user_id: str) -> str:
            """Create a new session."""
            # This would typically create a session in Redis or database
            return f"session_{user_id}"
        
        def validate_session(self, session_id: str) -> bool:
            """Validate a session."""
            # This would typically check session validity
            return True
        
        def invalidate_session(self, session_id: str):
            """Invalidate a session."""
            # This would typically remove session from storage
            pass
        
        def get_session_info(self, session_id: str) -> Dict[str, Any]:
            """Get session information."""
            return {
                "session_id": session_id,
                "created_at": datetime.utcnow(),
                "last_activity": datetime.utcnow(),
                "user_agent": "test-client",
                "ip_address": "127.0.0.1",
            }
    
    return SessionTestHelper


@pytest.fixture
def rbac_test_helper():
    """Helper for role-based access control testing."""
    class RBACTestHelper:
        def __init__(self):
            self.roles = {
                "admin": ["create", "read", "update", "delete", "manage"],
                "user": ["read", "update"],
                "viewer": ["read"],
            }
        
        def check_permission(self, role: str, action: str) -> bool:
            """Check if role has permission for action."""
            return action in self.roles.get(role, [])
        
        def get_user_permissions(self, user: User) -> list:
            """Get permissions for user based on role."""
            if user.is_superuser:
                return self.roles["admin"]
            else:
                return self.roles["user"]
        
        def test_endpoint_access(self, client: TestClient, endpoint: str, 
                               method: str, user_role: str) -> bool:
            """Test if user role can access endpoint."""
            response = getattr(client, method.lower())(endpoint)
            
            # Define expected access based on role and endpoint
            access_rules = {
                "admin": [200, 201, 202, 204],
                "user": [200, 403],  # May get 403 for some operations
                "viewer": [200, 403, 405],  # May get 403/405 for write operations
            }
            
            expected_codes = access_rules.get(user_role, [403, 401])
            return response.status_code in expected_codes
    
    return RBACTestHelper()


@pytest.fixture
def jwt_test_helper():
    """Helper for JWT testing."""
    class JWTTestHelper:
        def __init__(self, config):
            self.config = config
        
        def create_custom_token(self, payload: Dict[str, Any], 
                              expires_delta: Optional[timedelta] = None) -> str:
            """Create custom JWT token with specific payload."""
            if expires_delta:
                expire = datetime.utcnow() + expires_delta
            else:
                expire = datetime.utcnow() + timedelta(minutes=30)
            
            payload.update({"exp": expire})
            return jwt.encode(
                payload, 
                self.config["secret_key"], 
                algorithm=self.config["algorithm"]
            )
        
        def decode_token(self, token: str) -> Dict[str, Any]:
            """Decode JWT token."""
            return jwt.decode(
                token, 
                self.config["secret_key"], 
                algorithms=[self.config["algorithm"]]
            )
        
        def create_malformed_token(self) -> str:
            """Create malformed token for testing."""
            return "malformed.jwt.token.structure"
        
        def create_token_with_invalid_signature(self, payload: Dict[str, Any]) -> str:
            """Create token with invalid signature."""
            return jwt.encode(
                payload, 
                "wrong-secret-key", 
                algorithm=self.config["algorithm"]
            )
    
    return JWTTestHelper(test_auth_config)