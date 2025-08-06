from typing import Optional, List, Generic, TypeVar
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, EmailStr, ConfigDict, field_validator
import re

# Generic type for pagination
T = TypeVar('T')

# Base Error Response Model
class ErrorResponse(BaseModel):
    """Standard error response model for API errors"""
    code: str = Field(..., description="Error code or identifier")
    message: str = Field(..., description="Detailed error message")
    details: Optional[dict] = Field(None, description="Additional error details")

# Organization Models
class OrgBase(BaseModel):
    """Base organization model"""
    name: str = Field(..., min_length=2, max_length=100, description="Organization name")
    domain: Optional[str] = Field(
        None, 
        description="Optional custom domain for the organization",
        pattern=r'^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    )

class OrgCreate(OrgBase):
    """Model for creating a new organization"""
    model_config = ConfigDict(extra='forbid')

class OrgOut(OrgBase):
    """Model for returning organization details"""
    id: UUID
    api_key: str
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class OrgCreateResponse(OrgOut):
    """Response model for organization creation with secret"""
    api_secret: str

# User Models
class UserBase(BaseModel):
    """Base user model"""
    email: EmailStr
    first_name: Optional[str] = Field(None, min_length=2, max_length=50)
    last_name: Optional[str] = Field(None, min_length=2, max_length=50)
    is_active: bool = Field(default=True)

class UserCreate(UserBase):
    """Model for creating a new user"""
    password: str = Field(..., min_length=8, description="User password")
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, password):
        """
        Validate password complexity:
        - At least 8 characters
        - At least one uppercase letter
        - At least one lowercase letter
        - At least one number
        - At least one special character
        """
        if not re.match(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,}$', password):
            raise ValueError('Password does not meet complexity requirements')
        return password

class UserOut(UserBase):
    """Model for returning user details"""
    id: UUID
    organization_id: UUID
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class UserUpdate(BaseModel):
    """Model for updating user details"""
    first_name: Optional[str] = Field(None, min_length=2, max_length=50)
    last_name: Optional[str] = Field(None, min_length=2, max_length=50)
    is_active: Optional[bool] = None

# Authentication Models
class APICredentials(BaseModel):
    """Model for API key and secret authentication"""
    api_key: str = Field(..., description="Organization API key")
    api_secret: str = Field(..., description="Organization API secret")

# Admin User Models
class AdminUserBase(BaseModel):
    """Base admin user model"""
    username: str = Field(..., min_length=3, max_length=50, pattern=r'^[a-zA-Z0-9_-]+$')
    email: EmailStr
    first_name: Optional[str] = Field(None, min_length=2, max_length=50)
    last_name: Optional[str] = Field(None, min_length=2, max_length=50)

class AdminUserCreate(AdminUserBase):
    """Model for creating a new admin user"""
    password: str = Field(..., min_length=12, description="Admin password")
    is_super_admin: bool = Field(default=False, description="Grant super admin privileges")
    
    @field_validator('password')
    @classmethod
    def validate_admin_password(cls, password):
        """
        Validate admin password complexity (stricter than regular users):
        - At least 12 characters
        - At least one uppercase letter
        - At least one lowercase letter
        - At least one number
        - At least one special character
        - No common patterns
        """
        if not re.match(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{12,}$', password):
            raise ValueError('Admin password does not meet complexity requirements')
        
        # Additional checks for admin passwords
        common_admin_patterns = ['admin', 'password', 'root', 'administrator']
        password_lower = password.lower()
        for pattern in common_admin_patterns:
            if pattern in password_lower:
                raise ValueError('Admin password cannot contain common administrative terms')
        
        return password

class AdminUserOut(AdminUserBase):
    """Model for returning admin user details"""
    id: UUID
    is_active: bool
    is_super_admin: bool
    require_password_change: bool
    last_login_at: Optional[datetime]
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class AdminUserUpdate(BaseModel):
    """Model for updating admin user details"""
    first_name: Optional[str] = Field(None, min_length=2, max_length=50)
    last_name: Optional[str] = Field(None, min_length=2, max_length=50)
    is_active: Optional[bool] = None
    is_super_admin: Optional[bool] = None

class AdminLoginRequest(BaseModel):
    """Model for admin login request"""
    username: str = Field(..., description="Admin username")
    password: str = Field(..., description="Admin password")

class AdminLoginResponse(BaseModel):
    """Model for admin login response"""
    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field(default="bearer", description="Token type")
    admin_user: AdminUserOut = Field(..., description="Admin user details")
    expires_in: int = Field(..., description="Token expiration time in seconds")

class AdminPasswordChangeRequest(BaseModel):
    """Model for admin password change"""
    current_password: str = Field(..., description="Current password")
    new_password: str = Field(..., min_length=12, description="New password")
    
    @field_validator('new_password')
    @classmethod
    def validate_new_password(cls, password):
        """Validate new admin password complexity"""
        if not re.match(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{12,}$', password):
            raise ValueError('New password does not meet complexity requirements')
        return password

# Pagination Model
class PaginatedResponse(BaseModel, Generic[T]):
    """Generic pagination response model"""
    total: int
    page: int
    page_size: int
    items: List[T]