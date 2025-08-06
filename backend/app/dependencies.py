"""
FastAPI Dependencies with Row Level Security (RLS) Support.

This module provides authentication and database session dependencies
that automatically configure RLS context for secure multi-tenant operations.
"""

import logging
from typing import Optional, Tuple
from uuid import UUID

from fastapi import Depends, HTTPException, Header
from sqlalchemy.orm import Session

from .core import get_db, get_tenant_db, get_admin_db, get_db_manager, settings
from .crud import authenticate_organization
from .auth import get_current_admin_user
from .models import Organization, AdminUser

logger = logging.getLogger(__name__)


class RLSAuthenticationDependencies:
    """
    Enhanced authentication dependencies with RLS context management.
    
    Provides secure authentication with automatic tenant context setting
    for database operations with Row Level Security.
    """
    
    @staticmethod
    async def get_authenticated_org_with_rls(
        x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
        x_api_secret: Optional[str] = Header(None, alias="X-API-Secret")
    ) -> Tuple[Organization, Session]:
        """
        Authenticate organization and return RLS-configured database session.
        
        Args:
            x_api_key: Organization API Key from X-API-Key header
            x_api_secret: Organization API Secret from X-API-Secret header
        
        Returns:
            Tuple of (Organization, Session with RLS context)
        
        Raises:
            HTTPException: If authentication fails or RLS not available
        """
        if not x_api_key or not x_api_secret:
            raise HTTPException(
                status_code=401, 
                detail="Missing X-API-Key or X-API-Secret headers"
            )
        
        # First authenticate with non-RLS session
        with next(get_db()) as db:
            try:
                org = authenticate_organization(db, x_api_key, x_api_secret)
                if not org:
                    raise HTTPException(
                        status_code=401, 
                        detail="Invalid API credentials"
                    )
            except Exception as e:
                logger.error(f"Authentication error: {e}")
                raise HTTPException(
                    status_code=401, 
                    detail="Authentication failed"
                )
        
        # Create RLS-configured session for the authenticated organization
        if settings.enable_rls:
            try:
                db_manager = get_db_manager()
                rls_session = db_manager.get_tenant_session(org.id)
                
                # Log RLS context activation for audit
                logger.info(f"RLS context activated for organization: {org.name} (ID: {org.id})")
                
                return org, rls_session
                
            except Exception as e:
                logger.error(f"Failed to create RLS session for org {org.id}: {e}")
                raise HTTPException(
                    status_code=500,
                    detail="Failed to establish secure database connection"
                )
        else:
            # Fallback to regular session if RLS disabled
            regular_session = next(get_db())
            logger.warning(f"RLS disabled - using regular session for org: {org.name}")
            return org, regular_session
    
    @staticmethod
    async def get_authenticated_admin_with_rls(
        current_admin: AdminUser = Depends(get_current_admin_user)
    ) -> Tuple[AdminUser, Session]:
        """
        Get authenticated admin user with RLS-configured database session.
        
        Args:
            current_admin: Authenticated admin user from JWT token
        
        Returns:
            Tuple of (AdminUser, Session with admin RLS context)
        
        Raises:
            HTTPException: If RLS configuration fails
        """
        if settings.enable_rls:
            try:
                db_manager = get_db_manager()
                rls_session = db_manager.get_admin_session(current_admin.id)
                
                # Log admin RLS context activation for audit
                logger.info(f"Admin RLS context activated for: {current_admin.username} (ID: {current_admin.id})")
                
                return current_admin, rls_session
                
            except Exception as e:
                logger.error(f"Failed to create admin RLS session for {current_admin.id}: {e}")
                raise HTTPException(
                    status_code=500,
                    detail="Failed to establish secure admin database connection"
                )
        else:
            # Fallback to regular session if RLS disabled
            regular_session = next(get_db())
            logger.warning(f"RLS disabled - using regular session for admin: {current_admin.username}")
            return current_admin, regular_session


# Convenience dependency instances
rls_auth = RLSAuthenticationDependencies()


async def get_org_and_rls_db(
    auth_data: Tuple[Organization, Session] = Depends(rls_auth.get_authenticated_org_with_rls)
) -> Tuple[Organization, Session]:
    """
    Dependency to get authenticated organization and RLS database session.
    
    Returns:
        Tuple of (Organization, RLS-configured Session)
    """
    return auth_data


async def get_admin_and_rls_db(
    auth_data: Tuple[AdminUser, Session] = Depends(rls_auth.get_authenticated_admin_with_rls)
) -> Tuple[AdminUser, Session]:
    """
    Dependency to get authenticated admin user and RLS database session.
    
    Returns:
        Tuple of (AdminUser, RLS-configured Session)
    """
    return auth_data


async def get_rls_tenant_session(organization_id: UUID) -> Session:
    """
    Get RLS-configured database session for specific tenant.
    
    Args:
        organization_id: Tenant organization ID
    
    Returns:
        Session with tenant RLS context
    
    Raises:
        HTTPException: If RLS not available or session creation fails
    """
    if not settings.enable_rls:
        raise HTTPException(
            status_code=503,
            detail="RLS not enabled on this instance"
        )
    
    try:
        db_manager = get_db_manager()
        return db_manager.get_tenant_session(organization_id)
    except Exception as e:
        logger.error(f"Failed to create tenant session for org {organization_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to establish secure database connection"
        )


async def get_rls_admin_session(admin_user_id: UUID) -> Session:
    """
    Get RLS-configured database session for admin operations.
    
    Args:
        admin_user_id: Admin user ID
    
    Returns:
        Session with admin RLS context
    
    Raises:
        HTTPException: If RLS not available or session creation fails
    """
    if not settings.enable_rls:
        raise HTTPException(
            status_code=503,
            detail="RLS not enabled on this instance"
        )
    
    try:
        db_manager = get_db_manager()
        return db_manager.get_admin_session(admin_user_id)
    except Exception as e:
        logger.error(f"Failed to create admin session for user {admin_user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to establish secure admin database connection"
        )


# Legacy compatibility - these maintain existing API behavior but add RLS warnings
async def get_authenticated_org_legacy(
    db: Session = Depends(get_db),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    x_api_secret: Optional[str] = Header(None, alias="X-API-Secret")
) -> Organization:
    """
    Legacy organization authentication without RLS context.
    
    WARNING: This provides authentication without RLS protection.
    Use get_org_and_rls_db() for secure multi-tenant operations.
    
    Args:
        db: Database session (non-RLS)
        x_api_key: Organization API Key from X-API-Key header
        x_api_secret: Organization API Secret from X-API-Secret header
    
    Returns:
        Organization: Authenticated organization
    
    Raises:
        HTTPException: If authentication fails
    """
    if settings.enable_rls:
        logger.warning("Using legacy authentication without RLS protection")
    
    if not x_api_key or not x_api_secret:
        raise HTTPException(
            status_code=401, 
            detail="Missing X-API-Key or X-API-Secret headers"
        )
    
    try:
        org = authenticate_organization(db, x_api_key, x_api_secret)
        if not org:
            raise HTTPException(
                status_code=401, 
                detail="Invalid API credentials"
            )
        return org
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        raise HTTPException(
            status_code=401, 
            detail="Authentication failed"
        )


# RLS Health Check Dependencies
async def get_rls_health_info():
    """
    Get RLS health and configuration information.
    
    Returns:
        Dict with RLS status and health information
    """
    if not settings.enable_rls:
        return {
            "rls_enabled": False,
            "status": "disabled",
            "message": "RLS is disabled in configuration"
        }
    
    try:
        db_manager = get_db_manager() 
        health_info = db_manager.health_check()
        return {
            "rls_enabled": True,
            "status": health_info['overall_status'],
            "details": health_info
        }
    except Exception as e:
        logger.error(f"RLS health check failed: {e}")
        return {
            "rls_enabled": True,
            "status": "unhealthy",
            "error": str(e)
        }


# Session cleanup utilities
class RLSSessionManager:
    """
    Context manager for RLS database sessions with automatic cleanup.
    """
    
    def __init__(self, session: Session):
        self.session = session
    
    def __enter__(self):
        return self.session
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            if exc_type is not None:
                self.session.rollback()
            else:
                self.session.commit()
        except Exception as e:
            logger.error(f"Error during session cleanup: {e}")
            self.session.rollback()
        finally:
            self.session.close()


def with_rls_session_cleanup(session: Session) -> RLSSessionManager:
    """
    Wrap RLS session with automatic cleanup and transaction management.
    
    Args:
        session: RLS-configured database session
    
    Returns:
        RLSSessionManager: Context manager for session
    """
    return RLSSessionManager(session)