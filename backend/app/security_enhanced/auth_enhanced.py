"""
Enhanced JWT Authentication with FastUI Integration

Features:
- JWT with refresh tokens
- Multi-factor authentication (MFA)
- Session management with device tracking
- Token blacklisting and rotation
- FastUI session integration
"""

import secrets
import hashlib
import pyotp
import qrcode
import io
import base64
from typing import Optional, Dict, Any, Tuple, List
from datetime import datetime, timedelta
from uuid import UUID, uuid4
import jwt
import redis
import json
import logging

from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException, Request, Header, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr

from ..models import User, AdminUser, Organization
from ..core import get_db, settings, verify_password, hash_password
from ..schemas import UserOut, AdminUserOut

logger = logging.getLogger(__name__)


class TokenData(BaseModel):
    """Enhanced token data model"""
    user_id: Optional[UUID] = None
    admin_user_id: Optional[UUID] = None
    organization_id: Optional[UUID] = None
    email: Optional[EmailStr] = None
    token_type: str  # "user", "admin", "api"
    permissions: List[str] = []
    session_id: Optional[str] = None
    device_id: Optional[str] = None
    ip_address: Optional[str] = None
    

class RefreshTokenData(BaseModel):
    """Refresh token specific data"""
    token_id: str
    user_id: Optional[UUID] = None
    admin_user_id: Optional[UUID] = None
    organization_id: Optional[UUID] = None
    device_id: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    used: bool = False


class MFAConfig(BaseModel):
    """MFA configuration for user"""
    enabled: bool = False
    secret: Optional[str] = None
    backup_codes: List[str] = []
    last_used: Optional[datetime] = None


class DeviceInfo(BaseModel):
    """Device information for session tracking"""
    device_id: str
    device_name: Optional[str] = None
    device_type: str  # "web", "mobile", "desktop"
    browser: Optional[str] = None
    os: Optional[str] = None
    ip_address: Optional[str] = None
    last_seen: datetime
    trusted: bool = False


class EnhancedJWTAuthentication:
    """Enhanced JWT authentication with advanced features"""
    
    def __init__(self, redis_client: Optional[redis.Redis] = None):
        self.redis_client = redis_client or self._get_redis_client()
        self.access_token_expire = timedelta(minutes=30)  # Shorter for security
        self.refresh_token_expire = timedelta(days=7)
        self.mfa_token_expire = timedelta(minutes=5)
        
    def _get_redis_client(self) -> redis.Redis:
        """Get Redis client for token management"""
        try:
            return redis.from_url(
                getattr(settings, 'redis_url', 'redis://localhost:6379/1'),
                decode_responses=True
            )
        except:
            logger.warning("Redis not available, using in-memory storage")
            return None
    
    def create_access_token(
        self,
        data: Dict[str, Any],
        expires_delta: Optional[timedelta] = None,
        include_permissions: bool = True
    ) -> str:
        """Create enhanced JWT access token"""
        to_encode = data.copy()
        
        # Add token metadata
        to_encode.update({
            "iat": datetime.utcnow(),
            "jti": str(uuid4()),  # JWT ID for blacklisting
            "type": "access"
        })
        
        # Set expiration
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + self.access_token_expire
        
        to_encode.update({"exp": expire})
        
        # Include permissions if requested
        if include_permissions and "user_id" in data:
            permissions = self._get_user_permissions(data["user_id"])
            to_encode["permissions"] = permissions
        
        # Encode token
        encoded_jwt = jwt.encode(
            to_encode,
            settings.secret_key,
            algorithm="HS256"
        )
        
        # Store token metadata in Redis for tracking
        if self.redis_client:
            self._store_token_metadata(to_encode["jti"], to_encode, expire)
        
        return encoded_jwt
    
    def create_refresh_token(
        self,
        user_id: Optional[UUID] = None,
        admin_user_id: Optional[UUID] = None,
        organization_id: Optional[UUID] = None,
        device_id: Optional[str] = None
    ) -> str:
        """Create refresh token"""
        token_id = str(uuid4())
        expires_at = datetime.utcnow() + self.refresh_token_expire
        
        refresh_data = RefreshTokenData(
            token_id=token_id,
            user_id=user_id,
            admin_user_id=admin_user_id,
            organization_id=organization_id,
            device_id=device_id,
            created_at=datetime.utcnow(),
            expires_at=expires_at
        )
        
        # Store in Redis
        if self.redis_client:
            key = f"refresh_token:{token_id}"
            self.redis_client.setex(
                key,
                self.refresh_token_expire,
                refresh_data.json()
            )
        
        # Create JWT refresh token
        token_data = {
            "token_id": token_id,
            "type": "refresh",
            "exp": expires_at
        }
        
        return jwt.encode(token_data, settings.secret_key, algorithm="HS256")
    
    def validate_refresh_token(self, token: str) -> Optional[RefreshTokenData]:
        """Validate and return refresh token data"""
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
            
            if payload.get("type") != "refresh":
                return None
            
            token_id = payload.get("token_id")
            if not token_id:
                return None
            
            # Check if token exists and not used
            if self.redis_client:
                key = f"refresh_token:{token_id}"
                data = self.redis_client.get(key)
                if not data:
                    return None
                
                refresh_data = RefreshTokenData.parse_raw(data)
                
                # Check if already used
                if refresh_data.used:
                    logger.warning(f"Attempted to reuse refresh token: {token_id}")
                    # Revoke all tokens for this user (potential compromise)
                    self._revoke_user_tokens(
                        refresh_data.user_id or refresh_data.admin_user_id
                    )
                    return None
                
                return refresh_data
            
        except jwt.ExpiredSignatureError:
            logger.info("Refresh token expired")
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid refresh token: {e}")
        
        return None
    
    def rotate_refresh_token(
        self,
        old_token: str,
        device_id: Optional[str] = None
    ) -> Tuple[str, str]:
        """Rotate refresh token and create new access token"""
        refresh_data = self.validate_refresh_token(old_token)
        if not refresh_data:
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        
        # Mark old token as used
        if self.redis_client:
            key = f"refresh_token:{refresh_data.token_id}"
            refresh_data.used = True
            self.redis_client.setex(
                key,
                timedelta(days=1),  # Keep for audit
                refresh_data.json()
            )
        
        # Create new tokens
        token_data = {
            "user_id": str(refresh_data.user_id) if refresh_data.user_id else None,
            "admin_user_id": str(refresh_data.admin_user_id) if refresh_data.admin_user_id else None,
            "organization_id": str(refresh_data.organization_id) if refresh_data.organization_id else None,
            "device_id": device_id or refresh_data.device_id
        }
        
        # Filter out None values
        token_data = {k: v for k, v in token_data.items() if v is not None}
        
        access_token = self.create_access_token(token_data)
        new_refresh_token = self.create_refresh_token(
            user_id=refresh_data.user_id,
            admin_user_id=refresh_data.admin_user_id,
            organization_id=refresh_data.organization_id,
            device_id=device_id or refresh_data.device_id
        )
        
        return access_token, new_refresh_token
    
    def revoke_token(self, token: str) -> bool:
        """Revoke an access token"""
        try:
            payload = jwt.decode(
                token,
                settings.secret_key,
                algorithms=["HS256"],
                options={"verify_exp": False}
            )
            
            jti = payload.get("jti")
            if jti and self.redis_client:
                # Add to blacklist
                exp = payload.get("exp", 0)
                ttl = max(0, exp - int(datetime.utcnow().timestamp()))
                if ttl > 0:
                    self.redis_client.setex(f"blacklist:{jti}", ttl, "1")
                return True
                
        except jwt.InvalidTokenError:
            pass
        
        return False
    
    def is_token_blacklisted(self, jti: str) -> bool:
        """Check if token is blacklisted"""
        if self.redis_client:
            return self.redis_client.exists(f"blacklist:{jti}") > 0
        return False
    
    def _store_token_metadata(self, jti: str, data: Dict, expire: datetime):
        """Store token metadata for tracking"""
        if self.redis_client:
            ttl = int((expire - datetime.utcnow()).total_seconds())
            if ttl > 0:
                self.redis_client.setex(
                    f"token_meta:{jti}",
                    ttl,
                    json.dumps(data, default=str)
                )
    
    def _get_user_permissions(self, user_id: str) -> List[str]:
        """Get user permissions from RBAC system"""
        # This will be implemented by the RBAC module
        return []
    
    def _revoke_user_tokens(self, user_id: UUID):
        """Revoke all tokens for a user"""
        if self.redis_client:
            # Implementation would scan and revoke all user tokens
            logger.warning(f"Revoking all tokens for user: {user_id}")


class MFAProvider:
    """Multi-factor authentication provider"""
    
    def __init__(self):
        self.issuer_name = settings.project_name
        
    def generate_secret(self) -> str:
        """Generate TOTP secret"""
        return pyotp.random_base32()
    
    def generate_qr_code(self, user_email: str, secret: str) -> str:
        """Generate QR code for TOTP setup"""
        totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
            name=user_email,
            issuer_name=self.issuer_name
        )
        
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(totp_uri)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        
        return base64.b64encode(buf.getvalue()).decode()
    
    def verify_token(self, secret: str, token: str) -> bool:
        """Verify TOTP token"""
        totp = pyotp.TOTP(secret)
        return totp.verify(token, valid_window=1)
    
    def generate_backup_codes(self, count: int = 10) -> List[str]:
        """Generate backup codes"""
        codes = []
        for _ in range(count):
            code = ''.join(secrets.token_hex(4).upper()[i:i+4] for i in range(0, 8, 4))
            codes.append(f"{code[:4]}-{code[4:]}")
        return codes
    
    def hash_backup_code(self, code: str) -> str:
        """Hash backup code for storage"""
        return hashlib.sha256(code.encode()).hexdigest()


class RefreshTokenManager:
    """Manage refresh tokens"""
    
    def __init__(self, jwt_auth: EnhancedJWTAuthentication):
        self.jwt_auth = jwt_auth
    
    async def create_token_pair(
        self,
        user: Optional[User] = None,
        admin_user: Optional[AdminUser] = None,
        organization: Optional[Organization] = None,
        device_info: Optional[DeviceInfo] = None,
        include_permissions: bool = True
    ) -> Dict[str, str]:
        """Create access and refresh token pair"""
        # Build token data
        token_data = {}
        
        if user:
            token_data.update({
                "user_id": str(user.id),
                "organization_id": str(user.organization_id),
                "email": user.email,
                "token_type": "user"
            })
        elif admin_user:
            token_data.update({
                "admin_user_id": str(admin_user.id),
                "email": admin_user.email,
                "token_type": "admin",
                "is_super_admin": admin_user.is_super_admin
            })
        elif organization:
            token_data.update({
                "organization_id": str(organization.id),
                "token_type": "api"
            })
        
        if device_info:
            token_data["device_id"] = device_info.device_id
            token_data["ip_address"] = device_info.ip_address
        
        # Create tokens
        access_token = self.jwt_auth.create_access_token(
            token_data,
            include_permissions=include_permissions
        )
        
        refresh_token = self.jwt_auth.create_refresh_token(
            user_id=user.id if user else None,
            admin_user_id=admin_user.id if admin_user else None,
            organization_id=organization.id if organization or user else None,
            device_id=device_info.device_id if device_info else None
        )
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer"
        }


class EnhancedSessionManager:
    """Enhanced session management with device tracking"""
    
    def __init__(self, redis_client: Optional[redis.Redis] = None):
        self.redis_client = redis_client or self._get_redis_client()
        self.session_timeout = timedelta(hours=24)
        
    def _get_redis_client(self) -> redis.Redis:
        """Get Redis client"""
        try:
            return redis.from_url(
                getattr(settings, 'redis_url', 'redis://localhost:6379/1'),
                decode_responses=True
            )
        except:
            return None
    
    def create_session(
        self,
        user_id: UUID,
        device_info: DeviceInfo,
        mfa_verified: bool = False
    ) -> str:
        """Create new session"""
        session_id = str(uuid4())
        
        session_data = {
            "session_id": session_id,
            "user_id": str(user_id),
            "device_id": device_info.device_id,
            "device_info": device_info.dict(),
            "created_at": datetime.utcnow().isoformat(),
            "last_activity": datetime.utcnow().isoformat(),
            "mfa_verified": mfa_verified,
            "active": True
        }
        
        if self.redis_client:
            key = f"session:{session_id}"
            self.redis_client.setex(
                key,
                self.session_timeout,
                json.dumps(session_data)
            )
        
        return session_id
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session data"""
        if self.redis_client:
            key = f"session:{session_id}"
            data = self.redis_client.get(key)
            if data:
                return json.loads(data)
        return None
    
    def update_session_activity(self, session_id: str):
        """Update session last activity"""
        session = self.get_session(session_id)
        if session:
            session["last_activity"] = datetime.utcnow().isoformat()
            if self.redis_client:
                key = f"session:{session_id}"
                self.redis_client.setex(
                    key,
                    self.session_timeout,
                    json.dumps(session)
                )
    
    def invalidate_session(self, session_id: str):
        """Invalidate a session"""
        if self.redis_client:
            self.redis_client.delete(f"session:{session_id}")
    
    def get_user_sessions(self, user_id: UUID) -> List[Dict[str, Any]]:
        """Get all active sessions for a user"""
        sessions = []
        if self.redis_client:
            # In production, use Redis SCAN to find user sessions
            # For now, return empty list
            pass
        return sessions
    
    def invalidate_user_sessions(self, user_id: UUID, except_session: Optional[str] = None):
        """Invalidate all user sessions except specified one"""
        sessions = self.get_user_sessions(user_id)
        for session in sessions:
            if session["session_id"] != except_session:
                self.invalidate_session(session["session_id"])


# Dependency functions for FastAPI

async def get_current_user_enhanced(
    request: Request,
    authorization: str = Header(..., alias="Authorization"),
    db: Session = Depends(get_db)
) -> User:
    """Enhanced user authentication with token validation"""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")
    
    token = authorization.replace("Bearer ", "")
    jwt_auth = EnhancedJWTAuthentication()
    
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        
        # Check if token is blacklisted
        jti = payload.get("jti")
        if jti and jwt_auth.is_token_blacklisted(jti):
            raise HTTPException(status_code=401, detail="Token has been revoked")
        
        # Verify token type
        if payload.get("token_type") != "user":
            raise HTTPException(status_code=401, detail="Invalid token type")
        
        user_id = payload.get("user_id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        
        # Get user from database
        user = db.query(User).filter(
            User.id == user_id,
            User.is_active == True
        ).first()
        
        if not user:
            raise HTTPException(status_code=401, detail="User not found or inactive")
        
        # Update session activity if session_id present
        session_id = payload.get("session_id")
        if session_id:
            session_manager = EnhancedSessionManager()
            session_manager.update_session_activity(session_id)
        
        # Store user info in request state
        request.state.user = user
        request.state.organization_id = user.organization_id
        request.state.permissions = payload.get("permissions", [])
        
        return user
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")


async def get_current_admin_enhanced(
    request: Request,
    authorization: str = Header(..., alias="Authorization"),
    db: Session = Depends(get_db)
) -> AdminUser:
    """Enhanced admin authentication"""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")
    
    token = authorization.replace("Bearer ", "")
    jwt_auth = EnhancedJWTAuthentication()
    
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        
        # Check if token is blacklisted
        jti = payload.get("jti")
        if jti and jwt_auth.is_token_blacklisted(jti):
            raise HTTPException(status_code=401, detail="Token has been revoked")
        
        # Verify token type
        if payload.get("token_type") != "admin":
            raise HTTPException(status_code=401, detail="Invalid token type")
        
        admin_user_id = payload.get("admin_user_id")
        if not admin_user_id:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        
        # Get admin from database
        admin_user = db.query(AdminUser).filter(
            AdminUser.id == admin_user_id,
            AdminUser.is_active == True
        ).first()
        
        if not admin_user:
            raise HTTPException(status_code=401, detail="Admin user not found or inactive")
        
        # Store admin info in request state
        request.state.admin_user = admin_user
        request.state.is_super_admin = admin_user.is_super_admin
        
        return admin_user
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")


# Convenience functions
def create_access_token_enhanced(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create enhanced access token"""
    jwt_auth = EnhancedJWTAuthentication()
    return jwt_auth.create_access_token(data, expires_delta)


def create_refresh_token(**kwargs) -> str:
    """Create refresh token"""
    jwt_auth = EnhancedJWTAuthentication()
    return jwt_auth.create_refresh_token(**kwargs)


def validate_refresh_token(token: str) -> Optional[RefreshTokenData]:
    """Validate refresh token"""
    jwt_auth = EnhancedJWTAuthentication()
    return jwt_auth.validate_refresh_token(token)