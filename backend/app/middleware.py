"""
Security middleware for the multi-tenant SaaS application.

This module provides:
- Security headers middleware
- CORS configuration
- Request/response security handling
"""

import time
import logging
from typing import Callable, List, Optional, Dict, Any
from fastapi import Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add comprehensive security headers to all responses.
    
    Implements defense-in-depth security headers following OWASP recommendations.
    """
    
    def __init__(
        self,
        app: ASGIApp,
        csp_directives: Optional[Dict[str, str]] = None,
        enable_hsts: bool = True,
        hsts_max_age: int = 31536000,  # 1 year
        hsts_include_subdomains: bool = True,
        hsts_preload: bool = False,
        frame_options: str = "DENY",
        content_type_options: str = "nosniff",
        xss_protection: str = "1; mode=block",
        referrer_policy: str = "strict-origin-when-cross-origin",
        permissions_policy: Optional[str] = None,
        custom_headers: Optional[Dict[str, str]] = None,
    ):
        super().__init__(app)
        self.enable_hsts = enable_hsts
        self.hsts_max_age = hsts_max_age
        self.hsts_include_subdomains = hsts_include_subdomains
        self.hsts_preload = hsts_preload
        self.frame_options = frame_options
        self.content_type_options = content_type_options
        self.xss_protection = xss_protection
        self.referrer_policy = referrer_policy
        self.permissions_policy = permissions_policy
        self.custom_headers = custom_headers or {}
        
        # Default CSP directives if none provided
        self.csp_directives = csp_directives or {
            "default-src": "'self'",
            "script-src": "'self' 'unsafe-inline' 'unsafe-eval'",  # Adjust based on your needs
            "style-src": "'self' 'unsafe-inline'",
            "img-src": "'self' data: https:",
            "font-src": "'self'",
            "connect-src": "'self'",
            "frame-ancestors": "'none'",
            "base-uri": "'self'",
            "form-action": "'self'",
            "upgrade-insecure-requests": "",
        }
    
    def _build_csp_header(self) -> str:
        """Build Content Security Policy header value."""
        csp_parts = []
        for directive, value in self.csp_directives.items():
            if value:
                csp_parts.append(f"{directive} {value}")
            else:
                csp_parts.append(directive)
        return "; ".join(csp_parts)
    
    def _build_hsts_header(self) -> str:
        """Build HTTP Strict Transport Security header value."""
        hsts_parts = [f"max-age={self.hsts_max_age}"]
        if self.hsts_include_subdomains:
            hsts_parts.append("includeSubDomains")
        if self.hsts_preload:
            hsts_parts.append("preload")
        return "; ".join(hsts_parts)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Add security headers to response."""
        start_time = time.time()
        
        # Process the request
        response = await call_next(request)
        
        # Add security headers
        
        # Content Security Policy
        response.headers["Content-Security-Policy"] = self._build_csp_header()
        
        # HTTP Strict Transport Security (only for HTTPS)
        if self.enable_hsts and request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = self._build_hsts_header()
        
        # Clickjacking Protection
        response.headers["X-Frame-Options"] = self.frame_options
        
        # MIME Type Sniffing Protection
        response.headers["X-Content-Type-Options"] = self.content_type_options
        
        # XSS Protection (for older browsers)
        response.headers["X-XSS-Protection"] = self.xss_protection
        
        # Referrer Policy
        response.headers["Referrer-Policy"] = self.referrer_policy
        
        # Permissions Policy (Feature Policy)
        if self.permissions_policy:
            response.headers["Permissions-Policy"] = self.permissions_policy
        
        # Custom headers
        for header, value in self.custom_headers.items():
            response.headers[header] = value
        
        # Add request timing header
        process_time = time.time() - start_time
        response.headers["X-Process-Time"] = str(process_time)
        
        return response


def get_cors_middleware(
    allow_origins: List[str],
    allow_credentials: bool = True,
    allow_methods: List[str] = None,
    allow_headers: List[str] = None,
    expose_headers: List[str] = None,
    max_age: int = 3600,
) -> CORSMiddleware:
    """
    Create CORS middleware with secure defaults.
    
    Args:
        allow_origins: List of allowed origins (no wildcards in production)
        allow_credentials: Whether to allow credentials
        allow_methods: Allowed HTTP methods
        allow_headers: Allowed request headers
        expose_headers: Headers exposed to the browser
        max_age: Max age for preflight cache
    
    Returns:
        Configured CORSMiddleware instance
    """
    # Default allowed methods
    if allow_methods is None:
        allow_methods = ["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"]
    
    # Default allowed headers
    if allow_headers is None:
        allow_headers = [
            "Accept",
            "Accept-Language",
            "Content-Type",
            "Authorization",
            "X-API-Key",
            "X-API-Secret",
            "X-Requested-With",
        ]
    
    # Default exposed headers
    if expose_headers is None:
        expose_headers = ["X-Process-Time", "X-Request-ID"]
    
    return CORSMiddleware(
        app=None,  # Will be set when added to app
        allow_origins=allow_origins,
        allow_credentials=allow_credentials,
        allow_methods=allow_methods,
        allow_headers=allow_headers,
        expose_headers=expose_headers,
        max_age=max_age,
    )


def get_security_headers_config(environment: str) -> Dict[str, Any]:
    """
    Get environment-specific security headers configuration.
    
    Args:
        environment: Current environment (development, staging, production)
    
    Returns:
        Dictionary with security headers configuration
    """
    # Base configuration for all environments
    config = {
        "frame_options": "DENY",
        "content_type_options": "nosniff",
        "xss_protection": "1; mode=block",
        "referrer_policy": "strict-origin-when-cross-origin",
    }
    
    # Environment-specific configurations
    if environment == "production":
        config.update({
            "enable_hsts": True,
            "hsts_max_age": 31536000,  # 1 year
            "hsts_include_subdomains": True,
            "hsts_preload": True,
            "csp_directives": {
                "default-src": "'self'",
                "script-src": "'self'",
                "style-src": "'self'",
                "img-src": "'self' data: https:",
                "font-src": "'self'",
                "connect-src": "'self'",
                "frame-ancestors": "'none'",
                "base-uri": "'self'",
                "form-action": "'self'",
                "upgrade-insecure-requests": "",
            },
            "permissions_policy": "geolocation=(), microphone=(), camera=()",
        })
    elif environment == "staging":
        config.update({
            "enable_hsts": True,
            "hsts_max_age": 86400,  # 1 day
            "hsts_include_subdomains": True,
            "hsts_preload": False,
            "csp_directives": {
                "default-src": "'self'",
                "script-src": "'self' 'unsafe-inline'",  # Allow inline scripts for staging
                "style-src": "'self' 'unsafe-inline'",
                "img-src": "'self' data: https:",
                "font-src": "'self'",
                "connect-src": "'self'",
                "frame-ancestors": "'none'",
                "base-uri": "'self'",
                "form-action": "'self'",
            },
        })
    else:  # development
        config.update({
            "enable_hsts": False,  # Usually not HTTPS in development
            "csp_directives": {
                "default-src": "'self'",
                "script-src": "'self' 'unsafe-inline' 'unsafe-eval'",  # More permissive for development
                "style-src": "'self' 'unsafe-inline'",
                "img-src": "'self' data: https:",
                "font-src": "'self'",
                "connect-src": "'self' ws: wss:",  # Allow WebSocket for hot reload
                "frame-ancestors": "'none'",
                "base-uri": "'self'",
                "form-action": "'self'",
            },
        })
    
    return config


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Middleware to add unique request ID to each request."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Add request ID to request and response."""
        import uuid
        
        # Generate or get request ID
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        
        # Store in request state
        request.state.request_id = request_id
        
        # Process request
        response = await call_next(request)
        
        # Add request ID to response
        response.headers["X-Request-ID"] = request_id
        
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Simple rate limiting middleware.
    
    Note: For production use, consider using a distributed rate limiter
    with Redis or similar backing store.
    """
    
    def __init__(
        self,
        app: ASGIApp,
        calls: int = 100,
        period: int = 60,
        exclude_paths: Optional[List[str]] = None,
    ):
        super().__init__(app)
        self.calls = calls
        self.period = period
        self.exclude_paths = exclude_paths or ["/health", "/health/detailed", "/docs", "/redoc"]
        self.requests = {}  # Simple in-memory store (not suitable for production)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Apply rate limiting."""
        # Skip rate limiting for excluded paths
        if request.url.path in self.exclude_paths:
            return await call_next(request)
        
        # Get client identifier (IP address)
        client_id = request.client.host if request.client else "unknown"
        
        # Current timestamp
        now = time.time()
        
        # Clean old entries
        self.requests = {
            k: [t for t in v if now - t < self.period]
            for k, v in self.requests.items()
        }
        
        # Check rate limit
        client_requests = self.requests.get(client_id, [])
        if len(client_requests) >= self.calls:
            response = Response(
                content='{"detail": "Rate limit exceeded"}',
                status_code=429,
                headers={
                    "Retry-After": str(self.period),
                    "X-RateLimit-Limit": str(self.calls),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(now + self.period)),
                },
            )
            return response
        
        # Record request
        client_requests.append(now)
        self.requests[client_id] = client_requests
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(self.calls)
        response.headers["X-RateLimit-Remaining"] = str(self.calls - len(client_requests))
        response.headers["X-RateLimit-Reset"] = str(int(now + self.period))
        
        return response