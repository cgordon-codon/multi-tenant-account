"""
Enhanced Pydantic schemas with comprehensive security validation.

This module replaces the existing schemas.py with enhanced security features:
- Advanced input validation with security focus
- Comprehensive sanitization of user inputs
- Business logic validation
- Protection against various injection attacks
"""

from typing import Optional, List, Generic, TypeVar, Dict, Any, Union
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, EmailStr, ConfigDict, field_validator, model_validator
import re
import logging

from .validation import (
    secure_string_validator,
    secure_email_validator,
    secure_password_validator,
    secure_url_validator,
    SecurityStringValidator,
    SecurityEmailValidator,
    SecurityPasswordValidator,
    ValidationError,
    SecurityValidationError
)

logger = logging.getLogger(__name__)

# Generic type for pagination
T = TypeVar('T')

# Base Error Response Model
class ErrorResponse(BaseModel):
    """Enhanced error response model with security context"""
    code: str = Field(..., description="Error code or identifier")
    message: str = Field(..., description="Detailed error message")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")
    field: Optional[str] = Field(None, description="Field that caused the error")
    security_risk: Optional[str] = Field(None, description="Security risk classification")
    timestamp: Optional[datetime] = Field(None, description="Error timestamp")

# File Upload Models
class FileUpload(BaseModel):
    """Secure file upload model with comprehensive validation"""
    filename: str = Field(..., description="Original filename")
    content_type: str = Field(..., description="MIME content type")
    size: int = Field(..., ge=0, le=50*1024*1024, description="File size in bytes (max 50MB)")
    content: bytes = Field(..., description="File content as bytes")

    @field_validator('filename')
    @classmethod
    def validate_filename(cls, v):
        """Validate and sanitize filename."""
        return SecurityStringValidator.validate_secure_string(
            v, field_name="filename", max_length=255, min_length=1,
            pattern=r'^[a-zA-Z0-9._-]+$'
        )

    @field_validator('content_type')
    @classmethod
    def validate_content_type(cls, v):
        """Validate MIME content type."""
        allowed_types = [
            'image/jpeg', 'image/png', 'image/gif', 'image/webp',
            'application/pdf', 'text/plain', 'text/csv',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        ]
        if v not in allowed_types:
            raise ValueError(f"Content type '{v}' is not allowed")
        return v

    @model_validator(mode='after')
    def validate_file_security(self):
        """Comprehensive file security validation."""
        from .validation.validators import validate_file_upload
        
        result = validate_file_upload(
            file_data=self.content,
            filename=self.filename,
            content_type=self.content_type,
            max_size=50*1024*1024  # 50MB
        )
        
        if not result.is_valid:
            error = result.errors[0]
            raise ValueError(error.message)
        
        return self

# Organization Models
class OrgBase(BaseModel):
    """Enhanced base organization model with security validation"""
    name: str = Field(
        ..., 
        min_length=2, 
        max_length=100, 
        description="Organization name (2-100 characters, alphanumeric with spaces, hyphens, underscores, dots, and ampersands only)"
    )
    description: Optional[str] = Field(
        None,
        max_length=1000,
        description="Optional organization description (max 1000 characters)"
    )
    domain: Optional[str] = Field(
        None, 
        description="Optional custom domain for the organization",
        pattern=r'^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    )

    @field_validator('name')
    @classmethod
    def validate_organization_name(cls, v):
        """Validate organization name with security checks."""
        # Use our custom validator
        sanitized = SecurityStringValidator.validate_secure_string(
            v, field_name="name", min_length=2, max_length=100,
            pattern=r'^[a-zA-Z0-9\s\-_\.&]+$'
        )
        
        # Business logic validation
        reserved_names = ['admin', 'administrator', 'root', 'system', 'test', 'api', 'www']
        if sanitized.lower() in reserved_names:
            raise ValueError("Organization name cannot be a reserved system name")
        
        # Check for suspicious patterns
        if re.search(r'\b(test|demo|sample|temp|tmp)\b', sanitized.lower()):
            logger.warning(f"Organization name '{sanitized}' appears to be temporary")
        
        return sanitized

    @field_validator('description')
    @classmethod
    def validate_description(cls, v):
        """Validate and sanitize description."""
        if v is None:
            return v
        return SecurityStringValidator.validate_secure_string(
            v, field_name="description", max_length=1000, allow_html=False
        )

    @field_validator('domain')
    @classmethod
    def validate_domain(cls, v):
        """Validate custom domain."""
        if v is None:
            return v
        
        # Basic domain format validation
        if not re.match(r'^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', v):
            raise ValueError("Invalid domain format")
        
        # Security checks
        if v.lower().startswith('localhost') or v.startswith('127.') or v.startswith('192.168.'):
            raise ValueError("Local domains are not allowed")
        
        return v.lower()

class OrgCreate(OrgBase):
    """Model for creating a new organization with enhanced validation"""
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class OrgOut(OrgBase):
    """Model for returning organization details"""
    id: UUID
    api_key: str
    is_active: bool = True
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class OrgCreateResponse(OrgOut):
    """Response model for organization creation with secret"""
    api_secret: str = Field(..., description="API secret (store securely, not returned again)")

# Enhanced User Models
class UserBase(BaseModel):
    """Enhanced base user model with security validation"""
    email: EmailStr = Field(..., description="Valid email address")
    first_name: Optional[str] = Field(
        None, 
        min_length=1, 
        max_length=50,
        description="First name (1-50 characters, letters and common symbols only)"
    )
    last_name: Optional[str] = Field(
        None, 
        min_length=1, 
        max_length=50,
        description="Last name (1-50 characters, letters and common symbols only)"
    )
    is_active: bool = Field(default=True, description="User account status")

    @field_validator('email')
    @classmethod
    def validate_email_security(cls, v):
        """Enhanced email validation with security checks."""
        return SecurityEmailValidator.validate_secure_email(
            v, field_name="email", check_disposable=True
        )

    @field_validator('first_name')
    @classmethod
    def validate_first_name(cls, v):
        """Validate first name."""
        if v is None:
            return v
        return SecurityStringValidator.validate_secure_string(
            v, field_name="first_name", min_length=1, max_length=50,
            pattern=r"^[a-zA-Z\s\-'\.]+$"
        )

    @field_validator('last_name')
    @classmethod
    def validate_last_name(cls, v):
        """Validate last name."""
        if v is None:
            return v
        return SecurityStringValidator.validate_secure_string(
            v, field_name="last_name", min_length=1, max_length=50,
            pattern=r"^[a-zA-Z\s\-'\.]+$"
        )

class UserCreate(UserBase):
    """Enhanced model for creating a new user"""
    password: str = Field(
        ..., 
        min_length=8,
        max_length=128,
        description="Password (8-128 characters with complexity requirements)"
    )
    
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('password')
    @classmethod
    def validate_password_security(cls, v, info):
        """Enhanced password validation with security checks."""
        # Get email and username from the model data
        email = info.data.get('email') if info.data else None
        username = None  # We don't have username in this model
        
        return SecurityPasswordValidator.validate_secure_password(
            v, field_name="password", username=username, email=email, is_admin=False
        )

    @model_validator(mode='after')
    def validate_user_data_consistency(self):
        """Validate user data consistency and security."""
        # Check if password contains personal information
        if hasattr(self, 'password') and self.email:
            email_local = self.email.split('@')[0].lower()
            if len(email_local) > 2 and email_local in self.password.lower():
                raise ValueError("Password cannot contain parts of your email address")
        
        if hasattr(self, 'password') and self.first_name:
            if len(self.first_name) > 2 and self.first_name.lower() in self.password.lower():
                raise ValueError("Password cannot contain your first name")
        
        if hasattr(self, 'password') and self.last_name:
            if len(self.last_name) > 2 and self.last_name.lower() in self.password.lower():
                raise ValueError("Password cannot contain your last name")
        
        return self

class UserOut(UserBase):
    """Model for returning user details"""
    id: UUID
    organization_id: UUID
    email_verified: bool = False
    last_login_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class UserUpdate(BaseModel):
    """Enhanced model for updating user details"""
    first_name: Optional[str] = Field(None, min_length=1, max_length=50)
    last_name: Optional[str] = Field(None, min_length=1, max_length=50)
    is_active: Optional[bool] = None
    
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('first_name')
    @classmethod
    def validate_first_name(cls, v):
        if v is None:
            return v
        return SecurityStringValidator.validate_secure_string(
            v, field_name="first_name", min_length=1, max_length=50,
            pattern=r"^[a-zA-Z\s\-'\.]+$"
        )

    @field_validator('last_name')
    @classmethod
    def validate_last_name(cls, v):
        if v is None:
            return v
        return SecurityStringValidator.validate_secure_string(
            v, field_name="last_name", min_length=1, max_length=50,
            pattern=r"^[a-zA-Z\s\-'\.]+$"
        )

# Authentication Models
class APICredentials(BaseModel):
    """Enhanced model for API key and secret authentication"""
    api_key: str = Field(
        ..., 
        min_length=32,
        max_length=64,
        description="Organization API key (32-64 characters)",
        pattern=r'^[a-zA-Z0-9_-]+$'
    )
    api_secret: str = Field(
        ..., 
        min_length=32,
        max_length=128,
        description="Organization API secret (32-128 characters)"
    )

    @field_validator('api_key')
    @classmethod
    def validate_api_key(cls, v):
        """Validate API key format and strength."""
        from .validation.validators import validate_api_key_format
        
        result = validate_api_key_format(v)
        if not result.is_valid:
            error = result.errors[0]
            raise ValueError(error.message)
        
        return v

    @field_validator('api_secret')
    @classmethod
    def validate_api_secret(cls, v):
        """Validate API secret format and strength."""
        from .validation.validators import validate_api_key_format
        
        result = validate_api_key_format("dummy", v)  # Pass dummy key, validate secret
        if not result.is_valid:
            # Find errors related to api_secret
            for error in result.errors:
                if error.field == "api_secret":
                    raise ValueError(error.message)
        
        return v

# Enhanced Admin User Models
class AdminUserBase(BaseModel):
    """Enhanced base admin user model with strict validation"""
    username: str = Field(
        ..., 
        min_length=3, 
        max_length=50,
        description="Admin username (3-50 characters, alphanumeric with hyphens and underscores only)",
        pattern=r'^[a-zA-Z0-9_-]+$'
    )
    email: EmailStr = Field(..., description="Valid admin email address")
    first_name: Optional[str] = Field(None, min_length=1, max_length=50)
    last_name: Optional[str] = Field(None, min_length=1, max_length=50)

    @field_validator('username')
    @classmethod
    def validate_admin_username(cls, v):
        """Validate admin username with security checks."""
        sanitized = SecurityStringValidator.validate_secure_string(
            v, field_name="username", min_length=3, max_length=50,
            pattern=r'^[a-zA-Z0-9_-]+$'
        )
        
        # Check for reserved admin usernames
        reserved_usernames = [
            'admin', 'administrator', 'root', 'superuser', 'system',
            'service', 'daemon', 'nobody', 'www', 'ftp', 'mail'
        ]
        if sanitized.lower() in reserved_usernames:
            raise ValueError(f"Username '{sanitized}' is reserved and cannot be used")
        
        return sanitized

    @field_validator('email')
    @classmethod
    def validate_admin_email(cls, v):
        """Enhanced admin email validation."""
        return SecurityEmailValidator.validate_secure_email(
            v, field_name="email", check_disposable=True
        )

class AdminUserCreate(AdminUserBase):
    """Enhanced model for creating a new admin user"""
    password: str = Field(
        ..., 
        min_length=12,
        max_length=128,
        description="Admin password (12-128 characters with strict complexity requirements)"
    )
    is_super_admin: bool = Field(
        default=False, 
        description="Grant super admin privileges (use with caution)"
    )
    
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('password')
    @classmethod
    def validate_admin_password(cls, v, info):
        """Enhanced admin password validation with strict security checks."""
        # Get username and email from the model data
        username = info.data.get('username') if info.data else None
        email = info.data.get('email') if info.data else None
        
        return SecurityPasswordValidator.validate_secure_password(
            v, field_name="password", username=username, email=email, is_admin=True
        )

    @model_validator(mode='after')
    def validate_admin_security_policy(self):
        """Validate admin security policies."""
        # Additional admin-specific validation
        if self.is_super_admin:
            logger.warning(f"Super admin account being created for username: {self.username}")
        
        # Check if username is in password (additional check)
        if hasattr(self, 'password') and self.username.lower() in self.password.lower():
            raise ValueError("Admin password cannot contain the username")
        
        return self

class AdminUserOut(AdminUserBase):
    """Model for returning admin user details"""
    id: UUID
    is_active: bool
    is_super_admin: bool
    require_password_change: bool
    last_login_at: Optional[datetime]
    last_password_change: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class AdminUserUpdate(BaseModel):
    """Enhanced model for updating admin user details"""
    first_name: Optional[str] = Field(None, min_length=1, max_length=50)
    last_name: Optional[str] = Field(None, min_length=1, max_length=50)
    is_active: Optional[bool] = None
    is_super_admin: Optional[bool] = None
    require_password_change: Optional[bool] = None
    
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class AdminLoginRequest(BaseModel):
    """Enhanced model for admin login request"""
    username: str = Field(
        ..., 
        min_length=3,
        max_length=50,
        description="Admin username"
    )
    password: str = Field(
        ..., 
        min_length=1,
        max_length=128,
        description="Admin password"
    )
    remember_me: bool = Field(default=False, description="Remember login session")
    
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        """Basic username validation for login."""
        return SecurityStringValidator.validate_secure_string(
            v, field_name="username", min_length=3, max_length=50,
            pattern=r'^[a-zA-Z0-9_-]+$'
        )

class AdminLoginResponse(BaseModel):
    """Model for admin login response"""
    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field(default="bearer", description="Token type")
    admin_user: AdminUserOut = Field(..., description="Admin user details")
    expires_in: int = Field(..., description="Token expiration time in seconds")
    require_password_change: bool = Field(default=False, description="Whether password change is required")

class AdminPasswordChangeRequest(BaseModel):
    """Enhanced model for admin password change"""
    current_password: str = Field(..., description="Current password")
    new_password: str = Field(
        ..., 
        min_length=12,
        max_length=128,
        description="New password (12-128 characters with strict complexity requirements)"
    )
    confirm_password: str = Field(..., description="Confirm new password")
    
    model_config = ConfigDict(extra='forbid')

    @field_validator('new_password')
    @classmethod
    def validate_new_password(cls, v):
        """Enhanced new password validation."""
        return SecurityPasswordValidator.validate_secure_password(
            v, field_name="new_password", is_admin=True
        )

    @model_validator(mode='after')
    def validate_password_consistency(self):
        """Validate password change consistency."""
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirmation password do not match")
        
        if self.current_password == self.new_password:
            raise ValueError("New password must be different from current password")
        
        return self

# Contact and Communication Models
class ContactInfo(BaseModel):
    """Enhanced contact information model"""
    phone: Optional[str] = Field(None, description="Phone number in international format")
    address: Optional[str] = Field(None, max_length=500, description="Physical address")
    website: Optional[str] = Field(None, description="Website URL")
    
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('phone')
    @classmethod
    def validate_phone(cls, v):
        """Validate phone number."""
        if v is None:
            return v
        
        from .validation.validators import validate_phone_security
        result = validate_phone_security(v)
        
        if not result.is_valid:
            error = result.errors[0]
            raise ValueError(error.message)
        
        return result.sanitized_value

    @field_validator('address')
    @classmethod
    def validate_address(cls, v):
        """Validate address."""
        if v is None:
            return v
        return SecurityStringValidator.validate_secure_string(
            v, field_name="address", max_length=500, allow_html=False
        )

    @field_validator('website')
    @classmethod
    def validate_website(cls, v):
        """Validate website URL."""
        if v is None:
            return v
        
        from .validation.validators import validate_url_security
        result = validate_url_security(v)
        
        if not result.is_valid:
            error = result.errors[0]
            raise ValueError(error.message)
        
        return result.sanitized_value

# Search and Filter Models
class SearchRequest(BaseModel):
    """Enhanced search request model"""
    query: str = Field(
        ..., 
        min_length=1,
        max_length=100,
        description="Search query (1-100 characters)"
    )
    filters: Optional[Dict[str, Any]] = Field(None, description="Search filters")
    page: int = Field(default=1, ge=1, le=1000, description="Page number")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")
    
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('query')
    @classmethod
    def validate_search_query(cls, v):
        """Validate and sanitize search query."""
        return SecurityStringValidator.validate_secure_string(
            v, field_name="query", min_length=1, max_length=100
        )

    @field_validator('filters')
    @classmethod
    def validate_filters(cls, v):
        """Validate search filters."""
        if v is None:
            return v
        
        # Limit the number of filters
        if len(v) > 10:
            raise ValueError("Too many search filters (maximum 10 allowed)")
        
        # Validate filter keys and values
        for key, value in v.items():
            if not isinstance(key, str) or len(key) > 50:
                raise ValueError(f"Invalid filter key: {key}")
            
            if isinstance(value, str) and len(value) > 100:
                raise ValueError(f"Filter value too long for key {key}")
        
        return v

# Pagination Model
class PaginatedResponse(BaseModel, Generic[T]):
    """Enhanced pagination response model"""
    total: int = Field(..., ge=0, description="Total number of items")
    page: int = Field(..., ge=1, description="Current page number")
    page_size: int = Field(..., ge=1, le=100, description="Items per page")
    total_pages: int = Field(..., ge=0, description="Total number of pages")
    has_next: bool = Field(..., description="Whether there is a next page")
    has_previous: bool = Field(..., description="Whether there is a previous page")
    items: List[T] = Field(..., description="List of items for current page")

    @model_validator(mode='after')
    def calculate_pagination_info(self):
        """Calculate pagination information."""
        import math
        self.total_pages = math.ceil(self.total / self.page_size) if self.page_size > 0 else 0
        self.has_next = self.page < self.total_pages
        self.has_previous = self.page > 1
        return self

# Audit and Logging Models
class AuditLogEntry(BaseModel):
    """Enhanced audit log entry model"""
    id: UUID
    user_id: Optional[UUID] = None
    admin_id: Optional[UUID] = None
    organization_id: Optional[UUID] = None
    action: str = Field(..., max_length=100, description="Action performed")
    resource_type: str = Field(..., max_length=50, description="Type of resource affected")
    resource_id: Optional[UUID] = None
    ip_address: Optional[str] = Field(None, description="IP address of the client")
    user_agent: Optional[str] = Field(None, max_length=500, description="User agent string")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional audit details")
    timestamp: datetime = Field(..., description="When the action occurred")
    
    model_config = ConfigDict(from_attributes=True)

# System Configuration Models
class SystemSettings(BaseModel):
    """Enhanced system settings model"""
    maintenance_mode: bool = Field(default=False, description="System maintenance mode")
    registration_enabled: bool = Field(default=True, description="User registration enabled")
    email_verification_required: bool = Field(default=True, description="Email verification required")
    password_reset_enabled: bool = Field(default=True, description="Password reset enabled")
    max_login_attempts: int = Field(default=5, ge=1, le=100, description="Maximum login attempts")
    session_timeout_minutes: int = Field(default=60, ge=5, le=1440, description="Session timeout in minutes")
    
    model_config = ConfigDict(extra='forbid')

# Export all models
__all__ = [
    # Base models
    'ErrorResponse',
    'FileUpload',
    
    # Organization models
    'OrgBase',
    'OrgCreate',
    'OrgOut',
    'OrgCreateResponse',
    
    # User models
    'UserBase',
    'UserCreate',
    'UserOut',
    'UserUpdate',
    
    # Authentication models
    'APICredentials',
    
    # Admin models
    'AdminUserBase',
    'AdminUserCreate',
    'AdminUserOut',
    'AdminUserUpdate',
    'AdminLoginRequest',
    'AdminLoginResponse',
    'AdminPasswordChangeRequest',
    
    # Communication models
    'ContactInfo',
    
    # Search models
    'SearchRequest',
    
    # Pagination models
    'PaginatedResponse',
    
    # Audit models
    'AuditLogEntry',
    
    # System models
    'SystemSettings'
]