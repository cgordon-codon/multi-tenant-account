"""
Simple configuration module for the multi-tenant SaaS application.
"""

import os
from typing import List

# Database Configuration
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://saasuser:saaspass123@localhost:5432/saas_db")
ASYNC_DATABASE_URL = os.getenv("ASYNC_DATABASE_URL", "postgresql+asyncpg://saasuser:saaspass123@localhost:5432/saas_db")

# Application Configuration
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
DEBUG = os.getenv("DEBUG", "true").lower() == "true"

# API Configuration
API_V1_PREFIX = os.getenv("API_V1_PREFIX", "/api/v1")
PROJECT_NAME = os.getenv("PROJECT_NAME", "Multi-Tenant SaaS Platform")

# CORS Configuration
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5000,http://localhost:8080").split(",")

# Security Configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))  # 24 hours

# Password Policy
PASSWORD_MIN_LENGTH = int(os.getenv("PASSWORD_MIN_LENGTH", "8"))
PASSWORD_REQUIRE_UPPERCASE = os.getenv("PASSWORD_REQUIRE_UPPERCASE", "true").lower() == "true"
PASSWORD_REQUIRE_LOWERCASE = os.getenv("PASSWORD_REQUIRE_LOWERCASE", "true").lower() == "true"
PASSWORD_REQUIRE_NUMBERS = os.getenv("PASSWORD_REQUIRE_NUMBERS", "true").lower() == "true"
PASSWORD_REQUIRE_SPECIAL = os.getenv("PASSWORD_REQUIRE_SPECIAL", "false").lower() == "true"

# Feature Flags
ENABLE_USER_REGISTRATION = os.getenv("ENABLE_USER_REGISTRATION", "true").lower() == "true"
MAX_USERS_PER_ORG = int(os.getenv("MAX_USERS_PER_ORG", "1000"))

# API Security
API_RATE_LIMIT_PER_MINUTE = int(os.getenv("API_RATE_LIMIT_PER_MINUTE", "60"))

def get_allowed_origins() -> List[str]:
    """Get CORS allowed origins based on environment."""
    if ENVIRONMENT == "production":
        return ["https://app.example.com"]
    elif ENVIRONMENT == "staging":
        return ["https://staging.example.com"]
    else:  # development, testing
        return ALLOWED_ORIGINS

def is_development() -> bool:
    """Check if running in development mode."""
    return ENVIRONMENT == "development"

def is_production() -> bool:
    """Check if running in production mode."""
    return ENVIRONMENT == "production"