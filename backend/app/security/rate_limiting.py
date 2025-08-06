"""
Advanced rate limiting with tenant-specific quotas.

This module provides:
- Tenant-based rate limiting
- API endpoint throttling
- Burst protection
- Quota management
- Rate limit analytics
"""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from uuid import UUID
from enum import Enum
import json
import logging
import asyncio
from collections import defaultdict

from redis import Redis
from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse

from ..core import settings
from .monitoring import SecurityEventLogger, SecurityEventType

logger = logging.getLogger(__name__)


class RateLimitType(str, Enum):
    """Types of rate limits."""
    GLOBAL = "global"
    PER_IP = "per_ip"
    PER_USER = "per_user"
    PER_TENANT = "per_tenant"
    PER_ENDPOINT = "per_endpoint"
    PER_API_KEY = "per_api_key"


class TenantTier(str, Enum):
    """Tenant subscription tiers."""
    FREE = "free"
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"
    CUSTOM = "custom"


# Rate limit configurations per tier
TIER_LIMITS = {
    TenantTier.FREE: {
        "requests_per_minute": 60,
        "requests_per_hour": 1000,
        "requests_per_day": 10000,
        "burst_size": 10,
        "concurrent_requests": 5,
        "data_transfer_mb_per_day": 100
    },
    TenantTier.STARTER: {
        "requests_per_minute": 300,
        "requests_per_hour": 10000,
        "requests_per_day": 100000,
        "burst_size": 50,
        "concurrent_requests": 20,
        "data_transfer_mb_per_day": 1000
    },
    TenantTier.PROFESSIONAL: {
        "requests_per_minute": 1000,
        "requests_per_hour": 50000,
        "requests_per_day": 500000,
        "burst_size": 100,
        "concurrent_requests": 50,
        "data_transfer_mb_per_day": 10000
    },
    TenantTier.ENTERPRISE: {
        "requests_per_minute": 5000,
        "requests_per_hour": 200000,
        "requests_per_day": 2000000,
        "burst_size": 500,
        "concurrent_requests": 200,
        "data_transfer_mb_per_day": 100000
    },
    TenantTier.CUSTOM: {
        # Custom limits loaded from database
    }
}


class RateLimitExceeded(Exception):
    """Rate limit exceeded exception."""
    def __init__(
        self,
        limit_type: str,
        limit: int,
        window: str,
        retry_after: int
    ):
        self.limit_type = limit_type
        self.limit = limit
        self.window = window
        self.retry_after = retry_after
        super().__init__(
            f"Rate limit exceeded: {limit} requests per {window}. "
            f"Retry after {retry_after} seconds."
        )


class RateLimiter:
    """Advanced rate limiter with multiple strategies."""
    
    def __init__(
        self,
        redis_client: Redis,
        event_logger: Optional[SecurityEventLogger] = None
    ):
        self.redis = redis_client
        self.event_logger = event_logger or SecurityEventLogger()
        self.concurrent_requests = defaultdict(int)
        self.locks = {}
    
    async def check_rate_limit(
        self,
        key: str,
        limit: int,
        window: int,
        burst_size: Optional[int] = None
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Check if request is within rate limit using sliding window.
        
        Returns:
            Tuple of (allowed, metadata)
        """
        now = datetime.utcnow().timestamp()
        window_start = now - window
        
        # Use Redis pipeline for atomic operations
        pipe = self.redis.pipeline()
        
        # Remove old entries
        pipe.zremrangebyscore(key, 0, window_start)
        
        # Count current requests
        pipe.zcard(key)
        
        # Add current request (optimistically)
        pipe.zadd(key, {str(now): now})
        
        # Set expiry
        pipe.expire(key, window + 60)  # Extra 60s buffer
        
        # Execute pipeline
        results = pipe.execute()
        current_count = results[1]
        
        # Check burst limit if specified
        if burst_size:
            burst_key = f"{key}:burst"
            burst_count = self.redis.incr(burst_key)
            
            if burst_count == 1:
                self.redis.expire(burst_key, 1)  # 1 second burst window
            
            if burst_count > burst_size:
                # Remove the optimistically added request
                self.redis.zrem(key, str(now))
                
                return False, {
                    "limit": burst_size,
                    "window": "1 second",
                    "current": burst_count,
                    "retry_after": 1,
                    "reason": "burst_limit_exceeded"
                }
        
        # Check rate limit
        if current_count > limit:
            # Remove the optimistically added request
            self.redis.zrem(key, str(now))
            
            # Calculate retry after
            oldest_request = self.redis.zrange(key, 0, 0, withscores=True)
            if oldest_request:
                retry_after = int(oldest_request[0][1] + window - now) + 1
            else:
                retry_after = window
            
            return False, {
                "limit": limit,
                "window": f"{window} seconds",
                "current": current_count,
                "retry_after": retry_after,
                "reason": "rate_limit_exceeded"
            }
        
        return True, {
            "limit": limit,
            "remaining": limit - current_count,
            "reset": int(now + window),
            "current": current_count
        }
    
    async def check_tenant_limits(
        self,
        tenant_id: UUID,
        tier: TenantTier,
        endpoint: Optional[str] = None
    ) -> Tuple[bool, Dict[str, Any]]:
        """Check all tenant-specific rate limits."""
        limits = TIER_LIMITS.get(tier, TIER_LIMITS[TenantTier.FREE])
        
        # If custom tier, load from database
        if tier == TenantTier.CUSTOM:
            limits = await self._load_custom_limits(tenant_id)
        
        # Check per-minute limit
        minute_key = f"rate_limit:tenant:{tenant_id}:minute"
        allowed, minute_meta = await self.check_rate_limit(
            minute_key,
            limits["requests_per_minute"],
            60,
            limits.get("burst_size")
        )
        
        if not allowed:
            self._log_rate_limit_exceeded(tenant_id, "minute", minute_meta)
            raise RateLimitExceeded(
                "tenant_per_minute",
                limits["requests_per_minute"],
                "minute",
                minute_meta["retry_after"]
            )
        
        # Check per-hour limit
        hour_key = f"rate_limit:tenant:{tenant_id}:hour"
        allowed, hour_meta = await self.check_rate_limit(
            hour_key,
            limits["requests_per_hour"],
            3600
        )
        
        if not allowed:
            self._log_rate_limit_exceeded(tenant_id, "hour", hour_meta)
            raise RateLimitExceeded(
                "tenant_per_hour",
                limits["requests_per_hour"],
                "hour",
                hour_meta["retry_after"]
            )
        
        # Check per-day limit
        day_key = f"rate_limit:tenant:{tenant_id}:day"
        allowed, day_meta = await self.check_rate_limit(
            day_key,
            limits["requests_per_day"],
            86400
        )
        
        if not allowed:
            self._log_rate_limit_exceeded(tenant_id, "day", day_meta)
            raise RateLimitExceeded(
                "tenant_per_day",
                limits["requests_per_day"],
                "day",
                day_meta["retry_after"]
            )
        
        # Check concurrent requests
        concurrent_key = f"concurrent:{tenant_id}"
        current_concurrent = self.concurrent_requests[str(tenant_id)]
        
        if current_concurrent >= limits["concurrent_requests"]:
            return False, {
                "limit": limits["concurrent_requests"],
                "current": current_concurrent,
                "reason": "concurrent_limit_exceeded"
            }
        
        # Check endpoint-specific limits if applicable
        if endpoint:
            endpoint_limits = await self._get_endpoint_limits(endpoint, tier)
            if endpoint_limits:
                endpoint_key = f"rate_limit:tenant:{tenant_id}:endpoint:{endpoint}"
                allowed, endpoint_meta = await self.check_rate_limit(
                    endpoint_key,
                    endpoint_limits["limit"],
                    endpoint_limits["window"]
                )
                
                if not allowed:
                    self._log_rate_limit_exceeded(
                        tenant_id,
                        f"endpoint:{endpoint}",
                        endpoint_meta
                    )
                    raise RateLimitExceeded(
                        f"endpoint_{endpoint}",
                        endpoint_limits["limit"],
                        f"{endpoint_limits['window']} seconds",
                        endpoint_meta["retry_after"]
                    )
        
        return True, {
            "tier": tier.value,
            "limits": {
                "per_minute": {
                    "limit": limits["requests_per_minute"],
                    "remaining": minute_meta["remaining"],
                    "reset": minute_meta["reset"]
                },
                "per_hour": {
                    "limit": limits["requests_per_hour"],
                    "remaining": hour_meta["remaining"],
                    "reset": hour_meta["reset"]
                },
                "per_day": {
                    "limit": limits["requests_per_day"],
                    "remaining": day_meta["remaining"],
                    "reset": day_meta["reset"]
                },
                "concurrent": {
                    "limit": limits["concurrent_requests"],
                    "current": current_concurrent
                }
            }
        }
    
    async def check_ip_limits(
        self,
        ip_address: str,
        endpoint: Optional[str] = None
    ) -> Tuple[bool, Dict[str, Any]]:
        """Check IP-based rate limits."""
        # Global IP limit
        ip_key = f"rate_limit:ip:{ip_address}"
        allowed, meta = await self.check_rate_limit(
            ip_key,
            settings.get("ip_rate_limit", 600),  # Default 600/min
            60,
            burst_size=20
        )
        
        if not allowed:
            self._log_rate_limit_exceeded(ip_address, "ip", meta)
            return False, meta
        
        # Check for suspicious activity
        if await self._is_suspicious_ip(ip_address):
            # Apply stricter limits
            strict_key = f"rate_limit:ip:strict:{ip_address}"
            allowed, meta = await self.check_rate_limit(
                strict_key,
                60,  # 60 requests per minute for suspicious IPs
                60
            )
            
            if not allowed:
                self._log_suspicious_activity(ip_address, meta)
                return False, meta
        
        return True, meta
    
    async def check_api_key_limits(
        self,
        api_key: str,
        organization_id: UUID
    ) -> Tuple[bool, Dict[str, Any]]:
        """Check API key specific limits."""
        # Get API key configuration
        key_config = await self._get_api_key_config(api_key)
        
        if not key_config:
            # Use default limits
            key_config = {
                "requests_per_minute": 1000,
                "requests_per_hour": 50000
            }
        
        # Check limits
        key_prefix = f"rate_limit:api_key:{api_key[:8]}"  # Use prefix for security
        
        # Per-minute check
        allowed, meta = await self.check_rate_limit(
            f"{key_prefix}:minute",
            key_config["requests_per_minute"],
            60
        )
        
        if not allowed:
            self._log_rate_limit_exceeded(
                organization_id,
                f"api_key:{api_key[:8]}",
                meta
            )
            return False, meta
        
        return True, meta
    
    async def track_concurrent_request(
        self,
        tenant_id: UUID,
        increment: bool = True
    ):
        """Track concurrent requests for a tenant."""
        key = str(tenant_id)
        
        if increment:
            self.concurrent_requests[key] += 1
        else:
            self.concurrent_requests[key] = max(0, self.concurrent_requests[key] - 1)
    
    def get_rate_limit_headers(self, metadata: Dict[str, Any]) -> Dict[str, str]:
        """Get rate limit headers for response."""
        headers = {}
        
        if "limit" in metadata:
            headers["X-RateLimit-Limit"] = str(metadata["limit"])
        
        if "remaining" in metadata:
            headers["X-RateLimit-Remaining"] = str(metadata["remaining"])
        
        if "reset" in metadata:
            headers["X-RateLimit-Reset"] = str(metadata["reset"])
        
        if "retry_after" in metadata:
            headers["Retry-After"] = str(metadata["retry_after"])
        
        return headers
    
    async def get_usage_analytics(
        self,
        tenant_id: UUID,
        period: str = "hour"
    ) -> Dict[str, Any]:
        """Get rate limit usage analytics for a tenant."""
        analytics = {
            "tenant_id": str(tenant_id),
            "period": period,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Get current usage
        if period == "minute":
            key = f"rate_limit:tenant:{tenant_id}:minute"
            window = 60
        elif period == "hour":
            key = f"rate_limit:tenant:{tenant_id}:hour"
            window = 3600
        elif period == "day":
            key = f"rate_limit:tenant:{tenant_id}:day"
            window = 86400
        else:
            raise ValueError(f"Invalid period: {period}")
        
        # Get request count
        now = datetime.utcnow().timestamp()
        window_start = now - window
        count = self.redis.zcount(key, window_start, now)
        
        # Get tier and limits
        tier = await self._get_tenant_tier(tenant_id)
        limits = TIER_LIMITS.get(tier, TIER_LIMITS[TenantTier.FREE])
        
        analytics["usage"] = {
            "current_requests": count,
            "limit": limits[f"requests_per_{period}"],
            "percentage_used": (count / limits[f"requests_per_{period}"]) * 100,
            "remaining": max(0, limits[f"requests_per_{period}"] - count)
        }
        
        # Get historical data
        analytics["history"] = await self._get_usage_history(tenant_id, period)
        
        # Get violations
        analytics["violations"] = await self._get_rate_limit_violations(
            tenant_id,
            datetime.utcnow() - timedelta(days=7)
        )
        
        return analytics
    
    async def _load_custom_limits(self, tenant_id: UUID) -> Dict[str, Any]:
        """Load custom rate limits for a tenant."""
        # TODO: Load from database
        return TIER_LIMITS[TenantTier.ENTERPRISE]
    
    async def _get_endpoint_limits(
        self,
        endpoint: str,
        tier: TenantTier
    ) -> Optional[Dict[str, Any]]:
        """Get endpoint-specific rate limits."""
        # Define endpoint-specific limits
        endpoint_limits = {
            "/api/data/export": {
                TenantTier.FREE: {"limit": 10, "window": 3600},
                TenantTier.STARTER: {"limit": 50, "window": 3600},
                TenantTier.PROFESSIONAL: {"limit": 200, "window": 3600},
                TenantTier.ENTERPRISE: {"limit": 1000, "window": 3600}
            },
            "/api/analytics/report": {
                TenantTier.FREE: {"limit": 5, "window": 3600},
                TenantTier.STARTER: {"limit": 20, "window": 3600},
                TenantTier.PROFESSIONAL: {"limit": 100, "window": 3600},
                TenantTier.ENTERPRISE: {"limit": 500, "window": 3600}
            }
        }
        
        if endpoint in endpoint_limits:
            return endpoint_limits[endpoint].get(tier)
        
        return None
    
    async def _is_suspicious_ip(self, ip_address: str) -> bool:
        """Check if IP is suspicious based on behavior."""
        # Check if IP is in blocklist
        if self.redis.sismember("blocked_ips", ip_address):
            return True
        
        # Check recent failures
        failures_key = f"auth_failures:{ip_address}"
        failures = self.redis.get(failures_key)
        if failures and int(failures) > 10:
            return True
        
        # Check for scanning behavior
        endpoints_key = f"ip_endpoints:{ip_address}"
        endpoint_count = self.redis.scard(endpoints_key)
        if endpoint_count > 50:  # Accessing too many different endpoints
            return True
        
        return False
    
    async def _get_api_key_config(self, api_key: str) -> Optional[Dict[str, Any]]:
        """Get API key configuration."""
        # TODO: Load from database
        return None
    
    async def _get_tenant_tier(self, tenant_id: UUID) -> TenantTier:
        """Get tenant subscription tier."""
        # TODO: Load from database
        tier_value = self.redis.get(f"tenant_tier:{tenant_id}")
        if tier_value:
            return TenantTier(tier_value.decode())
        return TenantTier.FREE
    
    async def _get_usage_history(
        self,
        tenant_id: UUID,
        period: str
    ) -> List[Dict[str, Any]]:
        """Get historical usage data."""
        # TODO: Implement historical data retrieval
        return []
    
    async def _get_rate_limit_violations(
        self,
        tenant_id: UUID,
        since: datetime
    ) -> List[Dict[str, Any]]:
        """Get rate limit violations for a tenant."""
        # TODO: Query from audit logs
        return []
    
    def _log_rate_limit_exceeded(
        self,
        identifier: Any,
        limit_type: str,
        metadata: Dict[str, Any]
    ):
        """Log rate limit exceeded event."""
        self.event_logger.log_event(
            SecurityEventType.RATE_LIMIT_EXCEEDED,
            organization_id=identifier if isinstance(identifier, UUID) else None,
            details={
                "identifier": str(identifier),
                "limit_type": limit_type,
                "metadata": metadata
            }
        )
    
    def _log_suspicious_activity(
        self,
        ip_address: str,
        metadata: Dict[str, Any]
    ):
        """Log suspicious activity."""
        self.event_logger.log_event(
            SecurityEventType.SUSPICIOUS_ACTIVITY,
            details={
                "ip_address": ip_address,
                "reason": "rate_limit_abuse",
                "metadata": metadata
            }
        )


class RateLimitMiddleware:
    """FastAPI middleware for rate limiting."""
    
    def __init__(
        self,
        app,
        redis_client: Redis,
        enable_tenant_limits: bool = True,
        enable_ip_limits: bool = True
    ):
        self.app = app
        self.rate_limiter = RateLimiter(redis_client)
        self.enable_tenant_limits = enable_tenant_limits
        self.enable_ip_limits = enable_ip_limits
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            request = Request(scope, receive)
            
            # Extract identifiers
            ip_address = request.client.host if request.client else "unknown"
            path = request.url.path
            
            try:
                # Check IP limits
                if self.enable_ip_limits:
                    allowed, ip_meta = await self.rate_limiter.check_ip_limits(
                        ip_address,
                        path
                    )
                    
                    if not allowed:
                        response = JSONResponse(
                            status_code=429,
                            content={
                                "error": "Rate limit exceeded",
                                "details": ip_meta
                            },
                            headers=self.rate_limiter.get_rate_limit_headers(ip_meta)
                        )
                        await response(scope, receive, send)
                        return
                
                # Check tenant limits if authenticated
                if self.enable_tenant_limits and hasattr(request.state, "organization_id"):
                    tenant_id = request.state.organization_id
                    tier = await self.rate_limiter._get_tenant_tier(tenant_id)
                    
                    # Track concurrent request
                    await self.rate_limiter.track_concurrent_request(
                        tenant_id,
                        increment=True
                    )
                    
                    try:
                        allowed, tenant_meta = await self.rate_limiter.check_tenant_limits(
                            tenant_id,
                            tier,
                            path
                        )
                        
                        # Add rate limit headers to response
                        async def send_wrapper(message):
                            if message["type"] == "http.response.start":
                                headers = dict(message.get("headers", []))
                                
                                # Add rate limit headers
                                rate_headers = self.rate_limiter.get_rate_limit_headers(
                                    tenant_meta.get("limits", {}).get("per_minute", {})
                                )
                                
                                for key, value in rate_headers.items():
                                    headers[key.encode()] = value.encode()
                                
                                message["headers"] = list(headers.items())
                            
                            await send(message)
                        
                        await self.app(scope, receive, send_wrapper)
                        
                    except RateLimitExceeded as e:
                        response = JSONResponse(
                            status_code=429,
                            content={
                                "error": str(e),
                                "limit_type": e.limit_type,
                                "retry_after": e.retry_after
                            },
                            headers={"Retry-After": str(e.retry_after)}
                        )
                        await response(scope, receive, send)
                        
                    finally:
                        # Decrement concurrent request count
                        await self.rate_limiter.track_concurrent_request(
                            tenant_id,
                            increment=False
                        )
                else:
                    await self.app(scope, receive, send)
                    
            except Exception as e:
                logger.error(f"Rate limit middleware error: {e}")
                await self.app(scope, receive, send)
        else:
            await self.app(scope, receive, send)


# Utility functions

def get_tenant_rate_limits(tier: TenantTier) -> Dict[str, Any]:
    """Get rate limits for a tenant tier."""
    return TIER_LIMITS.get(tier, TIER_LIMITS[TenantTier.FREE])


def calculate_retry_after(
    current_count: int,
    limit: int,
    window: int
) -> int:
    """Calculate retry-after seconds."""
    if current_count <= limit:
        return 0
    
    # Simple calculation - could be more sophisticated
    overflow = current_count - limit
    retry_after = min(window, overflow * 2)
    
    return retry_after