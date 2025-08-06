"""
Pydantic models for admin portal UI components.

These models define the data structures used by the admin portal
for rendering and validating form data.
"""

from typing import Optional, List, Dict, Any, Union
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, EmailStr
from enum import Enum


class SystemStatus(str, Enum):
    """System health status."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    MAINTENANCE = "maintenance"


class OrganizationStatus(str, Enum):
    """Organization status."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING = "pending"


class AdminDashboardStats(BaseModel):
    """Admin dashboard statistics."""
    total_organizations: int = Field(description="Total number of organizations")
    active_organizations: int = Field(description="Number of active organizations")
    total_users: int = Field(description="Total number of users across all organizations")
    total_admin_users: int = Field(description="Total number of admin users")
    system_status: SystemStatus = Field(description="Overall system health status")
    uptime_percentage: float = Field(description="System uptime percentage")
    api_requests_24h: int = Field(description="API requests in last 24 hours")
    data_generated_24h: int = Field(description="Rows of data generated in last 24 hours")
    storage_used_mb: float = Field(description="Storage used in megabytes")
    active_sessions: int = Field(description="Current active user sessions")


class OrganizationSummary(BaseModel):
    """Organization summary for admin views."""
    id: UUID
    name: str
    domain: Optional[str] = None
    status: OrganizationStatus = OrganizationStatus.ACTIVE
    user_count: int = Field(description="Number of users in organization")
    api_key: str = Field(description="Organization API key")
    created_at: datetime
    last_activity: Optional[datetime] = None
    storage_used_mb: Optional[float] = None
    api_calls_30d: Optional[int] = None
    
    class Config:
        from_attributes = True


class CreateOrganizationForm(BaseModel):
    """Form data for creating new organization."""
    name: str = Field(min_length=2, max_length=100, description="Organization name")
    domain: Optional[str] = Field(None, max_length=255, description="Organization domain")
    description: Optional[str] = Field(None, max_length=500, description="Organization description")
    admin_email: EmailStr = Field(description="Initial admin user email")
    admin_first_name: str = Field(min_length=1, max_length=50, description="Admin first name")
    admin_last_name: str = Field(min_length=1, max_length=50, description="Admin last name")
    admin_password: str = Field(min_length=12, description="Admin password")


class UpdateOrganizationForm(BaseModel):
    """Form data for updating organization."""
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    domain: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = Field(None, max_length=500)
    status: Optional[OrganizationStatus] = None


class UserSummary(BaseModel):
    """User summary for admin views."""
    id: UUID
    email: EmailStr
    first_name: str
    last_name: str
    organization_id: UUID
    organization_name: str
    is_active: bool
    is_admin: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class AdminUserSummary(BaseModel):
    """Admin user summary."""
    id: UUID
    username: str
    email: EmailStr
    first_name: str
    last_name: str
    is_active: bool
    is_super_admin: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class CreateAdminUserForm(BaseModel):
    """Form data for creating admin user."""
    username: str = Field(min_length=3, max_length=30, description="Admin username")
    email: EmailStr = Field(description="Admin email address")
    first_name: str = Field(min_length=1, max_length=50, description="First name")
    last_name: str = Field(min_length=1, max_length=50, description="Last name")
    password: str = Field(min_length=12, description="Admin password")
    is_super_admin: bool = Field(default=False, description="Grant super admin privileges")


class SystemHealthInfo(BaseModel):
    """System health information."""
    status: SystemStatus
    database_status: str
    redis_status: str
    rls_enabled: bool
    rls_status: str
    security_status: str
    uptime_seconds: int
    memory_usage_mb: float
    cpu_usage_percent: float
    disk_usage_percent: float
    active_connections: int
    error_rate_1h: float
    
    
class SecurityMetrics(BaseModel):
    """Security metrics and monitoring."""
    failed_login_attempts_1h: int
    blocked_ips_count: int
    active_sessions: int
    api_rate_limit_violations_1h: int
    csrf_token_failures_1h: int
    suspicious_activity_alerts: int
    last_security_scan: Optional[datetime] = None
    security_level: str
    
    
class SystemAlert(BaseModel):
    """System alert information."""
    id: str
    level: str  # info, warning, error, critical
    title: str
    message: str
    timestamp: datetime
    acknowledged: bool = False
    source: str  # system, security, performance, etc.


class RLSStatusInfo(BaseModel):
    """Row Level Security status information."""
    enabled: bool
    policies_active: int
    organizations_isolated: int
    last_test_passed: bool
    last_test_time: Optional[datetime] = None
    performance_impact_ms: Optional[float] = None


class APIUsageStats(BaseModel):
    """API usage statistics."""
    endpoint: str
    requests_24h: int
    avg_response_time_ms: float
    error_rate_percent: float
    organization_breakdown: Dict[str, int]


class DataGenerationStats(BaseModel):
    """Data generation statistics."""
    total_rows_generated: int
    generation_jobs_24h: int
    avg_generation_time_s: float
    most_popular_datasets: List[Dict[str, Union[str, int]]]
    quality_scores: Dict[str, float]


class PaginatedResponse(BaseModel):
    """Paginated response wrapper."""
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int
    
    @classmethod
    def create(cls, items: List[Any], total: int, page: int, page_size: int):
        """Create paginated response."""
        total_pages = (total + page_size - 1) // page_size
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )


class BulkActionRequest(BaseModel):
    """Bulk action request."""
    action: str  # activate, deactivate, delete, etc.
    item_ids: List[UUID]
    confirm: bool = False
    

class ExportRequest(BaseModel):
    """Data export request."""
    format: str = Field(default="csv", description="Export format: csv, xlsx, json")
    filters: Optional[Dict[str, Any]] = None
    columns: Optional[List[str]] = None


class SystemConfigUpdate(BaseModel):
    """System configuration update."""
    setting_key: str
    setting_value: Union[str, int, float, bool]
    requires_restart: bool = False


class AuditLogEntry(BaseModel):
    """Audit log entry."""
    id: UUID
    timestamp: datetime
    admin_user_id: UUID
    admin_username: str
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    details: Dict[str, Any]
    ip_address: str
    user_agent: str
    
    class Config:
        from_attributes = True