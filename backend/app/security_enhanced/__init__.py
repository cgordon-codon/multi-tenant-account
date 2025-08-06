"""
Enhanced Security System for Multi-tenant FastAPI + FastUI Platform

This module provides enterprise-grade security features including:
- Advanced JWT authentication with refresh tokens
- Role-based access control (RBAC) with fine-grained permissions
- Multi-tenant security isolation with RLS enhancements
- API security with rate limiting and request validation
- Security monitoring and audit logging
- Compliance tools for GDPR, SOC2, HIPAA

Core Components:
- Authentication: JWT with refresh tokens, MFA support
- Authorization: RBAC with dynamic permissions
- Tenant Isolation: Enhanced RLS with security policies
- API Security: Rate limiting, request validation, API versioning
- Monitoring: Real-time security alerts and audit trails
- Compliance: GDPR data handling, SOC2 controls, HIPAA safeguards
"""

from .auth_enhanced import (
    EnhancedJWTAuthentication,
    RefreshTokenManager,
    MFAProvider,
    SessionManager as EnhancedSessionManager,
    get_current_user_enhanced,
    get_current_admin_enhanced,
    create_access_token_enhanced,
    create_refresh_token,
    validate_refresh_token
)

from .rbac import (
    RBACManager,
    Permission,
    Role,
    RolePermission,
    UserRole,
    check_permission,
    require_permission,
    require_any_permission,
    require_all_permissions,
    get_user_permissions
)

from .tenant_security import (
    TenantSecurityManager,
    TenantIsolationPolicy,
    TenantAccessControl,
    validate_tenant_access,
    enforce_tenant_isolation,
    get_tenant_context
)

from .api_security import (
    APISecurityManager,
    EnhancedRateLimiter,
    RequestValidator,
    APIVersioning,
    SignatureValidator,
    apply_api_security
)

from .monitoring import (
    SecurityMonitor,
    AuditLogger,
    SecurityAlert,
    AlertSeverity,
    SecurityEvent,
    log_security_event,
    monitor_security_metric,
    create_security_alert
)

from .compliance import (
    ComplianceManager,
    GDPRHandler,
    SOC2Controls,
    HIPAACompliance,
    DataClassification,
    encrypt_pii,
    audit_data_access,
    generate_compliance_report
)

from .integration import (
    SecurityIntegration,
    FastUISecurityBridge,
    apply_enhanced_security,
    create_security_context,
    get_security_headers
)

__all__ = [
    # Authentication
    "EnhancedJWTAuthentication",
    "RefreshTokenManager",
    "MFAProvider",
    "EnhancedSessionManager",
    "get_current_user_enhanced",
    "get_current_admin_enhanced",
    "create_access_token_enhanced",
    "create_refresh_token",
    "validate_refresh_token",
    
    # Authorization
    "RBACManager",
    "Permission",
    "Role",
    "RolePermission",
    "UserRole",
    "check_permission",
    "require_permission",
    "require_any_permission",
    "require_all_permissions",
    "get_user_permissions",
    
    # Tenant Security
    "TenantSecurityManager",
    "TenantIsolationPolicy",
    "TenantAccessControl",
    "validate_tenant_access",
    "enforce_tenant_isolation",
    "get_tenant_context",
    
    # API Security
    "APISecurityManager",
    "EnhancedRateLimiter",
    "RequestValidator",
    "APIVersioning",
    "SignatureValidator",
    "apply_api_security",
    
    # Monitoring
    "SecurityMonitor",
    "AuditLogger",
    "SecurityAlert",
    "AlertSeverity",
    "SecurityEvent",
    "log_security_event",
    "monitor_security_metric",
    "create_security_alert",
    
    # Compliance
    "ComplianceManager",
    "GDPRHandler",
    "SOC2Controls",
    "HIPAACompliance",
    "DataClassification",
    "encrypt_pii",
    "audit_data_access",
    "generate_compliance_report",
    
    # Integration
    "SecurityIntegration",
    "FastUISecurityBridge",
    "apply_enhanced_security",
    "create_security_context",
    "get_security_headers"
]

# Version
__version__ = "1.0.0"