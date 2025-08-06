from fastapi import FastAPI, Depends, HTTPException, Request, Header
from fastapi.responses import JSONResponse
from pydantic import ValidationError
import logging
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import text

# Import schemas and dependencies
from .schemas import (
    OrgCreate, OrgOut, OrgCreateResponse,
    UserCreate, UserOut, UserUpdate,
    ErrorResponse, APICredentials,
    AdminUserCreate, AdminUserOut, AdminUserUpdate,
    AdminLoginRequest, AdminLoginResponse, AdminPasswordChangeRequest
)

# Import CRUD operations
from .crud import (
    create_organization as crud_create_organization,
    create_user as crud_create_user,
    list_users as crud_list_users,
    authenticate_organization,
    get_organization_by_id,
    create_admin_user as crud_create_admin_user,
    list_admin_users as crud_list_admin_users,
    get_admin_user_by_id as crud_get_admin_user_by_id,
    update_admin_user as crud_update_admin_user,
    change_admin_password as crud_change_admin_password
)

# Import database dependencies
from .core import get_db, create_tables, settings, get_db_manager
from .dependencies import get_org_and_rls_db, get_admin_and_rls_db, get_rls_health_info, with_rls_session_cleanup

# Import configuration
from .env_config import get_config

# Import health check endpoints
from .health import router as health_router

# Import visualization endpoints
from .visualization_endpoints import visualization_bp

# Import admin authentication
from .auth import (
    get_current_admin_user, 
    require_super_admin, 
    authenticate_admin_user, 
    create_admin_token
)

# Import legacy middleware
from .middleware import (
    SecurityHeadersMiddleware,
    get_cors_middleware,
    get_security_headers_config,
    RequestIDMiddleware,
    RateLimitMiddleware
)

# Import advanced security system
from .security import (
    SecuritySettings,
    SecurityConfigManager,
    add_security_to_app,
    add_security_api_routes,
    log_alert_handler,
    email_alert_handler
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create database tables on startup
create_tables()

# Get configuration
config = get_config()

# Create FastAPI app
app = FastAPI(
    title=settings.project_name,
    description="A scalable multi-tenant SaaS application with comprehensive security and rate limiting",
    version="1.0.0",
    docs_url="/docs" if settings.environment == 'development' else None,
    redoc_url="/redoc" if settings.environment == 'development' else None
)

# Initialize advanced security system
try:
    # Configure security settings based on environment
    security_settings = SecuritySettings(
        environment=settings.environment,
        security_level="high" if settings.environment == "production" else "medium",
        redis_url=getattr(settings, 'redis_url', 'redis://localhost:6379/0'),
        enable_rate_limiting=True,
        enable_organization_limits=True,
        enable_concurrent_limits=True,
        enable_abuse_detection=True,
        enable_ip_blocking=settings.environment == "production",
        enable_signature_validation=False,  # Disabled for now
        global_rate_limit_requests=settings.api_rate_limit_per_minute * 60,  # Convert to per-hour
        max_request_size=10 * 1024 * 1024,  # 10MB
        max_concurrent_per_ip=20,
        enable_security_logging=True,
        log_successful_requests=settings.environment == "development",
    )
    
    # Add alert handlers
    alert_handlers = [log_alert_handler]
    if settings.environment == "production":
        alert_handlers.append(email_alert_handler)
    
    # Initialize advanced security
    security_integration = add_security_to_app(app, security_settings, alert_handlers)
    
    # Add security management API routes (protected by admin auth)
    add_security_api_routes(app, security_integration)
    
    logger.info("Advanced security system initialized successfully")
    
except Exception as e:
    logger.warning(f"Advanced security system failed to initialize: {e}")
    logger.info("Falling back to basic security middleware")
    
    # Fallback to basic middleware if advanced security fails
    # Rate limiting middleware
    app.add_middleware(
        RateLimitMiddleware,
        calls=settings.api_rate_limit_per_minute,
        period=60,
    )
    
    # Request ID middleware
    app.add_middleware(RequestIDMiddleware)
    
    # Security headers middleware
    security_config = get_security_headers_config(settings.environment)
    app.add_middleware(
        SecurityHeadersMiddleware,
        **security_config
    )

# CORS middleware (must be added last to handle preflight requests)
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
    expose_headers=settings.cors_expose_headers,
    max_age=settings.cors_max_age,
)

# Include health check router
app.include_router(health_router, prefix="")

# Include visualization blueprint
app.include_router(visualization_bp, prefix="/visualizations", tags=["Visualizations"])

# Legacy Authentication Dependency (for backward compatibility)
async def get_authenticated_org(
    db: Session = Depends(get_db),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    x_api_secret: Optional[str] = Header(None, alias="X-API-Secret")
):
    """
    Legacy organization authentication without RLS context.
    
    WARNING: This provides authentication without RLS protection.
    New endpoints should use get_org_and_rls_db() for secure operations.
    
    Args:
        db: Database session (non-RLS)
        x_api_key: Organization API Key from X-API-Key header
        x_api_secret: Organization API Secret from X-API-Secret header
    
    Raises:
        HTTPException: If authentication fails
    
    Returns:
        Organization: Authenticated organization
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

# Global Exception Handlers
@app.exception_handler(ValidationError)
async def validation_exception_handler(request: Request, exc: ValidationError):
    """Handle Pydantic validation errors"""
    return JSONResponse(
        status_code=422,
        content={
            "code": "validation_error",
            "message": "Validation failed",
            "details": exc.errors()
        }
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unexpected errors"""
    logger.error(f"Unexpected error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "code": "internal_server_error",
            "message": "An unexpected error occurred",
            "details": str(exc)
        }
    )

# Organization Routes (Protected by Admin Authentication with RLS)
@app.post("/orgs/", response_model=OrgCreateResponse, status_code=201)
async def create_organization_endpoint(
    org_data: OrgCreate,
    admin_auth: tuple = Depends(get_admin_and_rls_db)
):
    """
    Create a new organization and generate API credentials.
    
    **REQUIRES ADMIN AUTHENTICATION WITH RLS PROTECTION**
    
    Args:
        org_data: Organization creation details
        admin_auth: Tuple of (AdminUser, RLS-configured Session)
    
    Returns:
        OrgCreateResponse: Created organization with API key and secret
    
    Raises:
        HTTPException: If organization name already exists or admin authentication fails
    """
    current_admin, db = admin_auth
    
    try:
        with with_rls_session_cleanup(db) as session:
            # Log admin action for security audit
            logger.info(f"Admin {current_admin.username} (ID: {current_admin.id}) creating organization with RLS: {org_data.name}")
            
            org, api_secret = crud_create_organization(
                db=session, 
                name=org_data.name,
                description=getattr(org_data, 'description', None)
            )
            
            # Log successful organization creation
            logger.info(f"Organization created successfully with RLS: {org.name} (ID: {org.id}) by admin {current_admin.username}")
            
            return OrgCreateResponse(
                id=org.id,
                name=org.name,
                domain=getattr(org_data, 'domain', None),
                api_key=org.api_key,
                api_secret=api_secret,
                created_at=org.created_at
            )
        
    except ValueError as e:
        logger.warning(f"Organization creation failed for admin {current_admin.username}: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating organization for admin {current_admin.username}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

# User Routes with RLS Protection
@app.post("/orgs/{org_id}/users/", response_model=UserOut, status_code=201)
async def create_user_endpoint(
    org_id: UUID, 
    user_data: UserCreate,
    org_auth: tuple = Depends(get_org_and_rls_db)
):
    """
    Create a new user under a specific organization with RLS protection.
    
    Args:
        org_id: Organization ID from URL path
        user_data: User creation details
        org_auth: Tuple of (Organization, RLS-configured Session)
    
    Returns:
        UserOut: Created user details
    
    Raises:
        HTTPException: If org_id doesn't match authenticated org or user creation fails
    """
    authenticated_org, db = org_auth
    
    # Ensure the authenticated org matches the provided org_id
    if authenticated_org.id != org_id:
        raise HTTPException(
            status_code=403, 
            detail="Cannot create user for different organization"
        )
    
    try:
        with with_rls_session_cleanup(db) as session:
            logger.info(f"Creating user with RLS protection for org: {authenticated_org.name} (ID: {org_id})")
            
            user = crud_create_user(
                db=session,
                organization=authenticated_org,
                email=user_data.email,
                password=user_data.password,
                first_name=user_data.first_name,
                last_name=user_data.last_name
            )
            
            logger.info(f"User created successfully with RLS: {user.email} (ID: {user.id}) for org {authenticated_org.name}")
            
            return UserOut(
                id=user.id,
                email=user.email,
                first_name=user.first_name,
                last_name=user.last_name,
                is_active=user.is_active,
                organization_id=user.organization_id,
                created_at=user.created_at
            )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating user with RLS: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/users/", response_model=List[UserOut])
async def list_users_endpoint(
    org_auth: tuple = Depends(get_org_and_rls_db),
    page: int = 1,
    page_size: int = 20
):
    """
    List users for the authenticated organization with RLS protection.
    
    Args:
        org_auth: Tuple of (Organization, RLS-configured Session)
        page: Page number for pagination (1-based)
        page_size: Number of users per page (max 100)
    
    Returns:
        List[UserOut]: List of users visible to the authenticated organization
    
    Raises:
        HTTPException: If pagination parameters are invalid
    """
    authenticated_org, db = org_auth
    
    # Validate pagination parameters
    if page < 1:
        raise HTTPException(status_code=400, detail="Page must be >= 1")
    if page_size < 1 or page_size > 100:
        raise HTTPException(status_code=400, detail="Page size must be between 1 and 100")
    
    try:
        with with_rls_session_cleanup(db) as session:
            logger.info(f"Listing users with RLS protection for org: {authenticated_org.name} (ID: {authenticated_org.id})")
            
            # Calculate skip value for pagination (page is 1-based)
            skip = (page - 1) * page_size
            
            users = crud_list_users(
                db=session,
                organization=authenticated_org,
                skip=skip,
                limit=page_size
            )
            
            logger.info(f"Listed {len(users)} users with RLS protection for org {authenticated_org.name}")
            
            return [
                UserOut(
                    id=user.id,
                    email=user.email,
                    first_name=user.first_name,
                    last_name=user.last_name,
                    is_active=user.is_active,
                    organization_id=user.organization_id,
                    created_at=user.created_at
                )
                for user in users
            ]
        
    except Exception as e:
        logger.error(f"Error listing users with RLS: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

# RLS Status and Monitoring Routes
@app.get("/rls/status")
async def rls_status_endpoint(
    rls_health = Depends(get_rls_health_info)
):
    """
    Get Row Level Security status and health information.
    
    Returns:
        Dict with RLS configuration, status, and health details
    """
    return rls_health


@app.get("/rls/test/{org1_id}/{org2_id}")
async def rls_isolation_test_endpoint(
    org1_id: UUID,
    org2_id: UUID,
    admin_auth: tuple = Depends(get_admin_and_rls_db)
):
    """
    Test RLS tenant isolation between two organizations.
    
    **REQUIRES ADMIN AUTHENTICATION**
    
    Args:
        org1_id: First organization ID for isolation testing
        org2_id: Second organization ID for isolation testing
        admin_auth: Tuple of (AdminUser, RLS-configured Session)
    
    Returns:
        Dict with isolation test results
    
    Raises:
        HTTPException: If RLS not enabled or test fails
    """
    current_admin, db = admin_auth
    
    if not settings.enable_rls:
        raise HTTPException(
            status_code=503,
            detail="RLS testing not available - RLS is disabled"
        )
    
    try:
        db_manager = get_db_manager()
        test_results = db_manager.rls.test_rls_isolation(org1_id, org2_id)
        
        logger.info(f"RLS isolation test performed by admin {current_admin.username}: {test_results['test_passed']}")
        
        return {
            "test_results": test_results,
            "tested_by": {
                "admin_username": current_admin.username,
                "admin_id": current_admin.id
            }
        }
        
    except Exception as e:
        logger.error(f"RLS isolation test failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"RLS isolation test failed: {str(e)}"
        )


# Admin Authentication Routes
@app.post("/admin/login", response_model=AdminLoginResponse)
async def admin_login_endpoint(
    login_data: AdminLoginRequest,
    db: Session = Depends(get_db)
):
    """
    Admin user login endpoint.
    
    Args:
        login_data: Admin login credentials
        db: Database session
    
    Returns:
        AdminLoginResponse: JWT token and admin user details
    
    Raises:
        HTTPException: If authentication fails
    """
    try:
        admin_user, error_message = authenticate_admin_user(
            db=db,
            username=login_data.username,
            password=login_data.password
        )
        
        if not admin_user:
            logger.warning(f"Failed admin login attempt for username: {login_data.username}")
            raise HTTPException(status_code=401, detail=error_message or "Invalid credentials")
        
        # Create JWT token
        access_token = create_admin_token(admin_user)
        
        logger.info(f"Successful admin login: {admin_user.username} (ID: {admin_user.id})")
        
        return AdminLoginResponse(
            access_token=access_token,
            token_type="bearer",
            admin_user=AdminUserOut(
                id=admin_user.id,
                username=admin_user.username,
                email=admin_user.email,
                first_name=admin_user.first_name,
                last_name=admin_user.last_name,
                is_active=admin_user.is_active,
                is_super_admin=admin_user.is_super_admin,
                require_password_change=admin_user.require_password_change,
                last_login_at=admin_user.last_login_at,
                created_at=admin_user.created_at
            ),
            expires_in=28800  # 8 hours in seconds
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during admin login: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

# Admin Management Routes (Protected)
@app.post("/admin/users", response_model=AdminUserOut, status_code=201)
async def create_admin_user_endpoint(
    admin_data: AdminUserCreate,
    db: Session = Depends(get_db),
    current_admin = Depends(require_super_admin)
):
    """
    Create a new admin user.
    
    **REQUIRES SUPER ADMIN PRIVILEGES**
    
    Args:
        admin_data: Admin user creation details
        db: Database session
        current_admin: Authenticated super admin user
    
    Returns:
        AdminUserOut: Created admin user details
    
    Raises:
        HTTPException: If creation fails or insufficient privileges
    """
    try:
        logger.info(f"Super admin {current_admin.username} creating new admin user: {admin_data.username}")
        
        admin_user = crud_create_admin_user(
            db=db,
            username=admin_data.username,
            email=admin_data.email,
            password=admin_data.password,
            first_name=admin_data.first_name,
            last_name=admin_data.last_name,
            is_super_admin=admin_data.is_super_admin
        )
        
        logger.info(f"Admin user created successfully: {admin_user.username} (ID: {admin_user.id})")
        
        return AdminUserOut(
            id=admin_user.id,
            username=admin_user.username,
            email=admin_user.email,
            first_name=admin_user.first_name,
            last_name=admin_user.last_name,
            is_active=admin_user.is_active,
            is_super_admin=admin_user.is_super_admin,
            require_password_change=admin_user.require_password_change,
            last_login_at=admin_user.last_login_at,
            created_at=admin_user.created_at
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating admin user: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/admin/users", response_model=List[AdminUserOut])
async def list_admin_users_endpoint(
    db: Session = Depends(get_db),
    current_admin = Depends(require_super_admin),
    page: int = 1,
    page_size: int = 20
):
    """
    List admin users.
    
    **REQUIRES SUPER ADMIN PRIVILEGES**
    
    Args:
        db: Database session
        current_admin: Authenticated super admin user
        page: Page number for pagination
        page_size: Number of users per page
    
    Returns:
        List[AdminUserOut]: List of admin users
    """
    try:
        # Validate pagination parameters
        if page < 1:
            raise HTTPException(status_code=400, detail="Page must be >= 1")
        if page_size < 1 or page_size > 100:
            raise HTTPException(status_code=400, detail="Page size must be between 1 and 100")
        
        skip = (page - 1) * page_size
        
        admin_users = crud_list_admin_users(
            db=db,
            skip=skip,
            limit=page_size,
            active_only=True
        )
        
        return [
            AdminUserOut(
                id=admin.id,
                username=admin.username,
                email=admin.email,
                first_name=admin.first_name,
                last_name=admin.last_name,
                is_active=admin.is_active,
                is_super_admin=admin.is_super_admin,
                require_password_change=admin.require_password_change,
                last_login_at=admin.last_login_at,
                created_at=admin.created_at
            )
            for admin in admin_users
        ]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing admin users: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/admin/profile", response_model=AdminUserOut)
async def get_admin_profile_endpoint(
    current_admin = Depends(get_current_admin_user)
):
    """
    Get current admin user profile.
    
    Args:
        current_admin: Authenticated admin user
    
    Returns:
        AdminUserOut: Admin user profile
    """
    return AdminUserOut(
        id=current_admin.id,
        username=current_admin.username,
        email=current_admin.email,
        first_name=current_admin.first_name,
        last_name=current_admin.last_name,
        is_active=current_admin.is_active,
        is_super_admin=current_admin.is_super_admin,
        require_password_change=current_admin.require_password_change,
        last_login_at=current_admin.last_login_at,
        created_at=current_admin.created_at
    )

@app.put("/admin/password", status_code=200)
async def change_admin_password_endpoint(
    password_data: AdminPasswordChangeRequest,
    db: Session = Depends(get_db),
    current_admin = Depends(get_current_admin_user)
):
    """
    Change admin user password.
    
    Args:
        password_data: Current and new password
        db: Database session
        current_admin: Authenticated admin user
    
    Returns:
        Success message
    
    Raises:
        HTTPException: If password change fails
    """
    try:
        success, error_message = crud_change_admin_password(
            db=db,
            admin_id=current_admin.id,
            current_password=password_data.current_password,
            new_password=password_data.new_password
        )
        
        if not success:
            raise HTTPException(status_code=400, detail=error_message)
        
        logger.info(f"Admin password changed successfully: {current_admin.username} (ID: {current_admin.id})")
        
        return {"message": "Password changed successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error changing admin password: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

# Startup and Shutdown Events
@app.on_event("startup")
async def startup_event():
    """Startup event for application initialization"""
    logger.info(f"{settings.project_name} starting up...")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Debug mode: {settings.debug}")
    
    # Validate configuration
    config_health = config.health_check()
    if config_health['status'] == 'unhealthy':
        logger.critical(f"Configuration issues: {config_health.get('issues')}")
        if settings.environment == 'production':
            raise RuntimeError("Cannot start with unhealthy configuration in production")
    
    if config_health.get('warnings'):
        for warning in config_health['warnings']:
            logger.warning(f"Configuration warning: {warning}")
    
    logger.info("Database tables created/verified")
    logger.info("Application ready to serve requests")

@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown event for cleanup"""
    logger.info("Multi-Tenant SaaS Platform shutting down...")
    logger.info("Cleanup completed")

# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.project_name,
        "version": "1.0.0",
        "environment": settings.environment,
        "documentation": "/docs" if settings.environment == 'development' else None,
        "health_check": "/health",
        "detailed_health": "/health/detailed"
    }