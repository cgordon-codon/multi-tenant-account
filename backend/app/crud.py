"""
CRUD operations for multi-tenant SaaS application.

This module provides database operations for:
- Organization management with API key/secret authentication
- Multi-tenant user management with proper isolation
- Authentication and authorization functions
"""

import logging
from typing import Optional, List, Tuple
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from .models import Organization, User, AdminUser
from .core import hash_password, verify_password, generate_api_key, generate_api_secret, hash_secret, verify_secret

logger = logging.getLogger(__name__)


# Organization CRUD Operations

def create_organization(db: Session, name: str, description: Optional[str] = None) -> Tuple[Organization, str]:
    """
    Create a new organization with API credentials.
    
    Args:
        db: Database session
        name: Organization name (must be unique)
        description: Optional organization description
        
    Returns:
        Tuple[Organization, str]: Created organization and plain API secret
        
    Raises:
        ValueError: If organization name already exists
        IntegrityError: If database constraints are violated
    """
    try:
        # Generate API credentials
        api_key = generate_api_key()
        api_secret = generate_api_secret()
        api_secret_hash = hash_secret(api_secret)
        
        # Create organization
        org = Organization(
            name=name,
            description=description,
            api_key=api_key,
            api_secret_hash=api_secret_hash
        )
        
        db.add(org)
        db.commit()
        db.refresh(org)
        
        logger.info(f"Created organization: {org.name} (ID: {org.id})")
        return org, api_secret
        
    except IntegrityError as e:
        db.rollback()
        if "uq_organizations_name" in str(e) or "organizations_name_key" in str(e):
            raise ValueError(f"Organization name '{name}' already exists")
        else:
            logger.error(f"Database integrity error creating organization: {e}")
            raise


def get_organization_by_api_key(db: Session, api_key: str) -> Optional[Organization]:
    """
    Get organization by API key.
    
    Args:
        db: Database session
        api_key: Organization API key
        
    Returns:
        Organization or None if not found
    """
    return db.query(Organization).filter(
        Organization.api_key == api_key,
        Organization.is_active == True
    ).first()


def authenticate_organization(db: Session, api_key: str, api_secret: str) -> Optional[Organization]:
    """
    Authenticate organization using API key and secret.
    
    Args:
        db: Database session
        api_key: Organization API key
        api_secret: Plain text API secret
        
    Returns:
        Organization if authentication successful, None otherwise
    """
    try:
        org = get_organization_by_api_key(db, api_key)
        if org and verify_secret(api_secret, org.api_secret_hash):
            logger.info(f"Successfully authenticated organization: {org.name} (ID: {org.id})")
            return org
        
        logger.warning(f"Failed authentication attempt for API key: {api_key[:8]}...")
        return None
        
    except Exception as e:
        logger.error(f"Error during organization authentication: {e}")
        return None


def get_organization_by_id(db: Session, org_id: UUID) -> Optional[Organization]:
    """
    Get organization by ID.
    
    Args:
        db: Database session
        org_id: Organization UUID
        
    Returns:
        Organization or None if not found
    """
    return db.query(Organization).filter(
        Organization.id == org_id,
        Organization.is_active == True
    ).first()


# User CRUD Operations

def create_user(
    db: Session, 
    organization: Organization, 
    email: str, 
    password: str,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    is_admin: bool = False
) -> User:
    """
    Create a new user within an organization.
    
    Args:
        db: Database session
        organization: Organization the user belongs to
        email: User email (must be unique within organization)
        password: Plain text password (will be hashed)
        first_name: Optional first name
        last_name: Optional last name
        is_admin: Whether user has admin privileges
        
    Returns:
        User: Created user
        
    Raises:
        ValueError: If email already exists within organization
        IntegrityError: If database constraints are violated
    """
    try:
        # Hash password
        password_hash = hash_password(password)
        
        # Create user
        user = User(
            email=email,
            password_hash=password_hash,
            organization_id=organization.id,
            first_name=first_name,
            last_name=last_name,
            is_admin=is_admin
        )
        
        db.add(user)
        db.commit()
        db.refresh(user)
        
        logger.info(f"Created user: {user.email} for organization: {organization.name} (ID: {user.id})")
        return user
        
    except IntegrityError as e:
        db.rollback()
        if "uq_user_email_org" in str(e):
            raise ValueError(f"User with email '{email}' already exists in organization '{organization.name}'")
        else:
            logger.error(f"Database integrity error creating user: {e}")
            raise


def list_users(
    db: Session, 
    organization: Organization, 
    skip: int = 0, 
    limit: int = 100,
    active_only: bool = True
) -> List[User]:
    """
    List users for an organization with pagination.
    
    Args:
        db: Database session
        organization: Organization to list users for
        skip: Number of records to skip (for pagination)
        limit: Maximum number of records to return
        active_only: Whether to only return active users
        
    Returns:
        List[User]: List of users
    """
    query = db.query(User).filter(User.organization_id == organization.id)
    
    if active_only:
        query = query.filter(User.is_active == True)
    
    users = query.offset(skip).limit(limit).all()
    
    logger.debug(f"Listed {len(users)} users for organization: {organization.name}")
    return users


def get_user_by_email(db: Session, organization: Organization, email: str) -> Optional[User]:
    """
    Get user by email within an organization.
    
    Args:
        db: Database session
        organization: Organization to search within
        email: User email
        
    Returns:
        User or None if not found
    """
    return db.query(User).filter(
        User.organization_id == organization.id,
        User.email == email,
        User.is_active == True
    ).first()


def get_user_by_id(db: Session, organization: Organization, user_id: UUID) -> Optional[User]:
    """
    Get user by ID within an organization (tenant isolation).
    
    Args:
        db: Database session
        organization: Organization to search within
        user_id: User UUID
        
    Returns:
        User or None if not found
    """
    return db.query(User).filter(
        User.organization_id == organization.id,
        User.id == user_id,
        User.is_active == True
    ).first()


def update_user(
    db: Session, 
    organization: Organization, 
    user_id: UUID, 
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    is_active: Optional[bool] = None
) -> Optional[User]:
    """
    Update user details within an organization.
    
    Args:
        db: Database session
        organization: Organization the user belongs to
        user_id: User UUID to update
        first_name: New first name (if provided)
        last_name: New last name (if provided)
        is_active: New active status (if provided)
        
    Returns:
        Updated User or None if not found
    """
    user = get_user_by_id(db, organization, user_id)
    if not user:
        return None
    
    # Update fields if provided
    if first_name is not None:
        user.first_name = first_name
    if last_name is not None:
        user.last_name = last_name
    if is_active is not None:
        user.is_active = is_active
    
    try:
        db.commit()
        db.refresh(user)
        logger.info(f"Updated user: {user.email} (ID: {user.id})")
        return user
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error updating user {user_id}: {e}")
        raise


def authenticate_user(db: Session, organization: Organization, email: str, password: str) -> Optional[User]:
    """
    Authenticate user within an organization.
    
    Args:
        db: Database session
        organization: Organization to authenticate within
        email: User email
        password: Plain text password
        
    Returns:
        User if authentication successful, None otherwise
    """
    try:
        user = get_user_by_email(db, organization, email)
        if user and verify_password(password, user.password_hash):
            logger.info(f"Successfully authenticated user: {user.email} (ID: {user.id})")
            return user
        
        logger.warning(f"Failed authentication attempt for user: {email} in organization: {organization.name}")
        return None
        
    except Exception as e:
        logger.error(f"Error during user authentication: {e}")
        return None


def count_users(db: Session, organization: Organization, active_only: bool = True) -> int:
    """
    Count users in an organization.
    
    Args:
        db: Database session
        organization: Organization to count users for
        active_only: Whether to only count active users
        
    Returns:
        int: Number of users
    """
    query = db.query(User).filter(User.organization_id == organization.id)
    
    if active_only:
        query = query.filter(User.is_active == True)
    
    return query.count()


# Utility functions

def delete_user(db: Session, organization: Organization, user_id: UUID) -> bool:
    """
    Soft delete a user (mark as inactive).
    
    Args:
        db: Database session
        organization: Organization the user belongs to
        user_id: User UUID to delete
        
    Returns:
        bool: True if user was deleted, False if not found
    """
    user = get_user_by_id(db, organization, user_id)
    if not user:
        return False
    
    user.is_active = False
    
    try:
        db.commit()
        logger.info(f"Soft deleted user: {user.email} (ID: {user.id})")
        return True
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error deleting user {user_id}: {e}")
        raise


def reactivate_user(db: Session, organization: Organization, user_id: UUID) -> bool:
    """
    Reactivate a soft-deleted user.
    
    Args:
        db: Database session
        organization: Organization the user belongs to
        user_id: User UUID to reactivate
        
    Returns:
        bool: True if user was reactivated, False if not found
    """
    user = db.query(User).filter(
        User.organization_id == organization.id,
        User.id == user_id
    ).first()
    
    if not user:
        return False
    
    user.is_active = True
    
    try:
        db.commit()
        logger.info(f"Reactivated user: {user.email} (ID: {user.id})")
        return True
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error reactivating user {user_id}: {e}")
        raise


# Admin User CRUD Operations

def create_admin_user(
    db: Session, 
    username: str, 
    email: str, 
    password: str,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    is_super_admin: bool = False
) -> AdminUser:
    """
    Create a new admin user.
    
    Args:
        db: Database session
        username: Unique admin username
        email: Unique admin email
        password: Plain text password (will be hashed)
        first_name: Optional first name
        last_name: Optional last name
        is_super_admin: Whether to grant super admin privileges
        
    Returns:
        AdminUser: Created admin user
        
    Raises:
        ValueError: If username or email already exists
        IntegrityError: If database constraints are violated
    """
    try:
        # Check if username already exists
        existing_admin = db.query(AdminUser).filter(
            AdminUser.username == username
        ).first()
        if existing_admin:
            raise ValueError(f"Admin username '{username}' already exists")
        
        # Check if email already exists
        existing_email = db.query(AdminUser).filter(
            AdminUser.email == email
        ).first()
        if existing_email:
            raise ValueError(f"Admin email '{email}' already exists")
        
        # Hash password
        password_hash = hash_password(password)
        
        # Create admin user
        admin_user = AdminUser(
            username=username,
            email=email,
            password_hash=password_hash,
            first_name=first_name,
            last_name=last_name,
            is_super_admin=is_super_admin
        )
        
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)
        
        logger.info(f"Created admin user: {admin_user.username} (ID: {admin_user.id})")
        return admin_user
        
    except IntegrityError as e:
        db.rollback()
        logger.error(f"Integrity error creating admin user: {e}")
        if "username" in str(e):
            raise ValueError(f"Admin username '{username}' already exists")
        elif "email" in str(e):
            raise ValueError(f"Admin email '{email}' already exists")
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating admin user: {e}")
        raise


def get_admin_user_by_username(db: Session, username: str) -> Optional[AdminUser]:
    """
    Get admin user by username.
    
    Args:
        db: Database session
        username: Admin username
        
    Returns:
        AdminUser or None if not found
    """
    return db.query(AdminUser).filter(
        AdminUser.username == username,
        AdminUser.is_active == True
    ).first()


def get_admin_user_by_id(db: Session, admin_id: UUID) -> Optional[AdminUser]:
    """
    Get admin user by ID.
    
    Args:
        db: Database session
        admin_id: Admin user UUID
        
    Returns:
        AdminUser or None if not found
    """
    return db.query(AdminUser).filter(
        AdminUser.id == admin_id,
        AdminUser.is_active == True
    ).first()


def list_admin_users(
    db: Session, 
    skip: int = 0, 
    limit: int = 100, 
    active_only: bool = True
) -> List[AdminUser]:
    """
    List admin users with pagination.
    
    Args:
        db: Database session
        skip: Number of records to skip (for pagination)
        limit: Maximum number of records to return
        active_only: Whether to only return active admin users
        
    Returns:
        List[AdminUser]: List of admin users
    """
    query = db.query(AdminUser)
    
    if active_only:
        query = query.filter(AdminUser.is_active == True)
    
    admin_users = query.offset(skip).limit(limit).all()
    
    logger.debug(f"Listed {len(admin_users)} admin users")
    return admin_users


def update_admin_user(
    db: Session, 
    admin_id: UUID, 
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    is_active: Optional[bool] = None,
    is_super_admin: Optional[bool] = None
) -> Optional[AdminUser]:
    """
    Update admin user details.
    
    Args:
        db: Database session
        admin_id: Admin user UUID to update
        first_name: New first name (if provided)
        last_name: New last name (if provided)
        is_active: New active status (if provided)
        is_super_admin: New super admin status (if provided)
        
    Returns:
        Updated AdminUser or None if not found
    """
    admin_user = get_admin_user_by_id(db, admin_id)
    if not admin_user:
        return None
    
    # Update fields if provided
    if first_name is not None:
        admin_user.first_name = first_name
    if last_name is not None:
        admin_user.last_name = last_name
    if is_active is not None:
        admin_user.is_active = is_active
    if is_super_admin is not None:
        admin_user.is_super_admin = is_super_admin
    
    try:
        db.commit()
        db.refresh(admin_user)
        logger.info(f"Updated admin user: {admin_user.username} (ID: {admin_user.id})")
        return admin_user
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error updating admin user {admin_id}: {e}")
        raise


def change_admin_password(
    db: Session, 
    admin_id: UUID, 
    current_password: str, 
    new_password: str
) -> Tuple[bool, Optional[str]]:
    """
    Change admin user password.
    
    Args:
        db: Database session
        admin_id: Admin user UUID
        current_password: Current password for verification
        new_password: New password to set
        
    Returns:
        Tuple[bool, Optional[str]]: Success status and error message if any
    """
    admin_user = get_admin_user_by_id(db, admin_id)
    if not admin_user:
        return False, "Admin user not found"
    
    # Verify current password
    if not verify_password(current_password, admin_user.password_hash):
        return False, "Current password is incorrect"
    
    # Hash new password
    new_password_hash = hash_password(new_password)
    
    # Update password
    admin_user.password_hash = new_password_hash
    admin_user.last_password_change = db.query(AdminUser).filter(
        AdminUser.id == admin_id
    ).first().updated_at  # Will be updated by trigger
    admin_user.require_password_change = False
    
    try:
        db.commit()
        db.refresh(admin_user)
        logger.info(f"Changed password for admin user: {admin_user.username} (ID: {admin_user.id})")
        return True, None
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error changing password for admin user {admin_id}: {e}")
        return False, "Failed to update password"


def count_admin_users(db: Session, active_only: bool = True) -> int:
    """
    Count admin users.
    
    Args:
        db: Database session
        active_only: Whether to only count active admin users
        
    Returns:
        int: Number of admin users
    """
    query = db.query(AdminUser)
    
    if active_only:
        query = query.filter(AdminUser.is_active == True)
    
    return query.count()