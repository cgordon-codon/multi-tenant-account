"""
Security Configuration Management

This module provides environment-based security configuration including:
- Rate limiting configurations per environment
- Redis connection settings
- Security feature toggles
- Alert thresholds and monitoring settings
- Runtime configuration updates
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from enum import Enum

from pydantic import BaseModel, Field, validator
from pydantic_settings import BaseSettings

from .rate_limiter import RateLimit, OrganizationTier
from .middleware import SecurityConfig


logger = logging.getLogger(__name__)


class Environment(str, Enum):
    """Environment types."""
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"


class SecurityLevel(str, Enum):
    """Security levels for different configurations."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    MAXIMUM = "maximum"


class SecuritySettings(BaseSettings):
    """
    Comprehensive security settings with environment-based defaults.
    """
    
    # Environment
    environment: Environment = Field(default=Environment.DEVELOPMENT, env="ENVIRONMENT")
    security_level: SecurityLevel = Field(default=SecurityLevel.MEDIUM, env="SECURITY_LEVEL")
    
    # Redis Configuration
    redis_url: str = Field(default="redis://localhost:6379/0", env="REDIS_URL")
    redis_password: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    redis_ssl: bool = Field(default=False, env="REDIS_SSL")
    redis_timeout: int = Field(default=5, env="REDIS_TIMEOUT")
    redis_max_connections: int = Field(default=20, env="REDIS_MAX_CONNECTIONS")
    
    # Rate Limiting - Global Settings
    global_rate_limit_requests: int = Field(default=1000, env="GLOBAL_RATE_LIMIT_REQUESTS")
    global_rate_limit_window: int = Field(default=3600, env="GLOBAL_RATE_LIMIT_WINDOW")
    auth_rate_limit_requests: int = Field(default=5, env="AUTH_RATE_LIMIT_REQUESTS")
    auth_rate_limit_window: int = Field(default=300, env="AUTH_RATE_LIMIT_WINDOW")
    auth_block_duration: int = Field(default=900, env="AUTH_BLOCK_DURATION")
    
    # Rate Limiting - Organization Tiers
    free_tier_requests: int = Field(default=100, env="FREE_TIER_REQUESTS")
    free_tier_window: int = Field(default=3600, env="FREE_TIER_WINDOW")
    basic_tier_requests: int = Field(default=1000, env="BASIC_TIER_REQUESTS")
    basic_tier_window: int = Field(default=3600, env="BASIC_TIER_WINDOW")
    premium_tier_requests: int = Field(default=5000, env="PREMIUM_TIER_REQUESTS")
    premium_tier_window: int = Field(default=3600, env="PREMIUM_TIER_WINDOW")
    enterprise_tier_requests: int = Field(default=50000, env="ENTERPRISE_TIER_REQUESTS")
    enterprise_tier_window: int = Field(default=3600, env="ENTERPRISE_TIER_WINDOW")
    
    # Request Size Limits
    max_request_size: int = Field(default=10 * 1024 * 1024, env="MAX_REQUEST_SIZE")  # 10MB
    max_json_payload_size: int = Field(default=1024 * 1024, env="MAX_JSON_PAYLOAD_SIZE")  # 1MB
    
    # Concurrent Request Limits
    max_concurrent_per_ip: int = Field(default=10, env="MAX_CONCURRENT_PER_IP")
    max_concurrent_per_org: int = Field(default=50, env="MAX_CONCURRENT_PER_ORG")
    
    # Abuse Detection
    suspicious_activity_threshold: int = Field(default=50, env="SUSPICIOUS_ACTIVITY_THRESHOLD")
    auto_block_threshold: int = Field(default=100, env="AUTO_BLOCK_THRESHOLD")
    blocked_ip_duration: int = Field(default=3600, env="BLOCKED_IP_DURATION")  # 1 hour
    
    # Security Features
    enable_rate_limiting: bool = Field(default=True, env="ENABLE_RATE_LIMITING")
    enable_organization_limits: bool = Field(default=True, env="ENABLE_ORGANIZATION_LIMITS")
    enable_concurrent_limits: bool = Field(default=True, env="ENABLE_CONCURRENT_LIMITS")
    enable_abuse_detection: bool = Field(default=True, env="ENABLE_ABUSE_DETECTION")
    enable_ip_blocking: bool = Field(default=True, env="ENABLE_IP_BLOCKING")
    enable_request_size_validation: bool = Field(default=True, env="ENABLE_REQUEST_SIZE_VALIDATION")
    enable_signature_validation: bool = Field(default=False, env="ENABLE_SIGNATURE_VALIDATION")
    
    # Signature Validation
    signature_header: str = Field(default="X-Signature", env="SIGNATURE_HEADER")
    signature_secret: Optional[str] = Field(default=None, env="SIGNATURE_SECRET")
    signature_algorithm: str = Field(default="sha256", env="SIGNATURE_ALGORITHM")
    
    # Monitoring and Logging
    enable_security_logging: bool = Field(default=True, env="ENABLE_SECURITY_LOGGING")
    log_successful_requests: bool = Field(default=False, env="LOG_SUCCESSFUL_REQUESTS")
    enable_metrics_collection: bool = Field(default=True, env="ENABLE_METRICS_COLLECTION")
    enable_alerting: bool = Field(default=True, env="ENABLE_ALERTING")
    enable_auto_response: bool = Field(default=True, env="ENABLE_AUTO_RESPONSE")
    
    # Data Retention
    events_retention_hours: int = Field(default=72, env="EVENTS_RETENTION_HOURS")  # 3 days
    metrics_retention_hours: int = Field(default=168, env="METRICS_RETENTION_HOURS")  # 7 days
    alerts_retention_hours: int = Field(default=168, env="ALERTS_RETENTION_HOURS")  # 7 days
    
    # Whitelisting
    whitelisted_ips: str = Field(default="", env="WHITELISTED_IPS")  # Comma-separated
    whitelisted_user_agents: str = Field(default="", env="WHITELISTED_USER_AGENTS")  # Comma-separated
    
    # Performance
    enable_request_caching: bool = Field(default=True, env="ENABLE_REQUEST_CACHING")
    cache_ttl_seconds: int = Field(default=300, env="CACHE_TTL_SECONDS")
    
    # Health Check Exclusions
    excluded_paths: str = Field(
        default="/health,/health/detailed,/docs,/redoc,/openapi.json",
        env="EXCLUDED_PATHS"
    )
    
    class Config:
        env_file = ".env"
        case_sensitive = False
    
    @validator('whitelisted_ips')
    def parse_whitelisted_ips(cls, v):
        """Parse comma-separated IP list."""
        if not v:
            return []
        return [ip.strip() for ip in v.split(',') if ip.strip()]
    
    @validator('whitelisted_user_agents') 
    def parse_whitelisted_user_agents(cls, v):
        """Parse comma-separated user agent list."""
        if not v:
            return []
        return [ua.strip() for ua in v.split(',') if ua.strip()]
    
    @validator('excluded_paths')
    def parse_excluded_paths(cls, v):
        """Parse comma-separated paths list."""
        if not v:
            return []
        return [path.strip() for path in v.split(',') if path.strip()]


class SecurityConfigManager:
    """
    Security configuration manager with environment-specific defaults
    and runtime configuration updates.
    """
    
    def __init__(self, settings: Optional[SecuritySettings] = None):
        self.settings = settings or SecuritySettings()
        self._apply_environment_defaults()
        self._validate_configuration()
    
    def _apply_environment_defaults(self):
        """Apply environment-specific security defaults."""
        env = self.settings.environment
        security_level = self.settings.security_level
        
        # Development environment
        if env == Environment.DEVELOPMENT:
            self._apply_development_defaults()
        
        # Testing environment
        elif env == Environment.TESTING:
            self._apply_testing_defaults()
        
        # Staging environment
        elif env == Environment.STAGING:
            self._apply_staging_defaults()
        
        # Production environment
        elif env == Environment.PRODUCTION:
            self._apply_production_defaults()
        
        # Apply security level overrides
        self._apply_security_level_overrides(security_level)
    
    def _apply_development_defaults(self):
        """Apply development environment defaults."""
        # More lenient rate limits for development
        if self.settings.global_rate_limit_requests == 1000:  # Default value
            self.settings.global_rate_limit_requests = 10000
        
        # Disable some security features for easier development
        if not os.getenv("ENABLE_SIGNATURE_VALIDATION"):
            self.settings.enable_signature_validation = False
        
        if not os.getenv("ENABLE_AUTO_RESPONSE"):
            self.settings.enable_auto_response = False
        
        # Shorter retention for faster testing
        if not os.getenv("EVENTS_RETENTION_HOURS"):
            self.settings.events_retention_hours = 24
        
        logger.info("Applied development environment security defaults")
    
    def _apply_testing_defaults(self):
        """Apply testing environment defaults."""
        # Very high limits for testing
        self.settings.global_rate_limit_requests = 100000
        self.settings.free_tier_requests = 10000
        
        # Disable blocking for tests
        self.settings.enable_ip_blocking = False
        self.settings.enable_auto_response = False
        
        # Short retention
        self.settings.events_retention_hours = 1
        self.settings.metrics_retention_hours = 1
        
        logger.info("Applied testing environment security defaults")
    
    def _apply_staging_defaults(self):
        """Apply staging environment defaults."""
        # Production-like but slightly more lenient
        if self.settings.global_rate_limit_requests == 1000:
            self.settings.global_rate_limit_requests = 2000
        
        # Enable most security features
        self.settings.enable_signature_validation = True
        self.settings.enable_auto_response = True
        
        logger.info("Applied staging environment security defaults")
    
    def _apply_production_defaults(self):
        """Apply production environment defaults."""
        # Strict security settings
        self.settings.enable_signature_validation = True
        self.settings.enable_auto_response = True
        self.settings.enable_ip_blocking = True
        self.settings.enable_abuse_detection = True
        
        # Conservative rate limits if not explicitly set
        if not os.getenv("GLOBAL_RATE_LIMIT_REQUESTS"):
            self.settings.global_rate_limit_requests = 500  # More conservative
        
        if not os.getenv("AUTH_RATE_LIMIT_REQUESTS"):
            self.settings.auth_rate_limit_requests = 3  # Very conservative
        
        # Longer retention for forensics
        if not os.getenv("EVENTS_RETENTION_HOURS"):
            self.settings.events_retention_hours = 168  # 7 days
        
        # Disable request logging by default in production
        if not os.getenv("LOG_SUCCESSFUL_REQUESTS"):
            self.settings.log_successful_requests = False
        
        logger.info("Applied production environment security defaults")
    
    def _apply_security_level_overrides(self, security_level: SecurityLevel):
        """Apply security level specific overrides."""
        if security_level == SecurityLevel.LOW:
            # Minimal security for performance
            self.settings.enable_abuse_detection = False
            self.settings.enable_signature_validation = False
            self.settings.global_rate_limit_requests *= 2
        
        elif security_level == SecurityLevel.HIGH:
            # Enhanced security
            self.settings.global_rate_limit_requests = int(self.settings.global_rate_limit_requests * 0.7)
            self.settings.auth_rate_limit_requests = max(1, self.settings.auth_rate_limit_requests - 1)
            self.settings.suspicious_activity_threshold = int(self.settings.suspicious_activity_threshold * 0.7)
        
        elif security_level == SecurityLevel.MAXIMUM:
            # Maximum security
            self.settings.global_rate_limit_requests = int(self.settings.global_rate_limit_requests * 0.5)
            self.settings.auth_rate_limit_requests = 1
            self.settings.suspicious_activity_threshold = int(self.settings.suspicious_activity_threshold * 0.5)
            self.settings.auto_block_threshold = int(self.settings.auto_block_threshold * 0.5)
            self.settings.blocked_ip_duration *= 2
        
        logger.info(f"Applied {security_level} security level overrides")
    
    def _validate_configuration(self):
        """Validate configuration and warn about potential issues."""
        warnings = []
        errors = []
        
        # Check Redis configuration
        if not self.settings.redis_url:
            errors.append("Redis URL is required for rate limiting")
        
        # Check rate limits
        if self.settings.global_rate_limit_requests <= 0:
            errors.append("Global rate limit requests must be positive")
        
        if self.settings.auth_rate_limit_requests <= 0:
            warnings.append("Auth rate limit is very low, may cause legitimate login issues")
        
        # Check signature validation
        if self.settings.enable_signature_validation and not self.settings.signature_secret:
            errors.append("Signature validation enabled but no secret configured")
        
        # Check production settings
        if self.settings.environment == Environment.PRODUCTION:
            if self.settings.log_successful_requests:
                warnings.append("Logging successful requests in production may impact performance")
            
            if not self.settings.enable_ip_blocking:
                warnings.append("IP blocking disabled in production reduces security")
            
            if self.settings.redis_url.startswith("redis://localhost"):
                warnings.append("Using localhost Redis in production is not recommended")
        
        # Log warnings and errors
        for warning in warnings:
            logger.warning(f"Configuration warning: {warning}")
        
        for error in errors:
            logger.error(f"Configuration error: {error}")
        
        if errors:
            raise ValueError(f"Configuration errors: {'; '.join(errors)}")
    
    def get_security_middleware_config(self) -> SecurityConfig:
        """Get SecurityConfig for middleware."""
        return SecurityConfig(
            redis_url=self.settings.redis_url,
            redis_password=self.settings.redis_password,
            redis_ssl=self.settings.redis_ssl,
            redis_timeout=self.settings.redis_timeout,
            enable_rate_limiting=self.settings.enable_rate_limiting,
            enable_organization_limits=self.settings.enable_organization_limits,
            enable_concurrent_limits=self.settings.enable_concurrent_limits,
            enable_abuse_detection=self.settings.enable_abuse_detection,
            enable_request_size_validation=self.settings.enable_request_size_validation,
            enable_signature_validation=self.settings.enable_signature_validation,
            signature_header=self.settings.signature_header,
            signature_secret=self.settings.signature_secret,
            enable_ip_blocking=self.settings.enable_ip_blocking,
            auto_block_threshold=self.settings.auto_block_threshold,
            enable_security_logging=self.settings.enable_security_logging,
            log_successful_requests=self.settings.log_successful_requests,
            enable_request_caching=self.settings.enable_request_caching,
            cache_ttl_seconds=self.settings.cache_ttl_seconds,
            whitelisted_ips=self.settings.whitelisted_ips,
            whitelisted_user_agents=self.settings.whitelisted_user_agents
        )
    
    def get_rate_limit_config(self):
        """Get RateLimitConfig from settings."""
        from .rate_limiter import RateLimitConfig, RateLimit
        
        return RateLimitConfig(
            global_limits={
                "default": RateLimit(
                    requests=self.settings.global_rate_limit_requests,
                    window_seconds=self.settings.global_rate_limit_window
                ),
                "auth": RateLimit(
                    requests=self.settings.auth_rate_limit_requests,
                    window_seconds=self.settings.auth_rate_limit_window,
                    block_duration_seconds=self.settings.auth_block_duration
                ),
                "strict": RateLimit(
                    requests=int(self.settings.global_rate_limit_requests * 0.1),
                    window_seconds=self.settings.global_rate_limit_window
                )
            },
            organization_limits={
                OrganizationTier.FREE: RateLimit(
                    requests=self.settings.free_tier_requests,
                    window_seconds=self.settings.free_tier_window
                ),
                OrganizationTier.BASIC: RateLimit(
                    requests=self.settings.basic_tier_requests,
                    window_seconds=self.settings.basic_tier_window
                ),
                OrganizationTier.PREMIUM: RateLimit(
                    requests=self.settings.premium_tier_requests,
                    window_seconds=self.settings.premium_tier_window
                ),
                OrganizationTier.ENTERPRISE: RateLimit(
                    requests=self.settings.enterprise_tier_requests,
                    window_seconds=self.settings.enterprise_tier_window
                )
            },
            endpoint_limits={
                "/admin/login": RateLimit(
                    requests=self.settings.auth_rate_limit_requests,
                    window_seconds=self.settings.auth_rate_limit_window,
                    block_duration_seconds=self.settings.auth_block_duration
                ),
                "/orgs/": RateLimit(
                    requests=10,
                    window_seconds=3600
                )
            },
            max_request_size=self.settings.max_request_size,
            max_json_payload_size=self.settings.max_json_payload_size,
            max_concurrent_requests_per_ip=self.settings.max_concurrent_per_ip,
            max_concurrent_requests_per_org=self.settings.max_concurrent_per_org,
            suspicious_activity_threshold=self.settings.suspicious_activity_threshold,
            auto_block_threshold=self.settings.auto_block_threshold,
            blocked_ip_duration_seconds=self.settings.blocked_ip_duration,
            excluded_paths=self.settings.excluded_paths
        )
    
    def update_runtime_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update configuration at runtime.
        
        Args:
            updates: Dictionary of configuration updates
            
        Returns:
            Dictionary of applied updates
        """
        applied_updates = {}
        
        for key, value in updates.items():
            if hasattr(self.settings, key):
                old_value = getattr(self.settings, key)
                setattr(self.settings, key, value)
                applied_updates[key] = {"old": old_value, "new": value}
                logger.info(f"Updated runtime config: {key} = {value}")
            else:
                logger.warning(f"Unknown configuration key: {key}")
        
        # Re-validate after updates
        try:
            self._validate_configuration()
        except ValueError as e:
            # Rollback changes if validation fails
            for key, change in applied_updates.items():
                setattr(self.settings, key, change["old"])
            raise e
        
        return applied_updates
    
    def get_configuration_summary(self) -> Dict[str, Any]:
        """Get a summary of current configuration."""
        return {
            "environment": self.settings.environment,
            "security_level": self.settings.security_level,
            "redis_configured": bool(self.settings.redis_url),
            "features_enabled": {
                "rate_limiting": self.settings.enable_rate_limiting,
                "organization_limits": self.settings.enable_organization_limits,
                "concurrent_limits": self.settings.enable_concurrent_limits,
                "abuse_detection": self.settings.enable_abuse_detection,
                "ip_blocking": self.settings.enable_ip_blocking,
                "signature_validation": self.settings.enable_signature_validation,
                "auto_response": self.settings.enable_auto_response
            },
            "rate_limits": {
                "global_requests_per_hour": self.settings.global_rate_limit_requests,
                "auth_requests_per_5min": self.settings.auth_rate_limit_requests,
                "free_tier_requests_per_hour": self.settings.free_tier_requests,
                "enterprise_tier_requests_per_hour": self.settings.enterprise_tier_requests
            },
            "thresholds": {
                "suspicious_activity": self.settings.suspicious_activity_threshold,
                "auto_block": self.settings.auto_block_threshold,
                "max_concurrent_per_ip": self.settings.max_concurrent_per_ip
            },
            "retention": {
                "events_hours": self.settings.events_retention_hours,
                "metrics_hours": self.settings.metrics_retention_hours,
                "alerts_hours": self.settings.alerts_retention_hours
            }
        }
    
    def export_config(self, include_secrets: bool = False) -> Dict[str, Any]:
        """
        Export configuration for backup or migration.
        
        Args:
            include_secrets: Whether to include sensitive data
            
        Returns:
            Configuration dictionary
        """
        config = self.settings.dict()
        
        if not include_secrets:
            # Remove sensitive fields
            sensitive_fields = ['redis_password', 'signature_secret']
            for field in sensitive_fields:
                if field in config:
                    config[field] = "***REDACTED***"
        
        return config
    
    def import_config(self, config_data: Dict[str, Any], validate: bool = True):
        """
        Import configuration from dictionary.
        
        Args:
            config_data: Configuration data to import
            validate: Whether to validate after import
        """
        for key, value in config_data.items():
            if hasattr(self.settings, key) and value != "***REDACTED***":
                setattr(self.settings, key, value)
        
        if validate:
            self._validate_configuration()
        
        logger.info("Configuration imported successfully")


# Global configuration manager
config_manager: Optional[SecurityConfigManager] = None


def get_security_config() -> SecurityConfigManager:
    """Get the global security configuration manager."""
    global config_manager
    if config_manager is None:
        config_manager = SecurityConfigManager()
    return config_manager


def init_security_config(settings: Optional[SecuritySettings] = None) -> SecurityConfigManager:
    """Initialize the global security configuration manager."""
    global config_manager
    config_manager = SecurityConfigManager(settings)
    return config_manager