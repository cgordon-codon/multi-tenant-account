"""
Security System Integration for FastAPI + FastUI

This module integrates all security components and provides
a unified interface for applying security to the application.
"""

import logging
from typing import Dict, Optional, List, Any, Callable
from datetime import datetime
from uuid import UUID

from fastapi import FastAPI, Request, Response, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import redis

from ..core import settings, get_db
from .auth_enhanced import (
    EnhancedJWTAuthentication,
    RefreshTokenManager,
    MFAProvider,
    EnhancedSessionManager
)
from .rbac import RBACManager, ResourceType, PermissionType
from .tenant_security import TenantSecurityManager, TenantAccessControl
from .api_security import (
    APISecurityManager,
    APISecurityMiddleware,
    RateLimitConfig,
    RequestValidationConfig,
    IPSecurityConfig,
    APIVersionConfig
)
from .monitoring import SecurityMonitor, AuditLogger, log_alert_handler, email_alert_handler
from .compliance import ComplianceManager, DataClassification

logger = logging.getLogger(__name__)


class SecuritySettings:
    """Unified security settings"""
    
    def __init__(
        self,
        # General settings
        environment: str = "development",
        security_level: str = "medium",  # low, medium, high, paranoid
        
        # Redis settings
        redis_url: str = "redis://localhost:6379/0",
        
        # Authentication settings
        enable_mfa: bool = False,
        enable_refresh_tokens: bool = True,
        access_token_expire_minutes: int = 30,
        refresh_token_expire_days: int = 7,
        
        # Authorization settings
        enable_rbac: bool = True,
        cache_permissions: bool = True,
        
        # Tenant security settings
        enable_tenant_isolation: bool = True,
        tenant_isolation_level: str = "strict",
        enable_tenant_encryption: bool = True,
        
        # API security settings
        enable_rate_limiting: bool = True,
        rate_limit_strategy: str = "sliding_window",
        requests_per_minute: int = 60,
        requests_per_hour: int = 1000,
        enable_request_validation: bool = True,
        enable_ip_security: bool = False,
        enable_api_versioning: bool = True,
        
        # Monitoring settings
        enable_security_monitoring: bool = True,
        enable_audit_logging: bool = True,
        enable_anomaly_detection: bool = True,
        alert_email_enabled: bool = False,
        
        # Compliance settings
        enable_gdpr: bool = True,
        enable_soc2: bool = True,
        enable_hipaa: bool = False,
        data_retention_days: int = 365,
        
        # Advanced settings
        enable_request_signing: bool = False,
        enable_field_encryption: bool = True,
        enable_session_tracking: bool = True,
        max_sessions_per_user: int = 5
    ):
        self.environment = environment
        self.security_level = security_level
        self.redis_url = redis_url
        
        # Apply security level presets
        if security_level == "paranoid":
            enable_mfa = True
            enable_request_signing = True
            enable_ip_security = True
            tenant_isolation_level = "strict"
            requests_per_minute = 30
            max_sessions_per_user = 2
        elif security_level == "high":
            enable_mfa = True
            tenant_isolation_level = "strict"
            requests_per_minute = 60
        elif security_level == "low":
            enable_rate_limiting = False
            enable_request_validation = False
            tenant_isolation_level = "minimal"
        
        # Set all attributes
        self.enable_mfa = enable_mfa
        self.enable_refresh_tokens = enable_refresh_tokens
        self.access_token_expire_minutes = access_token_expire_minutes
        self.refresh_token_expire_days = refresh_token_expire_days
        self.enable_rbac = enable_rbac
        self.cache_permissions = cache_permissions
        self.enable_tenant_isolation = enable_tenant_isolation
        self.tenant_isolation_level = tenant_isolation_level
        self.enable_tenant_encryption = enable_tenant_encryption
        self.enable_rate_limiting = enable_rate_limiting
        self.rate_limit_strategy = rate_limit_strategy
        self.requests_per_minute = requests_per_minute
        self.requests_per_hour = requests_per_hour
        self.enable_request_validation = enable_request_validation
        self.enable_ip_security = enable_ip_security
        self.enable_api_versioning = enable_api_versioning
        self.enable_security_monitoring = enable_security_monitoring
        self.enable_audit_logging = enable_audit_logging
        self.enable_anomaly_detection = enable_anomaly_detection
        self.alert_email_enabled = alert_email_enabled
        self.enable_gdpr = enable_gdpr
        self.enable_soc2 = enable_soc2
        self.enable_hipaa = enable_hipaa
        self.data_retention_days = data_retention_days
        self.enable_request_signing = enable_request_signing
        self.enable_field_encryption = enable_field_encryption
        self.enable_session_tracking = enable_session_tracking
        self.max_sessions_per_user = max_sessions_per_user


class SecurityContext:
    """Security context for request processing"""
    
    def __init__(
        self,
        user_id: Optional[UUID] = None,
        admin_id: Optional[UUID] = None,
        organization_id: Optional[UUID] = None,
        session_id: Optional[str] = None,
        permissions: Optional[List[str]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        api_version: Optional[str] = None
    ):
        self.user_id = user_id
        self.admin_id = admin_id
        self.organization_id = organization_id
        self.session_id = session_id
        self.permissions = permissions or []
        self.ip_address = ip_address
        self.user_agent = user_agent
        self.api_version = api_version
        self.created_at = datetime.utcnow()


class SecurityIntegration:
    """Main security integration class"""
    
    def __init__(self, settings: SecuritySettings):
        self.settings = settings
        self._setup_redis()
        self._setup_components()
    
    def _setup_redis(self):
        """Setup Redis connection"""
        try:
            self.redis_client = redis.from_url(
                self.settings.redis_url,
                decode_responses=True
            )
            self.redis_client.ping()
            logger.info("Redis connection established for security system")
        except Exception as e:
            logger.warning(f"Redis not available: {e}")
            self.redis_client = None
    
    def _setup_components(self):
        """Setup security components"""
        # Authentication
        self.jwt_auth = EnhancedJWTAuthentication(self.redis_client)
        self.refresh_manager = RefreshTokenManager(self.jwt_auth)
        self.mfa_provider = MFAProvider() if self.settings.enable_mfa else None
        self.session_manager = EnhancedSessionManager(self.redis_client)
        
        # Authorization
        self.rbac_manager = RBACManager(self.redis_client) if self.settings.enable_rbac else None
        
        # Tenant Security
        self.tenant_manager = TenantSecurityManager() if self.settings.enable_tenant_isolation else None
        
        # API Security
        api_security_config = self._create_api_security_config()
        self.api_security = APISecurityManager(
            rate_limit_config=api_security_config["rate_limit"],
            validation_config=api_security_config["validation"],
            ip_security_config=api_security_config["ip_security"],
            api_version_config=api_security_config["api_version"],
            enable_signature_validation=self.settings.enable_request_signing
        )
        
        # Monitoring
        self.security_monitor = SecurityMonitor(self.redis_client) if self.settings.enable_security_monitoring else None
        if self.security_monitor:
            self.security_monitor.add_alert_handler(log_alert_handler)
            if self.settings.alert_email_enabled:
                self.security_monitor.add_alert_handler(email_alert_handler)
        
        # Compliance
        self.compliance_manager = ComplianceManager() if any([
            self.settings.enable_gdpr,
            self.settings.enable_soc2,
            self.settings.enable_hipaa
        ]) else None
    
    def _create_api_security_config(self) -> Dict[str, Any]:
        """Create API security configuration"""
        return {
            "rate_limit": RateLimitConfig(
                strategy=self.settings.rate_limit_strategy,
                requests_per_minute=self.settings.requests_per_minute,
                requests_per_hour=self.settings.requests_per_hour,
                enable_adaptive=self.settings.security_level in ["high", "paranoid"]
            ) if self.settings.enable_rate_limiting else None,
            
            "validation": RequestValidationConfig(
                require_user_agent=self.settings.security_level != "low"
            ) if self.settings.enable_request_validation else None,
            
            "ip_security": IPSecurityConfig(
                enable_ip_whitelist=self.settings.enable_ip_security and self.settings.security_level == "paranoid",
                enable_ip_blacklist=self.settings.enable_ip_security
            ) if self.settings.enable_ip_security else None,
            
            "api_version": APIVersionConfig() if self.settings.enable_api_versioning else None
        }
    
    def apply_to_app(self, app: FastAPI):
        """Apply security to FastAPI application"""
        logger.info(f"Applying enhanced security (level: {self.settings.security_level})")
        
        # Add security middleware
        if self.settings.enable_rate_limiting or self.settings.enable_request_validation:
            app.add_middleware(APISecurityMiddleware, security_manager=self.api_security)
        
        # Add security event listeners
        @app.middleware("http")
        async def security_context_middleware(request: Request, call_next):
            """Create security context for each request"""
            # Create security context
            context = SecurityContext(
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent")
            )
            
            request.state.security_context = context
            
            # Process request
            response = await call_next(request)
            
            # Log security metrics
            if self.security_monitor:
                await self.security_monitor.record_metric(
                    "api.request_count",
                    1,
                    organization_id=context.organization_id,
                    tags={
                        "endpoint": request.url.path,
                        "method": request.method,
                        "status": str(response.status_code)
                    }
                )
            
            return response
        
        # Initialize RBAC system
        if self.rbac_manager:
            @app.on_event("startup")
            async def init_rbac():
                """Initialize RBAC with default roles"""
                db = next(get_db())
                try:
                    self.rbac_manager.create_default_roles(db)
                    logger.info("RBAC system initialized")
                finally:
                    db.close()
        
        # Add security headers
        @app.middleware("http")
        async def add_security_headers(request: Request, call_next):
            """Add security headers to responses"""
            response = await call_next(request)
            
            headers = get_security_headers(self.settings.environment)
            for header, value in headers.items():
                response.headers[header] = value
            
            return response
        
        logger.info("Enhanced security system applied successfully")
    
    def get_current_user_dependency(self):
        """Get FastAPI dependency for current user"""
        from .auth_enhanced import get_current_user_enhanced
        return get_current_user_enhanced
    
    def get_current_admin_dependency(self):
        """Get FastAPI dependency for current admin"""
        from .auth_enhanced import get_current_admin_enhanced
        return get_current_admin_enhanced
    
    def get_permission_dependency(self, resource: ResourceType, action: PermissionType):
        """Get FastAPI dependency for permission checking"""
        from .rbac import check_permission
        return check_permission(resource, action)
    
    def get_tenant_validation_dependency(self):
        """Get FastAPI dependency for tenant validation"""
        from .tenant_security import validate_tenant_access
        return validate_tenant_access


class FastUISecurityBridge:
    """Bridge between FastAPI security and FastUI components"""
    
    def __init__(self, security_integration: SecurityIntegration):
        self.security = security_integration
    
    def create_secure_form(self, form_data: Dict[str, Any]) -> Dict[str, Any]:
        """Add security features to FastUI forms"""
        # Add CSRF token
        if hasattr(self.security, 'csrf_protection'):
            form_data['csrf_token'] = self.security.csrf_protection.generate_token()
        
        # Add field encryption markers
        if self.security.settings.enable_field_encryption:
            form_data['encrypted_fields'] = self._get_encrypted_fields(form_data)
        
        return form_data
    
    def _get_encrypted_fields(self, form_data: Dict[str, Any]) -> List[str]:
        """Identify fields that should be encrypted"""
        encrypted_fields = []
        
        # Common PII fields
        pii_fields = ['ssn', 'tax_id', 'passport', 'driver_license', 'credit_card']
        
        for field in form_data.get('fields', []):
            field_name = field.get('name', '').lower()
            if any(pii in field_name for pii in pii_fields):
                encrypted_fields.append(field['name'])
        
        return encrypted_fields
    
    def validate_form_submission(
        self,
        form_data: Dict[str, Any],
        context: SecurityContext
    ) -> tuple[bool, Optional[str]]:
        """Validate form submission with security checks"""
        # CSRF validation
        if hasattr(self.security, 'csrf_protection'):
            csrf_token = form_data.get('csrf_token')
            if not csrf_token or not self.security.csrf_protection.validate_token(csrf_token):
                return False, "Invalid CSRF token"
        
        # Input validation
        if self.security.api_security.validator:
            for field, value in form_data.items():
                if isinstance(value, str):
                    form_data[field] = self.security.api_security.validator.sanitize_input(value)
        
        return True, None
    
    def create_secure_table(
        self,
        table_data: Dict[str, Any],
        context: SecurityContext
    ) -> Dict[str, Any]:
        """Apply security to FastUI tables"""
        # Filter columns based on permissions
        if context.permissions and self.security.rbac_manager:
            visible_columns = self._filter_columns_by_permission(
                table_data.get('columns', []),
                context.permissions
            )
            table_data['columns'] = visible_columns
        
        # Encrypt sensitive data
        if self.security.settings.enable_field_encryption:
            table_data['data'] = self._encrypt_table_data(
                table_data.get('data', []),
                table_data.get('encrypted_columns', [])
            )
        
        return table_data
    
    def _filter_columns_by_permission(
        self,
        columns: List[Dict[str, Any]],
        permissions: List[str]
    ) -> List[Dict[str, Any]]:
        """Filter table columns based on user permissions"""
        # Map columns to required permissions
        column_permissions = {
            'ssn': 'user:read_sensitive',
            'salary': 'user:read_financial',
            'medical_record': 'user:read_phi'
        }
        
        filtered = []
        for column in columns:
            col_name = column.get('field', '').lower()
            required_perm = column_permissions.get(col_name)
            
            if not required_perm or required_perm in permissions:
                filtered.append(column)
        
        return filtered
    
    def _encrypt_table_data(
        self,
        data: List[Dict[str, Any]],
        encrypted_columns: List[str]
    ) -> List[Dict[str, Any]]:
        """Encrypt sensitive table data"""
        from .compliance import encrypt_pii
        
        encrypted_data = []
        for row in data:
            encrypted_row = row.copy()
            for column in encrypted_columns:
                if column in encrypted_row:
                    encrypted_row[column] = encrypt_pii(
                        str(encrypted_row[column]),
                        DataClassification.PII
                    )
            encrypted_data.append(encrypted_row)
        
        return encrypted_data


def apply_enhanced_security(
    app: FastAPI,
    settings: Optional[SecuritySettings] = None,
    alert_handlers: Optional[List[Callable]] = None
) -> SecurityIntegration:
    """Apply enhanced security to FastAPI application"""
    # Use provided settings or create defaults
    if not settings:
        settings = SecuritySettings(
            environment=getattr(settings, 'environment', 'development'),
            security_level="high" if getattr(settings, 'environment', 'development') == "production" else "medium"
        )
    
    # Create security integration
    security_integration = SecurityIntegration(settings)
    
    # Add custom alert handlers
    if alert_handlers and security_integration.security_monitor:
        for handler in alert_handlers:
            security_integration.security_monitor.add_alert_handler(handler)
    
    # Apply to app
    security_integration.apply_to_app(app)
    
    return security_integration


def create_security_context(request: Request) -> SecurityContext:
    """Create security context from request"""
    if hasattr(request.state, 'security_context'):
        return request.state.security_context
    
    # Create new context
    context = SecurityContext(
        user_id=getattr(request.state, 'user_id', None),
        admin_id=getattr(request.state, 'admin_user_id', None),
        organization_id=getattr(request.state, 'organization_id', None),
        session_id=getattr(request.state, 'session_id', None),
        permissions=getattr(request.state, 'permissions', []),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get('user-agent')
    )
    
    return context


def get_security_headers(environment: str = "development") -> Dict[str, str]:
    """Get security headers based on environment"""
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cache-Control": "no-store, no-cache, must-revalidate, proxy-revalidate",
        "Pragma": "no-cache",
        "Expires": "0"
    }
    
    if environment == "production":
        headers.update({
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload",
            "Content-Security-Policy": (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: https:; "
                "font-src 'self' data:; "
                "connect-src 'self' wss: https:; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'"
            )
        })
    
    return headers