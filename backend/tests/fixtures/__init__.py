"""
Shared test fixtures for the comprehensive testing framework.

This package provides reusable test fixtures for:
- Database setup and teardown
- Authentication and authorization
- Test data creation
- Mock services
- Performance testing utilities
"""

from .database import *
from .auth import *
from .data_factories import *
from .mock_services import *
from .performance import *
from .security import *

__all__ = [
    # Database fixtures
    "test_db_engine",
    "test_db_session",
    "test_async_db_session",
    "clean_database",
    
    # Auth fixtures
    "auth_client",
    "admin_user",
    "tenant_user",
    "test_jwt_token",
    
    # Data factories
    "organization_factory",
    "user_factory",
    "test_data_generator",
    
    # Mock services
    "mock_redis",
    "mock_email_service",
    "mock_external_api",
    
    # Performance fixtures
    "performance_timer",
    "load_test_client",
    "memory_profiler",
    
    # Security fixtures
    "security_client",
    "vulnerability_scanner",
    "rls_test_context",
]