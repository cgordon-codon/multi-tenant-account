"""
Production-ready configuration for the multi-tenant SaaS application.

This module provides:
- Environment-specific configuration
- Security settings
- Feature flags
- Monitoring configuration
"""

import os
from typing import List, Optional, Dict, Any
from pydantic_settings import BaseSettings
from pydantic import Field, validator, SecretStr
from functools import lru_cache


class SecurityConfig(BaseSettings):
    """Security-specific configuration."""
    
    # Authentication
    jwt_secret_key: SecretStr = Field(..., env="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=1440, env="ACCESS_TOKEN_EXPIRE_MINUTES")  # 24 hours
    refresh_token_expire_days: int = Field(default=30, env="REFRESH_TOKEN_EXPIRE_DAYS")
    
    # Password Policy
    password_min_length: int = Field(default=12, env="PASSWORD_MIN_LENGTH")
    password_require_uppercase: bool = Field(default=True, env="PASSWORD_REQUIRE_UPPERCASE")
    password_require_lowercase: bool = Field(default=True, env="PASSWORD_REQUIRE_LOWERCASE")
    password_require_numbers: bool = Field(default=True, env="PASSWORD_REQUIRE_NUMBERS")
    password_require_special: bool = Field(default=True, env="PASSWORD_REQUIRE_SPECIAL")
    password_history_count: int = Field(default=5, env="PASSWORD_HISTORY_COUNT")
    password_expiry_days: int = Field(default=90, env="PASSWORD_EXPIRY_DAYS")
    
    # Account Security
    max_login_attempts: int = Field(default=5, env="MAX_LOGIN_ATTEMPTS")
    lockout_duration_minutes: int = Field(default=30, env="LOCKOUT_DURATION_MINUTES")
    require_email_verification: bool = Field(default=True, env="REQUIRE_EMAIL_VERIFICATION")
    
    # API Security
    api_key_length: int = Field(default=64, env="API_KEY_LENGTH")
    api_secret_length: int = Field(default=128, env="API_SECRET_LENGTH")
    api_rate_limit_per_minute: int = Field(default=60, env="API_RATE_LIMIT_PER_MINUTE")
    
    # Session Security
    session_timeout_minutes: int = Field(default=60, env="SESSION_TIMEOUT_MINUTES")
    session_cookie_secure: bool = Field(default=True, env="SESSION_COOKIE_SECURE")
    session_cookie_httponly: bool = Field(default=True, env="SESSION_COOKIE_HTTPONLY")
    session_cookie_samesite: str = Field(default="Lax", env="SESSION_COOKIE_SAMESITE")
    
    # CORS Configuration
    cors_allow_origins: List[str] = Field(
        default=["https://app.example.com"],
        env="CORS_ALLOW_ORIGINS"
    )
    cors_allow_credentials: bool = Field(default=True, env="CORS_ALLOW_CREDENTIALS")
    cors_allow_methods: List[str] = Field(
        default=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        env="CORS_ALLOW_METHODS"
    )
    cors_allow_headers: List[str] = Field(
        default=["*"],
        env="CORS_ALLOW_HEADERS"
    )
    
    @validator("cors_allow_origins", pre=True)
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v
    
    class Config:
        env_file = ".env"
        env_prefix = "SECURITY_"


class DatabaseConfig(BaseSettings):
    """Database configuration."""
    
    # Primary database
    database_url: SecretStr = Field(..., env="DATABASE_URL")
    async_database_url: SecretStr = Field(..., env="ASYNC_DATABASE_URL")
    
    # Connection pool
    db_pool_size: int = Field(default=20, env="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=10, env="DB_MAX_OVERFLOW")
    db_pool_timeout: int = Field(default=30, env="DB_POOL_TIMEOUT")
    db_pool_recycle: int = Field(default=3600, env="DB_POOL_RECYCLE")
    
    # Query settings
    db_echo: bool = Field(default=False, env="DB_ECHO")
    db_echo_pool: bool = Field(default=False, env="DB_ECHO_POOL")
    
    # Multi-tenant settings
    enable_rls: bool = Field(default=True, env="ENABLE_RLS")
    tenant_isolation_mode: str = Field(default="strict", env="TENANT_ISOLATION_MODE")
    
    class Config:
        env_file = ".env"
        env_prefix = "DB_"


class CacheConfig(BaseSettings):
    """Cache configuration."""
    
    redis_url: Optional[SecretStr] = Field(None, env="REDIS_URL")
    cache_ttl_seconds: int = Field(default=300, env="CACHE_TTL_SECONDS")
    cache_key_prefix: str = Field(default="saas:", env="CACHE_KEY_PREFIX")
    enable_query_cache: bool = Field(default=True, env="ENABLE_QUERY_CACHE")
    
    class Config:
        env_file = ".env"
        env_prefix = "CACHE_"


class MonitoringConfig(BaseSettings):
    """Monitoring and observability configuration."""
    
    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_format: str = Field(default="json", env="LOG_FORMAT")
    log_file_path: Optional[str] = Field(None, env="LOG_FILE_PATH")
    
    # Metrics
    enable_metrics: bool = Field(default=True, env="ENABLE_METRICS")
    metrics_port: int = Field(default=9090, env="METRICS_PORT")
    
    # Tracing
    enable_tracing: bool = Field(default=False, env="ENABLE_TRACING")
    jaeger_endpoint: Optional[str] = Field(None, env="JAEGER_ENDPOINT")
    
    # Health checks
    health_check_interval: int = Field(default=30, env="HEALTH_CHECK_INTERVAL")
    
    # Audit logging
    enable_audit_log: bool = Field(default=True, env="ENABLE_AUDIT_LOG")
    audit_log_file: Optional[str] = Field(None, env="AUDIT_LOG_FILE")
    
    class Config:
        env_file = ".env"
        env_prefix = "MONITORING_"


class FeatureFlags(BaseSettings):
    """Feature flags for gradual rollout and A/B testing."""
    
    # Features
    enable_user_registration: bool = Field(default=True, env="ENABLE_USER_REGISTRATION")
    enable_api_v2: bool = Field(default=False, env="ENABLE_API_V2")
    enable_advanced_analytics: bool = Field(default=False, env="ENABLE_ADVANCED_ANALYTICS")
    enable_webhooks: bool = Field(default=False, env="ENABLE_WEBHOOKS")
    enable_sso: bool = Field(default=False, env="ENABLE_SSO")
    
    # Limits
    max_users_per_org: int = Field(default=1000, env="MAX_USERS_PER_ORG")
    max_api_calls_per_day: int = Field(default=10000, env="MAX_API_CALLS_PER_DAY")
    max_file_upload_size_mb: int = Field(default=10, env="MAX_FILE_UPLOAD_SIZE_MB")
    
    class Config:
        env_file = ".env"
        env_prefix = "FEATURE_"


class Settings(BaseSettings):
    """Main application settings."""
    
    # Application
    app_name: str = Field(default="Multi-Tenant SaaS", env="APP_NAME")
    environment: str = Field(default="development", env="ENVIRONMENT")
    debug: bool = Field(default=False, env="DEBUG")
    api_v1_prefix: str = Field(default="/api/v1", env="API_V1_PREFIX")
    
    # Server
    host: str = Field(default="0.0.0.0", env="HOST")
    port: int = Field(default=8000, env="PORT")
    workers: int = Field(default=4, env="WORKERS")
    
    # Documentation
    docs_enabled: bool = Field(default=True, env="DOCS_ENABLED")
    docs_url: Optional[str] = Field(default="/docs", env="DOCS_URL")
    redoc_url: Optional[str] = Field(default="/redoc", env="REDOC_URL")
    
    # External services
    email_smtp_host: Optional[str] = Field(None, env="EMAIL_SMTP_HOST")
    email_smtp_port: int = Field(default=587, env="EMAIL_SMTP_PORT")
    email_smtp_user: Optional[str] = Field(None, env="EMAIL_SMTP_USER")
    email_smtp_password: Optional[SecretStr] = Field(None, env="EMAIL_SMTP_PASSWORD")
    email_from_address: Optional[str] = Field(None, env="EMAIL_FROM_ADDRESS")
    
    # Sub-configurations
    security: SecurityConfig = SecurityConfig()
    database: DatabaseConfig = DatabaseConfig()
    cache: CacheConfig = CacheConfig()
    monitoring: MonitoringConfig = MonitoringConfig()
    features: FeatureFlags = FeatureFlags()
    
    @validator("environment")
    def validate_environment(cls, v):
        allowed = ["development", "staging", "production", "testing"]
        if v not in allowed:
            raise ValueError(f"Environment must be one of: {allowed}")
        return v
    
    @validator("docs_url", "redoc_url")
    def disable_docs_in_production(cls, v, values):
        if values.get("environment") == "production" and values.get("docs_enabled") is False:
            return None
        return v
    
    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


def get_environment_config() -> Dict[str, Any]:
    """Get environment-specific configuration."""
    settings = get_settings()
    
    configs = {
        "development": {
            "reload": True,
            "log_level": "DEBUG",
            "cors_allow_origins": ["http://localhost:3000", "http://localhost:5000"],
            "docs_enabled": True,
        },
        "staging": {
            "reload": False,
            "log_level": "INFO",
            "cors_allow_origins": ["https://staging.example.com"],
            "docs_enabled": True,
        },
        "production": {
            "reload": False,
            "log_level": "WARNING",
            "cors_allow_origins": ["https://app.example.com"],
            "docs_enabled": False,
        },
        "testing": {
            "reload": False,
            "log_level": "DEBUG",
            "cors_allow_origins": ["*"],
            "docs_enabled": True,
        }
    }
    
    return configs.get(settings.environment, configs["development"])


# Export commonly used settings
settings = get_settings()