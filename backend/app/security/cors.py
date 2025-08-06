"""
CORS configuration and management for FastUI integration.

This module provides:
- Dynamic CORS configuration
- Origin validation
- Preflight request handling
- Security headers management
"""

from typing import List, Dict, Any, Optional, Set
from urllib.parse import urlparse
import re
import logging
from functools import lru_cache

from fastapi import Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from ..core import settings

logger = logging.getLogger(__name__)


class CORSConfig:
    """CORS configuration management."""
    
    def __init__(self):
        self.allowed_origins: Set[str] = set()
        self.allowed_origin_patterns: List[re.Pattern] = []
        self.allowed_methods: List[str] = ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
        self.allowed_headers: List[str] = [
            "Authorization",
            "Content-Type",
            "X-Requested-With",
            "X-API-Key",
            "X-API-Secret",
            "X-CSRF-Token",
            "X-Request-ID",
            "X-Correlation-ID"
        ]
        self.expose_headers: List[str] = [
            "X-Request-ID",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
            "Content-Range",
            "Accept-Ranges"
        ]
        self.allow_credentials: bool = True
        self.max_age: int = 86400  # 24 hours
        
        # Load configuration
        self._load_config()
    
    def _load_config(self):
        """Load CORS configuration from settings."""
        # Load allowed origins
        if hasattr(settings, 'cors_allowed_origins'):
            if settings.cors_allowed_origins == ["*"]:
                # Handle wildcard
                self.allowed_origins = {"*"}
            else:
                self.allowed_origins = set(settings.cors_allowed_origins)
        
        # Load origin patterns (for regex matching)
        if hasattr(settings, 'cors_allowed_origin_patterns'):
            self.allowed_origin_patterns = [
                re.compile(pattern)
                for pattern in settings.cors_allowed_origin_patterns
            ]
        
        # Environment-specific origins
        if settings.environment == "development":
            # Add common development origins
            self.allowed_origins.update([
                "http://localhost:3000",
                "http://localhost:3001",
                "http://localhost:8000",
                "http://localhost:8080",
                "http://127.0.0.1:3000",
                "http://127.0.0.1:8000"
            ])
        
        # Add FastUI specific origins
        if hasattr(settings, 'fastui_url'):
            self.allowed_origins.add(settings.fastui_url)
    
    def is_origin_allowed(self, origin: str) -> bool:
        """Check if origin is allowed."""
        if not origin:
            return False
        
        # Check wildcard
        if "*" in self.allowed_origins:
            return True
        
        # Check exact match
        if origin in self.allowed_origins:
            return True
        
        # Check patterns
        for pattern in self.allowed_origin_patterns:
            if pattern.match(origin):
                return True
        
        # Check if it's a subdomain of allowed origins
        parsed_origin = urlparse(origin)
        origin_host = parsed_origin.hostname
        
        if origin_host:
            for allowed_origin in self.allowed_origins:
                parsed_allowed = urlparse(allowed_origin)
                allowed_host = parsed_allowed.hostname
                
                if allowed_host and origin_host.endswith(allowed_host):
                    # Check scheme matches
                    if parsed_origin.scheme == parsed_allowed.scheme:
                        return True
        
        return False
    
    def add_origin(self, origin: str):
        """Dynamically add an allowed origin."""
        self.allowed_origins.add(origin)
        logger.info(f"Added CORS origin: {origin}")
    
    def remove_origin(self, origin: str):
        """Remove an allowed origin."""
        self.allowed_origins.discard(origin)
        logger.info(f"Removed CORS origin: {origin}")
    
    def get_cors_headers(
        self,
        origin: str,
        method: str = "GET",
        request_headers: Optional[List[str]] = None
    ) -> Dict[str, str]:
        """Get CORS headers for response."""
        headers = {}
        
        if self.is_origin_allowed(origin):
            headers["Access-Control-Allow-Origin"] = origin
            
            if self.allow_credentials:
                headers["Access-Control-Allow-Credentials"] = "true"
            
            if method == "OPTIONS":
                # Preflight response
                headers["Access-Control-Allow-Methods"] = ", ".join(self.allowed_methods)
                headers["Access-Control-Allow-Headers"] = ", ".join(self.allowed_headers)
                headers["Access-Control-Max-Age"] = str(self.max_age)
            
            if self.expose_headers:
                headers["Access-Control-Expose-Headers"] = ", ".join(self.expose_headers)
        
        return headers


class EnhancedCORSMiddleware:
    """Enhanced CORS middleware with security features."""
    
    def __init__(
        self,
        app: ASGIApp,
        cors_config: Optional[CORSConfig] = None,
        enable_logging: bool = True
    ):
        self.app = app
        self.config = cors_config or CORSConfig()
        self.enable_logging = enable_logging
    
    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        request = Request(scope, receive)
        origin = request.headers.get("origin")
        method = request.method
        
        # Handle preflight requests
        if method == "OPTIONS":
            if origin and self.config.is_origin_allowed(origin):
                # Send preflight response
                response_headers = self.config.get_cors_headers(
                    origin,
                    method,
                    request.headers.getlist("access-control-request-headers")
                )
                
                await self._send_preflight_response(scope, receive, send, response_headers)
                return
            else:
                # Origin not allowed - send 403
                await self._send_error_response(scope, receive, send, 403, "Origin not allowed")
                return
        
        # Handle regular requests
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = dict(message.get("headers", []))
                
                if origin:
                    # Add CORS headers
                    cors_headers = self.config.get_cors_headers(origin, method)
                    for key, value in cors_headers.items():
                        headers[key.encode()] = value.encode()
                    
                    # Log CORS activity if enabled
                    if self.enable_logging and not self.config.is_origin_allowed(origin):
                        logger.warning(f"CORS: Rejected origin {origin} for {method} {request.url.path}")
                
                # Add security headers
                security_headers = self._get_security_headers()
                for key, value in security_headers.items():
                    headers[key.encode()] = value.encode()
                
                message["headers"] = list(headers.items())
            
            await send(message)
        
        await self.app(scope, receive, send_wrapper)
    
    async def _send_preflight_response(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        headers: Dict[str, str]
    ):
        """Send preflight response."""
        await send({
            "type": "http.response.start",
            "status": 204,
            "headers": [
                (key.encode(), value.encode())
                for key, value in headers.items()
            ]
        })
        await send({
            "type": "http.response.body",
            "body": b""
        })
    
    async def _send_error_response(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        status: int,
        message: str
    ):
        """Send error response."""
        await send({
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json")
            ]
        })
        await send({
            "type": "http.response.body",
            "body": f'{{"error": "{message}"}}'.encode()
        })
    
    def _get_security_headers(self) -> Dict[str, str]:
        """Get additional security headers."""
        return {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Referrer-Policy": "strict-origin-when-cross-origin"
        }


class DynamicCORSManager:
    """Manage CORS configuration dynamically."""
    
    def __init__(self, cors_config: CORSConfig):
        self.config = cors_config
        self._origin_cache = {}
    
    @lru_cache(maxsize=1000)
    def validate_origin(self, origin: str) -> bool:
        """Validate origin with caching."""
        return self.config.is_origin_allowed(origin)
    
    def add_trusted_origin(self, origin: str, tenant_id: Optional[str] = None):
        """Add a trusted origin, optionally for a specific tenant."""
        # Validate origin format
        try:
            parsed = urlparse(origin)
            if not parsed.scheme or not parsed.netloc:
                raise ValueError("Invalid origin format")
        except Exception as e:
            logger.error(f"Invalid origin format: {origin} - {e}")
            return False
        
        # Add to configuration
        self.config.add_origin(origin)
        
        # Store tenant association if provided
        if tenant_id:
            if tenant_id not in self._origin_cache:
                self._origin_cache[tenant_id] = set()
            self._origin_cache[tenant_id].add(origin)
        
        # Clear LRU cache
        self.validate_origin.cache_clear()
        
        return True
    
    def remove_trusted_origin(self, origin: str, tenant_id: Optional[str] = None):
        """Remove a trusted origin."""
        self.config.remove_origin(origin)
        
        # Remove from tenant cache if applicable
        if tenant_id and tenant_id in self._origin_cache:
            self._origin_cache[tenant_id].discard(origin)
        
        # Clear LRU cache
        self.validate_origin.cache_clear()
    
    def get_tenant_origins(self, tenant_id: str) -> List[str]:
        """Get all origins associated with a tenant."""
        return list(self._origin_cache.get(tenant_id, set()))
    
    def export_config(self) -> Dict[str, Any]:
        """Export current CORS configuration."""
        return {
            "allowed_origins": list(self.config.allowed_origins),
            "allowed_methods": self.config.allowed_methods,
            "allowed_headers": self.config.allowed_headers,
            "expose_headers": self.config.expose_headers,
            "allow_credentials": self.config.allow_credentials,
            "max_age": self.config.max_age,
            "tenant_origins": {
                tenant_id: list(origins)
                for tenant_id, origins in self._origin_cache.items()
            }
        }
    
    def import_config(self, config_data: Dict[str, Any]):
        """Import CORS configuration."""
        if "allowed_origins" in config_data:
            self.config.allowed_origins = set(config_data["allowed_origins"])
        
        if "allowed_methods" in config_data:
            self.config.allowed_methods = config_data["allowed_methods"]
        
        if "allowed_headers" in config_data:
            self.config.allowed_headers = config_data["allowed_headers"]
        
        if "expose_headers" in config_data:
            self.config.expose_headers = config_data["expose_headers"]
        
        if "allow_credentials" in config_data:
            self.config.allow_credentials = config_data["allow_credentials"]
        
        if "max_age" in config_data:
            self.config.max_age = config_data["max_age"]
        
        if "tenant_origins" in config_data:
            self._origin_cache = {
                tenant_id: set(origins)
                for tenant_id, origins in config_data["tenant_origins"].items()
            }
        
        # Clear LRU cache
        self.validate_origin.cache_clear()


# Factory functions

def create_cors_config() -> CORSConfig:
    """Create CORS configuration from settings."""
    return CORSConfig()


def create_cors_middleware(app: ASGIApp) -> EnhancedCORSMiddleware:
    """Create enhanced CORS middleware."""
    cors_config = create_cors_config()
    return EnhancedCORSMiddleware(app, cors_config)


def get_default_cors_middleware() -> dict:
    """Get default CORS middleware configuration for FastAPI."""
    return {
        "allow_origins": settings.cors_allowed_origins if hasattr(settings, 'cors_allowed_origins') else ["*"],
        "allow_credentials": True,
        "allow_methods": ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
        "allow_headers": [
            "Authorization",
            "Content-Type",
            "X-Requested-With",
            "X-API-Key",
            "X-API-Secret",
            "X-CSRF-Token",
            "X-Request-ID"
        ],
        "expose_headers": [
            "X-Request-ID",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset"
        ],
        "max_age": 86400
    }