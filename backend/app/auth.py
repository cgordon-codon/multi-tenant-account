"""
Enhanced authentication and authorization module for multi-tenant SaaS.

This module provides:
- Secure authentication mechanisms
- Multi-tenant authorization
- Session management
- Password policies
"""

import re
from typing import Optional, Tuple, Dict, Any
from datetime import datetime, timedelta
from uuid import UUID
import secrets
import hashlib
import logging

from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt

from .models import Organization, User, AdminUser
from .core import get_db, settings, verify_password, hash_password
from .security import create_access_token, constant_time_compare, hash_api_key

logger = logging.getLogger(__name__)

# Password policy configuration
PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128
PASSWORD_HISTORY_COUNT = 5
PASSWORD_EXPIRY_DAYS = 90
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 30

# Password complexity regex
PASSWORD_REGEX = re.compile(
    r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{12,}$'
)


class PasswordPolicy:
    """Enforce password policies."""
    
    @staticmethod
    def validate_password(password: str, user_email: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """
        Validate password against policy.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Length check
        if len(password) < PASSWORD_MIN_LENGTH:
            return False, f"Password must be at least {PASSWORD_MIN_LENGTH} characters long"
        
        if len(password) > PASSWORD_MAX_LENGTH:
            return False, f"Password must not exceed {PASSWORD_MAX_LENGTH} characters"
        
        # Complexity check
        if not PASSWORD_REGEX.match(password):
            return False, (
                "Password must contain at least one uppercase letter, "
                "one lowercase letter, one digit, and one special character"
            )
        
        # Check for common passwords
        common_passwords = {
            "Password123!", "Admin123!", "Welcome123!", "Qwerty123!",
            "Password@123", "Admin@123", "Welcome@123"
        }
        if password in common_passwords:
            return False, "Password is too common. Please choose a stronger password"
        
        # Check password doesn't contain email
        if user_email and user_email.lower() in password.lower():
            return False, "Password must not contain your email address"
        
        return True, None
    
    @staticmethod
    def check_password_history(password: str, password_hashes: list[str]) -> bool:
        """Check if password was recently used."""
        for old_hash in password_hashes[-PASSWORD_HISTORY_COUNT:]:
            if verify_password(password, old_hash):
                return False
        return True


class AuthenticationError(Exception):
    """Custom authentication exception."""
    pass


class AuthorizationError(Exception):
    """Custom authorization exception."""
    pass


def get_authenticated_organization(
    request: Request,
    db: Session = Depends(get_db),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    x_api_secret: Optional[str] = Header(None, alias="X-API-Secret"),
    authorization: Optional[str] = Header(None)
) -> Organization:
    """
    Authenticate organization using API credentials or JWT token.
    
    Supports both API key/secret and Bearer token authentication.
    """
    # Try JWT authentication first
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "")
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
            org_id = payload.get("organization_id")
            if not org_id:
                raise AuthenticationError("Invalid token payload")
            
            org = db.query(Organization).filter(
                Organization.id == org_id,
                Organization.is_active == True
            ).first()
            
            if not org:
                raise AuthenticationError("Organization not found or inactive")
            
            # Store in request state for logging
            request.state.organization_id = org.id
            return org
            
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")
        except AuthenticationError as e:
            raise HTTPException(status_code=401, detail=str(e))
    
    # Try API key/secret authentication
    if x_api_key and x_api_secret:
        # Hash the API key for comparison (if storing hashed)
        org = db.query(Organization).filter(
            Organization.api_key == x_api_key,
            Organization.is_active == True
        ).first()
        
        if not org:
            logger.warning(f"Invalid API key attempt: {x_api_key[:8]}...")
            raise HTTPException(status_code=401, detail="Invalid API credentials")
        
        # Verify API secret
        if not verify_password(x_api_secret, org.api_secret_hash):
            logger.warning(f"Invalid API secret for org: {org.id}")
            raise HTTPException(status_code=401, detail="Invalid API credentials")
        
        # Store in request state for logging
        request.state.organization_id = org.id
        return org
    
    # No valid authentication provided
    raise HTTPException(
        status_code=401,
        detail="Authentication required. Provide either Bearer token or API key/secret"
    )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(None)
) -> User:
    """Get current authenticated user from JWT token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    
    token = authorization.replace("Bearer ", "")
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        user_id = payload.get("user_id")
        org_id = payload.get("organization_id")
        
        if not user_id or not org_id:
            raise AuthenticationError("Invalid token payload")
        
        user = db.query(User).filter(
            User.id == user_id,
            User.organization_id == org_id,
            User.is_active == True
        ).first()
        
        if not user:
            raise AuthenticationError("User not found or inactive")
        
        # Store in request state
        request.state.user_id = user.id
        request.state.organization_id = user.organization_id
        
        return user
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    except AuthenticationError as e:
        raise HTTPException(status_code=401, detail=str(e))


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Require admin privileges for the current user."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Admin privileges required"
        )
    return current_user


def check_tenant_access(
    organization_id: UUID,
    current_org: Organization = Depends(get_authenticated_organization)
) -> None:
    """Verify the authenticated organization has access to the requested resource."""
    if current_org.id != organization_id:
        logger.warning(
            f"Tenant access violation: Org {current_org.id} attempted to access org {organization_id}"
        )
        raise HTTPException(
            status_code=403,
            detail="Access denied to this organization's resources"
        )


class SessionManager:
    """Manage user sessions with security features."""
    
    def __init__(self):
        self.failed_attempts: Dict[str, list] = {}
        self.locked_accounts: Dict[str, datetime] = {}
    
    def record_failed_attempt(self, identifier: str) -> None:
        """Record a failed login attempt."""
        current_time = datetime.utcnow()
        
        # Clean old attempts (older than 1 hour)
        if identifier in self.failed_attempts:
            self.failed_attempts[identifier] = [
                attempt for attempt in self.failed_attempts[identifier]
                if current_time - attempt < timedelta(hours=1)
            ]
        else:
            self.failed_attempts[identifier] = []
        
        self.failed_attempts[identifier].append(current_time)
        
        # Check if account should be locked
        if len(self.failed_attempts[identifier]) >= MAX_LOGIN_ATTEMPTS:
            self.locked_accounts[identifier] = current_time
            logger.warning(f"Account locked due to failed attempts: {identifier}")
    
    def is_locked(self, identifier: str) -> bool:
        """Check if an account is locked."""
        if identifier not in self.locked_accounts:
            return False
        
        lock_time = self.locked_accounts[identifier]
        current_time = datetime.utcnow()
        
        # Check if lockout period has expired
        if current_time - lock_time > timedelta(minutes=LOCKOUT_DURATION_MINUTES):
            del self.locked_accounts[identifier]
            if identifier in self.failed_attempts:
                del self.failed_attempts[identifier]
            return False
        
        return True
    
    def clear_failed_attempts(self, identifier: str) -> None:
        """Clear failed attempts after successful login."""
        if identifier in self.failed_attempts:
            del self.failed_attempts[identifier]
        if identifier in self.locked_accounts:
            del self.locked_accounts[identifier]
    
    def get_lockout_time_remaining(self, identifier: str) -> Optional[int]:
        """Get remaining lockout time in seconds."""
        if identifier not in self.locked_accounts:
            return None
        
        lock_time = self.locked_accounts[identifier]
        current_time = datetime.utcnow()
        elapsed = current_time - lock_time
        remaining = timedelta(minutes=LOCKOUT_DURATION_MINUTES) - elapsed
        
        return max(0, int(remaining.total_seconds()))


# Global session manager instance
session_manager = SessionManager()


def authenticate_user_with_lockout(
    db: Session,
    organization: Organization,
    email: str,
    password: str
) -> Tuple[Optional[User], Optional[str]]:
    """
    Authenticate user with account lockout protection.
    
    Returns:
        Tuple of (user, error_message)
    """
    identifier = f"{organization.id}:{email}"
    
    # Check if account is locked
    if session_manager.is_locked(identifier):
        remaining = session_manager.get_lockout_time_remaining(identifier)
        return None, f"Account locked. Try again in {remaining // 60} minutes"
    
    # Find user
    user = db.query(User).filter(
        User.organization_id == organization.id,
        User.email == email,
        User.is_active == True
    ).first()
    
    if not user:
        session_manager.record_failed_attempt(identifier)
        return None, "Invalid email or password"
    
    # Verify password
    if not verify_password(password, user.password_hash):
        session_manager.record_failed_attempt(identifier)
        attempts_left = MAX_LOGIN_ATTEMPTS - len(
            session_manager.failed_attempts.get(identifier, [])
        )
        return None, f"Invalid email or password. {attempts_left} attempts remaining"
    
    # Clear failed attempts on successful login
    session_manager.clear_failed_attempts(identifier)
    
    # Update last login
    user.last_login_at = datetime.utcnow()
    db.commit()
    
    return user, None


def create_user_token(user: User, organization: Organization) -> str:
    """Create JWT token for authenticated user."""
    token_data = {
        "user_id": str(user.id),
        "organization_id": str(organization.id),
        "email": user.email,
        "is_admin": user.is_admin
    }
    
    # Token expires in 24 hours
    access_token = create_access_token(
        data=token_data,
        expires_delta=timedelta(hours=24)
    )
    
    return access_token


def create_api_credentials() -> Tuple[str, str, str]:
    """
    Generate new API key and secret.
    
    Returns:
        Tuple of (api_key, api_secret, api_secret_hash)
    """
    # Generate cryptographically secure API key (64 chars)
    api_key = secrets.token_urlsafe(48)[:64]
    
    # Generate API secret (128 chars)
    api_secret = secrets.token_urlsafe(96)[:128]
    
    # Hash the secret for storage
    api_secret_hash = hash_password(api_secret)
    
    return api_key, api_secret, api_secret_hash


# Admin Authentication Functions

def get_current_admin_user(
    request: Request,
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(None)
) -> AdminUser:
    """Get current authenticated admin user from JWT token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required for admin access")
    
    token = authorization.replace("Bearer ", "")
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        admin_user_id = payload.get("admin_user_id")
        token_type = payload.get("token_type")
        
        if not admin_user_id or token_type != "admin":
            raise AuthenticationError("Invalid admin token payload")
        
        admin_user = db.query(AdminUser).filter(
            AdminUser.id == admin_user_id,
            AdminUser.is_active == True
        ).first()
        
        if not admin_user:
            raise AuthenticationError("Admin user not found or inactive")
        
        # Store in request state
        request.state.admin_user_id = admin_user.id
        
        return admin_user
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Admin token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid admin token")
    except AuthenticationError as e:
        raise HTTPException(status_code=401, detail=str(e))


def require_super_admin(current_admin: AdminUser = Depends(get_current_admin_user)) -> AdminUser:
    """Require super admin privileges for the current admin user."""
    if not current_admin.is_super_admin:
        raise HTTPException(
            status_code=403,
            detail="Super admin privileges required"
        )
    return current_admin


def authenticate_admin_user(
    db: Session,
    username: str,
    password: str
) -> Tuple[Optional[AdminUser], Optional[str]]:
    """
    Authenticate admin user with account lockout protection.
    
    Returns:
        Tuple of (admin_user, error_message)
    """
    identifier = f"admin:{username}"
    
    # Check if account is locked
    if session_manager.is_locked(identifier):
        remaining = session_manager.get_lockout_time_remaining(identifier)
        return None, f"Admin account locked. Try again in {remaining // 60} minutes"
    
    # Find admin user
    admin_user = db.query(AdminUser).filter(
        AdminUser.username == username,
        AdminUser.is_active == True
    ).first()
    
    if not admin_user:
        session_manager.record_failed_attempt(identifier)
        return None, "Invalid username or password"
    
    # Verify password
    if not verify_password(password, admin_user.password_hash):
        session_manager.record_failed_attempt(identifier)
        attempts_left = MAX_LOGIN_ATTEMPTS - len(
            session_manager.failed_attempts.get(identifier, [])
        )
        return None, f"Invalid username or password. {attempts_left} attempts remaining"
    
    # Clear failed attempts on successful login
    session_manager.clear_failed_attempts(identifier)
    
    # Update last login
    admin_user.last_login_at = datetime.utcnow()
    db.commit()
    
    return admin_user, None


def create_admin_token(admin_user: AdminUser) -> str:
    """Create JWT token for authenticated admin user."""
    token_data = {
        "admin_user_id": str(admin_user.id),
        "username": admin_user.username,
        "email": admin_user.email,
        "is_super_admin": admin_user.is_super_admin,
        "token_type": "admin"
    }
    
    # Admin token expires in 8 hours (shorter than org tokens for security)
    access_token = create_access_token(
        data=token_data,
        expires_delta=timedelta(hours=8)
    )
    
    return access_token