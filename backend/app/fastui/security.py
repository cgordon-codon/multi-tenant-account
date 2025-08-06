"""
Security utilities and middleware for FastUI frontend.

This module provides CSRF protection, input validation, and other
security measures for the FastUI interface.
"""

import secrets
import hashlib
import hmac
from typing import Optional, Dict, Any, List
from fastapi import Request, Response, HTTPException, Header
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from datetime import datetime, timedelta
import logging
import re

from ..security import SecuritySettings
from .config import ui_settings

logger = logging.getLogger(__name__)


class CSRFProtection:
    """CSRF protection for UI forms."""
    
    def __init__(self, secret_key: str):
        self.secret_key = secret_key.encode()
    
    def generate_token(self, session_id: str) -> str:
        """Generate CSRF token for session."""
        timestamp = str(int(datetime.utcnow().timestamp()))
        message = f"{session_id}:{timestamp}"
        signature = hmac.new(
            self.secret_key,
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        return f"{timestamp}:{signature}"
    
    def validate_token(self, token: str, session_id: str, max_age: int = 3600) -> bool:
        """Validate CSRF token."""
        try:
            timestamp_str, signature = token.split(":", 1)
            timestamp = int(timestamp_str)
            
            # Check token age
            if datetime.utcnow().timestamp() - timestamp > max_age:
                return False
            
            # Verify signature
            message = f"{session_id}:{timestamp_str}"
            expected_signature = hmac.new(
                self.secret_key,
                message.encode(),
                hashlib.sha256
            ).hexdigest()
            
            return hmac.compare_digest(signature, expected_signature)
        except (ValueError, TypeError):
            return False


class InputValidator:
    """Input validation and sanitization for UI."""
    
    # Common regex patterns
    EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    USERNAME_PATTERN = re.compile(r'^[a-zA-Z0-9_-]{3,30}$')
    SAFE_STRING_PATTERN = re.compile(r'^[a-zA-Z0-9\s\-_.@]{1,255}$')
    
    @classmethod
    def validate_email(cls, email: str) -> bool:
        """Validate email format."""
        return bool(cls.EMAIL_PATTERN.match(email))
    
    @classmethod
    def validate_username(cls, username: str) -> bool:
        """Validate username format."""
        return bool(cls.USERNAME_PATTERN.match(username))
    
    @classmethod
    def validate_safe_string(cls, value: str) -> bool:
        """Validate safe string (no special characters that could be dangerous)."""
        return bool(cls.SAFE_STRING_PATTERN.match(value))
    
    @classmethod
    def sanitize_string(cls, value: str, max_length: int = 255) -> str:
        """Sanitize string input."""
        if not isinstance(value, str):
            value = str(value)
        
        # Remove null bytes and control characters
        value = ''.join(char for char in value if ord(char) >= 32 or char in ['\n', '\r', '\t'])
        
        # Trim whitespace and limit length
        value = value.strip()[:max_length]
        
        return value
    
    @classmethod
    def validate_pagination(cls, page: int, page_size: int, max_page_size: int = 100) -> tuple[int, int]:
        """Validate and normalize pagination parameters."""
        page = max(1, int(page)) if page else 1
        page_size = max(1, min(int(page_size), max_page_size)) if page_size else 20
        return page, page_size


class RateLimiter:
    """Simple in-memory rate limiter for UI endpoints."""
    
    def __init__(self):
        self.requests: Dict[str, List[datetime]] = {}
    
    def is_allowed(self, identifier: str, max_requests: int = 60, window_seconds: int = 60) -> bool:
        """Check if request is allowed under rate limit."""
        now = datetime.utcnow()
        window_start = now - timedelta(seconds=window_seconds)
        
        # Clean old requests
        if identifier in self.requests:
            self.requests[identifier] = [
                req_time for req_time in self.requests[identifier]
                if req_time > window_start
            ]
        else:
            self.requests[identifier] = []
        
        # Check rate limit
        if len(self.requests[identifier]) >= max_requests:
            return False
        
        # Record request
        self.requests[identifier].append(now)
        return True


class SecurityHeaders:
    """Security headers for UI responses."""
    
    @staticmethod
    def get_security_headers() -> Dict[str, str]:
        """Get standard security headers."""
        return {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            "Content-Security-Policy": (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: https:; "
                "font-src 'self' data:; "
                "connect-src 'self' ws: wss:; "
                "frame-ancestors 'none';"
            ),
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()"
        }


class UISecurityMiddleware:
    """Security middleware for FastUI application."""
    
    def __init__(self, app):
        self.app = app
        self.csrf_protection = CSRFProtection(str(ui_settings.app_name))
        self.rate_limiter = RateLimiter()
        self.validator = InputValidator()
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            request = Request(scope, receive)
            
            # Rate limiting
            client_ip = request.client.host if request.client else "unknown"
            if not self.rate_limiter.is_allowed(client_ip, max_requests=120, window_seconds=60):
                response = JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests"}
                )
                await response(scope, receive, send)
                return
            
            # CSRF protection for state-changing requests
            if request.method in ["POST", "PUT", "DELETE", "PATCH"]:
                if request.url.path.startswith("/api/"):
                    await self._check_csrf_token(request, scope, receive, send)
        
        # Continue to app
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = dict(message.get("headers", []))
                
                # Add security headers
                security_headers = SecurityHeaders.get_security_headers()
                for key, value in security_headers.items():
                    headers[key.encode()] = value.encode()
                
                message["headers"] = list(headers.items())
            
            await send(message)
        
        await self.app(scope, receive, send_wrapper)
    
    async def _check_csrf_token(self, request: Request, scope, receive, send):
        """Check CSRF token for state-changing requests."""
        if not ui_settings.enable_csrf_protection:
            return
        
        # Skip CSRF for login endpoints
        if request.url.path in ["/api/auth/login", "/api/auth/admin/login"]:
            return
        
        session_id = request.cookies.get("fastui_session")
        csrf_token = request.headers.get("X-CSRF-Token")
        
        if not session_id or not csrf_token:
            response = JSONResponse(
                status_code=403,
                content={"detail": "CSRF token required"}
            )
            await response(scope, receive, send)
            return
        
        if not self.csrf_protection.validate_token(csrf_token, session_id):
            response = JSONResponse(
                status_code=403,
                content={"detail": "Invalid CSRF token"}
            )
            await response(scope, receive, send)
            return


# Utility functions for security validation

async def validate_csrf_token(
    request: Request,
    csrf_token: Optional[str] = Header(None, alias="X-CSRF-Token"),
    session_id: Optional[str] = None
) -> bool:
    """Dependency to validate CSRF token."""
    if not ui_settings.enable_csrf_protection:
        return True
    
    if not session_id:
        session_id = request.cookies.get("fastui_session")
    
    if not session_id or not csrf_token:
        raise HTTPException(status_code=403, detail="CSRF token required")
    
    csrf_protection = CSRFProtection(str(ui_settings.app_name))
    if not csrf_protection.validate_token(csrf_token, session_id):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")
    
    return True


def validate_input_length(value: str, field_name: str, max_length: int = 255) -> str:
    """Validate input length."""
    if len(value) > max_length:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} exceeds maximum length of {max_length} characters"
        )
    return value


def validate_pagination_params(page: Optional[int] = None, page_size: Optional[int] = None) -> tuple[int, int]:
    """Validate pagination parameters."""
    return InputValidator.validate_pagination(
        page or 1,
        page_size or ui_settings.default_page_size,
        ui_settings.max_page_size
    )


# Content Security Policy helper
def get_csp_nonce() -> str:
    """Generate CSP nonce for inline scripts/styles."""
    return secrets.token_urlsafe(16)


# File upload security
class FileUploadValidator:
    """Validate file uploads for security."""
    
    ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.pdf', '.txt', '.csv', '.xlsx'}
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    
    @classmethod
    def validate_file(cls, filename: str, content: bytes) -> tuple[bool, Optional[str]]:
        """Validate uploaded file."""
        # Check file extension
        if not any(filename.lower().endswith(ext) for ext in cls.ALLOWED_EXTENSIONS):
            return False, "File type not allowed"
        
        # Check file size
        if len(content) > cls.MAX_FILE_SIZE:
            return False, f"File size exceeds {cls.MAX_FILE_SIZE // 1024 // 1024}MB limit"
        
        # Basic content validation (check for null bytes)
        if b'\x00' in content:
            return False, "Invalid file content"
        
        return True, None


# Session security
class SessionSecurity:
    """Session security utilities."""
    
    @staticmethod
    def is_session_hijacked(request: Request, session_data: Dict[str, Any]) -> bool:
        """Check for potential session hijacking."""
        # Compare user agent (basic check)
        stored_user_agent = session_data.get("user_agent")
        current_user_agent = request.headers.get("user-agent")
        
        if stored_user_agent and current_user_agent:
            if stored_user_agent != current_user_agent:
                logger.warning(f"User agent mismatch for session {session_data.get('id')}")
                return True
        
        # Compare IP address (optional, can be problematic with proxies)
        stored_ip = session_data.get("ip_address")
        current_ip = request.client.host if request.client else None
        
        if stored_ip and current_ip and stored_ip != current_ip:
            logger.info(f"IP address change for session {session_data.get('id')}: {stored_ip} -> {current_ip}")
            # Don't return True here as IP changes are common with mobile users
        
        return False
    
    @staticmethod
    def update_session_security_info(request: Request, session_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update session with security information."""
        session_data["user_agent"] = request.headers.get("user-agent")
        session_data["ip_address"] = request.client.host if request.client else None
        session_data["last_activity"] = datetime.utcnow()
        return session_data