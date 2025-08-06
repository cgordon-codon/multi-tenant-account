"""
Security middleware and utilities for the multi-tenant SaaS application.

This module provides:
- Security headers middleware
- Rate limiting implementation
- CSRF protection
- Request validation utilities
- Audit logging
"""

import time
import hmac
import hashlib
import secrets
from typing import Dict, Optional, Callable, Any
from datetime import datetime, timedelta
from collections import defaultdict
import logging

from fastapi import Request, HTTPException, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response as StarletteResponse
import jwt
from pydantic import ValidationError

from .core import settings

logger = logging.getLogger(__name__)

# Security configuration
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "1; mode=block",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}

# Content Security Policy
CSP_POLICY = {
    "default-src": "'self'",
    "script-src": "'self' 'unsafe-inline' 'unsafe-eval'",  # Tighten in production
    "style-src": "'self' 'unsafe-inline'",
    "img-src": "'self' data: https:",
    "font-src": "'self'",
    "connect-src": "'self'",
    "frame-ancestors": "'none'",
    "base-uri": "'self'",
    "form-action": "'self'",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> StarletteResponse:
        response = await call_next(request)
        
        # Add security headers
        for header, value in SECURITY_HEADERS.items():
            response.headers[header] = value
        
        # Add CSP header
        csp_string = "; ".join([f"{key} {value}" for key, value in CSP_POLICY.items()])
        response.headers["Content-Security-Policy"] = csp_string
        
        # Add HSTS in production
        if settings.environment == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
        
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware to prevent abuse."""
    
    def __init__(self, app, requests_per_minute: int = 60):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.request_counts: Dict[str, list] = defaultdict(list)
        self.cleanup_interval = 300  # Clean up old entries every 5 minutes
        self.last_cleanup = time.time()
    
    def _get_client_id(self, request: Request) -> str:
        """Get client identifier from request."""
        # Use X-Forwarded-For if behind proxy, otherwise use client host
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "unknown"
        
        # For authenticated requests, use org ID + IP
        if hasattr(request.state, "organization_id"):
            return f"{request.state.organization_id}:{client_ip}"
        
        return client_ip
    
    def _cleanup_old_requests(self):
        """Remove old request timestamps."""
        current_time = time.time()
        if current_time - self.last_cleanup > self.cleanup_interval:
            cutoff_time = current_time - 60  # Keep last minute only
            for client_id in list(self.request_counts.keys()):
                self.request_counts[client_id] = [
                    ts for ts in self.request_counts[client_id] if ts > cutoff_time
                ]
                if not self.request_counts[client_id]:
                    del self.request_counts[client_id]
            self.last_cleanup = current_time
    
    async def dispatch(self, request: Request, call_next: Callable) -> StarletteResponse:
        # Skip rate limiting for health checks
        if request.url.path == "/health":
            return await call_next(request)
        
        client_id = self._get_client_id(request)
        current_time = time.time()
        
        # Cleanup old requests periodically
        self._cleanup_old_requests()
        
        # Get requests in the last minute
        minute_ago = current_time - 60
        recent_requests = [
            ts for ts in self.request_counts[client_id] if ts > minute_ago
        ]
        
        # Check rate limit
        if len(recent_requests) >= self.requests_per_minute:
            logger.warning(f"Rate limit exceeded for client: {client_id}")
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded. Please try again later.",
                headers={"Retry-After": "60"}
            )
        
        # Record this request
        self.request_counts[client_id].append(current_time)
        
        # Add rate limit headers
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(
            self.requests_per_minute - len(recent_requests) - 1
        )
        response.headers["X-RateLimit-Reset"] = str(int(minute_ago + 60))
        
        return response


class AuditLogMiddleware(BaseHTTPMiddleware):
    """Audit logging middleware for security events."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> StarletteResponse:
        start_time = time.time()
        
        # Capture request details
        audit_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "method": request.method,
            "path": request.url.path,
            "client_ip": self._get_client_ip(request),
            "user_agent": request.headers.get("User-Agent", "unknown"),
        }
        
        # Add authentication context if available
        if hasattr(request.state, "organization_id"):
            audit_entry["organization_id"] = str(request.state.organization_id)
        
        try:
            response = await call_next(request)
            
            # Log response details
            audit_entry["status_code"] = response.status_code
            audit_entry["response_time_ms"] = int((time.time() - start_time) * 1000)
            
            # Log security-relevant events
            if self._is_security_relevant(request, response):
                logger.info(f"Security audit: {audit_entry}")
            
            return response
            
        except Exception as e:
            audit_entry["error"] = str(e)
            audit_entry["status_code"] = 500
            logger.error(f"Security audit (error): {audit_entry}")
            raise
    
    def _get_client_ip(self, request: Request) -> str:
        """Get client IP address."""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
    
    def _is_security_relevant(self, request: Request, response: StarletteResponse) -> bool:
        """Determine if request is security-relevant and should be logged."""
        # Always log authentication attempts
        if request.url.path in ["/orgs/", "/admin/login", "/org/login"]:
            return True
        
        # Log failed requests
        if response.status_code >= 400:
            return True
        
        # Log organization and user management
        if any(path in request.url.path for path in ["/orgs/", "/users/"]):
            return True
        
        return False


def generate_csrf_token() -> str:
    """Generate a CSRF token."""
    return secrets.token_urlsafe(32)


def verify_csrf_token(token: str, session_token: str) -> bool:
    """Verify a CSRF token matches the session token."""
    return hmac.compare_digest(token, session_token)


class CSRFProtection:
    """CSRF protection for state-changing operations."""
    
    def __init__(self, cookie_name: str = "csrf_token", header_name: str = "X-CSRF-Token"):
        self.cookie_name = cookie_name
        self.header_name = header_name
    
    async def __call__(self, request: Request) -> Optional[str]:
        # Skip CSRF for safe methods
        if request.method in ["GET", "HEAD", "OPTIONS"]:
            return None
        
        # Get token from cookie
        cookie_token = request.cookies.get(self.cookie_name)
        if not cookie_token:
            raise HTTPException(
                status_code=403,
                detail="CSRF token missing from cookie"
            )
        
        # Get token from header or form data
        header_token = request.headers.get(self.header_name)
        if not header_token:
            # Try to get from form data for form submissions
            if request.headers.get("Content-Type", "").startswith("application/x-www-form-urlencoded"):
                form_data = await request.form()
                header_token = form_data.get("csrf_token")
        
        if not header_token:
            raise HTTPException(
                status_code=403,
                detail="CSRF token missing from request"
            )
        
        # Verify tokens match
        if not verify_csrf_token(header_token, cookie_token):
            raise HTTPException(
                status_code=403,
                detail="CSRF token verification failed"
            )
        
        return cookie_token


def sanitize_log_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize sensitive data before logging."""
    sensitive_fields = {
        "password", "api_secret", "secret", "token", "api_key",
        "authorization", "cookie", "session"
    }
    
    sanitized = {}
    for key, value in data.items():
        if any(sensitive in key.lower() for sensitive in sensitive_fields):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = sanitize_log_data(value)
        elif isinstance(value, str) and len(value) > 100:
            sanitized[key] = value[:50] + "...[truncated]"
        else:
            sanitized[key] = value
    
    return sanitized


class JWTBearer(HTTPBearer):
    """JWT token verification for API authentication."""
    
    def __init__(self, auto_error: bool = True):
        super().__init__(auto_error=auto_error)
    
    async def __call__(self, request: Request) -> Optional[str]:
        credentials: HTTPAuthorizationCredentials = await super().__call__(request)
        if credentials:
            if not credentials.scheme == "Bearer":
                raise HTTPException(
                    status_code=403,
                    detail="Invalid authentication scheme"
                )
            
            token = credentials.credentials
            payload = self.verify_jwt(token)
            if not payload:
                raise HTTPException(
                    status_code=403,
                    detail="Invalid or expired token"
                )
            
            # Store organization ID in request state
            request.state.organization_id = payload.get("organization_id")
            return token
        
        return None
    
    def verify_jwt(self, token: str) -> Optional[dict]:
        """Verify JWT token and return payload."""
        try:
            payload = jwt.decode(
                token,
                settings.secret_key,
                algorithms=["HS256"]
            )
            return payload
        except jwt.ExpiredSignatureError:
            logger.warning("JWT token expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid JWT token: {e}")
            return None


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=24)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm="HS256")
    return encoded_jwt


def hash_api_key(api_key: str) -> str:
    """Hash an API key for secure storage."""
    return hashlib.sha256(api_key.encode()).hexdigest()


def constant_time_compare(a: str, b: str) -> bool:
    """Compare two strings in constant time to prevent timing attacks."""
    return hmac.compare_digest(a.encode(), b.encode())


# Input validation utilities
def validate_uuid(uuid_string: str) -> bool:
    """Validate UUID format."""
    import uuid
    try:
        uuid.UUID(uuid_string)
        return True
    except ValueError:
        return False


def validate_email(email: str) -> bool:
    """Validate email format."""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def validate_pagination(page: int, page_size: int) -> tuple[int, int]:
    """Validate and sanitize pagination parameters."""
    # Ensure positive integers
    page = max(1, int(page))
    page_size = max(1, min(100, int(page_size)))  # Max 100 items per page
    
    return page, page_size