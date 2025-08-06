"""
API Security with Rate Limiting and Validation

Features:
- Advanced rate limiting with multiple strategies
- Request validation and sanitization
- API versioning support
- Request signature validation
- IP-based security controls
"""

import time
import hmac
import hashlib
import json
import ipaddress
from typing import Dict, Optional, List, Any, Callable, Set
from datetime import datetime, timedelta
from collections import defaultdict, deque
import redis
import logging
from enum import Enum

from fastapi import Request, HTTPException, Header
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from pydantic import BaseModel, validator
import aioredis

from ..core import settings

logger = logging.getLogger(__name__)


class RateLimitStrategy(str, Enum):
    """Rate limiting strategies"""
    FIXED_WINDOW = "fixed_window"
    SLIDING_WINDOW = "sliding_window"
    TOKEN_BUCKET = "token_bucket"
    LEAKY_BUCKET = "leaky_bucket"
    ADAPTIVE = "adaptive"


class RateLimitConfig(BaseModel):
    """Rate limit configuration"""
    strategy: RateLimitStrategy = RateLimitStrategy.SLIDING_WINDOW
    requests_per_minute: int = 60
    requests_per_hour: int = 1000
    requests_per_day: int = 10000
    burst_size: int = 10
    
    # Per-endpoint limits
    endpoint_limits: Dict[str, int] = {}
    
    # Per-organization limits
    organization_limits: Dict[str, int] = {}
    
    # IP-based limits
    ip_limits: Dict[str, int] = {}
    
    # Adaptive rate limiting
    enable_adaptive: bool = True
    min_rate: int = 10
    max_rate: int = 1000
    

class APIVersionConfig(BaseModel):
    """API versioning configuration"""
    current_version: str = "v1"
    supported_versions: List[str] = ["v1"]
    deprecated_versions: List[str] = []
    sunset_dates: Dict[str, datetime] = {}


class RequestValidationConfig(BaseModel):
    """Request validation configuration"""
    max_body_size: int = 10 * 1024 * 1024  # 10MB
    max_header_size: int = 8192  # 8KB
    allowed_content_types: Set[str] = {
        "application/json",
        "application/x-www-form-urlencoded",
        "multipart/form-data"
    }
    blocked_user_agents: List[str] = []
    require_user_agent: bool = True
    

class IPSecurityConfig(BaseModel):
    """IP security configuration"""
    enable_ip_whitelist: bool = False
    ip_whitelist: List[str] = []
    enable_ip_blacklist: bool = True
    ip_blacklist: List[str] = []
    enable_geo_blocking: bool = False
    blocked_countries: List[str] = []
    rate_limit_by_ip: bool = True


class EnhancedRateLimiter:
    """Enhanced rate limiter with multiple strategies"""
    
    def __init__(self, config: RateLimitConfig, redis_client: Optional[redis.Redis] = None):
        self.config = config
        self.redis_client = redis_client or self._get_redis_client()
        
        # In-memory fallback
        self.memory_store: Dict[str, deque] = defaultdict(deque)
        self.token_buckets: Dict[str, Dict[str, float]] = defaultdict(dict)
        
    def _get_redis_client(self) -> Optional[redis.Redis]:
        """Get Redis client"""
        try:
            return redis.from_url(
                getattr(settings, 'redis_url', 'redis://localhost:6379/3'),
                decode_responses=True
            )
        except:
            logger.warning("Redis not available for rate limiting")
            return None
    
    async def check_rate_limit(
        self,
        identifier: str,
        endpoint: Optional[str] = None,
        organization_id: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> tuple[bool, Dict[str, Any]]:
        """Check if request is within rate limits"""
        # Determine applicable limits
        limits = self._get_applicable_limits(endpoint, organization_id, ip_address)
        
        # Check rate limit based on strategy
        if self.config.strategy == RateLimitStrategy.SLIDING_WINDOW:
            return await self._check_sliding_window(identifier, limits)
        elif self.config.strategy == RateLimitStrategy.TOKEN_BUCKET:
            return await self._check_token_bucket(identifier, limits)
        elif self.config.strategy == RateLimitStrategy.ADAPTIVE:
            return await self._check_adaptive_limit(identifier, limits)
        else:
            return await self._check_fixed_window(identifier, limits)
    
    def _get_applicable_limits(
        self,
        endpoint: Optional[str],
        organization_id: Optional[str],
        ip_address: Optional[str]
    ) -> Dict[str, int]:
        """Get applicable rate limits"""
        limits = {
            "per_minute": self.config.requests_per_minute,
            "per_hour": self.config.requests_per_hour,
            "per_day": self.config.requests_per_day
        }
        
        # Apply endpoint-specific limits
        if endpoint and endpoint in self.config.endpoint_limits:
            limits["per_minute"] = min(
                limits["per_minute"],
                self.config.endpoint_limits[endpoint]
            )
        
        # Apply organization-specific limits
        if organization_id and organization_id in self.config.organization_limits:
            limits["per_minute"] = min(
                limits["per_minute"],
                self.config.organization_limits[organization_id]
            )
        
        # Apply IP-specific limits
        if ip_address and ip_address in self.config.ip_limits:
            limits["per_minute"] = min(
                limits["per_minute"],
                self.config.ip_limits[ip_address]
            )
        
        return limits
    
    async def _check_sliding_window(
        self,
        identifier: str,
        limits: Dict[str, int]
    ) -> tuple[bool, Dict[str, Any]]:
        """Sliding window rate limiting"""
        current_time = time.time()
        
        if self.redis_client:
            # Redis-based implementation
            key = f"rate_limit:sliding:{identifier}"
            
            # Remove old entries
            await self.redis_client.zremrangebyscore(
                key, 0, current_time - 86400  # Keep last 24 hours
            )
            
            # Count requests in windows
            minute_count = await self.redis_client.zcount(
                key, current_time - 60, current_time
            )
            hour_count = await self.redis_client.zcount(
                key, current_time - 3600, current_time
            )
            day_count = await self.redis_client.zcount(
                key, current_time - 86400, current_time
            )
            
            # Check limits
            if (minute_count >= limits["per_minute"] or
                hour_count >= limits["per_hour"] or
                day_count >= limits["per_day"]):
                
                return False, {
                    "retry_after": 60,
                    "limits": limits,
                    "current": {
                        "minute": minute_count,
                        "hour": hour_count,
                        "day": day_count
                    }
                }
            
            # Add current request
            await self.redis_client.zadd(key, {str(current_time): current_time})
            await self.redis_client.expire(key, 86400)
            
            return True, {
                "remaining": {
                    "minute": limits["per_minute"] - minute_count - 1,
                    "hour": limits["per_hour"] - hour_count - 1,
                    "day": limits["per_day"] - day_count - 1
                }
            }
        else:
            # In-memory fallback
            requests = self.memory_store[identifier]
            
            # Remove old entries
            while requests and requests[0] < current_time - 86400:
                requests.popleft()
            
            # Count requests
            minute_count = sum(1 for t in requests if t > current_time - 60)
            hour_count = sum(1 for t in requests if t > current_time - 3600)
            day_count = len(requests)
            
            # Check limits
            if (minute_count >= limits["per_minute"] or
                hour_count >= limits["per_hour"] or
                day_count >= limits["per_day"]):
                
                return False, {"retry_after": 60}
            
            # Add current request
            requests.append(current_time)
            
            return True, {
                "remaining": {
                    "minute": limits["per_minute"] - minute_count - 1
                }
            }
    
    async def _check_token_bucket(
        self,
        identifier: str,
        limits: Dict[str, int]
    ) -> tuple[bool, Dict[str, Any]]:
        """Token bucket rate limiting"""
        current_time = time.time()
        bucket = self.token_buckets[identifier]
        
        # Initialize bucket
        if "tokens" not in bucket:
            bucket["tokens"] = float(self.config.burst_size)
            bucket["last_refill"] = current_time
        
        # Refill tokens
        time_passed = current_time - bucket["last_refill"]
        tokens_to_add = time_passed * (limits["per_minute"] / 60.0)
        bucket["tokens"] = min(
            bucket["tokens"] + tokens_to_add,
            float(self.config.burst_size)
        )
        bucket["last_refill"] = current_time
        
        # Check if token available
        if bucket["tokens"] >= 1:
            bucket["tokens"] -= 1
            return True, {
                "tokens_remaining": int(bucket["tokens"]),
                "refill_rate": limits["per_minute"] / 60.0
            }
        
        return False, {
            "retry_after": 1 / (limits["per_minute"] / 60.0),
            "tokens_remaining": 0
        }
    
    async def _check_adaptive_limit(
        self,
        identifier: str,
        base_limits: Dict[str, int]
    ) -> tuple[bool, Dict[str, Any]]:
        """Adaptive rate limiting based on behavior"""
        # Get historical behavior
        behavior_score = await self._calculate_behavior_score(identifier)
        
        # Adjust limits based on behavior
        adjusted_limit = int(
            base_limits["per_minute"] * (0.5 + behavior_score * 0.5)
        )
        adjusted_limit = max(
            self.config.min_rate,
            min(adjusted_limit, self.config.max_rate)
        )
        
        # Apply adjusted limit
        adjusted_limits = base_limits.copy()
        adjusted_limits["per_minute"] = adjusted_limit
        
        return await self._check_sliding_window(identifier, adjusted_limits)
    
    async def _calculate_behavior_score(self, identifier: str) -> float:
        """Calculate behavior score for adaptive limiting"""
        # Factors to consider:
        # - Error rate
        # - Request patterns
        # - Resource usage
        # - Compliance with limits
        
        # Simplified implementation
        if self.redis_client:
            error_key = f"rate_limit:errors:{identifier}"
            error_count = await self.redis_client.get(error_key)
            error_count = int(error_count) if error_count else 0
            
            # Score based on error rate
            if error_count > 10:
                return 0.3
            elif error_count > 5:
                return 0.5
            else:
                return 1.0
        
        return 0.8  # Default score
    
    async def _check_fixed_window(
        self,
        identifier: str,
        limits: Dict[str, int]
    ) -> tuple[bool, Dict[str, Any]]:
        """Fixed window rate limiting"""
        current_minute = int(time.time() / 60)
        
        if self.redis_client:
            key = f"rate_limit:fixed:{identifier}:{current_minute}"
            
            count = await self.redis_client.incr(key)
            if count == 1:
                await self.redis_client.expire(key, 60)
            
            if count > limits["per_minute"]:
                return False, {
                    "retry_after": 60 - (time.time() % 60),
                    "limit": limits["per_minute"],
                    "current": count
                }
            
            return True, {
                "remaining": limits["per_minute"] - count,
                "reset": current_minute * 60 + 60
            }
        else:
            # In-memory fallback
            return await self._check_sliding_window(identifier, limits)


class RequestValidator:
    """Request validation and sanitization"""
    
    def __init__(self, config: RequestValidationConfig):
        self.config = config
    
    async def validate_request(self, request: Request) -> tuple[bool, Optional[str]]:
        """Validate incoming request"""
        # Check content type
        content_type = request.headers.get("content-type", "").split(";")[0]
        if content_type not in self.config.allowed_content_types:
            return False, f"Content type '{content_type}' not allowed"
        
        # Check user agent
        user_agent = request.headers.get("user-agent", "")
        if self.config.require_user_agent and not user_agent:
            return False, "User-Agent header required"
        
        # Check blocked user agents
        for blocked in self.config.blocked_user_agents:
            if blocked in user_agent.lower():
                return False, f"User agent blocked: {blocked}"
        
        # Check request size
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > self.config.max_body_size:
                    return False, f"Request body too large: {content_length} bytes"
            except ValueError:
                return False, "Invalid Content-Length header"
        
        # Validate headers size
        header_size = sum(len(k) + len(v) for k, v in request.headers.items())
        if header_size > self.config.max_header_size:
            return False, f"Headers too large: {header_size} bytes"
        
        return True, None
    
    def sanitize_input(self, data: Any) -> Any:
        """Sanitize input data"""
        if isinstance(data, str):
            # Remove null bytes
            data = data.replace('\x00', '')
            
            # Strip control characters
            data = ''.join(char for char in data if ord(char) >= 32 or char in '\n\r\t')
            
        elif isinstance(data, dict):
            return {k: self.sanitize_input(v) for k, v in data.items()}
        
        elif isinstance(data, list):
            return [self.sanitize_input(item) for item in data]
        
        return data


class SignatureValidator:
    """Request signature validation for API security"""
    
    def __init__(self, secret_key: str):
        self.secret_key = secret_key.encode()
    
    def generate_signature(
        self,
        method: str,
        path: str,
        timestamp: str,
        body: Optional[bytes] = None
    ) -> str:
        """Generate request signature"""
        # Create signing string
        parts = [method.upper(), path, timestamp]
        
        if body:
            body_hash = hashlib.sha256(body).hexdigest()
            parts.append(body_hash)
        
        signing_string = '\n'.join(parts)
        
        # Generate signature
        signature = hmac.new(
            self.secret_key,
            signing_string.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return signature
    
    async def validate_signature(
        self,
        request: Request,
        signature_header: str = "X-Signature",
        timestamp_header: str = "X-Timestamp"
    ) -> tuple[bool, Optional[str]]:
        """Validate request signature"""
        # Get headers
        provided_signature = request.headers.get(signature_header)
        timestamp = request.headers.get(timestamp_header)
        
        if not provided_signature or not timestamp:
            return False, "Missing signature or timestamp headers"
        
        # Check timestamp freshness (5 minutes)
        try:
            request_time = datetime.fromisoformat(timestamp)
            if abs((datetime.utcnow() - request_time).total_seconds()) > 300:
                return False, "Request timestamp too old"
        except ValueError:
            return False, "Invalid timestamp format"
        
        # Get request body
        body = await request.body()
        
        # Generate expected signature
        expected_signature = self.generate_signature(
            request.method,
            str(request.url.path),
            timestamp,
            body if body else None
        )
        
        # Compare signatures
        if not hmac.compare_digest(provided_signature, expected_signature):
            return False, "Invalid signature"
        
        return True, None


class APIVersioning:
    """API versioning support"""
    
    def __init__(self, config: APIVersionConfig):
        self.config = config
    
    def get_version_from_request(self, request: Request) -> Optional[str]:
        """Extract API version from request"""
        # Check URL path
        path_parts = request.url.path.strip("/").split("/")
        if path_parts and path_parts[0] in self.config.supported_versions:
            return path_parts[0]
        
        # Check header
        version_header = request.headers.get("X-API-Version")
        if version_header and version_header in self.config.supported_versions:
            return version_header
        
        # Check query parameter
        version_param = request.query_params.get("api_version")
        if version_param and version_param in self.config.supported_versions:
            return version_param
        
        return self.config.current_version
    
    def validate_version(self, version: str) -> tuple[bool, Optional[str]]:
        """Validate API version"""
        if version not in self.config.supported_versions:
            return False, f"API version '{version}' not supported"
        
        if version in self.config.deprecated_versions:
            sunset_date = self.config.sunset_dates.get(version)
            if sunset_date and datetime.utcnow() > sunset_date:
                return False, f"API version '{version}' has been sunset"
        
        return True, None


class APISecurityManager:
    """Main API security manager"""
    
    def __init__(
        self,
        rate_limit_config: Optional[RateLimitConfig] = None,
        validation_config: Optional[RequestValidationConfig] = None,
        ip_security_config: Optional[IPSecurityConfig] = None,
        api_version_config: Optional[APIVersionConfig] = None,
        enable_signature_validation: bool = False
    ):
        self.rate_limiter = EnhancedRateLimiter(
            rate_limit_config or RateLimitConfig()
        )
        self.validator = RequestValidator(
            validation_config or RequestValidationConfig()
        )
        self.ip_security_config = ip_security_config or IPSecurityConfig()
        self.api_versioning = APIVersioning(
            api_version_config or APIVersionConfig()
        )
        self.signature_validator = SignatureValidator(
            settings.secret_key
        ) if enable_signature_validation else None
    
    async def check_ip_security(
        self,
        ip_address: str
    ) -> tuple[bool, Optional[str]]:
        """Check IP-based security"""
        # Check blacklist
        if self.ip_security_config.enable_ip_blacklist:
            for blocked_ip in self.ip_security_config.ip_blacklist:
                try:
                    if ipaddress.ip_address(ip_address) in ipaddress.ip_network(blocked_ip):
                        return False, f"IP address {ip_address} is blacklisted"
                except ValueError:
                    continue
        
        # Check whitelist
        if self.ip_security_config.enable_ip_whitelist:
            allowed = False
            for allowed_ip in self.ip_security_config.ip_whitelist:
                try:
                    if ipaddress.ip_address(ip_address) in ipaddress.ip_network(allowed_ip):
                        allowed = True
                        break
                except ValueError:
                    continue
            
            if not allowed:
                return False, f"IP address {ip_address} not in whitelist"
        
        return True, None
    
    async def process_request(
        self,
        request: Request,
        identifier: str,
        organization_id: Optional[str] = None
    ) -> tuple[bool, Optional[Dict[str, Any]]]:
        """Process request through security checks"""
        # Get client IP
        client_ip = request.client.host if request.client else "unknown"
        
        # Check IP security
        ip_allowed, ip_error = await self.check_ip_security(client_ip)
        if not ip_allowed:
            return False, {"error": ip_error, "type": "ip_security"}
        
        # Validate request
        valid, validation_error = await self.validator.validate_request(request)
        if not valid:
            return False, {"error": validation_error, "type": "validation"}
        
        # Check API version
        version = self.api_versioning.get_version_from_request(request)
        version_valid, version_error = self.api_versioning.validate_version(version)
        if not version_valid:
            return False, {"error": version_error, "type": "version"}
        
        # Check signature if enabled
        if self.signature_validator:
            sig_valid, sig_error = await self.signature_validator.validate_signature(request)
            if not sig_valid:
                return False, {"error": sig_error, "type": "signature"}
        
        # Check rate limit
        rate_allowed, rate_info = await self.rate_limiter.check_rate_limit(
            identifier,
            endpoint=request.url.path,
            organization_id=organization_id,
            ip_address=client_ip if self.ip_security_config.rate_limit_by_ip else None
        )
        
        if not rate_allowed:
            return False, {
                "error": "Rate limit exceeded",
                "type": "rate_limit",
                "details": rate_info
            }
        
        return True, {
            "version": version,
            "rate_limit_info": rate_info
        }


# Middleware for API security

class APISecurityMiddleware(BaseHTTPMiddleware):
    """API security middleware"""
    
    def __init__(self, app, security_manager: APISecurityManager):
        super().__init__(app)
        self.security_manager = security_manager
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip health checks
        if request.url.path in ["/health", "/health/live", "/health/ready"]:
            return await call_next(request)
        
        # Get identifier
        identifier = self._get_identifier(request)
        organization_id = request.headers.get("X-Organization-ID")
        
        # Process security checks
        allowed, error_info = await self.security_manager.process_request(
            request,
            identifier,
            organization_id
        )
        
        if not allowed:
            return JSONResponse(
                status_code=self._get_error_status(error_info["type"]),
                content={
                    "error": error_info["error"],
                    "type": error_info["type"],
                    "details": error_info.get("details", {})
                },
                headers=self._get_error_headers(error_info)
            )
        
        # Add security headers to response
        response = await call_next(request)
        
        # Add rate limit headers
        if "rate_limit_info" in error_info:
            rate_info = error_info["rate_limit_info"]
            if "remaining" in rate_info:
                response.headers["X-RateLimit-Remaining"] = str(
                    rate_info["remaining"].get("minute", 0)
                )
        
        # Add version header
        if "version" in error_info:
            response.headers["X-API-Version"] = error_info["version"]
        
        return response
    
    def _get_identifier(self, request: Request) -> str:
        """Get identifier for rate limiting"""
        # Try to get from authentication
        if hasattr(request.state, "user_id"):
            return f"user:{request.state.user_id}"
        elif hasattr(request.state, "organization_id"):
            return f"org:{request.state.organization_id}"
        
        # Fall back to IP
        if request.client:
            return f"ip:{request.client.host}"
        
        return "anonymous"
    
    def _get_error_status(self, error_type: str) -> int:
        """Get HTTP status code for error type"""
        status_map = {
            "ip_security": 403,
            "validation": 400,
            "version": 400,
            "signature": 401,
            "rate_limit": 429
        }
        return status_map.get(error_type, 400)
    
    def _get_error_headers(self, error_info: Dict[str, Any]) -> Dict[str, str]:
        """Get error response headers"""
        headers = {}
        
        if error_info["type"] == "rate_limit":
            details = error_info.get("details", {})
            if "retry_after" in details:
                headers["Retry-After"] = str(details["retry_after"])
        
        return headers


# FastAPI dependency

def apply_api_security(
    rate_limit_config: Optional[RateLimitConfig] = None,
    validation_config: Optional[RequestValidationConfig] = None,
    ip_security_config: Optional[IPSecurityConfig] = None,
    api_version_config: Optional[APIVersionConfig] = None,
    enable_signature_validation: bool = False
):
    """Apply API security to FastAPI app"""
    def security_dependency(request: Request):
        # Security checks are handled by middleware
        # This dependency can be used for additional checks
        return True
    
    return security_dependency