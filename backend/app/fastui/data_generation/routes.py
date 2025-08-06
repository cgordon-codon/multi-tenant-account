"""
Data generation routes for FastUI application.

This module provides all data generation endpoints including form handling,
job management, and real-time progress tracking.
"""

import asyncio
import json
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Query, Request, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from sqlalchemy.orm import Session
from fastui import FastUI, AnyComponent
import logging

# Import backend dependencies
from ...core import get_db, settings

# Import UI components and models
from .components import DataGenerationComponents
from .models import (
    GenerationConfig, GenerationProgress, GenerationResult, ValidationResult,
    QualityMetrics, SchemaTemplate, DataSchema, ProgressStage, GenerationMethod
)
from .websockets import send_progress_update, send_completion_notification, send_error_notification
from ..auth import get_current_ui_user
from ..tenant.components import TenantComponents

logger = logging.getLogger(__name__)

# Create data generation router
data_gen_router = APIRouter(prefix="/api/data-generation")

# In-memory job storage (in production, use database)
active_jobs: Dict[str, Dict[str, Any]] = {}


@data_gen_router.get("/", response_model=FastUI, response_model_exclude_none=True)
async def data_generation_interface(
    current_user: Dict[str, Any] = Depends(get_current_ui_user)
) -> List[AnyComponent]:
    """Interactive data generation interface."""
    try:
        # Get available templates
        templates = await _get_schema_templates()
        
        # Create generation form
        content = DataGenerationComponents.create_generation_form(templates)
        
        return TenantComponents.create_tenant_layout(
            content=content,
            current_user=current_user,
            active_nav="data-generation"
        )
        
    except Exception as e:
        logger.error(f"Data generation interface error: {e}")
        return TenantComponents.create_tenant_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Interface Error", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load data generation interface. Please try again.")
                    ]
                )
            ],
            current_user=current_user,
            active_nav="data-generation"
        )


@data_gen_router.post("/validate")
async def validate_schema(
    schema_data: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_ui_user)
):
    """Validate data generation schema."""
    try:
        # Parse and validate schema
        validation_result = await _validate_generation_schema(schema_data)
        
        return validation_result
        
    except Exception as e:
        logger.error(f"Schema validation error: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[f"Validation failed: {str(e)}"],
            warnings=[],
            suggestions=["Please check your schema format and try again."]
        )


@data_gen_router.post("/generate")
async def start_generation(
    config: GenerationConfig,
    background_tasks: BackgroundTasks,
    current_user: Dict[str, Any] = Depends(get_current_ui_user),
    db: Session = Depends(get_db)
):
    """Start data generation job."""
    try:
        # Validate configuration
        validation = await _validate_generation_schema(config.dict())
        if not validation.is_valid:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "Schema validation failed",
                    "errors": validation.errors,
                    "warnings": validation.warnings
                }
            )
        
        # Create job
        job_id = uuid4()
        job_info = {
            "id": str(job_id),
            "user_id": current_user["id"],
            "organization_id": current_user["organization_id"],
            "config": config.dict(),
            "status": "pending",
            "created_at": datetime.utcnow(),
            "progress": None,
            "result": None
        }
        
        active_jobs[str(job_id)] = job_info
        
        # Start generation in background
        background_tasks.add_task(
            _execute_generation_job,
            job_id,
            config,
            current_user
        )
        
        logger.info(f"Started data generation job {job_id} for user {current_user['email']}")
        
        return {
            "job_id": str(job_id),
            "status": "pending",
            "message": "Data generation job started successfully",
            "progress_url": f"/data-generation/jobs/{job_id}/progress",
            "websocket_url": f"/ws/data-generation/{job_id}"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Generation start error: {e}")
        raise HTTPException(status_code=500, detail="Failed to start data generation")


@data_gen_router.get("/jobs/{job_id}", response_model=FastUI, response_model_exclude_none=True)
async def job_progress_page(
    job_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_ui_user)
) -> List[AnyComponent]:
    """Job progress tracking page."""
    try:
        job_info = active_jobs.get(str(job_id))
        if not job_info:
            raise HTTPException(status_code=404, detail="Job not found")
        
        # Check user access
        if job_info["user_id"] != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Create progress component
        if job_info.get("progress"):
            progress_data = GenerationProgress(**job_info["progress"])
            progress_component = DataGenerationComponents.create_real_time_progress(progress_data)
        else:
            progress_component = Card(
                class_name="p-6 text-center",
                components=[
                    Heading("Initializing...", level=2),
                    Spinner(),
                    Paragraph("Job is being prepared for execution.")
                ]
            )
        
        content = [
            Div(
                class_name="flex justify-between items-center mb-6",
                components=[
                    Heading(f"Generation Job: {job_info['config']['dataset_name']}", level=1),
                    Button(
                        "Back to Dashboard",
                        on_click=GoToEvent(url="/dashboard"),
                        class_name="btn-outline"
                    )
                ]
            ),
            progress_component,
            
            # Job details
            Card(
                class_name="mt-6 p-6",
                components=[
                    Heading("Job Configuration", level=3, class_name="mb-4"),
                    Grid(
                        columns=2,
                        gap=6,
                        components=[
                            Div(
                                components=[
                                    Paragraph("Dataset Name:", class_name="font-medium"),
                                    Paragraph(job_info['config']['dataset_name'])
                                ]
                            ),
                            Div(
                                components=[
                                    Paragraph("Rows to Generate:", class_name="font-medium"),
                                    Paragraph(f"{job_info['config']['num_rows']:,}")
                                ]
                            ),
                            Div(
                                components=[
                                    Paragraph("Output Format:", class_name="font-medium"),
                                    Paragraph(job_info['config']['output_format'].upper())
                                ]
                            ),
                            Div(
                                components=[
                                    Paragraph("Generation Method:", class_name="font-medium"),
                                    Paragraph(job_info['config']['schema']['generation_method'].replace('_', ' ').title())
                                ]
                            )
                        ]
                    )
                ]
            )
        ]
        
        return TenantComponents.create_tenant_layout(
            content=content,
            current_user=current_user,
            active_nav="data-generation"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Job progress page error: {e}")
        return TenantComponents.create_tenant_layout(
            content=[
                Div(
                    class_name="text-center py-8",
                    components=[
                        Heading("Error Loading Job", level=2, class_name="text-red-600"),
                        Paragraph("Unable to load job progress. Please try again.")
                    ]
                )
            ],
            current_user=current_user,
            active_nav="data-generation"
        )


@data_gen_router.get("/jobs/{job_id}/progress")
async def get_job_progress(
    job_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_ui_user)
):
    """Get current job progress (for polling)."""
    try:
        job_info = active_jobs.get(str(job_id))
        if not job_info:
            raise HTTPException(status_code=404, detail="Job not found")
        
        # Check user access
        if job_info["user_id"] != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        return {
            "job_id": str(job_id),
            "status": job_info["status"],
            "progress": job_info.get("progress"),
            "result": job_info.get("result"),
            "created_at": job_info["created_at"],
            "updated_at": job_info.get("updated_at", job_info["created_at"])
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get job progress error: {e}")
        raise HTTPException(status_code=500, detail="Unable to get job progress")


@data_gen_router.post("/jobs/{job_id}/cancel")
async def cancel_job(
    job_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_ui_user)
):
    """Cancel running job."""
    try:
        job_info = active_jobs.get(str(job_id))
        if not job_info:
            raise HTTPException(status_code=404, detail="Job not found")
        
        # Check user access
        if job_info["user_id"] != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        if job_info["status"] not in ["pending", "running"]:
            raise HTTPException(status_code=400, detail="Job cannot be cancelled")
        
        # Update job status
        job_info["status"] = "cancelled"
        job_info["updated_at"] = datetime.utcnow()
        
        # Notify via WebSocket
        await send_error_notification(
            job_id,
            "Job cancelled by user",
            {"cancelled_at": datetime.utcnow().isoformat()}
        )
        
        logger.info(f"Job {job_id} cancelled by user {current_user['email']}")
        
        return {"message": "Job cancelled successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Cancel job error: {e}")
        raise HTTPException(status_code=500, detail="Unable to cancel job")


@data_gen_router.get("/jobs/{job_id}/download")
async def download_result(
    job_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_ui_user)
):
    """Download generation result file."""
    try:
        job_info = active_jobs.get(str(job_id))
        if not job_info:
            raise HTTPException(status_code=404, detail="Job not found")
        
        # Check user access
        if job_info["user_id"] != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        if job_info["status"] != "completed":
            raise HTTPException(status_code=400, detail="Job not completed")
        
        result = job_info.get("result")
        if not result or not result.get("output_file_path"):
            raise HTTPException(status_code=404, detail="Result file not found")
        
        # In real implementation, return actual file
        # For now, return placeholder response
        return JSONResponse(
            content={
                "message": "File download would start here",
                "file_path": result["output_file_path"],
                "file_size_mb": result.get("output_file_size_mb", 0)
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Download result error: {e}")
        raise HTTPException(status_code=500, detail="Unable to download result")


@data_gen_router.get("/templates")
async def get_templates():
    """Get available schema templates."""
    try:
        templates = await _get_schema_templates()
        return {"templates": templates}
        
    except Exception as e:
        logger.error(f"Get templates error: {e}")
        raise HTTPException(status_code=500, detail="Unable to get templates")


@data_gen_router.get("/templates/{template_id}")
async def get_template(template_id: str):
    """Get specific template details."""
    try:
        templates = await _get_schema_templates()
        template = next((t for t in templates if t["id"] == template_id), None)
        
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")
        
        return template
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get template error: {e}")
        raise HTTPException(status_code=500, detail="Unable to get template")


# Helper functions

async def _get_schema_templates() -> List[Dict[str, Any]]:
    """Get available schema templates."""
    # Mock templates for demonstration
    return [
        {
            "id": "customers",
            "name": "Customer Database",
            "description": "Typical customer information with demographics and contact details",
            "category": "Business",
            "difficulty_level": "beginner",
            "estimated_rows": 1000,
            "estimated_generation_time_seconds": 30,
            "tags": ["customers", "demographics", "business", "crm"],
            "schema": {
                "table_name": "customers",
                "columns": [
                    {"name": "id", "data_type": "integer", "primary_key": True},
                    {"name": "first_name", "data_type": "name"},
                    {"name": "last_name", "data_type": "name"},
                    {"name": "email", "data_type": "email", "unique": True},
                    {"name": "phone", "data_type": "phone"},
                    {"name": "address", "data_type": "address"},
                    {"name": "city", "data_type": "string"},
                    {"name": "state", "data_type": "string"},
                    {"name": "zip_code", "data_type": "string"},
                    {"name": "age", "data_type": "integer", "min_value": 18, "max_value": 80},
                    {"name": "created_at", "data_type": "datetime"}
                ],
                "generation_method": "faker"
            }
        },
        {
            "id": "sales",
            "name": "Sales Transactions",
            "description": "E-commerce sales data with products, orders, and customer relationships",
            "category": "E-commerce",
            "difficulty_level": "intermediate",
            "estimated_rows": 5000,
            "estimated_generation_time_seconds": 120,
            "tags": ["sales", "transactions", "e-commerce", "orders"],
            "schema": {
                "table_name": "sales",
                "columns": [
                    {"name": "transaction_id", "data_type": "uuid", "primary_key": True},
                    {"name": "customer_id", "data_type": "integer"},
                    {"name": "product_name", "data_type": "string"},
                    {"name": "category", "data_type": "string"},
                    {"name": "quantity", "data_type": "integer", "min_value": 1, "max_value": 10},
                    {"name": "unit_price", "data_type": "float", "min_value": 10.0, "max_value": 500.0},
                    {"name": "total_amount", "data_type": "float"},
                    {"name": "discount_percent", "data_type": "float", "min_value": 0.0, "max_value": 0.3},
                    {"name": "payment_method", "data_type": "string"},
                    {"name": "transaction_date", "data_type": "datetime"}
                ],
                "generation_method": "sdv_gaussian"
            }
        },
        {
            "id": "financial",
            "name": "Financial Records",
            "description": "Banking and financial transaction data with privacy considerations",
            "category": "Finance",
            "difficulty_level": "advanced",
            "estimated_rows": 10000,
            "estimated_generation_time_seconds": 300,
            "tags": ["finance", "banking", "transactions", "compliance"],
            "schema": {
                "table_name": "transactions",
                "columns": [
                    {"name": "transaction_id", "data_type": "uuid", "primary_key": True},
                    {"name": "account_number", "data_type": "string", "pattern": "[0-9]{10,12}"},
                    {"name": "transaction_type", "data_type": "string"},
                    {"name": "amount", "data_type": "float", "min_value": -10000.0, "max_value": 10000.0},
                    {"name": "balance_after", "data_type": "float"},
                    {"name": "merchant", "data_type": "string"},
                    {"name": "category", "data_type": "string"},
                    {"name": "description", "data_type": "text"},
                    {"name": "transaction_date", "data_type": "datetime"},
                    {"name": "is_flagged", "data_type": "boolean"}
                ],
                "generation_method": "sdv_ctgan"
            }
        }
    ]


async def _validate_generation_schema(schema_data: Dict[str, Any]) -> ValidationResult:
    """Validate generation schema."""
    errors = []
    warnings = []
    suggestions = []
    
    try:
        # Basic validation
        if not schema_data.get("dataset_name"):
            errors.append("Dataset name is required")
        
        if not schema_data.get("num_rows") or schema_data.get("num_rows", 0) <= 0:
            errors.append("Number of rows must be greater than 0")
        
        if schema_data.get("num_rows", 0) > 1000000:
            errors.append("Number of rows cannot exceed 1,000,000")
        
        # Schema validation
        schema = schema_data.get("schema", {})
        if not schema:
            errors.append("Data schema is required")
        else:
            columns = schema.get("columns", [])
            if not columns:
                errors.append("At least one column is required")
            
            # Check for primary key
            primary_keys = [col for col in columns if col.get("primary_key")]
            if not primary_keys:
                warnings.append("No primary key defined - consider adding one")
            elif len(primary_keys) > 1:
                errors.append("Only one primary key allowed")
        
        # Performance warnings
        num_rows = schema_data.get("num_rows", 0)
        generation_method = schema.get("generation_method", "faker")
        
        if generation_method in ["sdv_ctgan", "sdv_tablegan", "sdv_tvae"] and num_rows > 10000:
            warnings.append("Deep learning methods may be slow for large datasets")
        
        if num_rows > 100000:
            suggestions.append("Consider using batch processing for large datasets")
        
        # Estimates
        estimated_time = _estimate_generation_time(num_rows, generation_method)
        estimated_memory = _estimate_memory_usage(num_rows, len(columns))
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            suggestions=suggestions,
            estimated_generation_time=estimated_time,
            estimated_memory_usage=estimated_memory
        )
        
    except Exception as e:
        return ValidationResult(
            is_valid=False,
            errors=[f"Validation error: {str(e)}"],
            warnings=[],
            suggestions=[]
        )


def _estimate_generation_time(num_rows: int, method: str) -> int:
    """Estimate generation time in seconds."""
    base_rates = {
        "faker": 1000,  # rows per second
        "sdv_gaussian": 500,
        "sdv_copula": 300,
        "sdv_ctgan": 50,
        "sdv_tablegan": 30,
        "sdv_tvae": 40
    }
    
    rate = base_rates.get(method, 500)
    return max(1, int(num_rows / rate))


def _estimate_memory_usage(num_rows: int, num_columns: int) -> int:
    """Estimate memory usage in MB."""
    # Rough estimate: 8 bytes per cell + overhead
    base_usage = (num_rows * num_columns * 8) / (1024 * 1024)
    overhead = base_usage * 0.5  # 50% overhead
    return max(1, int(base_usage + overhead))


async def _execute_generation_job(job_id: UUID, config: GenerationConfig, user: Dict[str, Any]):
    """Execute data generation job in background."""
    job_str_id = str(job_id)
    job_info = active_jobs.get(job_str_id)
    
    if not job_info:
        logger.error(f"Job {job_id} not found in active jobs")
        return
    
    try:
        # Update job status
        job_info["status"] = "running"
        job_info["started_at"] = datetime.utcnow()
        
        # Simulate generation process with progress updates
        stages = [
            (ProgressStage.INITIALIZING, "Initializing generation environment", 5),
            (ProgressStage.VALIDATING_SCHEMA, "Validating data schema", 10),
            (ProgressStage.PREPARING_DATA, "Preparing data structures", 15),
            (ProgressStage.TRAINING_MODEL, "Training generation model", 30),
            (ProgressStage.GENERATING_DATA, "Generating synthetic data", 70),
            (ProgressStage.VALIDATING_OUTPUT, "Validating generated data", 85),
            (ProgressStage.SAVING_RESULTS, "Saving results to file", 95),
            (ProgressStage.COMPUTING_QUALITY, "Computing quality metrics", 98),
            (ProgressStage.COMPLETED, "Generation completed successfully", 100)
        ]
        
        total_rows = config.num_rows
        rows_completed = 0
        
        for i, (stage, step_description, progress_percent) in enumerate(stages):
            if job_info["status"] == "cancelled":
                logger.info(f"Job {job_id} was cancelled, stopping execution")
                return
            
            # Create progress update
            progress = GenerationProgress(
                job_id=job_id,
                stage=stage,
                progress_percent=progress_percent,
                current_step=step_description,
                total_steps=len(stages),
                current_step_number=i + 1,
                started_at=job_info["started_at"],
                estimated_completion=datetime.utcnow() + timedelta(seconds=30),
                elapsed_seconds=(datetime.utcnow() - job_info["started_at"]).total_seconds(),
                rows_completed=rows_completed,
                rows_total=total_rows,
                current_batch=max(1, rows_completed // 1000),
                total_batches=max(1, total_rows // 1000),
                status_message=step_description,
                rows_per_second=100.0 + (i * 50),
                memory_usage_mb=256.0 + (i * 32),
                cpu_usage_percent=min(90.0, 20.0 + (i * 10))
            )
            
            # Update job progress
            job_info["progress"] = progress.dict()
            job_info["updated_at"] = datetime.utcnow()
            
            # Send WebSocket update
            await send_progress_update(job_id, progress)
            
            # Simulate work
            await asyncio.sleep(2)
            
            # Update rows completed for data generation stage
            if stage == ProgressStage.GENERATING_DATA:
                rows_completed = int(total_rows * (progress_percent - 30) / 40)
        
        # Create final result
        result = GenerationResult(
            job_id=job_id,
            status="completed",
            output_file_path=f"/tmp/generated_data_{job_id}.csv",
            output_file_size_mb=5.2,
            output_file_url=f"/api/data-generation/jobs/{job_id}/download",
            rows_generated=total_rows,
            generation_time_seconds=(datetime.utcnow() - job_info["started_at"]).total_seconds(),
            average_rows_per_second=total_rows / max(1, (datetime.utcnow() - job_info["started_at"]).total_seconds()),
            quality_score=0.87,
            quality_report={
                "completeness": 0.95,
                "validity": 0.89,
                "consistency": 0.84,
                "uniqueness": 0.92,
                "accuracy": 0.81
            },
            metadata={
                "generation_method": config.schema.generation_method,
                "schema_version": config.schema.version,
                "privacy_level": config.privacy_level
            },
            peak_memory_mb=512.0,
            total_cpu_seconds=45.2
        )
        
        # Update job with result
        job_info["status"] = "completed"
        job_info["completed_at"] = datetime.utcnow()
        job_info["result"] = result.dict()
        
        # Send completion notification
        await send_completion_notification(job_id, result)
        
        logger.info(f"Job {job_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        
        # Update job status
        job_info["status"] = "failed"
        job_info["error"] = str(e)
        job_info["completed_at"] = datetime.utcnow()
        
        # Send error notification
        await send_error_notification(job_id, f"Generation failed: {str(e)}")


# Import missing components
from fastui.components import Div, Heading, Paragraph, Card, Button, Spinner, Grid
from fastui.events import GoToEvent