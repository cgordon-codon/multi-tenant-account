"""
Tenant portal routes for FastUI application.

This module provides all tenant portal endpoints including dashboard,
user management, data generation, and settings.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Query, Request, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from fastui import FastUI, AnyComponent
import logging
import json

# Import backend dependencies
from ...core import get_db, settings
from ...models import Organization, User
from ...crud import (
    create_user as crud_create_user,
    list_users as crud_list_users
)

# Import UI components and models
from .components import TenantComponents
from .models import (
    TenantDashboardStats, OrganizationUserSummary, DataGenerationJob,
    DataGenerationRequest, QualityMetrics, UserRole, DataGenerationStatus,
    CreateUserForm, GenerationProgress
)
from ..auth import get_current_ui_user
from ..security import validate_pagination_params

logger = logging.getLogger(__name__)

# Create tenant router
tenant_router = APIRouter(prefix="/api")


@tenant_router.get("/dashboard", response_model=FastUI, response_model_exclude_none=True)
async def tenant_dashboard(
    current_user: Dict[str, Any] = Depends(get_current_ui_user),
    db: Session = Depends(get_db)
) -> List[AnyComponent]:
    """Tenant dashboard with organization overview."""
    try:
        # Gather dashboard statistics
        stats = await _get_tenant_dashboard_stats(db, current_user["organization_id"])
        
        # Create dashboard components
        content = TenantComponents.create_dashboard_stats(stats)
        
        # Wrap in tenant layout
        return TenantComponents.create_tenant_layout(
            content=content,
            current_user=current_user,
            active_nav="dashboard"
        )
        
    except Exception as e:
        logger.error(f"Tenant dashboard error: {e}")
        return TenantComponents.create_tenant_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Dashboard Error", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load dashboard data. Please try again.")
                    ]
                )
            ],
            current_user=current_user,
            active_nav="dashboard"
        )


@tenant_router.get("/users", response_model=FastUI, response_model_exclude_none=True)
async def tenant_users_list(
    current_user: Dict[str, Any] = Depends(get_current_ui_user),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
) -> List[AnyComponent]:
    """List users in current organization."""
    try:
        # Check if user has admin privileges
        if not current_user.get("is_admin", False):
            raise HTTPException(status_code=403, detail="Admin privileges required")
        
        # Validate pagination
        page, page_size = validate_pagination_params(page, page_size)
        
        # Get organization
        org_id = UUID(current_user["organization_id"])
        
        # Get users with pagination
        offset = (page - 1) * page_size
        query = db.query(User).filter(User.organization_id == org_id).order_by(User.created_at.desc())
        total = query.count()
        users = query.offset(offset).limit(page_size).all()
        
        # Convert to summary objects
        user_summaries = []
        for user in users:
            user_summaries.append(OrganizationUserSummary(
                id=user.id,
                email=user.email,
                first_name=user.first_name,
                last_name=user.last_name,
                role=UserRole.ADMIN if getattr(user, 'is_admin', False) else UserRole.USER,
                is_active=user.is_active,
                last_login_at=user.last_login_at,
                created_at=user.created_at
            ))
        
        total_pages = (total + page_size - 1) // page_size
        
        # Create users table
        content = TenantComponents.create_users_table(
            users=user_summaries,
            page=page,
            total_pages=total_pages,
            current_user_id=current_user["id"]
        )
        
        return TenantComponents.create_tenant_layout(
            content=content,
            current_user=current_user,
            active_nav="users"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Users list error: {e}")
        return TenantComponents.create_tenant_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Error Loading Users", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load users. Please try again.")
                    ]
                )
            ],
            current_user=current_user,
            active_nav="users"
        )


@tenant_router.get("/data-generation", response_model=FastUI, response_model_exclude_none=True)
async def data_generation_form(
    current_user: Dict[str, Any] = Depends(get_current_ui_user)
) -> List[AnyComponent]:
    """Data generation form interface."""
    try:
        # Create data generation form
        content = TenantComponents.create_data_generation_form()
        
        return TenantComponents.create_tenant_layout(
            content=content,
            current_user=current_user,
            active_nav="data-generation"
        )
        
    except Exception as e:
        logger.error(f"Data generation form error: {e}")
        return TenantComponents.create_tenant_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Form Error", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load data generation form. Please try again.")
                    ]
                )
            ],
            current_user=current_user,
            active_nav="data-generation"
        )


@tenant_router.post("/data-generation/generate")
async def generate_data(
    generation_request: DataGenerationRequest,
    background_tasks: BackgroundTasks,
    current_user: Dict[str, Any] = Depends(get_current_ui_user),
    db: Session = Depends(get_db)
):
    """Start data generation job."""
    try:
        # Create a new generation job record
        job_id = uuid4()
        
        # In a real implementation, this would:
        # 1. Validate the schema
        # 2. Create a job record in the database
        # 3. Start the generation process in the background
        # 4. Return the job ID for tracking
        
        # For now, return a mock job ID
        logger.info(f"Starting data generation job for user {current_user['email']}: {generation_request.dataset_name}")
        
        # Add background task (mock implementation)
        background_tasks.add_task(_mock_data_generation, job_id, generation_request, current_user)
        
        return {
            "job_id": str(job_id),
            "status": "pending",
            "message": "Data generation job started successfully",
            "redirect_url": f"/data-generation/jobs/{job_id}"
        }
        
    except Exception as e:
        logger.error(f"Data generation error: {e}")
        raise HTTPException(status_code=500, detail="Failed to start data generation")


@tenant_router.get("/data-generation/history", response_model=FastUI, response_model_exclude_none=True)
async def data_generation_history(
    current_user: Dict[str, Any] = Depends(get_current_ui_user),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
) -> List[AnyComponent]:
    """Data generation history."""
    try:
        # Validate pagination
        page, page_size = validate_pagination_params(page, page_size)
        
        # Get mock generation jobs (in real implementation, query from database)
        jobs = await _get_mock_generation_jobs(current_user["organization_id"], page, page_size)
        total_pages = 3  # Mock total pages
        
        # Create jobs table
        content = TenantComponents.create_generation_jobs_table(
            jobs=jobs,
            page=page,
            total_pages=total_pages
        )
        
        return TenantComponents.create_tenant_layout(
            content=content,
            current_user=current_user,
            active_nav="history"
        )
        
    except Exception as e:
        logger.error(f"Generation history error: {e}")
        return TenantComponents.create_tenant_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Error Loading History", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load generation history. Please try again.")
                    ]
                )
            ],
            current_user=current_user,
            active_nav="history"
        )


@tenant_router.get("/data-generation/quality", response_model=FastUI, response_model_exclude_none=True)
async def data_quality_reports(
    current_user: Dict[str, Any] = Depends(get_current_ui_user),
    db: Session = Depends(get_db)
) -> List[AnyComponent]:
    """Data quality reports."""
    try:
        # Get mock quality metrics (in real implementation, compute from actual data)
        metrics = QualityMetrics(
            overall_score=0.85,
            completeness=0.92,
            validity=0.88,
            consistency=0.83,
            uniqueness=0.95,
            accuracy=0.79,
            statistical_similarity=0.87
        )
        
        # Create quality metrics panel
        content = TenantComponents.create_quality_metrics_panel(metrics)
        
        return TenantComponents.create_tenant_layout(
            content=content,
            current_user=current_user,
            active_nav="quality"
        )
        
    except Exception as e:
        logger.error(f"Quality reports error: {e}")
        return TenantComponents.create_tenant_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Error Loading Quality Reports", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load quality reports. Please try again.")
                    ]
                )
            ],
            current_user=current_user,
            active_nav="quality"
        )


@tenant_router.get("/data-generation/jobs/{job_id}/progress")
async def get_generation_progress(
    job_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_ui_user)
):
    """Get real-time progress for generation job."""
    try:
        # In real implementation, query job status from database
        # For now, return mock progress
        progress = GenerationProgress(
            job_id=job_id,
            status=DataGenerationStatus.RUNNING,
            progress_percent=65.5,
            current_step="Generating customer records",
            estimated_completion=datetime.utcnow() + timedelta(minutes=5),
            rows_completed=6550,
            rows_total=10000
        )
        
        return progress
        
    except Exception as e:
        logger.error(f"Progress tracking error: {e}")
        raise HTTPException(status_code=500, detail="Unable to get job progress")


# Helper functions

async def _get_tenant_dashboard_stats(db: Session, organization_id: str) -> TenantDashboardStats:
    """Get tenant dashboard statistics."""
    try:
        org_id = UUID(organization_id)
        
        # Count users in organization
        total_users = db.query(func.count(User.id)).filter(
            User.organization_id == org_id
        ).scalar() or 0
        
        active_users = db.query(func.count(User.id)).filter(
            User.organization_id == org_id,
            User.is_active == True
        ).scalar() or 0
        
        # Mock other stats (in real app would come from job/usage tables)
        data_generation_jobs = 15
        rows_generated_total = 150000
        rows_generated_30d = 45000
        api_calls_30d = 1250
        storage_used_mb = 256.7
        last_generation_job = datetime.utcnow() - timedelta(hours=3)
        
        return TenantDashboardStats(
            total_users=total_users,
            active_users=active_users,
            data_generation_jobs=data_generation_jobs,
            rows_generated_total=rows_generated_total,
            rows_generated_30d=rows_generated_30d,
            api_calls_30d=api_calls_30d,
            storage_used_mb=storage_used_mb,
            last_generation_job=last_generation_job
        )
        
    except Exception as e:
        logger.error(f"Error gathering tenant dashboard stats: {e}")
        # Return default stats on error
        return TenantDashboardStats(
            total_users=0,
            active_users=0,
            data_generation_jobs=0,
            rows_generated_total=0,
            rows_generated_30d=0,
            api_calls_30d=0,
            storage_used_mb=0.0,
            last_generation_job=None
        )


async def _get_mock_generation_jobs(organization_id: str, page: int, page_size: int) -> List[DataGenerationJob]:
    """Get mock generation jobs for demonstration."""
    # In real implementation, this would query the database
    mock_jobs = [
        DataGenerationJob(
            id=uuid4(),
            dataset_name="Customer Data",
            table_name="customers",
            num_rows=10000,
            status=DataGenerationStatus.COMPLETED,
            progress_percent=100.0,
            created_at=datetime.utcnow() - timedelta(hours=2),
            started_at=datetime.utcnow() - timedelta(hours=2),
            completed_at=datetime.utcnow() - timedelta(hours=1, minutes=30),
            quality_score=0.85,
            generation_time_seconds=1800.5
        ),
        DataGenerationJob(
            id=uuid4(),
            dataset_name="Sales Transactions",
            table_name="sales",
            num_rows=50000,
            status=DataGenerationStatus.RUNNING,
            progress_percent=65.2,
            created_at=datetime.utcnow() - timedelta(minutes=30),
            started_at=datetime.utcnow() - timedelta(minutes=25)
        ),
        DataGenerationJob(
            id=uuid4(),
            dataset_name="Product Catalog",
            table_name="products",
            num_rows=5000,
            status=DataGenerationStatus.FAILED,
            progress_percent=25.0,
            created_at=datetime.utcnow() - timedelta(hours=6),
            started_at=datetime.utcnow() - timedelta(hours=6),
            error_message="Schema validation failed: Invalid column type for 'price'"
        )
    ]
    
    # Return paginated results
    start = (page - 1) * page_size
    end = start + page_size
    return mock_jobs[start:end]


async def _mock_data_generation(job_id: UUID, request: DataGenerationRequest, user: Dict[str, Any]):
    """Mock data generation background task."""
    # In real implementation, this would:
    # 1. Parse and validate the schema
    # 2. Use the enhanced_data_generator.py to generate data
    # 3. Update job status and progress in database
    # 4. Store generated data and quality metrics
    # 5. Send notifications when complete
    
    logger.info(f"Mock data generation started for job {job_id}")
    # Simulate generation process...
    logger.info(f"Mock data generation completed for job {job_id}")


# Import missing components
from fastui.components import Div, Heading, Paragraph