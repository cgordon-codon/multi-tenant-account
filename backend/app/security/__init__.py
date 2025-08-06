"""
Security package for the multi-tenant SaaS application.

This package provides advanced security features including:
- Rate limiting with Redis backend
- API security middleware
- Request validation
- Abuse detection
- Security event logging
"""

from .rate_limiter import (
    AdvancedRateLimiter,
    RateLimitConfig,
    RateLimitType,
    SecurityEventType,
    OrganizationTier,
    get_rate_limiter,
    init_rate_limiter
)

from .middleware import (
    AdvancedSecurityMiddleware,
    SecurityConfig,
    get_redis_client
)

from .config import (
    SecuritySettings,
    SecurityConfigManager,
    get_security_config,
    init_security_config
)

from .integration import (
    add_security_to_app,
    add_security_api_routes,
    SecurityIntegration,
    log_alert_handler,
    email_alert_handler,
    webhook_alert_handler
)

__all__ = [
    "AdvancedRateLimiter",
    "RateLimitConfig", 
    "RateLimitType",
    "SecurityEventType",
    "OrganizationTier",
    "get_rate_limiter",
    "init_rate_limiter",
    "AdvancedSecurityMiddleware",
    "SecurityConfig",
    "get_redis_client",
    "SecuritySettings",
    "SecurityConfigManager",
    "get_security_config",
    "init_security_config",
    "add_security_to_app",
    "add_security_api_routes",
    "SecurityIntegration",
    "log_alert_handler",
    "email_alert_handler",
    "webhook_alert_handler"
]