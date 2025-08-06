"""
Advanced Rate Limiting and API Security Module

This module provides comprehensive rate limiting capabilities including:
- Redis-based distributed rate limiting
- Organization-specific limits
- IP-based global limits
- Concurrent request limiting
- Request size validation
- Abuse detection and blocking
- Security event logging
"""

import asyncio
import json
import time
import hashlib
import logging
from typing import Dict, List, Optional, Tuple, Union, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum

import redis.asyncio as redis
from fastapi import HTTPException, Request
from pydantic import BaseModel


logger = logging.getLogger(__name__)


class RateLimitType(str, Enum):
    """Rate limit types."""
    GLOBAL = "global"
    ORGANIZATION = "organization"
    ENDPOINT = "endpoint"
    USER = "user"
    AUTHENTICATION = "auth"


class SecurityEventType(str, Enum):
    """Security event types."""
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    LARGE_PAYLOAD = "large_payload"
    CONCURRENT_LIMIT_EXCEEDED = "concurrent_limit_exceeded"
    IP_BLOCKED = "ip_blocked"
    REPLAY_ATTACK = "replay_attack"


@dataclass
class RateLimit:
    """Rate limit configuration."""
    requests: int
    window_seconds: int
    burst_allowance: int = 0
    block_duration_seconds: int = 300  # 5 minutes default


@dataclass
class SecurityEvent:
    """Security event data structure."""
    event_type: SecurityEventType
    client_id: str
    ip_address: str
    user_agent: Optional[str]
    endpoint: str
    timestamp: datetime
    details: Dict[str, Any]
    severity: str = "medium"


class OrganizationTier(str, Enum):
    """Organization tiers with different rate limits."""
    FREE = "free"
    BASIC = "basic"
    PREMIUM = "premium"
    ENTERPRISE = "enterprise"


class RateLimitConfig(BaseModel):
    """Rate limiting configuration."""
    
    # Global rate limits (per IP)
    global_limits: Dict[str, RateLimit] = {
        "default": RateLimit(requests=1000, window_seconds=3600),  # 1000/hour
        "auth": RateLimit(requests=5, window_seconds=300, block_duration_seconds=900),  # 5/5min
        "strict": RateLimit(requests=100, window_seconds=3600),  # 100/hour for suspicious IPs
    }
    
    # Organization-specific limits by tier
    organization_limits: Dict[OrganizationTier, RateLimit] = {
        OrganizationTier.FREE: RateLimit(requests=100, window_seconds=3600),  # 100/hour
        OrganizationTier.BASIC: RateLimit(requests=1000, window_seconds=3600),  # 1000/hour
        OrganizationTier.PREMIUM: RateLimit(requests=5000, window_seconds=3600),  # 5000/hour
        OrganizationTier.ENTERPRISE: RateLimit(requests=50000, window_seconds=3600),  # 50k/hour
    }
    
    # Endpoint-specific limits
    endpoint_limits: Dict[str, RateLimit] = {
        "/admin/login": RateLimit(requests=5, window_seconds=300, block_duration_seconds=900),
        "/orgs/": RateLimit(requests=10, window_seconds=3600),  # Org creation
    }
    
    # Request size limits (bytes)
    max_request_size: int = 10 * 1024 * 1024  # 10MB
    max_json_payload_size: int = 1024 * 1024  # 1MB for JSON
    
    # Concurrent request limits
    max_concurrent_requests_per_ip: int = 10
    max_concurrent_requests_per_org: int = 50
    
    # Abuse detection thresholds
    suspicious_activity_threshold: int = 50  # requests in 60 seconds
    auto_block_threshold: int = 100  # requests in 60 seconds
    
    # IP blocking
    blocked_ip_duration_seconds: int = 3600  # 1 hour
    
    # Health check exclusions
    excluded_paths: List[str] = [
        "/health", "/health/detailed", "/docs", "/redoc", "/openapi.json"
    ]


class AdvancedRateLimiter:
    """
    Advanced rate limiter with Redis backend and comprehensive security features.
    """
    
    def __init__(
        self,
        redis_client: redis.Redis,
        config: Optional[RateLimitConfig] = None,
        key_prefix: str = "rate_limit:",
        enable_logging: bool = True
    ):
        self.redis = redis_client
        self.config = config or RateLimitConfig()
        self.key_prefix = key_prefix
        self.enable_logging = enable_logging
        
        # Lua scripts for atomic operations
        self._init_lua_scripts()
    
    def _init_lua_scripts(self):
        """Initialize Lua scripts for atomic Redis operations."""
        
        # Sliding window rate limiting script
        self.sliding_window_script = """
        local key = KEYS[1]
        local window = tonumber(ARGV[1])
        local limit = tonumber(ARGV[2])
        local now = tonumber(ARGV[3])
        local expire = tonumber(ARGV[4])
        
        -- Remove expired entries
        redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
        
        -- Count current requests
        local current = redis.call('ZCARD', key)
        
        if current < limit then
            -- Add current request
            redis.call('ZADD', key, now, now .. ':' .. math.random())
            redis.call('EXPIRE', key, expire)
            return {1, limit - current - 1, now + window}
        else
            return {0, 0, now + window}
        end
        """
        
        # Concurrent request tracking script
        self.concurrent_script = """
        local key = KEYS[1]
        local limit = tonumber(ARGV[1])
        local expire = tonumber(ARGV[2])
        local request_id = ARGV[3]
        
        local current = redis.call('SCARD', key)
        
        if current < limit then
            redis.call('SADD', key, request_id)
            redis.call('EXPIRE', key, expire)
            return {1, limit - current - 1}
        else
            return {0, 0}
        end
        """
        
        # Release concurrent request script
        self.release_concurrent_script = """
        local key = KEYS[1]
        local request_id = ARGV[1]
        
        return redis.call('SREM', key, request_id)
        """
    
    async def check_rate_limit(
        self,
        client_id: str,
        limit_type: RateLimitType,
        rate_limit: RateLimit,
        endpoint: Optional[str] = None
    ) -> Tuple[bool, int, int]:
        """
        Check if request is within rate limit.
        
        Args:
            client_id: Unique client identifier
            limit_type: Type of rate limit to check
            rate_limit: Rate limit configuration
            endpoint: Optional endpoint for logging
            
        Returns:
            Tuple of (allowed, remaining_requests, reset_timestamp)
        """
        key = f"{self.key_prefix}{limit_type}:{client_id}"
        now = int(time.time())
        
        try:
            result = await self.redis.eval(
                self.sliding_window_script,
                1,
                key,
                rate_limit.window_seconds,
                rate_limit.requests,
                now,
                rate_limit.window_seconds + 60  # Key expiry buffer
            )
            
            allowed, remaining, reset_time = result
            
            if not allowed and self.enable_logging:
                await self._log_security_event(
                    SecurityEvent(
                        event_type=SecurityEventType.RATE_LIMIT_EXCEEDED,
                        client_id=client_id,
                        ip_address=client_id.split(":")[-1] if ":" in client_id else client_id,
                        user_agent=None,
                        endpoint=endpoint or "unknown",
                        timestamp=datetime.now(),
                        details={
                            "limit_type": limit_type,
                            "limit": rate_limit.requests,
                            "window": rate_limit.window_seconds,
                            "reset_time": reset_time
                        }
                    )
                )
            
            return bool(allowed), remaining, reset_time
            
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            # Fail open for availability, but log the error
            return True, rate_limit.requests, now + rate_limit.window_seconds
    
    async def check_concurrent_limit(
        self,
        client_id: str,
        limit: int,
        request_id: str,
        expire_seconds: int = 300
    ) -> Tuple[bool, int]:
        """
        Check and reserve concurrent request slot.
        
        Args:
            client_id: Client identifier
            limit: Maximum concurrent requests
            request_id: Unique request identifier
            expire_seconds: Expiry time for tracking
            
        Returns:
            Tuple of (allowed, remaining_slots)
        """
        key = f"{self.key_prefix}concurrent:{client_id}"
        
        try:
            result = await self.redis.eval(
                self.concurrent_script,
                1,
                key,
                limit,
                expire_seconds,
                request_id
            )
            
            allowed, remaining = result
            return bool(allowed), remaining
            
        except Exception as e:
            logger.error(f"Concurrent limit check failed: {e}")
            return True, limit  # Fail open
    
    async def release_concurrent_slot(self, client_id: str, request_id: str):
        """Release a concurrent request slot."""
        key = f"{self.key_prefix}concurrent:{client_id}"
        
        try:
            await self.redis.eval(
                self.release_concurrent_script,
                1,
                key,
                request_id
            )
        except Exception as e:
            logger.error(f"Failed to release concurrent slot: {e}")
    
    async def is_ip_blocked(self, ip_address: str) -> bool:
        """Check if IP address is blocked."""
        key = f"{self.key_prefix}blocked_ip:{ip_address}"
        
        try:
            blocked_until = await self.redis.get(key)
            if blocked_until:
                blocked_until_time = int(blocked_until)
                if time.time() < blocked_until_time:
                    return True
                else:
                    # Block expired, remove it
                    await self.redis.delete(key)
            return False
        except Exception as e:
            logger.error(f"IP block check failed: {e}")
            return False
    
    async def block_ip(self, ip_address: str, duration_seconds: Optional[int] = None):
        """Block an IP address for suspicious activity."""
        duration = duration_seconds or self.config.blocked_ip_duration_seconds
        key = f"{self.key_prefix}blocked_ip:{ip_address}"
        blocked_until = int(time.time()) + duration
        
        try:
            await self.redis.setex(key, duration, str(blocked_until))
            
            if self.enable_logging:
                await self._log_security_event(
                    SecurityEvent(
                        event_type=SecurityEventType.IP_BLOCKED,
                        client_id=ip_address,
                        ip_address=ip_address,
                        user_agent=None,
                        endpoint="security",
                        timestamp=datetime.now(),
                        details={
                            "duration_seconds": duration,
                            "blocked_until": blocked_until
                        },
                        severity="high"
                    )
                )
            
            logger.warning(f"Blocked IP {ip_address} for {duration} seconds")
            
        except Exception as e:
            logger.error(f"Failed to block IP {ip_address}: {e}")
    
    async def detect_suspicious_activity(
        self,
        ip_address: str,
        endpoint: str,
        time_window: int = 60
    ) -> bool:
        """
        Detect suspicious activity patterns.
        
        Args:
            ip_address: Client IP address
            endpoint: Accessed endpoint
            time_window: Time window in seconds to analyze
            
        Returns:
            True if suspicious activity detected
        """
        key = f"{self.key_prefix}activity:{ip_address}"
        now = int(time.time())
        
        try:
            # Count requests in the last time_window
            count = await self.redis.zcount(
                key,
                now - time_window,
                now
            )
            
            # Check thresholds
            if count >= self.config.auto_block_threshold:
                await self.block_ip(ip_address)
                return True
            elif count >= self.config.suspicious_activity_threshold:
                if self.enable_logging:
                    await self._log_security_event(
                        SecurityEvent(
                            event_type=SecurityEventType.SUSPICIOUS_ACTIVITY,
                            client_id=ip_address,
                            ip_address=ip_address,
                            user_agent=None,
                            endpoint=endpoint,
                            timestamp=datetime.now(),
                            details={
                                "request_count": count,
                                "time_window": time_window,
                                "threshold": self.config.suspicious_activity_threshold
                            },
                            severity="medium"
                        )
                    )
                return True
            
            # Track this request
            await self.redis.zadd(
                key,
                {f"{now}:{endpoint}": now}
            )
            await self.redis.expire(key, time_window + 60)
            
            return False
            
        except Exception as e:
            logger.error(f"Suspicious activity detection failed: {e}")
            return False
    
    async def validate_request_size(
        self,
        request: Request,
        max_size: Optional[int] = None
    ) -> bool:
        """
        Validate request size limits.
        
        Args:
            request: FastAPI request object
            max_size: Maximum allowed size (uses config default if None)
            
        Returns:
            True if request size is acceptable
        """
        max_size = max_size or self.config.max_request_size
        
        try:
            content_length = request.headers.get("content-length")
            if content_length:
                size = int(content_length)
                if size > max_size:
                    if self.enable_logging:
                        client_ip = self._get_client_ip(request)
                        await self._log_security_event(
                            SecurityEvent(
                                event_type=SecurityEventType.LARGE_PAYLOAD,
                                client_id=client_ip,
                                ip_address=client_ip,
                                user_agent=request.headers.get("user-agent"),
                                endpoint=str(request.url.path),
                                timestamp=datetime.now(),
                                details={
                                    "content_length": size,
                                    "max_allowed": max_size
                                },
                                severity="medium"
                            )
                        )
                    return False
            return True
            
        except (ValueError, TypeError) as e:
            logger.warning(f"Invalid content-length header: {e}")
            return True  # Allow if we can't determine size
    
    async def validate_request_timestamp(
        self,
        timestamp: Optional[str],
        tolerance_seconds: int = 300
    ) -> bool:
        """
        Validate request timestamp to prevent replay attacks.
        
        Args:
            timestamp: Request timestamp (ISO format or Unix timestamp)
            tolerance_seconds: Allowed time difference
            
        Returns:
            True if timestamp is valid
        """
        if not timestamp:
            return True  # Optional validation
        
        try:
            # Try parsing as Unix timestamp first
            try:
                request_time = float(timestamp)
                request_datetime = datetime.fromtimestamp(request_time)
            except ValueError:
                # Try parsing as ISO format
                request_datetime = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            
            now = datetime.now()
            time_diff = abs((now - request_datetime).total_seconds())
            
            if time_diff > tolerance_seconds:
                return False
            
            return True
            
        except (ValueError, TypeError) as e:
            logger.warning(f"Invalid timestamp format: {e}")
            return False
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request."""
        # Check for forwarded headers (in order of preference)
        forwarded_headers = [
            "cf-connecting-ip",  # Cloudflare
            "x-real-ip",         # Nginx
            "x-forwarded-for",   # Standard
            "x-client-ip",       # Some proxies
        ]
        
        for header in forwarded_headers:
            ip = request.headers.get(header)
            if ip:
                # Take the first IP if multiple are present
                return ip.split(",")[0].strip()
        
        # Fallback to request client
        return request.client.host if request.client else "unknown"
    
    def _get_organization_tier(self, org_id: str) -> OrganizationTier:
        """
        Get organization tier (placeholder - should integrate with your org model).
        
        Args:
            org_id: Organization ID
            
        Returns:
            Organization tier
        """
        # TODO: Integrate with actual organization model
        # For now, return FREE as default
        return OrganizationTier.FREE
    
    async def _log_security_event(self, event: SecurityEvent):
        """Log security event to Redis and application logs."""
        try:
            # Store in Redis for monitoring
            key = f"{self.key_prefix}events:{event.client_id}:{int(time.time())}"
            await self.redis.setex(
                key,
                86400,  # 24 hours
                json.dumps(asdict(event), default=str)
            )
            
            # Log to application logger
            logger.warning(
                f"Security Event: {event.event_type} from {event.ip_address} "
                f"on {event.endpoint} - {event.details}"
            )
            
        except Exception as e:
            logger.error(f"Failed to log security event: {e}")
    
    async def get_rate_limit_status(
        self,
        client_id: str,
        limit_type: RateLimitType
    ) -> Dict[str, Any]:
        """Get current rate limit status for a client."""
        key = f"{self.key_prefix}{limit_type}:{client_id}"
        now = int(time.time())
        
        try:
            # Get current count
            count = await self.redis.zcount(key, now - 3600, now)  # Last hour
            
            # Get TTL
            ttl = await self.redis.ttl(key)
            
            return {
                "client_id": client_id,
                "limit_type": limit_type,
                "current_count": count,
                "ttl_seconds": ttl,
                "status": "active" if count > 0 else "inactive"
            }
            
        except Exception as e:
            logger.error(f"Failed to get rate limit status: {e}")
            return {
                "client_id": client_id,
                "limit_type": limit_type,
                "error": str(e)
            }
    
    async def reset_rate_limit(
        self,
        client_id: str,
        limit_type: RateLimitType
    ) -> bool:
        """Reset rate limit for a client (admin function)."""
        key = f"{self.key_prefix}{limit_type}:{client_id}"
        
        try:
            deleted = await self.redis.delete(key)
            logger.info(f"Reset rate limit for {client_id}:{limit_type}")
            return deleted > 0
        except Exception as e:
            logger.error(f"Failed to reset rate limit: {e}")
            return False
    
    async def cleanup_expired_data(self):
        """Clean up expired rate limit data (maintenance function)."""
        try:
            now = int(time.time())
            
            # Clean up sliding window data
            pattern = f"{self.key_prefix}*"
            async for key in self.redis.scan_iter(match=pattern):
                if key.endswith(b':activity') or key.endswith(b':concurrent'):
                    continue  # These have their own expiry
                
                # Remove old entries from sorted sets
                await self.redis.zremrangebyscore(key, 0, now - 7200)  # 2 hours old
            
            logger.info("Completed rate limit data cleanup")
            
        except Exception as e:
            logger.error(f"Rate limit cleanup failed: {e}")


# Rate limiter instance (will be initialized by the middleware)
rate_limiter: Optional[AdvancedRateLimiter] = None


def get_rate_limiter() -> AdvancedRateLimiter:
    """Get the global rate limiter instance."""
    if rate_limiter is None:
        raise RuntimeError("Rate limiter not initialized")
    return rate_limiter


def init_rate_limiter(redis_client: redis.Redis, config: Optional[RateLimitConfig] = None):
    """Initialize the global rate limiter instance."""
    global rate_limiter
    rate_limiter = AdvancedRateLimiter(redis_client, config)
    return rate_limiter