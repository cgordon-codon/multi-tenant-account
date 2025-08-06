"""
Secure environment configuration management with validation.

This module provides:
- Environment variable loading with validation
- Secure defaults and required field enforcement
- Configuration health checks
- Secret management utilities
"""

import os
import sys
import secrets
import string
from typing import Optional, List, Dict, Any
from functools import lru_cache
import logging

logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """Raised when configuration validation fails."""
    pass


class SecureConfig:
    """Secure configuration loader with validation."""
    
    def __init__(self):
        self._validate_environment()
        self._load_config()
        self._validate_config()
    
    def _validate_environment(self):
        """Validate that we're not using default credentials in production."""
        env = os.getenv('ENVIRONMENT', 'development')
        
        if env == 'production':
            # Check for default/weak credentials
            default_indicators = [
                ('SECRET_KEY', 'dev-'),
                ('UI_SECRET_KEY', 'dev-'),
                ('POSTGRES_PASSWORD', 'saaspass123'),
                ('ADMIN_PASSWORD', 'admin123'),
                ('JWT_SECRET_KEY', 'dev-'),
            ]
            
            for var, indicator in default_indicators:
                value = os.getenv(var, '')
                if indicator in value:
                    raise ConfigurationError(
                        f"SECURITY ERROR: Default/weak value detected for {var} in production. "
                        f"Please set a secure value."
                    )
    
    def _load_config(self):
        """Load configuration from environment variables."""
        # Database Configuration
        self.database_url = self._get_required('DATABASE_URL')
        self.async_database_url = self._get_required('ASYNC_DATABASE_URL')
        
        # Security Configuration
        self.secret_key = self._get_required('SECRET_KEY')
        self.jwt_secret_key = self._get_required('JWT_SECRET_KEY', self.secret_key)
        self.jwt_algorithm = os.getenv('JWT_ALGORITHM', 'HS256')
        self.access_token_expire_minutes = int(os.getenv('ACCESS_TOKEN_EXPIRE_MINUTES', '1440'))
        
        # Admin Configuration (Optional - admin users are managed via database)
        self.admin_username = os.getenv('ADMIN_USERNAME')  # Optional for backwards compatibility
        self.admin_password = os.getenv('ADMIN_PASSWORD')  # Optional for backwards compatibility
        self.admin_email = os.getenv('ADMIN_EMAIL', 'admin@example.com')
        
        # Application Configuration
        self.environment = os.getenv('ENVIRONMENT', 'development')
        self.debug = os.getenv('DEBUG', 'false').lower() == 'true'
        self.app_name = os.getenv('APP_NAME', 'Multi-Tenant SaaS')
        self.api_v1_prefix = os.getenv('API_V1_PREFIX', '/api/v1')
        
        # Password Policy
        self.password_min_length = int(os.getenv('PASSWORD_MIN_LENGTH', '12'))
        self.password_require_uppercase = os.getenv('PASSWORD_REQUIRE_UPPERCASE', 'true').lower() == 'true'
        self.password_require_lowercase = os.getenv('PASSWORD_REQUIRE_LOWERCASE', 'true').lower() == 'true'
        self.password_require_numbers = os.getenv('PASSWORD_REQUIRE_NUMBERS', 'true').lower() == 'true'
        self.password_require_special = os.getenv('PASSWORD_REQUIRE_SPECIAL', 'true').lower() == 'true'
        
        # API Security
        self.api_key_length = int(os.getenv('API_KEY_LENGTH', '64'))
        self.api_secret_length = int(os.getenv('API_SECRET_LENGTH', '128'))
        self.api_rate_limit_per_minute = int(os.getenv('API_RATE_LIMIT_PER_MINUTE', '60'))
        
        # Session Security
        self.session_timeout_minutes = int(os.getenv('SESSION_TIMEOUT_MINUTES', '60'))
        self.session_cookie_secure = self.environment == 'production'
        self.session_cookie_httponly = True
        self.session_cookie_samesite = 'Lax'
        
        # CORS Configuration
        # In production, CORS origins should be explicitly set via environment variable
        default_origins = {
            'development': 'http://localhost:3000,http://localhost:5000,http://localhost:8000',
            'staging': os.getenv('CORS_ALLOW_ORIGINS', ''),
            'production': os.getenv('CORS_ALLOW_ORIGINS', ''),
            'testing': 'http://localhost:3000,http://localhost:5000,http://testserver'
        }
        
        cors_origins = os.getenv('CORS_ALLOW_ORIGINS', default_origins.get(self.environment, ''))
        if not cors_origins and self.environment in ['staging', 'production']:
            raise ConfigurationError(
                f"CORS_ALLOW_ORIGINS must be explicitly set for {self.environment} environment. "
                f"Example: CORS_ALLOW_ORIGINS=https://app.example.com,https://www.example.com"
            )
        
        self.cors_allow_origins = [origin.strip() for origin in cors_origins.split(',') if origin.strip()]
        self.cors_allow_credentials = True
        self.cors_allow_methods = ["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"]
        self.cors_allow_headers = [
            "Accept",
            "Accept-Language", 
            "Content-Type",
            "Authorization",
            "X-API-Key",
            "X-API-Secret",
            "X-Requested-With",
            "X-Request-ID"
        ]
        self.cors_expose_headers = ["X-Process-Time", "X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset"]
        self.cors_max_age = 3600  # 1 hour
        
        # Redis Configuration
        self.redis_url = os.getenv('REDIS_URL')
        
        # Email Configuration
        self.email_smtp_host = os.getenv('EMAIL_SMTP_HOST')
        self.email_smtp_port = int(os.getenv('EMAIL_SMTP_PORT', '587'))
        self.email_smtp_user = os.getenv('EMAIL_SMTP_USER')
        self.email_smtp_password = os.getenv('EMAIL_SMTP_PASSWORD')
        self.email_from_address = os.getenv('EMAIL_FROM_ADDRESS', 'noreply@example.com')
        
        # Feature Flags
        self.enable_user_registration = os.getenv('ENABLE_USER_REGISTRATION', 'true').lower() == 'true'
        self.enable_audit_log = os.getenv('ENABLE_AUDIT_LOG', 'true').lower() == 'true'
        self.enable_rls = os.getenv('ENABLE_RLS', 'true').lower() == 'true'
    
    def _get_required(self, key: str, default: Optional[str] = None) -> str:
        """Get required environment variable or raise error."""
        value = os.getenv(key, default)
        if value is None:
            raise ConfigurationError(
                f"CONFIGURATION ERROR: Required environment variable {key} is not set. "
                f"Please check your .env file or environment configuration."
            )
        return value
    
    def _validate_config(self):
        """Validate configuration values."""
        # Validate environment
        valid_environments = ['development', 'staging', 'production', 'testing']
        if self.environment not in valid_environments:
            raise ConfigurationError(
                f"Invalid environment: {self.environment}. "
                f"Must be one of: {', '.join(valid_environments)}"
            )
        
        # Validate JWT algorithm
        valid_algorithms = ['HS256', 'HS384', 'HS512', 'RS256', 'RS384', 'RS512']
        if self.jwt_algorithm not in valid_algorithms:
            raise ConfigurationError(
                f"Invalid JWT algorithm: {self.jwt_algorithm}. "
                f"Must be one of: {', '.join(valid_algorithms)}"
            )
        
        # Validate password policy
        if self.password_min_length < 8:
            raise ConfigurationError(
                "Password minimum length must be at least 8 characters"
            )
        
        # Validate API configuration
        if self.api_key_length < 32:
            raise ConfigurationError(
                "API key length must be at least 32 characters"
            )
        
        if self.api_secret_length < 64:
            raise ConfigurationError(
                "API secret length must be at least 64 characters"
            )
        
        # Production-specific validations
        if self.environment == 'production':
            if self.debug:
                logger.warning("DEBUG mode is enabled in production - this is not recommended")
            
            if not self.email_smtp_host:
                logger.warning("Email configuration is not set in production")
            
            if not self.redis_url:
                logger.warning("Redis is not configured in production - consider enabling for better performance")
    
    def get_database_config(self) -> Dict[str, Any]:
        """Get database configuration for SQLAlchemy."""
        return {
            'pool_size': 20,
            'max_overflow': 10,
            'pool_timeout': 30,
            'pool_recycle': 3600,
            'echo': self.debug and self.environment == 'development',
        }
    
    def generate_secure_password(self, length: int = 32) -> str:
        """Generate a secure random password."""
        # Use a mix of characters for strong passwords
        alphabet = string.ascii_letters + string.digits + string.punctuation
        # Ensure at least one of each required character type
        password = []
        
        if self.password_require_uppercase:
            password.append(secrets.choice(string.ascii_uppercase))
        if self.password_require_lowercase:
            password.append(secrets.choice(string.ascii_lowercase))
        if self.password_require_numbers:
            password.append(secrets.choice(string.digits))
        if self.password_require_special:
            password.append(secrets.choice(string.punctuation))
        
        # Fill the rest with random characters
        remaining_length = max(length - len(password), self.password_min_length - len(password))
        password.extend(secrets.choice(alphabet) for _ in range(remaining_length))
        
        # Shuffle to avoid predictable patterns
        secrets.SystemRandom().shuffle(password)
        
        return ''.join(password)
    
    def validate_password(self, password: str) -> List[str]:
        """Validate password against policy. Returns list of errors."""
        errors = []
        
        if len(password) < self.password_min_length:
            errors.append(f"Password must be at least {self.password_min_length} characters long")
        
        if self.password_require_uppercase and not any(c.isupper() for c in password):
            errors.append("Password must contain at least one uppercase letter")
        
        if self.password_require_lowercase and not any(c.islower() for c in password):
            errors.append("Password must contain at least one lowercase letter")
        
        if self.password_require_numbers and not any(c.isdigit() for c in password):
            errors.append("Password must contain at least one number")
        
        if self.password_require_special and not any(c in string.punctuation for c in password):
            errors.append("Password must contain at least one special character")
        
        return errors
    
    def health_check(self) -> Dict[str, Any]:
        """Perform configuration health check."""
        issues = []
        warnings = []
        
        # Check critical configurations
        try:
            self._validate_environment()
            self._validate_config()
        except ConfigurationError as e:
            issues.append(str(e))
        
        # Check optional configurations
        if not self.redis_url:
            warnings.append("Redis is not configured - caching disabled")
        
        if not self.email_smtp_host:
            warnings.append("Email service is not configured")
        
        # Check security settings
        if self.environment == 'production':
            if 'localhost' in self.cors_allow_origins[0]:
                warnings.append("CORS is configured to allow localhost in production")
        
        return {
            'status': 'unhealthy' if issues else 'healthy',
            'environment': self.environment,
            'debug_mode': self.debug,
            'issues': issues,
            'warnings': warnings,
            'configured_features': {
                'redis': bool(self.redis_url),
                'email': bool(self.email_smtp_host),
                'user_registration': self.enable_user_registration,
                'audit_log': self.enable_audit_log,
                'row_level_security': self.enable_rls,
            }
        }


@lru_cache()
def get_config() -> SecureConfig:
    """Get cached configuration instance."""
    try:
        return SecureConfig()
    except ConfigurationError as e:
        logger.critical(f"Configuration error: {e}")
        sys.exit(1)


# Convenience function for generating secure secrets
def generate_secret_key(length: int = 64) -> str:
    """Generate a secure secret key."""
    return secrets.token_urlsafe(length)


def generate_api_credentials() -> Dict[str, str]:
    """Generate secure API key and secret."""
    config = get_config()
    return {
        'api_key': secrets.token_urlsafe(config.api_key_length // 4 * 3)[:config.api_key_length],
        'api_secret': secrets.token_urlsafe(config.api_secret_length // 4 * 3)[:config.api_secret_length],
    }