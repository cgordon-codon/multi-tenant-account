"""
Advanced Security Middleware

This module provides comprehensive security middleware including:
- Advanced rate limiting with Redis
- Request size validation
- API key rate limiting
- Concurrent request limiting
- Abuse detection and IP blocking
- Security event logging
- Request signature validation
"""

import asyncio
import time
import uuid
import hashlib
import hmac
import json
import logging
from typing import Callable, Dict, Any, Optional, List
from contextlib import asynccontextmanager

import redis.asyncio as redis
from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
from pydantic import BaseModel

from .rate_limiter import (
    AdvancedRateLimiter, 
    RateLimitConfig, 
    RateLimitType, 
    SecurityEventType,
    OrganizationTier,
    init_rate_limiter
)

logger = logging.getLogger(__name__)


class SecurityConfig(BaseModel):
    """Security middleware configuration."""
    
    # Redis configuration
    redis_url: str = "redis://localhost:6379/0"
    redis_password: Optional[str] = None
    redis_ssl: bool = False
    redis_timeout: int = 5
    
    # Rate limiting
    enable_rate_limiting: bool = True
    enable_organization_limits: bool = True
    enable_concurrent_limits: bool = True
    enable_abuse_detection: bool = True
    
    # Request validation
    enable_request_size_validation: bool = True
    enable_signature_validation: bool = False
    signature_header: str = "X-Signature"
    signature_secret: Optional[str] = None  # Should be set from environment
    
    # IP blocking
    enable_ip_blocking: bool = True
    auto_block_threshold: int = 100  # requests per minute
    
    # Monitoring
    enable_security_logging: bool = True
    log_successful_requests: bool = False
    
    # Performance
    enable_request_caching: bool = True
    cache_ttl_seconds: int = 300
    
    # Whitelist configuration
    whitelisted_ips: List[str] = []
    whitelisted_user_agents: List[str] = []


class AdvancedSecurityMiddleware(BaseHTTPMiddleware):
    """
    Advanced security middleware with comprehensive protection features.
    """
    
    def __init__(
        self,
        app: ASGIApp,
        config: SecurityConfig,
        rate_limit_config: Optional[RateLimitConfig] = None
    ):
        super().__init__(app)
        self.config = config
        self.rate_limit_config = rate_limit_config or RateLimitConfig()
        
        # Redis client (will be initialized in startup)
        self.redis: Optional[redis.Redis] = None
        self.rate_limiter: Optional[AdvancedRateLimiter] = None
        
        # Request tracking
        self.active_requests: Dict[str, float] = {}
        
        # Initialize Redis connection
        asyncio.create_task(self._init_redis())
    
    async def _init_redis(self):
        """Initialize Redis connection and rate limiter."""
        try:
            self.redis = await get_redis_client(self.config)
            
            # Test connection
            await self.redis.ping()
            logger.info("Redis connection established successfully")
            
            # Initialize rate limiter
            self.rate_limiter = init_rate_limiter(self.redis, self.rate_limit_config)
            logger.info("Rate limiter initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Redis connection: {e}")
            # Continue without Redis for development/testing
            self.redis = None
            self.rate_limiter = None
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request through security middleware."""
        start_time = time.time()
        request_id = str(uuid.uuid4())
        
        # Store request info in request state
        request.state.request_id = request_id
        request.state.start_time = start_time
        
        try:
            # Skip middleware for excluded paths
            if self._is_excluded_path(request.url.path):
                response = await call_next(request)
                return self._add_security_headers(response, request_id, start_time)
            
            # Extract client information
            client_ip = self._get_client_ip(request)
            user_agent = request.headers.get("user-agent", "")
            
            # Check if IP is whitelisted
            if client_ip in self.config.whitelisted_ips:
                response = await call_next(request)
                return self._add_security_headers(response, request_id, start_time)
            
            # Check if IP is blocked
            if self.config.enable_ip_blocking and self.rate_limiter:
                if await self.rate_limiter.is_ip_blocked(client_ip):
                    return self._create_blocked_response(request_id)
            
            # Request size validation
            if self.config.enable_request_size_validation:
                if not await self._validate_request_size(request):
                    return self._create_error_response(
                        "Request payload too large",
                        413,
                        request_id
                    )
            
            # Signature validation (if enabled)
            if self.config.enable_signature_validation:
                if not await self._validate_request_signature(request):
                    return self._create_error_response(
                        "Invalid request signature",
                        401,
                        request_id
                    )
            
            # Rate limiting checks
            if self.config.enable_rate_limiting and self.rate_limiter:
                rate_limit_response = await self._check_rate_limits(request, client_ip)
                if rate_limit_response:
                    return rate_limit_response
            
            # Concurrent request limiting
            if self.config.enable_concurrent_limits and self.rate_limiter:
                concurrent_response = await self._check_concurrent_limits(
                    request, client_ip, request_id
                )
                if concurrent_response:
                    return concurrent_response
            
            # Abuse detection
            if self.config.enable_abuse_detection and self.rate_limiter:
                if await self.rate_limiter.detect_suspicious_activity(
                    client_ip, 
                    request.url.path
                ):
                    logger.warning(f"Suspicious activity detected from {client_ip}")
            
            # Process request
            try:
                response = await call_next(request)
                
                # Log successful request if enabled
                if self.config.log_successful_requests:
                    logger.info(
                        f"Request processed: {request.method} {request.url.path} "
                        f"from {client_ip} - Status: {response.status_code}"
                    )
                
                return self._add_security_headers(response, request_id, start_time)
                
            finally:
                # Release concurrent request slot
                if self.config.enable_concurrent_limits and self.rate_limiter:
                    await self.rate_limiter.release_concurrent_slot(
                        f"ip:{client_ip}",
                        request_id
                    )
        
        except Exception as e:
            logger.error(f"Security middleware error: {e}")
            # Create error response but don't fail the request
            try:
                response = await call_next(request)
                return self._add_security_headers(response, request_id, start_time)
            except Exception as inner_e:
                logger.error(f"Request processing failed: {inner_e}")
                return self._create_error_response(
                    "Internal server error",
                    500,
                    request_id
                )
    
    async def _check_rate_limits(
        self, 
        request: Request, 
        client_ip: str
    ) -> Optional[Response]:
        """Check various rate limits and return error response if exceeded."""
        
        # Global IP-based rate limiting
        global_limit = self.rate_limit_config.global_limits["default"]
        allowed, remaining, reset_time = await self.rate_limiter.check_rate_limit(
            f"ip:{client_ip}",
            RateLimitType.GLOBAL,
            global_limit,
            request.url.path
        )
        
        if not allowed:
            return self._create_rate_limit_response(
                "Global rate limit exceeded",
                global_limit.requests,
                remaining,
                reset_time,
                request.state.request_id
            )
        
        # Endpoint-specific rate limiting
        endpoint = request.url.path
        if endpoint in self.rate_limit_config.endpoint_limits:
            endpoint_limit = self.rate_limit_config.endpoint_limits[endpoint]
            allowed, remaining, reset_time = await self.rate_limiter.check_rate_limit(
                f"ip:{client_ip}:endpoint:{endpoint}",
                RateLimitType.ENDPOINT,
                endpoint_limit,
                endpoint
            )
            
            if not allowed:
                return self._create_rate_limit_response(
                    f"Rate limit exceeded for {endpoint}",
                    endpoint_limit.requests,
                    remaining,
                    reset_time,
                    request.state.request_id
                )
        
        # Organization-specific rate limiting
        if self.config.enable_organization_limits:
            org_key = self._extract_organization_key(request)
            if org_key:
                org_tier = OrganizationTier.FREE  # TODO: Get from database
                org_limit = self.rate_limit_config.organization_limits[org_tier]
                
                allowed, remaining, reset_time = await self.rate_limiter.check_rate_limit(
                    f"org:{org_key}",
                    RateLimitType.ORGANIZATION,
                    org_limit,
                    endpoint
                )
                
                if not allowed:
                    return self._create_rate_limit_response(
                        "Organization rate limit exceeded",
                        org_limit.requests,
                        remaining,
                        reset_time,
                        request.state.request_id
                    )
        
        return None
    
    async def _check_concurrent_limits(
        self,
        request: Request,
        client_ip: str,
        request_id: str
    ) -> Optional[Response]:
        """Check concurrent request limits."""
        
        # IP-based concurrent limits
        ip_allowed, ip_remaining = await self.rate_limiter.check_concurrent_limit(
            f"ip:{client_ip}",
            self.rate_limit_config.max_concurrent_requests_per_ip,
            request_id
        )
        
        if not ip_allowed:
            return self._create_error_response(
                "Too many concurrent requests from this IP",
                429,
                request_id,
                {
                    "X-Concurrent-Limit": str(self.rate_limit_config.max_concurrent_requests_per_ip),
                    "X-Concurrent-Remaining": "0"
                }
            )
        
        # Organization-based concurrent limits
        org_key = self._extract_organization_key(request)
        if org_key:
            org_allowed, org_remaining = await self.rate_limiter.check_concurrent_limit(
                f"org:{org_key}",
                self.rate_limit_config.max_concurrent_requests_per_org,
                request_id
            )
            
            if not org_allowed:
                # Release IP slot since we're rejecting
                await self.rate_limiter.release_concurrent_slot(f"ip:{client_ip}", request_id)
                
                return self._create_error_response(
                    "Too many concurrent requests for this organization",
                    429,
                    request_id,
                    {
                        "X-Concurrent-Limit": str(self.rate_limit_config.max_concurrent_requests_per_org),
                        "X-Concurrent-Remaining": "0"
                    }
                )
        
        return None
    
    async def _validate_request_size(self, request: Request) -> bool:
        """Validate request size against configured limits."""
        if not self.rate_limiter:
            return True
        
        # Use JSON-specific limit for JSON content
        content_type = request.headers.get("content-type", "")
        max_size = self.rate_limit_config.max_request_size
        
        if "application/json" in content_type:
            max_size = min(max_size, self.rate_limit_config.max_json_payload_size)
        
        return await self.rate_limiter.validate_request_size(request, max_size)
    
    async def _validate_request_signature(self, request: Request) -> bool:
        """Validate request signature if signature validation is enabled."""
        if not self.config.signature_secret:
            logger.warning("Signature validation enabled but no secret configured")
            return True
        
        signature = request.headers.get(self.config.signature_header)
        if not signature:
            return False
        
        try:
            # Read request body
            body = await request.body()
            
            # Calculate expected signature
            expected = hmac.new(
                self.config.signature_secret.encode(),
                body,
                hashlib.sha256
            ).hexdigest()
            
            # Compare signatures (constant time comparison)
            return hmac.compare_digest(signature, expected)
            
        except Exception as e:
            logger.error(f"Signature validation error: {e}")
            return False
    
    def _extract_organization_key(self, request: Request) -> Optional[str]:
        """Extract organization identifier from request."""
        # Try API key header first
        api_key = request.headers.get("X-API-Key")
        if api_key:
            return api_key
        
        # Try extracting from URL path
        path_parts = request.url.path.strip("/").split("/")
        if len(path_parts) >= 2 and path_parts[0] == "orgs":
            return path_parts[1]
        
        return None
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request headers."""
        # Check forwarded headers in order of preference
        forwarded_headers = [
            "cf-connecting-ip",
            "x-real-ip", 
            "x-forwarded-for",
            "x-client-ip"
        ]
        
        for header in forwarded_headers:
            ip = request.headers.get(header)
            if ip:
                return ip.split(",")[0].strip()
        
        return request.client.host if request.client else "unknown"
    
    def _is_excluded_path(self, path: str) -> bool:
        """Check if path should be excluded from security checks."""
        return path in self.rate_limit_config.excluded_paths
    
    def _create_rate_limit_response(
        self,
        message: str,
        limit: int,
        remaining: int,
        reset_time: int,
        request_id: str
    ) -> Response:
        """Create rate limit exceeded response."""
        headers = {
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(reset_time),
            "X-Request-ID": request_id,
            "Retry-After": str(max(1, reset_time - int(time.time())))
        }
        
        return JSONResponse(
            status_code=429,
            content={
                "error": "rate_limit_exceeded",
                "message": message,
                "limit": limit,
                "remaining": remaining,
                "reset_time": reset_time
            },
            headers=headers
        )
    
    def _create_blocked_response(self, request_id: str) -> Response:
        """Create blocked IP response."""
        return JSONResponse(
            status_code=403,
            content={
                "error": "ip_blocked",
                "message": "IP address is temporarily blocked due to suspicious activity"
            },
            headers={"X-Request-ID": request_id}
        )
    
    def _create_error_response(
        self,
        message: str,
        status_code: int,
        request_id: str,
        extra_headers: Optional[Dict[str, str]] = None
    ) -> Response:
        """Create generic error response."""
        headers = {"X-Request-ID": request_id}
        if extra_headers:
            headers.update(extra_headers)
        
        return JSONResponse(
            status_code=status_code,
            content={
                "error": "security_violation",
                "message": message
            },
            headers=headers
        )
    
    def _add_security_headers(
        self,
        response: Response,
        request_id: str,
        start_time: float
    ) -> Response:
        """Add security headers to response."""
        # Request ID and timing
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = str(time.time() - start_time)
        
        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        
        return response


# Redis client management
_redis_client: Optional[redis.Redis] = None


async def get_redis_client(config: SecurityConfig) -> redis.Redis:
    """Get or create Redis client."""
    global _redis_client
    
    if _redis_client is None:
        try:
            # Parse Redis URL
            if config.redis_url.startswith("redis://") or config.redis_url.startswith("rediss://"):
                _redis_client = redis.from_url(
                    config.redis_url,
                    password=config.redis_password,
                    ssl=config.redis_ssl,
                    socket_timeout=config.redis_timeout,
                    socket_connect_timeout=config.redis_timeout,
                    decode_responses=False  # Keep as bytes for Lua scripts
                )
            else:
                # Manual configuration
                host, port = config.redis_url.split(":")
                _redis_client = redis.Redis(
                    host=host,
                    port=int(port),
                    password=config.redis_password,
                    ssl=config.redis_ssl,
                    socket_timeout=config.redis_timeout,
                    socket_connect_timeout=config.redis_timeout,
                    decode_responses=False
                )
            
            # Test connection
            await _redis_client.ping()
            logger.info(f"Connected to Redis at {config.redis_url}")
            
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    return _redis_client


async def close_redis_client():
    """Close Redis client connection."""
    global _redis_client
    if _redis_client:
        await _redis_client.close()
        _redis_client = None


@asynccontextmanager
async def redis_client_lifespan(config: SecurityConfig):
    """Context manager for Redis client lifecycle."""
    client = None
    try:
        client = await get_redis_client(config)
        yield client
    finally:
        if client:
            await client.close()


# Security middleware factory
def create_security_middleware(
    security_config: SecurityConfig,
    rate_limit_config: Optional[RateLimitConfig] = None
) -> AdvancedSecurityMiddleware:
    """
    Factory function to create security middleware with configuration.
    
    Args:
        security_config: Security configuration
        rate_limit_config: Rate limiting configuration
        
    Returns:
        Configured security middleware
    """
    return AdvancedSecurityMiddleware(
        app=None,  # Will be set when added to FastAPI app
        config=security_config,
        rate_limit_config=rate_limit_config
    )