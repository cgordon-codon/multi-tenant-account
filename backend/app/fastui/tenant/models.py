"""
Pydantic models for tenant portal UI components.

These models define the data structures used by the tenant portal
for rendering and validating form data.
"""

from typing import Optional, List, Dict, Any, Union
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, EmailStr
from enum import Enum


class UserRole(str, Enum):
    """User roles within organization."""
    ADMIN = "admin"
    USER = "user"
    VIEWER = "viewer"


class DataGenerationStatus(str, Enum):
    """Data generation job status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TenantDashboardStats(BaseModel):
    """Tenant dashboard statistics."""
    total_users: int = Field(description="Total users in organization")
    active_users: int = Field(description="Active users in organization")
    data_generation_jobs: int = Field(description="Total data generation jobs")
    rows_generated_total: int = Field(description="Total rows generated")
    rows_generated_30d: int = Field(description="Rows generated in last 30 days")
    api_calls_30d: int = Field(description="API calls in last 30 days")
    storage_used_mb: float = Field(description="Storage used in megabytes")
    last_generation_job: Optional[datetime] = Field(description="Last data generation job time")


class OrganizationUserSummary(BaseModel):
    """User summary for organization views."""
    id: UUID
    email: EmailStr
    first_name: str
    last_name: str
    role: UserRole = UserRole.USER
    is_active: bool = True
    last_login_at: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class CreateUserForm(BaseModel):
    """Form data for creating new user in organization."""
    email: EmailStr = Field(description="User email address")
    first_name: str = Field(min_length=1, max_length=50, description="First name")
    last_name: str = Field(min_length=1, max_length=50, description="Last name")
    password: str = Field(min_length=12, description="User password")
    role: UserRole = Field(default=UserRole.USER, description="User role")
    send_invitation: bool = Field(default=True, description="Send invitation email")


class UpdateUserForm(BaseModel):
    """Form data for updating user."""
    first_name: Optional[str] = Field(None, min_length=1, max_length=50)
    last_name: Optional[str] = Field(None, min_length=1, max_length=50)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class DataGenerationRequest(BaseModel):
    """Data generation request form."""
    dataset_name: str = Field(min_length=1, max_length=100, description="Dataset name")
    table_name: str = Field(min_length=1, max_length=100, description="Table name")
    num_rows: int = Field(ge=1, le=100000, description="Number of rows to generate")
    data_schema: Dict[str, Any] = Field(description="Data schema definition")
    quality_settings: Optional[Dict[str, Any]] = Field(None, description="Quality settings")
    output_format: str = Field(default="csv", description="Output format")
    include_metadata: bool = Field(default=True, description="Include generation metadata")


class DataGenerationJob(BaseModel):
    """Data generation job information."""
    id: UUID
    dataset_name: str
    table_name: str
    num_rows: int
    status: DataGenerationStatus
    progress_percent: float = 0.0
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    output_file_url: Optional[str] = None
    quality_score: Optional[float] = None
    generation_time_seconds: Optional[float] = None
    
    class Config:
        from_attributes = True


class QualityMetrics(BaseModel):
    """Data quality metrics."""
    overall_score: float = Field(ge=0.0, le=1.0, description="Overall quality score")
    completeness: float = Field(ge=0.0, le=1.0, description="Data completeness")
    validity: float = Field(ge=0.0, le=1.0, description="Data validity")
    consistency: float = Field(ge=0.0, le=1.0, description="Data consistency")
    uniqueness: float = Field(ge=0.0, le=1.0, description="Data uniqueness")
    accuracy: float = Field(ge=0.0, le=1.0, description="Data accuracy")
    statistical_similarity: Optional[float] = Field(None, description="Statistical similarity to original")


class DataSchema(BaseModel):
    """Data schema definition."""
    columns: List[Dict[str, Any]] = Field(description="Column definitions")
    constraints: Optional[List[Dict[str, Any]]] = Field(None, description="Data constraints")
    relationships: Optional[List[Dict[str, Any]]] = Field(None, description="Column relationships")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class ColumnDefinition(BaseModel):
    """Column definition for data schema."""
    name: str = Field(description="Column name")
    data_type: str = Field(description="Data type")
    nullable: bool = Field(default=True, description="Can be null")
    unique: bool = Field(default=False, description="Must be unique")
    primary_key: bool = Field(default=False, description="Is primary key")
    foreign_key: Optional[str] = Field(None, description="Foreign key reference")
    constraints: Optional[List[str]] = Field(None, description="Data constraints")
    distribution: Optional[Dict[str, Any]] = Field(None, description="Data distribution")
    examples: Optional[List[Any]] = Field(None, description="Example values")


class APIKeyInfo(BaseModel):
    """API key information."""
    key: str = Field(description="API key")
    created_at: datetime
    last_used_at: Optional[datetime] = None
    usage_count: int = 0
    is_active: bool = True


class APIUsageSummary(BaseModel):
    """API usage summary."""
    total_calls: int
    calls_today: int
    calls_this_month: int
    average_response_time_ms: float
    error_rate_percent: float
    most_used_endpoints: List[Dict[str, Union[str, int]]]
    usage_by_day: List[Dict[str, Union[str, int]]]


class UserPreferences(BaseModel):
    """User preferences and settings."""
    theme: str = Field(default="auto", description="UI theme preference")
    language: str = Field(default="en", description="Language preference")
    timezone: str = Field(default="UTC", description="Timezone preference")
    email_notifications: bool = Field(default=True, description="Enable email notifications")
    desktop_notifications: bool = Field(default=False, description="Enable desktop notifications")
    auto_download_results: bool = Field(default=False, description="Auto-download generation results")
    default_output_format: str = Field(default="csv", description="Default output format")


class OrganizationSettings(BaseModel):
    """Organization settings."""
    name: str = Field(description="Organization name")
    domain: Optional[str] = Field(None, description="Organization domain")
    description: Optional[str] = Field(None, description="Organization description")
    max_users: Optional[int] = Field(None, description="Maximum number of users")
    storage_limit_mb: Optional[int] = Field(None, description="Storage limit in MB")
    api_rate_limit: Optional[int] = Field(None, description="API rate limit per minute")
    data_retention_days: Optional[int] = Field(None, description="Data retention period in days")


class NotificationSettings(BaseModel):
    """Notification settings."""
    email_on_job_complete: bool = Field(default=True)
    email_on_job_failed: bool = Field(default=True)
    email_on_user_added: bool = Field(default=True)
    email_on_api_limit_reached: bool = Field(default=True)
    webhook_url: Optional[str] = Field(None, description="Webhook URL for notifications")
    webhook_events: List[str] = Field(default_factory=list, description="Events to webhook")


class SystemNotification(BaseModel):
    """System notification."""
    id: str
    title: str
    message: str
    type: str  # info, success, warning, error
    timestamp: datetime
    read: bool = False
    action_url: Optional[str] = None
    action_text: Optional[str] = None


class ExportRequest(BaseModel):
    """Data export request."""
    resource_type: str = Field(description="Type of resource to export")
    format: str = Field(default="csv", description="Export format")
    filters: Optional[Dict[str, Any]] = Field(None, description="Export filters")
    include_metadata: bool = Field(default=False, description="Include metadata in export")
    date_range: Optional[Dict[str, str]] = Field(None, description="Date range filter")


class DataTemplate(BaseModel):
    """Predefined data template."""
    id: str
    name: str
    description: str
    category: str
    schema: DataSchema
    sample_data: Optional[List[Dict[str, Any]]] = None
    usage_count: int = 0
    is_public: bool = True
    created_by: Optional[str] = None
    created_at: datetime


class GenerationProgress(BaseModel):
    """Real-time generation progress."""
    job_id: UUID
    status: DataGenerationStatus
    progress_percent: float
    current_step: str
    estimated_completion: Optional[datetime] = None
    rows_completed: int = 0
    rows_total: int
    error_message: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)


class BulkUserAction(BaseModel):
    """Bulk user action request."""
    action: str  # activate, deactivate, delete, change_role
    user_ids: List[UUID]
    new_role: Optional[UserRole] = None
    confirm: bool = False


class ActivityLogEntry(BaseModel):
    """User activity log entry."""
    id: UUID
    user_id: UUID
    user_email: str
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    details: Dict[str, Any]
    timestamp: datetime
    ip_address: str
    user_agent: str
    
    class Config:
        from_attributes = True