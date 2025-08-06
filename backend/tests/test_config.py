"""
Test configuration and environment settings for the comprehensive testing framework.

This module provides:
- Test environment configuration
- Database test settings
- Authentication test settings
- Feature flag overrides for testing
- Mock service configurations
"""

import os
import asyncio
from typing import Dict, Any, Optional
from pydantic import BaseSettings, Field
from app.config import Settings


class TestConfig(BaseSettings):
    """Test-specific configuration overrides."""
    
    # Test environment
    environment: str = "testing"
    debug: bool = True
    
    # Test database
    test_database_name: str = "test_saas_db"
    test_database_url: str = Field(
        default="postgresql://saasuser:saaspass123@localhost:5432/test_saas_db",
        env="TEST_DATABASE_URL"
    )
    test_async_database_url: str = Field(
        default="postgresql+asyncpg://saasuser:saaspass123@localhost:5432/test_saas_db",
        env="TEST_ASYNC_DATABASE_URL"
    )
    
    # Test Redis
    test_redis_url: str = Field(
        default="redis://localhost:6379/1",
        env="TEST_REDIS_URL"
    )
    
    # Test API settings
    test_api_base_url: str = Field(
        default="http://localhost:8000",
        env="TEST_API_BASE_URL"
    )
    test_ui_base_url: str = Field(
        default="http://localhost:3000",
        env="TEST_UI_BASE_URL"
    )
    
    # Test authentication
    test_jwt_secret: str = "test-jwt-secret-key-for-testing-only-never-use-in-production"
    test_admin_email: str = "admin@test.example.com"
    test_admin_password: str = "TestAdminPassword123!"
    
    # Test timeouts
    test_timeout_seconds: int = 30
    api_timeout_seconds: int = 10
    database_timeout_seconds: int = 15
    
    # Test data limits
    max_test_organizations: int = 100
    max_test_users_per_org: int = 50
    test_data_cleanup_enabled: bool = True
    
    # Browser testing
    browser_headless: bool = True
    browser_timeout_seconds: int = 30
    screenshot_on_failure: bool = True
    
    # Performance testing
    load_test_duration_seconds: int = 60
    max_concurrent_users: int = 10
    performance_threshold_ms: int = 1000
    
    # Feature flags for testing
    enable_test_mode_features: bool = True
    skip_email_verification: bool = True
    allow_weak_passwords: bool = False
    enable_test_endpoints: bool = True
    
    class Config:
        env_file = ".env.test"
        case_sensitive = False


class TestDatabaseConfig:
    """Database configuration for testing."""
    
    def __init__(self, config: TestConfig):
        self.config = config
        self.engine = None
        self.async_engine = None
    
    def get_sync_url(self) -> str:
        """Get synchronous database URL."""
        return self.config.test_database_url
    
    def get_async_url(self) -> str:
        """Get asynchronous database URL."""
        return self.config.test_async_database_url
    
    def get_connection_params(self) -> Dict[str, Any]:
        """Get database connection parameters."""
        return {
            "pool_size": 5,
            "max_overflow": 10,
            "pool_timeout": 30,
            "pool_recycle": 3600,
            "echo": False,
            "echo_pool": False,
        }


class TestAuthConfig:
    """Authentication configuration for testing."""
    
    def __init__(self, config: TestConfig):
        self.config = config
    
    def get_jwt_settings(self) -> Dict[str, Any]:
        """Get JWT settings for testing."""
        return {
            "secret_key": self.config.test_jwt_secret,
            "algorithm": "HS256",
            "access_token_expire_minutes": 30,
            "refresh_token_expire_days": 1,
        }
    
    def get_admin_credentials(self) -> Dict[str, str]:
        """Get admin test credentials."""
        return {
            "email": self.config.test_admin_email,
            "password": self.config.test_admin_password,
        }


class TestServiceConfig:
    """External service configuration for testing."""
    
    def __init__(self, config: TestConfig):
        self.config = config
    
    def get_redis_config(self) -> Dict[str, Any]:
        """Get Redis configuration for testing."""
        return {
            "url": self.config.test_redis_url,
            "decode_responses": True,
            "socket_timeout": 5,
            "socket_connect_timeout": 5,
            "retry_on_timeout": True,
        }
    
    def get_email_config(self) -> Dict[str, Any]:
        """Get email service configuration for testing."""
        return {
            "smtp_host": "localhost",
            "smtp_port": 1025,  # MailHog port
            "smtp_user": None,
            "smtp_password": None,
            "from_address": "test@example.com",
            "use_tls": False,
        }


class TestFeatureFlags:
    """Feature flags specifically for testing."""
    
    def __init__(self, config: TestConfig):
        self.config = config
    
    def get_test_flags(self) -> Dict[str, Any]:
        """Get feature flags for testing."""
        return {
            # Enable all features for comprehensive testing
            "enable_user_registration": True,
            "enable_api_v2": True,
            "enable_advanced_analytics": True,
            "enable_webhooks": True,
            "enable_sso": False,  # Keep disabled unless specifically testing
            
            # Test-specific features
            "enable_test_mode_features": self.config.enable_test_mode_features,
            "skip_email_verification": self.config.skip_email_verification,
            "allow_weak_passwords": self.config.allow_weak_passwords,
            "enable_test_endpoints": self.config.enable_test_endpoints,
            
            # Relaxed limits for testing
            "max_users_per_org": self.config.max_test_users_per_org,
            "max_api_calls_per_day": 100000,
            "max_file_upload_size_mb": 100,
        }


class TestEnvironmentManager:
    """Manages test environment setup and teardown."""
    
    def __init__(self):
        self.config = TestConfig()
        self.db_config = TestDatabaseConfig(self.config)
        self.auth_config = TestAuthConfig(self.config)
        self.service_config = TestServiceConfig(self.config)
        self.feature_flags = TestFeatureFlags(self.config)
    
    def get_test_settings(self) -> Settings:
        """Get application settings configured for testing."""
        # Override production settings with test values
        os.environ.update({
            "ENVIRONMENT": "testing",
            "DEBUG": "true",
            "DATABASE_URL": self.config.test_database_url,
            "ASYNC_DATABASE_URL": self.config.test_async_database_url,
            "REDIS_URL": self.config.test_redis_url,
            "JWT_SECRET_KEY": self.config.test_jwt_secret,
            "DOCS_ENABLED": "true",
            "ENABLE_TEST_ENDPOINTS": str(self.config.enable_test_endpoints),
        })
        
        # Create settings with test overrides
        settings = Settings()
        
        # Apply test-specific configurations
        test_flags = self.feature_flags.get_test_flags()
        for key, value in test_flags.items():
            if hasattr(settings.features, key):
                setattr(settings.features, key, value)
        
        return settings
    
    async def setup_test_environment(self):
        """Set up the test environment."""
        # Ensure test database exists
        await self._ensure_test_database()
        
        # Setup test Redis
        await self._setup_test_redis()
        
        # Initialize test data
        await self._initialize_test_data()
    
    async def teardown_test_environment(self):
        """Clean up the test environment."""
        if self.config.test_data_cleanup_enabled:
            await self._cleanup_test_data()
    
    async def _ensure_test_database(self):
        """Ensure test database exists and is ready."""
        # This would typically create the test database if it doesn't exist
        # and run migrations
        pass
    
    async def _setup_test_redis(self):
        """Setup test Redis instance."""
        # This would typically ensure Redis is available and flush test data
        pass
    
    async def _initialize_test_data(self):
        """Initialize basic test data."""
        # This would create any necessary seed data for tests
        pass
    
    async def _cleanup_test_data(self):
        """Clean up test data after tests."""
        # This would clean up any test data created during tests
        pass


# Global test configuration instance
test_env = TestEnvironmentManager()

# Helper functions for common test configurations
def get_test_config() -> TestConfig:
    """Get test configuration."""
    return test_env.config

def get_test_database_url() -> str:
    """Get test database URL."""
    return test_env.config.test_database_url

def get_test_redis_url() -> str:
    """Get test Redis URL."""
    return test_env.config.test_redis_url

def get_test_api_base_url() -> str:
    """Get test API base URL."""
    return test_env.config.test_api_base_url

def is_ci_environment() -> bool:
    """Check if running in CI environment."""
    return os.getenv("CI", "false").lower() == "true"

def should_run_slow_tests() -> bool:
    """Check if slow tests should be run."""
    return os.getenv("RUN_SLOW_TESTS", "false").lower() == "true"

def should_run_browser_tests() -> bool:
    """Check if browser tests should be run."""
    return os.getenv("RUN_BROWSER_TESTS", "false").lower() == "true"

def get_browser_config() -> Dict[str, Any]:
    """Get browser testing configuration."""
    config = get_test_config()
    return {
        "headless": config.browser_headless or is_ci_environment(),
        "timeout": config.browser_timeout_seconds,
        "screenshot_on_failure": config.screenshot_on_failure,
        "window_size": (1920, 1080),
        "page_load_timeout": 30,
        "implicit_wait": 10,
    }