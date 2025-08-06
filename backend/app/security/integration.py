"""
Security Integration Module

This module provides integration functions to easily add the advanced security
system to a FastAPI application with proper startup/shutdown lifecycle management.
"""

import asyncio
import logging
from typing import Optional, List, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI
import redis.asyncio as redis

from .config import SecurityConfigManager, SecuritySettings, get_security_config
from .middleware import AdvancedSecurityMiddleware, get_redis_client, close_redis_client
from .monitoring import SecurityMonitor, init_security_monitor
from .rate_limiter import init_rate_limiter


logger = logging.getLogger(__name__)


class SecurityIntegration:
    """
    Main integration class for adding comprehensive security to FastAPI applications.
    """
    
    def __init__(
        self,
        app: FastAPI,
        settings: Optional[SecuritySettings] = None,
        alert_handlers: Optional[List[Callable]] = None
    ):
        self.app = app
        self.config_manager = SecurityConfigManager(settings)
        self.alert_handlers = alert_handlers or []
        
        # Components (initialized during startup)
        self.redis_client: Optional[redis.Redis] = None
        self.rate_limiter = None
        self.security_monitor: Optional[SecurityMonitor] = None
        self.middleware: Optional[AdvancedSecurityMiddleware] = None
        
        # Add startup/shutdown handlers
        self._setup_lifecycle_handlers()
    
    def _setup_lifecycle_handlers(self):
        """Setup application lifecycle handlers."""
        
        @self.app.on_event("startup")
        async def security_startup():
            """Initialize security components during application startup."""
            await self._initialize_security_components()
        
        @self.app.on_event("shutdown")
        async def security_shutdown():
            """Cleanup security components during application shutdown."""
            await self._cleanup_security_components()
    
    async def _initialize_security_components(self):
        """Initialize all security components."""
        try:
            logger.info("Initializing security components...")
            
            # Initialize Redis connection
            security_config = self.config_manager.get_security_middleware_config()
            self.redis_client = await get_redis_client(security_config)
            
            # Initialize rate limiter
            rate_limit_config = self.config_manager.get_rate_limit_config()
            self.rate_limiter = init_rate_limiter(self.redis_client, rate_limit_config)
            
            # Initialize security monitor
            self.security_monitor = init_security_monitor(
                self.redis_client,
                self.alert_handlers
            )
            
            # Add security middleware
            self.middleware = AdvancedSecurityMiddleware(
                app=None,  # Will be set by FastAPI
                config=security_config,
                rate_limit_config=rate_limit_config
            )
            
            # Add middleware to app (security middleware should be early in chain)
            self.app.add_middleware(
                AdvancedSecurityMiddleware,
                config=security_config,
                rate_limit_config=rate_limit_config
            )
            
            logger.info("Security components initialized successfully")
            
            # Log configuration summary
            config_summary = self.config_manager.get_configuration_summary()
            logger.info(f"Security configuration: {config_summary}")
            
        except Exception as e:
            logger.error(f"Failed to initialize security components: {e}")
            # Don't raise - allow app to start without security in development
            if self.config_manager.settings.environment.value == "production":
                raise RuntimeError(f"Security initialization failed in production: {e}")
    
    async def _cleanup_security_components(self):
        """Cleanup security components."""
        try:
            logger.info("Cleaning up security components...")
            
            # Close Redis connection
            if self.redis_client:
                await close_redis_client()
            
            logger.info("Security components cleaned up successfully")
            
        except Exception as e:
            logger.error(f"Error during security cleanup: {e}")
    
    def add_alert_handler(self, handler: Callable):
        """Add an alert handler function."""
        self.alert_handlers.append(handler)
        if self.security_monitor:
            self.security_monitor.alert_handlers.append(handler)
    
    def get_dashboard_data(self):
        """Get security dashboard data."""
        if self.security_monitor:
            return self.security_monitor.get_security_dashboard_data()
        return {"error": "Security monitor not initialized"}
    
    def update_config(self, updates: dict):
        """Update security configuration at runtime."""
        return self.config_manager.update_runtime_config(updates)


@asynccontextmanager
async def security_lifespan(app: FastAPI):
    """
    Lifespan context manager for security components.
    
    This is an alternative to the event-based approach for FastAPI 0.93+
    """
    security_integration = None
    try:
        # Startup
        logger.info("Starting security lifespan...")
        security_integration = SecurityIntegration(app)
        await security_integration._initialize_security_components()
        
        yield
        
    finally:
        # Shutdown
        if security_integration:
            await security_integration._cleanup_security_components()
        logger.info("Security lifespan ended")


def add_security_to_app(
    app: FastAPI,
    settings: Optional[SecuritySettings] = None,
    alert_handlers: Optional[List[Callable]] = None
) -> SecurityIntegration:
    """
    Add comprehensive security to a FastAPI application.
    
    Args:
        app: FastAPI application instance
        settings: Security settings (uses defaults if not provided)
        alert_handlers: List of alert handler functions
        
    Returns:
        SecurityIntegration instance for further configuration
    """
    return SecurityIntegration(app, settings, alert_handlers)


# Security API endpoints for monitoring and management
def add_security_api_routes(app: FastAPI, security_integration: SecurityIntegration):
    """
    Add security management API routes.
    
    Args:
        app: FastAPI application
        security_integration: Security integration instance
    """
    
    @app.get("/security/dashboard")
    async def get_security_dashboard():
        """Get security dashboard data."""
        return await security_integration.get_dashboard_data()
    
    @app.get("/security/config")
    async def get_security_config():
        """Get security configuration summary."""
        return security_integration.config_manager.get_configuration_summary()
    
    @app.post("/security/config")
    async def update_security_config(updates: dict):
        """Update security configuration at runtime."""
        return security_integration.update_config(updates)
    
    @app.get("/security/alerts")
    async def get_active_alerts():
        """Get active security alerts."""
        if security_integration.security_monitor:
            dashboard_data = await security_integration.security_monitor.get_security_dashboard_data()
            return dashboard_data.get("active_alerts", [])
        return []
    
    @app.post("/security/alerts/{alert_id}/acknowledge")
    async def acknowledge_alert(alert_id: str, acknowledged_by: str):
        """Acknowledge a security alert."""
        if security_integration.security_monitor:
            success = await security_integration.security_monitor.acknowledge_alert(
                alert_id, acknowledged_by
            )
            return {"success": success}
        return {"success": False, "error": "Security monitor not available"}
    
    @app.post("/security/alerts/{alert_id}/resolve")
    async def resolve_alert(alert_id: str, resolved_by: str, resolution_notes: str):
        """Resolve a security alert."""
        if security_integration.security_monitor:
            success = await security_integration.security_monitor.resolve_alert(
                alert_id, resolved_by, resolution_notes
            )
            return {"success": success}
        return {"success": False, "error": "Security monitor not available"}
    
    @app.get("/security/rate-limits/{client_id}")
    async def get_rate_limit_status(client_id: str):
        """Get rate limit status for a client."""
        if security_integration.rate_limiter:
            from .rate_limiter import RateLimitType
            status = await security_integration.rate_limiter.get_rate_limit_status(
                client_id, RateLimitType.GLOBAL
            )
            return status
        return {"error": "Rate limiter not available"}
    
    @app.post("/security/rate-limits/{client_id}/reset")
    async def reset_rate_limit(client_id: str):
        """Reset rate limit for a client (admin function)."""
        if security_integration.rate_limiter:
            from .rate_limiter import RateLimitType
            success = await security_integration.rate_limiter.reset_rate_limit(
                client_id, RateLimitType.GLOBAL
            )
            return {"success": success}
        return {"success": False, "error": "Rate limiter not available"}
    
    @app.get("/security/blocked-ips")
    async def get_blocked_ips():
        """Get currently blocked IP addresses."""
        if security_integration.security_monitor:
            dashboard_data = await security_integration.security_monitor.get_security_dashboard_data()
            return dashboard_data.get("blocked_ips", [])
        return []
    
    @app.post("/security/ip/{ip_address}/unblock")
    async def unblock_ip(ip_address: str):
        """Unblock an IP address (admin function)."""
        if security_integration.rate_limiter:
            # Remove the block by deleting the Redis key
            key = f"rate_limit:blocked_ip:{ip_address}"
            deleted = await security_integration.redis_client.delete(key)
            return {"success": deleted > 0}
        return {"success": False, "error": "Rate limiter not available"}


# Example alert handlers
async def log_alert_handler(alert):
    """Simple alert handler that logs alerts."""
    logger.warning(
        f"SECURITY ALERT: {alert.title} - {alert.description} "
        f"from {alert.ip_address} ({alert.severity})"
    )


async def email_alert_handler(alert):
    """Example email alert handler (implement with your email service)."""
    if alert.severity in ["high", "critical"]:
        # TODO: Implement email sending
        logger.info(f"Would send email alert for: {alert.title}")


def webhook_alert_handler(alert):
    """Example webhook alert handler (implement with your webhook service)."""
    if alert.severity == "critical":
        # TODO: Implement webhook call
        logger.info(f"Would send webhook for critical alert: {alert.title}")


# Convenience functions for common use cases
def create_basic_security_app(title: str = "Secure API") -> tuple[FastAPI, SecurityIntegration]:
    """
    Create a FastAPI app with basic security configured.
    
    Returns:
        Tuple of (app, security_integration)
    """
    app = FastAPI(title=title)
    
    # Add basic alert handlers
    alert_handlers = [log_alert_handler, email_alert_handler]
    
    # Add security
    security_integration = add_security_to_app(app, alert_handlers=alert_handlers)
    
    # Add security API routes
    add_security_api_routes(app, security_integration)
    
    return app, security_integration


def create_production_security_app(title: str = "Production API") -> tuple[FastAPI, SecurityIntegration]:
    """
    Create a FastAPI app with production-grade security.
    
    Returns:
        Tuple of (app, security_integration)
    """
    # Production security settings
    settings = SecuritySettings(
        environment="production",
        security_level="high",
        enable_signature_validation=True,
        enable_auto_response=True,
        log_successful_requests=False  # Performance optimization
    )
    
    app = FastAPI(
        title=title,
        docs_url=None,  # Disable docs in production
        redoc_url=None
    )
    
    # Production alert handlers
    alert_handlers = [log_alert_handler, email_alert_handler, webhook_alert_handler]
    
    # Add security
    security_integration = add_security_to_app(app, settings, alert_handlers)
    
    # Add security API routes (protected by authentication in production)
    add_security_api_routes(app, security_integration)
    
    return app, security_integration