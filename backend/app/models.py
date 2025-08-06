"""
SQLAlchemy models for the multi-tenant SaaS application.

This module defines:
- Organization model for tenant management
- User model with organization-based multi-tenancy
- Proper relationships and indexes for efficient queries
"""

from datetime import datetime
from typing import List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.sql import func

from .core import Base


class Organization(Base):
    """
    Organization model representing a tenant in the multi-tenant system.
    
    Each organization acts as a separate tenant with its own users and data.
    Uses shared-schema multi-tenancy where all organizations share the same
    database schema but are logically separated by organization_id.
    """
    
    __tablename__ = "organizations"
    
    # Primary key
    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        index=True
    )
    
    # Organization details
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True
    )
    
    # API credentials for programmatic access
    api_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True
    )
    
    api_secret_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    
    # Optional organization metadata
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )
    
    # Status and configuration
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True
    )
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
    
    # Relationships
    users: Mapped[List["User"]] = relationship(
        "User",
        back_populates="organization",
        cascade="all, delete-orphan",
        lazy="select"
    )
    
    # Indexes for performance
    __table_args__ = (
        Index("idx_org_name_active", "name", "is_active"),
        Index("idx_org_api_key_active", "api_key", "is_active"),
    )
    
    def __repr__(self) -> str:
        return f"<Organization(id={self.id}, name='{self.name}', active={self.is_active})>"


class User(Base):
    """
    User model with organization-based multi-tenancy.
    
    Each user belongs to exactly one organization, enabling multi-tenant
    data isolation through organization_id filtering in queries.
    """
    
    __tablename__ = "users"
    
    # Primary key
    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        index=True
    )
    
    # User authentication
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True
    )
    
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    
    # Multi-tenant foreign key
    organization_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # User profile
    first_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )
    
    last_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )
    
    # User status and permissions
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True
    )
    
    is_admin: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )
    
    # Email verification
    email_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )
    
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    
    # Authentication tracking
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
    
    # Relationships
    organization: Mapped["Organization"] = relationship(
        "Organization",
        back_populates="users",
        lazy="select"
    )
    
    # Multi-tenant constraints and indexes
    __table_args__ = (
        # Unique email per organization (multi-tenant constraint)
        UniqueConstraint(
            "email", 
            "organization_id", 
            name="uq_user_email_org"
        ),
        
        # Performance indexes for multi-tenant queries
        Index("idx_user_org_email", "organization_id", "email"),
        Index("idx_user_org_active", "organization_id", "is_active"),
        Index("idx_user_org_admin", "organization_id", "is_admin"),
        Index("idx_user_email_verified", "email_verified", "organization_id"),
    )
    
    @property
    def full_name(self) -> str:
        """Get user's full name."""
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        elif self.first_name:
            return self.first_name
        elif self.last_name:
            return self.last_name
        else:
            return self.email
    
    def __repr__(self) -> str:
        return f"<User(id={self.id}, email='{self.email}', org_id={self.organization_id}, active={self.is_active})>"


class AdminUser(Base):
    """
    Admin user model for system administration.
    
    Admin users are separate from organization users and have privileges
    to create and manage organizations. They are not tied to any specific
    organization and operate at the system level.
    """
    
    __tablename__ = "admin_users"
    
    # Primary key
    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        index=True
    )
    
    # Admin authentication
    username: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
        index=True
    )
    
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True
    )
    
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    
    # Admin profile
    first_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )
    
    last_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )
    
    # Admin status and permissions
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True
    )
    
    is_super_admin: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Super admin can manage other admin users"
    )
    
    # Security features
    require_password_change: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Force password change on next login"
    )
    
    # Session management
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    
    last_password_change: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
    
    # Indexes for performance and security
    __table_args__ = (
        Index("idx_admin_username_active", "username", "is_active"),
        Index("idx_admin_email_active", "email", "is_active"),
    )
    
    @property
    def full_name(self) -> str:
        """Get admin user's full name."""
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        elif self.first_name:
            return self.first_name
        elif self.last_name:
            return self.last_name
        else:
            return self.username
    
    def __repr__(self) -> str:
        return f"<AdminUser(id={self.id}, username='{self.username}', active={self.is_active})>"


# Model exports for easy importing
__all__ = ["Organization", "User", "AdminUser", "Base"]