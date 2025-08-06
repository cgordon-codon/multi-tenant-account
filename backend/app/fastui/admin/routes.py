"""
Admin portal routes for FastUI application.

This module provides all admin portal endpoints including dashboard,
organization management, user administration, and system monitoring.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import text, func
from fastui import FastUI, AnyComponent
import logging

# Import backend dependencies
from ...core import get_db, settings
from ...auth import get_current_admin_user, require_super_admin
from ...models import Organization, User, AdminUser
from ...crud import (
    create_organization as crud_create_organization,
    create_admin_user as crud_create_admin_user,
    list_admin_users as crud_list_admin_users,
    get_admin_user_by_id as crud_get_admin_user_by_id
)

# Import UI components and models
from .components import AdminComponents
from .models import (
    AdminDashboardStats, OrganizationSummary, UserSummary, AdminUserSummary,
    SystemHealthInfo, SystemStatus, OrganizationStatus, CreateOrganizationForm,
    CreateAdminUserForm, PaginatedResponse
)
from ..auth import get_current_ui_admin
from ..security import validate_pagination_params

logger = logging.getLogger(__name__)

# Create admin router
admin_router = APIRouter(prefix="/api/admin")


@admin_router.get("/", response_model=FastUI, response_model_exclude_none=True)
async def admin_dashboard(
    current_admin: Dict[str, Any] = Depends(get_current_ui_admin),
    db: Session = Depends(get_db)
) -> List[AnyComponent]:
    """Admin dashboard with system overview."""
    try:
        # Gather dashboard statistics
        stats = await _get_dashboard_stats(db)
        
        # Create dashboard components
        content = AdminComponents.create_dashboard_stats(stats)
        
        # Wrap in admin layout
        return AdminComponents.create_admin_layout(
            content=content,
            current_admin=current_admin,
            active_nav="dashboard"
        )
        
    except Exception as e:
        logger.error(f"Admin dashboard error: {e}")
        return AdminComponents.create_admin_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Dashboard Error", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load dashboard data. Please try again.")
                    ]
                )
            ],
            current_admin=current_admin,
            active_nav="dashboard"
        )


@admin_router.get("/organizations", response_model=FastUI, response_model_exclude_none=True)
async def admin_organizations_list(
    current_admin: Dict[str, Any] = Depends(get_current_ui_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
) -> List[AnyComponent]:
    """List all organizations."""
    try:
        # Validate pagination
        page, page_size = validate_pagination_params(page, page_size)
        
        # Get organizations with pagination
        offset = (page - 1) * page_size
        
        # Query organizations with user counts
        query = db.query(Organization).order_by(Organization.created_at.desc())
        total = query.count()
        organizations = query.offset(offset).limit(page_size).all()
        
        # Convert to summary objects with user counts
        org_summaries = []
        for org in organizations:
            user_count = db.query(func.count(User.id)).filter(User.organization_id == org.id).scalar() or 0
            
            # Get last activity (most recent user login)
            last_activity = db.query(func.max(User.last_login_at)).filter(
                User.organization_id == org.id
            ).scalar()
            
            org_summaries.append(OrganizationSummary(
                id=org.id,
                name=org.name,
                domain=getattr(org, 'domain', None),
                status=OrganizationStatus.ACTIVE if org.is_active else OrganizationStatus.INACTIVE,
                user_count=user_count,
                api_key=org.api_key,
                created_at=org.created_at,
                last_activity=last_activity
            ))
        
        total_pages = (total + page_size - 1) // page_size
        
        # Create organizations table
        content = AdminComponents.create_organizations_table(
            organizations=org_summaries,
            page=page,
            total_pages=total_pages
        )
        
        return AdminComponents.create_admin_layout(
            content=content,
            current_admin=current_admin,
            active_nav="organizations"
        )
        
    except Exception as e:
        logger.error(f"Organizations list error: {e}")
        return AdminComponents.create_admin_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Error Loading Organizations", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load organizations. Please try again.")
                    ]
                )
            ],
            current_admin=current_admin,
            active_nav="organizations"
        )


@admin_router.get("/users", response_model=FastUI, response_model_exclude_none=True)
async def admin_users_list(
    current_admin: Dict[str, Any] = Depends(get_current_ui_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
) -> List[AnyComponent]:
    """List all organization users."""
    try:
        # Validate pagination
        page, page_size = validate_pagination_params(page, page_size)
        
        # Get users with organization info
        offset = (page - 1) * page_size
        
        query = db.query(User, Organization).join(
            Organization, User.organization_id == Organization.id
        ).order_by(User.created_at.desc())
        
        total = query.count()
        results = query.offset(offset).limit(page_size).all()
        
        # Convert to summary objects
        user_summaries = []
        for user, org in results:
            user_summaries.append(UserSummary(
                id=user.id,
                email=user.email,
                first_name=user.first_name,
                last_name=user.last_name,
                organization_id=user.organization_id,
                organization_name=org.name,
                is_active=user.is_active,
                is_admin=getattr(user, 'is_admin', False),
                last_login_at=user.last_login_at,
                created_at=user.created_at
            ))
        
        total_pages = (total + page_size - 1) // page_size
        
        # Create users table
        content = AdminComponents.create_users_table(
            users=user_summaries,
            page=page,
            total_pages=total_pages
        )
        
        return AdminComponents.create_admin_layout(
            content=content,
            current_admin=current_admin,
            active_nav="users"
        )
        
    except Exception as e:
        logger.error(f"Users list error: {e}")
        return AdminComponents.create_admin_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Error Loading Users", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load users. Please try again.")
                    ]
                )
            ],
            current_admin=current_admin,
            active_nav="users"
        )


@admin_router.get("/admin-users", response_model=FastUI, response_model_exclude_none=True)
async def admin_users_management(
    current_admin: Dict[str, Any] = Depends(get_current_ui_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
) -> List[AnyComponent]:
    """Manage admin users."""
    try:
        # Validate pagination
        page, page_size = validate_pagination_params(page, page_size)
        
        # Get admin users
        offset = (page - 1) * page_size
        admin_users = crud_list_admin_users(
            db=db,
            skip=offset,
            limit=page_size,
            active_only=False
        )
        
        # Get total count
        total = db.query(func.count(AdminUser.id)).scalar() or 0
        total_pages = (total + page_size - 1) // page_size
        
        # Convert to summary objects
        admin_summaries = []
        for admin in admin_users:
            admin_summaries.append(AdminUserSummary(
                id=admin.id,
                username=admin.username,
                email=admin.email,
                first_name=admin.first_name,
                last_name=admin.last_name,
                is_active=admin.is_active,
                is_super_admin=admin.is_super_admin,
                last_login_at=admin.last_login_at,
                created_at=admin.created_at
            ))
        
        # Create admin users table
        content = AdminComponents.create_admin_users_table(
            admin_users=admin_summaries,
            page=page,
            total_pages=total_pages,
            current_admin_id=current_admin.get("id", "")
        )
        
        return AdminComponents.create_admin_layout(
            content=content,
            current_admin=current_admin,
            active_nav="admin-users"
        )
        
    except Exception as e:
        logger.error(f"Admin users management error: {e}")
        return AdminComponents.create_admin_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Error Loading Admin Users", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load admin users. Please try again.")
                    ]
                )
            ],
            current_admin=current_admin,
            active_nav="admin-users"
        )


@admin_router.get("/system/health", response_model=FastUI, response_model_exclude_none=True)
async def system_health_monitor(
    current_admin: Dict[str, Any] = Depends(get_current_ui_admin),
    db: Session = Depends(get_db)
) -> List[AnyComponent]:
    """System health monitoring dashboard."""
    try:
        # Gather system health information
        health_info = await _get_system_health(db)
        
        # Create health monitoring panel
        content = AdminComponents.create_system_health_panel(health_info)
        
        return AdminComponents.create_admin_layout(
            content=content,
            current_admin=current_admin,
            active_nav="health"
        )
        
    except Exception as e:
        logger.error(f"System health monitor error: {e}")
        return AdminComponents.create_admin_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Health Monitor Error", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load system health data. Please try again.")
                    ]
                )
            ],
            current_admin=current_admin,
            active_nav="health"
        )


# Helper functions

async def _get_dashboard_stats(db: Session) -> AdminDashboardStats:
    """Get dashboard statistics."""
    try:
        # Count organizations
        total_orgs = db.query(func.count(Organization.id)).scalar() or 0
        active_orgs = db.query(func.count(Organization.id)).filter(
            Organization.is_active == True
        ).scalar() or 0
        
        # Count users
        total_users = db.query(func.count(User.id)).scalar() or 0
        
        # Count admin users
        total_admin_users = db.query(func.count(AdminUser.id)).scalar() or 0
        
        # System status (simplified - in real app would check various services)
        system_status = SystemStatus.HEALTHY
        
        # Mock other stats (in real app would come from monitoring systems)
        uptime_percentage = 99.9
        api_requests_24h = 1234  # Would come from monitoring
        data_generated_24h = 50000  # Would come from job logs
        storage_used_mb = 1024.5  # Would come from file system
        active_sessions = 42  # Would come from session store
        
        return AdminDashboardStats(
            total_organizations=total_orgs,
            active_organizations=active_orgs,
            total_users=total_users,
            total_admin_users=total_admin_users,
            system_status=system_status,
            uptime_percentage=uptime_percentage,
            api_requests_24h=api_requests_24h,
            data_generated_24h=data_generated_24h,
            storage_used_mb=storage_used_mb,
            active_sessions=active_sessions
        )
        
    except Exception as e:
        logger.error(f"Error gathering dashboard stats: {e}")
        # Return default/empty stats on error
        return AdminDashboardStats(
            total_organizations=0,
            active_organizations=0,
            total_users=0,
            total_admin_users=0,
            system_status=SystemStatus.CRITICAL,
            uptime_percentage=0.0,
            api_requests_24h=0,
            data_generated_24h=0,
            storage_used_mb=0.0,
            active_sessions=0
        )


async def _get_system_health(db: Session) -> SystemHealthInfo:
    """Get system health information."""
    try:
        # Test database connection
        db.execute(text("SELECT 1"))
        database_status = "healthy"
        
        # Mock other health checks (in real app would check actual services)
        redis_status = "healthy"
        rls_enabled = settings.enable_rls
        rls_status = "active" if rls_enabled else "disabled"
        security_status = "active"
        
        # Mock system metrics (in real app would come from system monitoring)
        import time
        uptime_seconds = int(time.time() % 86400)  # Mock uptime
        memory_usage_mb = 512.0
        cpu_usage_percent = 25.5
        disk_usage_percent = 45.2
        active_connections = 15
        error_rate_1h = 0.05
        
        return SystemHealthInfo(
            status=SystemStatus.HEALTHY,
            database_status=database_status,
            redis_status=redis_status,
            rls_enabled=rls_enabled,
            rls_status=rls_status,
            security_status=security_status,
            uptime_seconds=uptime_seconds,
            memory_usage_mb=memory_usage_mb,
            cpu_usage_percent=cpu_usage_percent,
            disk_usage_percent=disk_usage_percent,
            active_connections=active_connections,
            error_rate_1h=error_rate_1h
        )
        
    except Exception as e:
        logger.error(f"Error gathering system health: {e}")
        return SystemHealthInfo(
            status=SystemStatus.CRITICAL,
            database_status="error",
            redis_status="unknown",
            rls_enabled=False,
            rls_status="unknown",
            security_status="unknown",
            uptime_seconds=0,
            memory_usage_mb=0.0,
            cpu_usage_percent=0.0,
            disk_usage_percent=0.0,
            active_connections=0,
            error_rate_1h=100.0
        )


# Import missing components
from fastui.components import Div, Heading, Paragraph