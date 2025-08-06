"""
Core configuration and utilities for the multi-tenant SaaS application.

This module provides:
- Database configuration and session management with RLS support
- Security utilities for password hashing and API key generation
- Environment configuration management
- Row Level Security (RLS) integration for multi-tenant data isolation
"""

import os
import secrets
import string
import uuid
from typing import Generator, Optional

import bcrypt
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from .env_config import get_config, ConfigurationError
from .database import init_database_manager, get_database_manager

# Load secure configuration
try:
    config = get_config()
except ConfigurationError as e:
    import sys
    import logging
    logging.critical(f"Configuration error: {e}")
    sys.exit(1)

# Create settings object for backward compatibility
class Settings:
    """Settings wrapper for backward compatibility."""
    def __init__(self, config):
        self.database_url = config.database_url
        self.async_database_url = config.async_database_url
        self.secret_key = config.secret_key
        self.api_v1_prefix = config.api_v1_prefix
        self.project_name = config.app_name
        self.environment = config.environment
        self.debug = config.debug
        
        # Additional settings from config
        self.jwt_secret_key = config.jwt_secret_key
        self.jwt_algorithm = config.jwt_algorithm
        self.access_token_expire_minutes = config.access_token_expire_minutes
        
        # Password policy
        self.password_min_length = config.password_min_length
        self.password_require_uppercase = config.password_require_uppercase
        self.password_require_lowercase = config.password_require_lowercase
        self.password_require_numbers = config.password_require_numbers
        self.password_require_special = config.password_require_special
        
        # API settings
        self.api_key_length = config.api_key_length
        self.api_secret_length = config.api_secret_length
        self.api_rate_limit_per_minute = config.api_rate_limit_per_minute
        
        # Session settings
        self.session_timeout_minutes = config.session_timeout_minutes
        self.session_cookie_secure = config.session_cookie_secure
        self.session_cookie_httponly = config.session_cookie_httponly
        self.session_cookie_samesite = config.session_cookie_samesite
        
        # CORS settings
        self.cors_allow_origins = config.cors_allow_origins
        self.cors_allow_credentials = config.cors_allow_credentials
        self.cors_allow_methods = config.cors_allow_methods
        self.cors_allow_headers = config.cors_allow_headers
        self.cors_expose_headers = config.cors_expose_headers
        self.cors_max_age = config.cors_max_age
        
        # Feature flags
        self.enable_user_registration = config.enable_user_registration
        self.enable_audit_log = config.enable_audit_log
        self.enable_rls = config.enable_rls

# Global settings instance
settings = Settings(config)

# Database configuration
db_config = config.get_database_config()

# Initialize traditional engine for backward compatibility
engine = create_engine(
    settings.database_url,
    poolclass=StaticPool if "sqlite" in settings.database_url else None,
    echo=db_config['echo'],
    pool_size=db_config['pool_size'] if "sqlite" not in settings.database_url else None,
    max_overflow=db_config['max_overflow'] if "sqlite" not in settings.database_url else None,
    pool_timeout=db_config['pool_timeout'] if "sqlite" not in settings.database_url else None,
    pool_recycle=db_config['pool_recycle'] if "sqlite" not in settings.database_url else None,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Initialize RLS-aware database manager
if settings.enable_rls:
    db_manager = init_database_manager(
        settings.database_url,
        echo=db_config['echo'],
        pool_size=db_config['pool_size'] if "sqlite" not in settings.database_url else 10,
        max_overflow=db_config['max_overflow'] if "sqlite" not in settings.database_url else 20,
        pool_timeout=db_config['pool_timeout'] if "sqlite" not in settings.database_url else 30,
        pool_recycle=db_config['pool_recycle'] if "sqlite" not in settings.database_url else 3600,
    )
else:
    db_manager = None

# Base class for SQLAlchemy models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency for FastAPI dependency injection.
    
    WARNING: This provides a basic session without RLS context.
    Use get_tenant_db() or get_admin_db() for RLS-protected operations.
    
    Yields:
        Session: SQLAlchemy database session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_tenant_db(organization_id: uuid.UUID) -> Generator[Session, None, None]:
    """
    Get database session with tenant RLS context.
    
    Args:
        organization_id: Tenant organization ID for RLS context
        
    Yields:
        Session: SQLAlchemy database session with tenant isolation
        
    Raises:
        RuntimeError: If RLS is not enabled or database manager not initialized
    """
    if not settings.enable_rls or not db_manager:
        raise RuntimeError("RLS not enabled. Use get_db() for non-RLS operations.")
    
    session = db_manager.get_tenant_session(organization_id)
    try:
        yield session
    finally:
        session.close()


def get_admin_db(admin_user_id: uuid.UUID) -> Generator[Session, None, None]:
    """
    Get database session with admin RLS context.
    
    Args:
        admin_user_id: System admin user ID for RLS context
        
    Yields:
        Session: SQLAlchemy database session with admin privileges
        
    Raises:
        RuntimeError: If RLS is not enabled or database manager not initialized
    """
    if not settings.enable_rls or not db_manager:
        raise RuntimeError("RLS not enabled. Use get_db() for non-RLS operations.")
    
    session = db_manager.get_admin_session(admin_user_id)
    try:
        yield session
    finally:
        session.close()


def get_db_manager():
    """
    Get the global database manager instance.
    
    Returns:
        DatabaseConnectionManager: RLS-aware database manager
        
    Raises:
        RuntimeError: If RLS is not enabled or database manager not initialized
    """
    if not settings.enable_rls or not db_manager:
        raise RuntimeError("RLS not enabled or database manager not initialized.")
    return db_manager


# Security utilities

def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.
    
    Args:
        password: Plain text password to hash
        
    Returns:
        str: Hashed password as a string
    """
    # Generate salt and hash password
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def verify_password(password: str, hashed_password: str) -> bool:
    """
    Verify a password against its hash.
    
    Args:
        password: Plain text password to verify
        hashed_password: Previously hashed password
        
    Returns:
        bool: True if password matches, False otherwise
    """
    try:
        return bcrypt.checkpw(
            password.encode('utf-8'), 
            hashed_password.encode('utf-8')
        )
    except (ValueError, TypeError):
        return False


def generate_api_key(length: Optional[int] = None) -> str:
    """
    Generate a cryptographically secure API key.
    
    Args:
        length: Length of the API key (uses config default if not specified)
        
    Returns:
        str: Random API key containing letters and digits
    """
    if length is None:
        length = settings.api_key_length
    
    # Use URL-safe base64 encoding for better compatibility
    # This generates approximately 4/3 * length characters, so we adjust
    key = secrets.token_urlsafe(int(length * 3/4))[:length]
    return key


def generate_api_secret(length: Optional[int] = None) -> str:
    """
    Generate a cryptographically secure API secret.
    
    Args:
        length: Length of the API secret (uses config default if not specified)
        
    Returns:
        str: Random API secret containing URL-safe characters
    """
    if length is None:
        length = settings.api_secret_length
    
    # Use URL-safe base64 encoding for maximum compatibility
    secret = secrets.token_urlsafe(int(length * 3/4))[:length]
    return secret


def hash_secret(secret: str) -> str:
    """
    Hash an API secret using bcrypt.
    
    Args:
        secret: Plain text secret to hash
        
    Returns:
        str: Hashed secret as a string
    """
    return hash_password(secret)


def verify_secret(secret: str, hashed_secret: str) -> bool:
    """
    Verify an API secret against its hash.
    
    Args:
        secret: Plain text secret to verify
        hashed_secret: Previously hashed secret
        
    Returns:
        bool: True if secret matches, False otherwise
    """
    return verify_password(secret, hashed_secret)


def create_tables():
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)


def drop_tables():
    """Drop all database tables (use with caution)."""
    Base.metadata.drop_all(bind=engine)


def validate_password(password: str) -> list[str]:
    """Validate password against configured policy."""
    return config.validate_password(password)


def generate_secure_password(length: int = 32) -> str:
    """Generate a secure password meeting all policy requirements."""
    return config.generate_secure_password(length)