"""
Enhanced authentication system for multi-tenant SaaS platform.

This module provides:
- JWT-based authentication with refresh tokens
- Multi-factor authentication (MFA) support
- API key management
- Session management with Redis
- OAuth2 integration capabilities
"""

import secrets
import hashlib
import hmac
import base64
import qrcode
import io
from typing import Optional, Tuple, Dict, Any, List
from datetime import datetime, timedelta
from uuid import UUID
import json
import logging

from sqlalchemy.orm import Session
from sqlalchemy import and_
from fastapi import Depends, HTTPException, Header, Request, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, OAuth2PasswordBearer
import jwt
import pyotp
from redis import Redis

from ..models import Organization, User, AdminUser
from ..core import get_db, settings, verify_password, hash_password
from .encryption import SecureTokenGenerator, encrypt_data, decrypt_data
from .validation import InputSanitizer
from .monitoring import SecurityEventLogger, SecurityEventType

logger = logging.getLogger(__name__)

# Enhanced security settings
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 30
MFA_TOKEN_VALIDITY_SECONDS = 300
API_KEY_LENGTH = 64
API_SECRET_LENGTH = 128
MAX_ACTIVE_SESSIONS = 5
SESSION_TIMEOUT_MINUTES = 480  # 8 hours

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)

# HTTP Bearer for alternative auth
bearer_scheme = HTTPBearer(auto_error=False)


class EnhancedAuthenticationError(Exception):
    """Enhanced authentication exception with detailed error codes."""
    def __init__(self, message: str, error_code: str, details: Optional[Dict] = None):
        self.message = message
        self.error_code = error_code
        self.details = details or {}
        super().__init__(self.message)


class JWTManager:
    """Enhanced JWT token management with refresh tokens and revocation."""
    
    def __init__(self, secret_key: str, redis_client: Optional[Redis] = None):
        self.secret_key = secret_key
        self.algorithm = "HS256"
        self.redis_client = redis_client
        self.token_generator = SecureTokenGenerator()
    
    def create_access_token(
        self,
        data: Dict[str, Any],
        expires_delta: Optional[timedelta] = None,
        token_type: str = "access"
    ) -> str:
        """Create JWT access token with enhanced security."""
        to_encode = data.copy()
        
        # Add token metadata
        now = datetime.utcnow()
        expire = now + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
        
        to_encode.update({
            "exp": expire,
            "iat": now,
            "nbf": now,  # Not before
            "jti": self.token_generator.generate_token_id(),  # JWT ID for revocation
            "type": token_type,
            "iss": settings.project_name,  # Issuer
            "aud": settings.project_name,  # Audience
        })
        
        # Create token
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        
        # Store token metadata in Redis for revocation support
        if self.redis_client and token_type == "access":
            self._store_token_metadata(to_encode["jti"], to_encode, expire)
        
        return encoded_jwt
    
    def create_refresh_token(self, user_id: str, org_id: str) -> str:
        """Create refresh token for token renewal."""
        data = {
            "user_id": user_id,
            "organization_id": org_id,
            "purpose": "refresh"
        }
        
        return self.create_access_token(
            data,
            expires_delta=timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
            token_type="refresh"
        )
    
    def decode_token(self, token: str, token_type: str = "access") -> Dict[str, Any]:
        """Decode and validate JWT token."""
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
                audience=settings.project_name,
                issuer=settings.project_name
            )
            
            # Verify token type
            if payload.get("type") != token_type:
                raise EnhancedAuthenticationError(
                    "Invalid token type",
                    "INVALID_TOKEN_TYPE",
                    {"expected": token_type, "received": payload.get("type")}
                )
            
            # Check if token is revoked
            if self.redis_client and self._is_token_revoked(payload.get("jti")):
                raise EnhancedAuthenticationError(
                    "Token has been revoked",
                    "TOKEN_REVOKED"
                )
            
            return payload
            
        except jwt.ExpiredSignatureError:
            raise EnhancedAuthenticationError("Token has expired", "TOKEN_EXPIRED")
        except jwt.InvalidTokenError as e:
            raise EnhancedAuthenticationError(f"Invalid token: {str(e)}", "INVALID_TOKEN")
    
    def revoke_token(self, token: str) -> bool:
        """Revoke a token by adding it to blacklist."""
        if not self.redis_client:
            return False
        
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={"verify_exp": False}  # Allow expired tokens to be revoked
            )
            
            jti = payload.get("jti")
            if jti:
                exp = payload.get("exp")
                ttl = max(0, exp - int(datetime.utcnow().timestamp())) if exp else 86400
                self.redis_client.setex(f"revoked_token:{jti}", ttl, "1")
                return True
                
        except jwt.InvalidTokenError:
            pass
        
        return False
    
    def _store_token_metadata(self, jti: str, payload: Dict, expire: datetime):
        """Store token metadata for management."""
        if self.redis_client:
            ttl = int((expire - datetime.utcnow()).total_seconds())
            self.redis_client.setex(
                f"token:{jti}",
                ttl,
                json.dumps({
                    "user_id": payload.get("user_id"),
                    "org_id": payload.get("organization_id"),
                    "created": payload.get("iat"),
                    "expires": payload.get("exp")
                })
            )
    
    def _is_token_revoked(self, jti: str) -> bool:
        """Check if token is revoked."""
        if self.redis_client and jti:
            return bool(self.redis_client.exists(f"revoked_token:{jti}"))
        return False


class MFAManager:
    """Multi-factor authentication management."""
    
    def __init__(self, redis_client: Optional[Redis] = None):
        self.redis_client = redis_client
        self.token_generator = SecureTokenGenerator()
    
    def generate_secret(self, user_id: UUID) -> str:
        """Generate TOTP secret for user."""
        return pyotp.random_base32()
    
    def generate_qr_code(self, email: str, secret: str) -> bytes:
        """Generate QR code for TOTP setup."""
        totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
            name=email,
            issuer_name=settings.project_name
        )
        
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(totp_uri)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        return buf.getvalue()
    
    def verify_totp(self, secret: str, token: str, window: int = 1) -> bool:
        """Verify TOTP token."""
        totp = pyotp.TOTP(secret)
        return totp.verify(token, valid_window=window)
    
    def generate_backup_codes(self, user_id: UUID, count: int = 10) -> List[str]:
        """Generate backup codes for MFA."""
        codes = []
        for _ in range(count):
            code = self.token_generator.generate_secure_code(8)
            codes.append(code)
            
            # Store hashed backup codes
            if self.redis_client:
                code_hash = hashlib.sha256(f"{user_id}:{code}".encode()).hexdigest()
                self.redis_client.sadd(f"mfa_backup:{user_id}", code_hash)
        
        return codes
    
    def verify_backup_code(self, user_id: UUID, code: str) -> bool:
        """Verify and consume backup code."""
        if not self.redis_client:
            return False
        
        code_hash = hashlib.sha256(f"{user_id}:{code}".encode()).hexdigest()
        # Remove returns 1 if element was removed, 0 otherwise
        return bool(self.redis_client.srem(f"mfa_backup:{user_id}", code_hash))
    
    def send_mfa_code(self, user: User, method: str = "email") -> str:
        """Generate and send MFA code via specified method."""
        code = self.token_generator.generate_secure_code(6)
        
        # Store code in Redis with expiration
        if self.redis_client:
            self.redis_client.setex(
                f"mfa_code:{user.id}",
                MFA_TOKEN_VALIDITY_SECONDS,
                code
            )
        
        # TODO: Implement actual sending via email/SMS
        logger.info(f"MFA code generated for user {user.id} via {method}")
        
        return code
    
    def verify_mfa_code(self, user_id: UUID, code: str) -> bool:
        """Verify MFA code."""
        if not self.redis_client:
            return False
        
        stored_code = self.redis_client.get(f"mfa_code:{user_id}")
        if stored_code and stored_code.decode() == code:
            self.redis_client.delete(f"mfa_code:{user_id}")
            return True
        
        return False


class APIKeyManager:
    """Enhanced API key management with rotation and scoping."""
    
    def __init__(self, db: Session, redis_client: Optional[Redis] = None):
        self.db = db
        self.redis_client = redis_client
        self.token_generator = SecureTokenGenerator()
        self.event_logger = SecurityEventLogger()
    
    def create_api_key(
        self,
        organization: Organization,
        name: str,
        scopes: List[str],
        expires_at: Optional[datetime] = None
    ) -> Tuple[str, str]:
        """Create new API key with specified scopes."""
        # Generate key and secret
        api_key = self.token_generator.generate_api_key(API_KEY_LENGTH)
        api_secret = self.token_generator.generate_api_secret(API_SECRET_LENGTH)
        
        # Hash secret for storage
        secret_hash = hash_password(api_secret)
        
        # Store API key metadata (implement in database)
        # TODO: Add APIKey model to store this information
        
        # Log event
        self.event_logger.log_event(
            SecurityEventType.API_KEY_CREATED,
            organization_id=organization.id,
            details={
                "key_name": name,
                "scopes": scopes,
                "expires_at": expires_at.isoformat() if expires_at else None
            }
        )
        
        return api_key, api_secret
    
    def rotate_api_key(self, api_key: str) -> Tuple[str, str]:
        """Rotate API key, invalidating the old one."""
        # TODO: Implement key rotation logic
        pass
    
    def validate_api_key_scopes(self, api_key: str, required_scopes: List[str]) -> bool:
        """Validate API key has required scopes."""
        # TODO: Implement scope validation
        pass


class SessionManager:
    """Enhanced session management with Redis backend."""
    
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
        self.token_generator = SecureTokenGenerator()
    
    def create_session(
        self,
        user: User,
        organization: Organization,
        request: Request,
        device_info: Optional[Dict] = None
    ) -> str:
        """Create new user session."""
        session_id = self.token_generator.generate_session_id()
        
        session_data = {
            "user_id": str(user.id),
            "organization_id": str(organization.id),
            "email": user.email,
            "created_at": datetime.utcnow().isoformat(),
            "last_activity": datetime.utcnow().isoformat(),
            "ip_address": request.client.host if request.client else None,
            "user_agent": request.headers.get("user-agent"),
            "device_info": device_info or {}
        }
        
        # Store session
        self.redis.setex(
            f"session:{session_id}",
            SESSION_TIMEOUT_MINUTES * 60,
            json.dumps(session_data)
        )
        
        # Track active sessions
        self._add_to_active_sessions(user.id, session_id)
        
        return session_id
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session data."""
        data = self.redis.get(f"session:{session_id}")
        if data:
            session = json.loads(data)
            # Update last activity
            session["last_activity"] = datetime.utcnow().isoformat()
            self.redis.setex(
                f"session:{session_id}",
                SESSION_TIMEOUT_MINUTES * 60,
                json.dumps(session)
            )
            return session
        return None
    
    def invalidate_session(self, session_id: str):
        """Invalidate a session."""
        session_data = self.get_session(session_id)
        if session_data:
            user_id = session_data.get("user_id")
            self.redis.delete(f"session:{session_id}")
            if user_id:
                self._remove_from_active_sessions(user_id, session_id)
    
    def invalidate_all_user_sessions(self, user_id: UUID):
        """Invalidate all sessions for a user."""
        sessions = self.redis.smembers(f"user_sessions:{user_id}")
        for session_id in sessions:
            self.redis.delete(f"session:{session_id.decode()}")
        self.redis.delete(f"user_sessions:{user_id}")
    
    def _add_to_active_sessions(self, user_id: UUID, session_id: str):
        """Add session to user's active sessions."""
        key = f"user_sessions:{user_id}"
        self.redis.sadd(key, session_id)
        
        # Enforce max active sessions
        sessions = self.redis.smembers(key)
        if len(sessions) > MAX_ACTIVE_SESSIONS:
            # Remove oldest sessions
            session_times = []
            for sid in sessions:
                session_data = self.get_session(sid.decode())
                if session_data:
                    session_times.append((sid, session_data.get("created_at")))
            
            # Sort by creation time and remove oldest
            session_times.sort(key=lambda x: x[1])
            for sid, _ in session_times[:-MAX_ACTIVE_SESSIONS]:
                self.invalidate_session(sid.decode())
    
    def _remove_from_active_sessions(self, user_id: str, session_id: str):
        """Remove session from user's active sessions."""
        self.redis.srem(f"user_sessions:{user_id}", session_id)


class EnhancedAuthenticator:
    """Main authentication class combining all auth methods."""
    
    def __init__(
        self,
        db: Session,
        redis_client: Optional[Redis] = None,
        event_logger: Optional[SecurityEventLogger] = None
    ):
        self.db = db
        self.jwt_manager = JWTManager(settings.secret_key, redis_client)
        self.mfa_manager = MFAManager(redis_client)
        self.session_manager = SessionManager(redis_client) if redis_client else None
        self.event_logger = event_logger or SecurityEventLogger()
        self.sanitizer = InputSanitizer()
    
    async def authenticate_user(
        self,
        email: str,
        password: str,
        organization_id: UUID,
        mfa_token: Optional[str] = None,
        request: Optional[Request] = None
    ) -> Tuple[User, str, str]:
        """
        Authenticate user with MFA support.
        
        Returns:
            Tuple of (user, access_token, refresh_token)
        """
        # Sanitize inputs
        email = self.sanitizer.sanitize_email(email)
        
        # Find user
        user = self.db.query(User).filter(
            and_(
                User.email == email,
                User.organization_id == organization_id,
                User.is_active == True
            )
        ).first()
        
        if not user:
            self.event_logger.log_event(
                SecurityEventType.LOGIN_FAILED,
                organization_id=organization_id,
                details={"reason": "user_not_found", "email": email}
            )
            raise EnhancedAuthenticationError(
                "Invalid credentials",
                "INVALID_CREDENTIALS"
            )
        
        # Verify password
        if not verify_password(password, user.password_hash):
            self.event_logger.log_event(
                SecurityEventType.LOGIN_FAILED,
                user_id=user.id,
                organization_id=organization_id,
                details={"reason": "invalid_password"}
            )
            raise EnhancedAuthenticationError(
                "Invalid credentials",
                "INVALID_CREDENTIALS"
            )
        
        # Check MFA if enabled
        if user.mfa_enabled:
            if not mfa_token:
                # Send MFA code
                self.mfa_manager.send_mfa_code(user)
                raise EnhancedAuthenticationError(
                    "MFA token required",
                    "MFA_REQUIRED",
                    {"mfa_method": user.mfa_method}
                )
            
            # Verify MFA token
            if user.mfa_method == "totp":
                if not self.mfa_manager.verify_totp(user.mfa_secret, mfa_token):
                    raise EnhancedAuthenticationError(
                        "Invalid MFA token",
                        "INVALID_MFA_TOKEN"
                    )
            else:
                if not self.mfa_manager.verify_mfa_code(user.id, mfa_token):
                    raise EnhancedAuthenticationError(
                        "Invalid MFA code",
                        "INVALID_MFA_CODE"
                    )
        
        # Create tokens
        token_data = {
            "user_id": str(user.id),
            "organization_id": str(organization_id),
            "email": user.email,
            "is_admin": user.is_admin
        }
        
        access_token = self.jwt_manager.create_access_token(token_data)
        refresh_token = self.jwt_manager.create_refresh_token(
            str(user.id),
            str(organization_id)
        )
        
        # Create session
        if self.session_manager and request:
            session_id = self.session_manager.create_session(
                user,
                user.organization,
                request
            )
            # Store session ID in token for validation
            token_data["session_id"] = session_id
        
        # Update last login
        user.last_login_at = datetime.utcnow()
        self.db.commit()
        
        # Log successful login
        self.event_logger.log_event(
            SecurityEventType.LOGIN_SUCCESS,
            user_id=user.id,
            organization_id=organization_id
        )
        
        return user, access_token, refresh_token
    
    async def refresh_access_token(self, refresh_token: str) -> str:
        """Refresh access token using refresh token."""
        try:
            payload = self.jwt_manager.decode_token(refresh_token, token_type="refresh")
            
            # Get user
            user = self.db.query(User).filter(
                and_(
                    User.id == payload.get("user_id"),
                    User.organization_id == payload.get("organization_id"),
                    User.is_active == True
                )
            ).first()
            
            if not user:
                raise EnhancedAuthenticationError(
                    "User not found",
                    "USER_NOT_FOUND"
                )
            
            # Create new access token
            token_data = {
                "user_id": str(user.id),
                "organization_id": str(user.organization_id),
                "email": user.email,
                "is_admin": user.is_admin
            }
            
            return self.jwt_manager.create_access_token(token_data)
            
        except EnhancedAuthenticationError:
            raise
        except Exception as e:
            logger.error(f"Token refresh error: {e}")
            raise EnhancedAuthenticationError(
                "Failed to refresh token",
                "REFRESH_FAILED"
            )
    
    async def logout(self, access_token: str, refresh_token: Optional[str] = None):
        """Logout user by revoking tokens and session."""
        # Revoke access token
        self.jwt_manager.revoke_token(access_token)
        
        # Revoke refresh token if provided
        if refresh_token:
            self.jwt_manager.revoke_token(refresh_token)
        
        # Get session from token and invalidate
        try:
            payload = self.jwt_manager.decode_token(access_token)
            session_id = payload.get("session_id")
            if session_id and self.session_manager:
                self.session_manager.invalidate_session(session_id)
        except:
            pass


# Dependency injection functions

async def get_current_user_enhanced(
    request: Request,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)
) -> User:
    """Enhanced user authentication with multiple auth methods."""
    # Get token from various sources
    access_token = None
    
    if token:
        access_token = token
    elif credentials:
        access_token = credentials.credentials
    else:
        # Try to get from cookie for UI
        access_token = request.cookies.get("access_token")
    
    if not access_token:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    # Validate token
    jwt_manager = JWTManager(settings.secret_key)
    
    try:
        payload = jwt_manager.decode_token(access_token)
        
        # Get user
        user = db.query(User).filter(
            and_(
                User.id == payload.get("user_id"),
                User.organization_id == payload.get("organization_id"),
                User.is_active == True
            )
        ).first()
        
        if not user:
            raise HTTPException(
                status_code=401,
                detail="User not found"
            )
        
        # Validate session if present
        session_id = payload.get("session_id")
        if session_id:
            # TODO: Validate session exists and is active
            pass
        
        # Store user info in request state
        request.state.user = user
        request.state.organization_id = user.organization_id
        
        return user
        
    except EnhancedAuthenticationError as e:
        raise HTTPException(
            status_code=401,
            detail=e.message,
            headers={"WWW-Authenticate": "Bearer"}
        )


async def require_api_key(
    request: Request,
    db: Session = Depends(get_db),
    x_api_key: Optional[str] = Header(None),
    x_api_secret: Optional[str] = Header(None)
) -> Organization:
    """Require valid API key authentication."""
    if not x_api_key or not x_api_secret:
        raise HTTPException(
            status_code=401,
            detail="API key and secret required",
            headers={"WWW-Authenticate": "ApiKey"}
        )
    
    # Find organization by API key
    org = db.query(Organization).filter(
        and_(
            Organization.api_key == x_api_key,
            Organization.is_active == True
        )
    ).first()
    
    if not org:
        raise HTTPException(
            status_code=401,
            detail="Invalid API credentials"
        )
    
    # Verify API secret
    if not verify_password(x_api_secret, org.api_secret_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid API credentials"
        )
    
    # TODO: Check API key scopes and rate limits
    
    # Store org info in request state
    request.state.organization = org
    
    return org


def require_scopes(*required_scopes: str):
    """Decorator to require specific scopes for an endpoint."""
    async def scope_checker(
        request: Request,
        current_user: User = Depends(get_current_user_enhanced)
    ):
        # TODO: Implement scope checking logic
        # For now, just check if user is admin for admin scopes
        if "admin" in required_scopes and not current_user.is_admin:
            raise HTTPException(
                status_code=403,
                detail="Insufficient privileges"
            )
        
        return current_user
    
    return scope_checker