"""
Shared Pydantic models for FastUI application.

These models define common data structures used across
different modules of the FastUI application.
"""

from typing import Optional, List, Dict, Any, Union, Literal
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, EmailStr, validator
from enum import Enum


class NotificationType(str, Enum):
    """Types of notifications."""
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


class NotificationPosition(str, Enum):
    """Notification display positions."""
    TOP_RIGHT = "top-right"
    TOP_LEFT = "top-left"
    TOP_CENTER = "top-center"
    BOTTOM_RIGHT = "bottom-right"
    BOTTOM_LEFT = "bottom-left"
    BOTTOM_CENTER = "bottom-center"


class UINotification(BaseModel):
    """UI notification model."""
    id: str = Field(description="Unique notification ID")
    type: NotificationType = Field(description="Notification type")
    title: str = Field(description="Notification title")
    message: str = Field(description="Notification message")
    
    # Display options
    position: NotificationPosition = Field(default=NotificationPosition.TOP_RIGHT)
    duration_ms: int = Field(default=5000, description="Auto-dismiss duration in milliseconds")
    dismissible: bool = Field(default=True, description="Can be manually dismissed")
    persistent: bool = Field(default=False, description="Persist across page reloads")
    
    # Actions
    action_text: Optional[str] = Field(None, description="Action button text")
    action_url: Optional[str] = Field(None, description="Action button URL")
    
    # Metadata
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    user_id: Optional[str] = Field(None, description="Target user ID")
    organization_id: Optional[str] = Field(None, description="Target organization ID")
    
    # Display state
    read: bool = Field(default=False, description="Whether notification has been read")
    dismissed: bool = Field(default=False, description="Whether notification has been dismissed")


class TableColumn(BaseModel):
    """Table column definition."""
    key: str = Field(description="Column data key")
    title: str = Field(description="Column display title")
    sortable: bool = Field(default=False, description="Column is sortable")
    searchable: bool = Field(default=False, description="Column is searchable")
    width: Optional[str] = Field(None, description="Column width (CSS value)")
    align: Literal["left", "center", "right"] = Field(default="left", description="Text alignment")
    format: Optional[str] = Field(None, description="Data format type")
    render_as: Optional[Literal["text", "badge", "button", "link", "date", "number", "bool"]] = Field(
        None, description="How to render the data"
    )


class TableConfig(BaseModel):
    """Table configuration."""
    columns: List[TableColumn] = Field(description="Table columns")
    sortable: bool = Field(default=True, description="Table supports sorting")
    searchable: bool = Field(default=True, description="Table supports search")
    paginated: bool = Field(default=True, description="Table supports pagination")
    selectable: bool = Field(default=False, description="Rows are selectable")
    striped: bool = Field(default=True, description="Striped row styling")
    hover: bool = Field(default=True, description="Hover row highlighting")
    compact: bool = Field(default=False, description="Compact row spacing")
    
    # Pagination settings
    page_size: int = Field(default=20, ge=1, le=100, description="Rows per page")
    show_page_size_selector: bool = Field(default=True, description="Show page size selector")
    page_size_options: List[int] = Field(default=[10, 20, 50, 100], description="Page size options")


class FormField(BaseModel):
    """Form field definition."""
    name: str = Field(description="Field name")
    label: str = Field(description="Field label")
    type: Literal[
        "text", "email", "password", "number", "tel", "url", 
        "textarea", "select", "checkbox", "radio", "date", 
        "datetime", "time", "file", "hidden"
    ] = Field(description="Field type")
    
    # Validation
    required: bool = Field(default=False, description="Field is required")
    min_length: Optional[int] = Field(None, description="Minimum length")
    max_length: Optional[int] = Field(None, description="Maximum length")
    min_value: Optional[Union[int, float]] = Field(None, description="Minimum value")
    max_value: Optional[Union[int, float]] = Field(None, description="Maximum value")
    pattern: Optional[str] = Field(None, description="Validation regex pattern")
    
    # Display options
    placeholder: Optional[str] = Field(None, description="Placeholder text")
    help_text: Optional[str] = Field(None, description="Help text")
    disabled: bool = Field(default=False, description="Field is disabled")
    readonly: bool = Field(default=False, description="Field is readonly")
    
    # Options for select/radio fields
    options: Optional[List[Dict[str, Any]]] = Field(None, description="Field options")
    multiple: bool = Field(default=False, description="Allow multiple selections")
    
    # Default value
    default_value: Optional[Any] = Field(None, description="Default field value")
    
    # Styling
    class_name: Optional[str] = Field(None, description="CSS class names")
    size: Optional[Literal["sm", "md", "lg"]] = Field("md", description="Field size")


class FormConfig(BaseModel):
    """Form configuration."""
    fields: List[FormField] = Field(description="Form fields")
    submit_text: str = Field(default="Submit", description="Submit button text")
    cancel_text: str = Field(default="Cancel", description="Cancel button text")
    submit_url: str = Field(description="Form submission URL")
    method: Literal["GET", "POST", "PUT", "DELETE"] = Field(default="POST", description="HTTP method")
    
    # Validation options
    client_validation: bool = Field(default=True, description="Enable client-side validation")
    show_required_indicator: bool = Field(default=True, description="Show required field indicators")
    
    # Layout options
    layout: Literal["vertical", "horizontal", "inline"] = Field(default="vertical", description="Form layout")
    columns: int = Field(default=1, ge=1, le=4, description="Number of columns")
    
    # Behavior options
    show_cancel: bool = Field(default=True, description="Show cancel button")
    reset_on_submit: bool = Field(default=False, description="Reset form after submission")
    loading_text: str = Field(default="Submitting...", description="Loading state text")


class ChartConfig(BaseModel):
    """Chart configuration."""
    type: Literal["line", "bar", "pie", "doughnut", "area", "scatter"] = Field(description="Chart type")
    data: Dict[str, Any] = Field(description="Chart data")
    options: Dict[str, Any] = Field(default_factory=dict, description="Chart options")
    
    # Display options
    width: Optional[int] = Field(None, description="Chart width in pixels")
    height: Optional[int] = Field(None, description="Chart height in pixels")
    responsive: bool = Field(default=True, description="Responsive chart")
    
    # Styling
    theme: Optional[str] = Field("default", description="Chart theme")
    color_scheme: Optional[List[str]] = Field(None, description="Custom colors")


class ModalConfig(BaseModel):
    """Modal configuration."""
    title: str = Field(description="Modal title")
    size: Literal["sm", "md", "lg", "xl", "full"] = Field(default="md", description="Modal size")
    closable: bool = Field(default=True, description="Modal can be closed")
    backdrop_close: bool = Field(default=True, description="Close on backdrop click")
    keyboard_close: bool = Field(default=True, description="Close on escape key")
    
    # Footer buttons
    show_footer: bool = Field(default=True, description="Show modal footer")
    confirm_text: str = Field(default="Confirm", description="Confirm button text")
    cancel_text: str = Field(default="Cancel", description="Cancel button text")
    confirm_variant: str = Field(default="primary", description="Confirm button variant")


class BreadcrumbItem(BaseModel):
    """Breadcrumb navigation item."""
    label: str = Field(description="Breadcrumb label")
    url: Optional[str] = Field(None, description="Breadcrumb URL")
    active: bool = Field(default=False, description="Current/active item")
    icon: Optional[str] = Field(None, description="Icon name")


class NavigationItem(BaseModel):
    """Navigation menu item."""
    label: str = Field(description="Menu item label")
    url: Optional[str] = Field(None, description="Menu item URL")
    icon: Optional[str] = Field(None, description="Icon name")
    badge: Optional[str] = Field(None, description="Badge text")
    active: bool = Field(default=False, description="Current/active item")
    disabled: bool = Field(default=False, description="Item is disabled")
    children: Optional[List['NavigationItem']] = Field(None, description="Submenu items")
    
    # Permissions
    required_permission: Optional[str] = Field(None, description="Required permission")
    admin_only: bool = Field(default=False, description="Admin only item")


class StatsCard(BaseModel):
    """Statistics card data."""
    title: str = Field(description="Card title")
    value: Union[str, int, float] = Field(description="Primary value")
    subtitle: Optional[str] = Field(None, description="Subtitle text")
    change: Optional[float] = Field(None, description="Change percentage")
    change_label: Optional[str] = Field(None, description="Change period label")
    
    # Styling
    icon: Optional[str] = Field(None, description="Card icon")
    color: Optional[str] = Field(None, description="Color theme")
    trend: Optional[Literal["up", "down", "neutral"]] = Field(None, description="Trend direction")
    
    # Actions
    action_url: Optional[str] = Field(None, description="Action URL")
    action_text: Optional[str] = Field(None, description="Action button text")


class ErrorInfo(BaseModel):
    """Error information model."""
    code: str = Field(description="Error code")
    message: str = Field(description="Error message")
    details: Optional[Dict[str, Any]] = Field(None, description="Error details")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    # User-facing options
    user_message: Optional[str] = Field(None, description="User-friendly message")
    show_details: bool = Field(default=False, description="Show technical details to user")
    retry_available: bool = Field(default=False, description="Retry operation available")
    support_contact: Optional[str] = Field(None, description="Support contact info")


class FileUpload(BaseModel):
    """File upload model."""
    filename: str = Field(description="Original filename")
    content_type: str = Field(description="MIME content type")
    size_bytes: int = Field(description="File size in bytes")
    
    # Upload metadata
    upload_id: str = Field(description="Unique upload ID")
    upload_url: Optional[str] = Field(None, description="Upload URL")
    download_url: Optional[str] = Field(None, description="Download URL")
    
    # Validation
    max_size_mb: int = Field(default=10, description="Maximum file size in MB")
    allowed_types: List[str] = Field(default_factory=list, description="Allowed MIME types")
    
    # Status
    uploaded_at: Optional[datetime] = Field(None, description="Upload timestamp")
    status: Literal["pending", "uploading", "completed", "failed"] = Field(default="pending")
    error_message: Optional[str] = Field(None, description="Upload error message")


class SearchConfig(BaseModel):
    """Search configuration."""
    placeholder: str = Field(default="Search...", description="Search input placeholder")
    fields: List[str] = Field(description="Searchable fields")
    operators: List[Literal["contains", "equals", "starts_with", "ends_with"]] = Field(
        default=["contains"], description="Search operators"
    )
    
    # Advanced search
    advanced_search: bool = Field(default=False, description="Enable advanced search")
    filters: Optional[List[Dict[str, Any]]] = Field(None, description="Available filters")
    
    # Behavior
    min_length: int = Field(default=2, description="Minimum search length")
    debounce_ms: int = Field(default=300, description="Search debounce in milliseconds")
    search_on_type: bool = Field(default=True, description="Search as user types")


class ExportConfig(BaseModel):
    """Data export configuration."""
    formats: List[Literal["csv", "xlsx", "json", "pdf"]] = Field(
        default=["csv", "xlsx"], description="Available export formats"
    )
    include_metadata: bool = Field(default=True, description="Include metadata in export")
    max_rows: int = Field(default=10000, description="Maximum rows per export")
    
    # Customization
    custom_filename: bool = Field(default=True, description="Allow custom filename")
    column_selection: bool = Field(default=True, description="Allow column selection")
    filter_selection: bool = Field(default=True, description="Export filtered data only")


class ThemeConfig(BaseModel):
    """UI theme configuration."""
    name: str = Field(description="Theme name")
    mode: Literal["light", "dark", "auto"] = Field(default="auto", description="Theme mode")
    
    # Colors
    primary_color: str = Field(default="#3B82F6", description="Primary brand color")
    secondary_color: str = Field(default="#64748B", description="Secondary color")
    success_color: str = Field(default="#10B981", description="Success color")
    warning_color: str = Field(default="#F59E0B", description="Warning color")
    error_color: str = Field(default="#EF4444", description="Error color")
    
    # Typography
    font_family: str = Field(default="Inter, sans-serif", description="Primary font family")
    font_size_base: str = Field(default="16px", description="Base font size")
    
    # Layout
    border_radius: str = Field(default="0.375rem", description="Default border radius")
    spacing_unit: str = Field(default="0.25rem", description="Base spacing unit")


# Fix forward reference
NavigationItem.model_rebuild()