"""
Health check endpoints with configuration validation.

This module provides comprehensive health checks including:
- Configuration validation
- Database connectivity
- Redis connectivity (if configured)
- Security configuration status
"""

from typing import Dict, Any, List
import asyncio
import logging
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

# Optional imports for Redis
try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

try:
    import asyncpg
    ASYNCPG_AVAILABLE = True
except ImportError:
    ASYNCPG_AVAILABLE = False

from .core import get_db, settings
from .env_config import get_config, ConfigurationError

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


def check_database_sync(db: Session) -> Dict[str, Any]:
    """Check database connectivity synchronously."""
    try:
        # Execute a simple query
        result = db.execute(text("SELECT 1"))
        result.scalar()
        
        # Check if tables exist
        tables_result = db.execute(
            text("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public'")
        )
        table_count = tables_result.scalar()
        
        return {
            "status": "healthy",
            "connected": True,
            "table_count": table_count,
            "message": "Database connection successful"
        }
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return {
            "status": "unhealthy",
            "connected": False,
            "error": str(e),
            "message": "Database connection failed"
        }


async def check_database_async() -> Dict[str, Any]:
    """Check async database connectivity."""
    if not ASYNCPG_AVAILABLE:
        return {
            "status": "not_available",
            "connected": False,
            "message": "AsyncPG client not installed"
        }
    
    try:
        # Parse the async database URL
        config = get_config()
        db_url = config.async_database_url.replace('postgresql+asyncpg://', 'postgresql://')
        
        # Connect and execute a query
        conn = await asyncpg.connect(db_url)
        try:
            result = await conn.fetchval("SELECT 1")
            await conn.close()
            
            return {
                "status": "healthy",
                "connected": True,
                "message": "Async database connection successful"
            }
        finally:
            await conn.close()
    except Exception as e:
        logger.error(f"Async database health check failed: {e}")
        return {
            "status": "unhealthy",
            "connected": False,
            "error": str(e),
            "message": "Async database connection failed"
        }


def check_redis() -> Dict[str, Any]:
    """Check Redis connectivity if configured."""
    if not REDIS_AVAILABLE:
        return {
            "status": "not_available",
            "connected": False,
            "message": "Redis client not installed"
        }
    
    config = get_config()
    redis_url = getattr(config, 'redis_url', None)
    
    if not redis_url:
        return {
            "status": "not_configured",
            "connected": False,
            "message": "Redis is not configured"
        }
    
    try:
        r = redis.from_url(redis_url)
        r.ping()
        
        # Get some basic info
        info = r.info()
        
        return {
            "status": "healthy",
            "connected": True,
            "version": info.get("redis_version", "unknown"),
            "used_memory_human": info.get("used_memory_human", "unknown"),
            "message": "Redis connection successful"
        }
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        return {
            "status": "unhealthy",
            "connected": False,
            "error": str(e),
            "message": "Redis connection failed"
        }


def check_configuration() -> Dict[str, Any]:
    """Perform configuration health check."""
    try:
        config = get_config()
        health_result = config.health_check()
        
        # Add additional checks
        security_warnings = []
        
        # Check for development settings in non-development environments
        if config.environment != 'development':
            if config.debug:
                security_warnings.append("Debug mode is enabled in non-development environment")
            
            if 'dev-' in config.secret_key:
                security_warnings.append("Development secret key detected")
            
            if 'localhost' in str(config.cors_allow_origins):
                security_warnings.append("Localhost is allowed in CORS origins")
        
        # Merge warnings
        all_warnings = health_result.get('warnings', []) + security_warnings
        if all_warnings:
            health_result['warnings'] = all_warnings
        
        return health_result
        
    except ConfigurationError as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "message": "Configuration validation failed"
        }
    except Exception as e:
        logger.error(f"Configuration health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "message": "Unexpected configuration error"
        }


def get_feature_status() -> Dict[str, bool]:
    """Get status of enabled features."""
    config = get_config()
    
    return {
        "user_registration": config.enable_user_registration,
        "audit_logging": config.enable_audit_log,
        "row_level_security": config.enable_rls,
        "redis_caching": bool(getattr(config, 'redis_url', None)),
        "email_service": bool(getattr(config, 'email_smtp_host', None)),
    }


@router.get("/health")
async def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "service": "backend",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "environment": settings.environment,
        "version": "1.0.0"
    }


@router.get("/health/detailed")
async def detailed_health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Detailed health check with component status."""
    
    # Run all checks
    config_health = check_configuration()
    db_health = check_database_sync(db)
    redis_health = check_redis()
    features = get_feature_status()
    
    # Run async database check
    async_db_health = await check_database_async()
    
    # Determine overall status
    component_statuses = [
        config_health.get("status"),
        db_health.get("status"),
        async_db_health.get("status"),
        redis_health.get("status") if redis_health.get("status") != "not_configured" else "healthy"
    ]
    
    overall_status = "healthy"
    if any(status == "unhealthy" for status in component_statuses):
        overall_status = "unhealthy"
    elif any(status == "degraded" for status in component_statuses):
        overall_status = "degraded"
    
    # Collect all warnings
    warnings = []
    if config_health.get("warnings"):
        warnings.extend(config_health["warnings"])
    
    response = {
        "status": overall_status,
        "service": "backend",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "environment": settings.environment,
        "version": "1.0.0",
        "components": {
            "configuration": config_health,
            "database": db_health,
            "async_database": async_db_health,
            "redis": redis_health,
        },
        "features": features,
        "warnings": warnings if warnings else None
    }
    
    # Remove None values
    response = {k: v for k, v in response.items() if v is not None}
    
    return response


@router.get("/health/config")
async def config_health_check() -> Dict[str, Any]:
    """Configuration-specific health check."""
    config_health = check_configuration()
    
    # Add sensitive configuration status (without revealing values)
    config = get_config()
    
    config_status = {
        "environment": config.environment,
        "debug_mode": config.debug,
        "security": {
            "jwt_configured": bool(config.jwt_secret_key),
            "admin_configured": bool(config.admin_password_hash),
            "password_policy": {
                "min_length": config.password_min_length,
                "require_uppercase": config.password_require_uppercase,
                "require_lowercase": config.password_require_lowercase,
                "require_numbers": config.password_require_numbers,
                "require_special": config.password_require_special,
            },
            "api_security": {
                "key_length": config.api_key_length,
                "secret_length": config.api_secret_length,
                "rate_limit": config.api_rate_limit_per_minute,
            },
            "session_security": {
                "timeout_minutes": config.session_timeout_minutes,
                "secure_cookies": config.session_cookie_secure,
                "httponly": config.session_cookie_httponly,
                "samesite": config.session_cookie_samesite,
            }
        },
        "services": {
            "redis": "configured" if getattr(config, 'redis_url', None) else "not_configured",
            "email": "configured" if getattr(config, 'email_smtp_host', None) else "not_configured",
        }
    }
    
    return {
        "status": config_health.get("status"),
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "configuration": config_status,
        "health_check": config_health,
    }


@router.get("/health/ready")
async def readiness_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Kubernetes readiness probe endpoint."""
    # Check if the application is ready to serve requests
    db_health = check_database_sync(db)
    config_health = check_configuration()
    
    is_ready = (
        db_health.get("status") == "healthy" and
        config_health.get("status") == "healthy"
    )
    
    return {
        "ready": is_ready,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


@router.get("/health/live")
async def liveness_check() -> Dict[str, Any]:
    """Kubernetes liveness probe endpoint."""
    # Simple check to see if the application is alive
    return {
        "alive": True,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }