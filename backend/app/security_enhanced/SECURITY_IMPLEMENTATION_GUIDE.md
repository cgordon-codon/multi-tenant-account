# Enhanced Security Implementation Guide

## Overview

This guide provides detailed instructions for implementing and using the enhanced security system in your FastAPI + FastUI multi-tenant application.

## Quick Start

### 1. Installation Requirements

```bash
# Add to requirements.txt
redis>=4.5.0
cryptography>=41.0.0
pyotp>=2.8.0
qrcode>=7.4.0
aioredis>=2.0.0
aiosmtplib>=2.0.0
python-jose[cryptography]>=3.3.0
```

### 2. Environment Configuration

```python
# .env file
# Security
SECRET_KEY=your-secret-key-here
REDIS_URL=redis://localhost:6379/0
ENVIRONMENT=production
SECURITY_LEVEL=high  # low, medium, high, paranoid

# Authentication
ENABLE_MFA=true
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# RBAC
ENABLE_RBAC=true
CACHE_PERMISSIONS=true

# Tenant Security
ENABLE_TENANT_ISOLATION=true
TENANT_ISOLATION_LEVEL=strict

# API Security
ENABLE_RATE_LIMITING=true
REQUESTS_PER_MINUTE=60
REQUESTS_PER_HOUR=1000

# Compliance
ENABLE_GDPR=true
ENABLE_SOC2=true
ENABLE_HIPAA=false
```

### 3. Database Migration

```sql
-- Run these migrations to add security tables

-- RBAC tables
CREATE TABLE permissions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) UNIQUE NOT NULL,
    resource VARCHAR(50) NOT NULL,
    action VARCHAR(50) NOT NULL,
    description TEXT,
    conditions TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE roles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(50) NOT NULL,
    organization_id UUID REFERENCES organizations(id),
    description TEXT,
    is_system BOOLEAN DEFAULT FALSE,
    parent_role_id UUID REFERENCES roles(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE role_permissions (
    role_id UUID REFERENCES roles(id),
    permission_id UUID REFERENCES permissions(id),
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE user_roles (
    user_id UUID REFERENCES users(id),
    role_id UUID REFERENCES roles(id),
    assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    assigned_by UUID REFERENCES users(id),
    PRIMARY KEY (user_id, role_id)
);

-- Security monitoring tables
CREATE TABLE security_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    organization_id UUID REFERENCES organizations(id),
    user_id UUID REFERENCES users(id),
    admin_id UUID REFERENCES admin_users(id),
    ip_address VARCHAR(45),
    user_agent TEXT,
    resource_type VARCHAR(50),
    resource_id VARCHAR(100),
    action VARCHAR(100),
    result VARCHAR(50),
    details JSONB,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_security_events_type ON security_events(event_type);
CREATE INDEX idx_security_events_org ON security_events(organization_id);
CREATE INDEX idx_security_events_created ON security_events(created_at);

-- Compliance tables
CREATE TABLE data_subject_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_type VARCHAR(50) NOT NULL,
    subject_id UUID REFERENCES users(id),
    organization_id UUID REFERENCES organizations(id),
    status VARCHAR(20) DEFAULT 'pending',
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    data_provided TEXT,
    rejection_reason TEXT,
    processed_by UUID REFERENCES admin_users(id)
);

CREATE TABLE user_consents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    organization_id UUID REFERENCES organizations(id),
    consent_type VARCHAR(50) NOT NULL,
    granted BOOLEAN DEFAULT FALSE,
    granted_at TIMESTAMP,
    revoked_at TIMESTAMP,
    ip_address VARCHAR(45),
    user_agent TEXT,
    consent_text TEXT,
    version VARCHAR(20)
);
```

## Implementation Examples

### 1. Basic Application Setup

```python
# app/main.py
from fastapi import FastAPI
from app.security_enhanced import (
    SecuritySettings,
    apply_enhanced_security,
    log_alert_handler,
    email_alert_handler
)

# Create FastAPI app
app = FastAPI(title="Secure Multi-tenant App")

# Configure security
security_settings = SecuritySettings(
    environment=settings.environment,
    security_level="high",
    redis_url=settings.redis_url,
    enable_mfa=True,
    enable_rbac=True,
    enable_tenant_isolation=True,
    enable_gdpr=True,
    enable_soc2=True,
    requests_per_minute=60,
    requests_per_hour=1000
)

# Apply security
security_integration = apply_enhanced_security(
    app,
    settings=security_settings,
    alert_handlers=[log_alert_handler, email_alert_handler]
)

# Store for later use
app.state.security = security_integration
```

### 2. User Authentication with MFA

```python
# app/api/auth.py
from app.security_enhanced import (
    RefreshTokenManager,
    MFAProvider,
    DeviceInfo,
    log_security_event,
    SecurityEventType,
    AlertSeverity
)

@app.post("/api/auth/login")
async def login(
    credentials: LoginRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    # Authenticate user
    user = authenticate_user(db, credentials.email, credentials.password)
    if not user:
        await log_security_event(
            SecurityEventType.LOGIN_FAILURE,
            AlertSeverity.MEDIUM,
            ip_address=request.client.host,
            details={"email": credentials.email}
        )
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Check if MFA is enabled
    if user.mfa_enabled:
        # Generate MFA challenge
        return {
            "requires_mfa": True,
            "user_id": str(user.id),
            "message": "Please provide MFA token"
        }
    
    # Create device info
    device_info = DeviceInfo(
        device_id=credentials.device_id or str(uuid4()),
        device_type="web",
        browser=request.headers.get("user-agent"),
        ip_address=request.client.host,
        last_seen=datetime.utcnow()
    )
    
    # Create tokens
    refresh_manager = RefreshTokenManager(app.state.security.jwt_auth)
    tokens = await refresh_manager.create_token_pair(
        user=user,
        device_info=device_info,
        include_permissions=True
    )
    
    # Log success
    await log_security_event(
        SecurityEventType.LOGIN_SUCCESS,
        AlertSeverity.LOW,
        user_id=user.id,
        organization_id=user.organization_id,
        ip_address=request.client.host
    )
    
    return tokens

@app.post("/api/auth/mfa/verify")
async def verify_mfa(
    mfa_data: MFAVerificationRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    # Get user
    user = db.query(User).filter(User.id == mfa_data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Verify MFA token
    mfa_provider = MFAProvider()
    if not mfa_provider.verify_token(user.mfa_secret, mfa_data.token):
        await log_security_event(
            SecurityEventType.LOGIN_FAILURE,
            AlertSeverity.HIGH,
            user_id=user.id,
            details={"reason": "Invalid MFA token"}
        )
        raise HTTPException(status_code=401, detail="Invalid MFA token")
    
    # Create tokens
    device_info = DeviceInfo(
        device_id=mfa_data.device_id or str(uuid4()),
        device_type="web",
        browser=request.headers.get("user-agent"),
        ip_address=request.client.host,
        last_seen=datetime.utcnow(),
        trusted=True  # Device is trusted after MFA
    )
    
    refresh_manager = RefreshTokenManager(app.state.security.jwt_auth)
    tokens = await refresh_manager.create_token_pair(
        user=user,
        device_info=device_info,
        include_permissions=True
    )
    
    return tokens

@app.post("/api/auth/mfa/setup")
async def setup_mfa(
    current_user: User = Depends(get_current_user_enhanced),
    db: Session = Depends(get_db)
):
    # Generate MFA secret
    mfa_provider = MFAProvider()
    secret = mfa_provider.generate_secret()
    
    # Generate QR code
    qr_code = mfa_provider.generate_qr_code(current_user.email, secret)
    
    # Generate backup codes
    backup_codes = mfa_provider.generate_backup_codes()
    
    # Store secret (encrypted in production)
    current_user.mfa_secret = secret
    current_user.mfa_backup_codes = [
        mfa_provider.hash_backup_code(code) for code in backup_codes
    ]
    current_user.mfa_enabled = False  # Enable after verification
    
    db.commit()
    
    return {
        "qr_code": qr_code,
        "backup_codes": backup_codes,
        "message": "Scan QR code with authenticator app and verify"
    }
```

### 3. RBAC Implementation

```python
# app/api/users.py
from app.security_enhanced import (
    require_permission,
    require_any_permission,
    ResourceType,
    PermissionType,
    get_user_permissions,
    RBACManager
)

@app.get("/api/users")
@require_permission(ResourceType.USER, PermissionType.READ)
async def list_users(
    current_user: User = Depends(get_current_user_enhanced),
    permissions: Set[str] = Depends(get_user_permissions),
    db: Session = Depends(get_db)
):
    # Check if user can see all users or just their org
    if "user:admin" in permissions:
        users = db.query(User).all()
    else:
        users = db.query(User).filter(
            User.organization_id == current_user.organization_id
        ).all()
    
    return users

@app.post("/api/users/{user_id}/roles")
@require_permission(ResourceType.USER, PermissionType.ADMIN)
async def assign_role(
    user_id: UUID,
    role_assignment: RoleAssignmentRequest,
    current_user: User = Depends(get_current_user_enhanced),
    db: Session = Depends(get_db)
):
    # Assign role
    rbac = RBACManager()
    success = rbac.assign_role_to_user(
        db,
        user_id=user_id,
        role_id=role_assignment.role_id,
        assigned_by=current_user.id,
        organization_id=current_user.organization_id
    )
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to assign role")
    
    # Audit log
    await AuditLogger.log_action(
        db,
        action="role_assignment",
        resource_type="user",
        resource_id=str(user_id),
        changes={"role_id": str(role_assignment.role_id)},
        user_id=current_user.id
    )
    
    return {"message": "Role assigned successfully"}

@app.delete("/api/users/{user_id}")
@require_any_permission([
    (ResourceType.USER, PermissionType.DELETE),
    (ResourceType.USER, PermissionType.ADMIN)
])
async def delete_user(
    user_id: UUID,
    current_user: User = Depends(get_current_user_enhanced),
    db: Session = Depends(get_db)
):
    # Ensure user belongs to same org
    user = db.query(User).filter(
        User.id == user_id,
        User.organization_id == current_user.organization_id
    ).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Soft delete
    user.is_active = False
    user.deleted_at = datetime.utcnow()
    db.commit()
    
    return {"message": "User deleted"}
```

### 4. Tenant Isolation

```python
# app/api/tenant_data.py
from app.security_enhanced import (
    enforce_tenant_isolation,
    TenantAccessControl,
    validate_tenant_access,
    get_tenant_context
)

@app.get("/api/organizations/{org_id}/data")
@enforce_tenant_isolation("org_id")
async def get_organization_data(
    org_id: UUID,
    current_user: User = Depends(get_current_user_enhanced),
    db: Session = Depends(get_db)
):
    # Tenant isolation is automatically enforced
    # This will raise 403 if user tries to access different org
    
    # Set tenant context for RLS
    TenantAccessControl.set_tenant_context(db, org_id)
    
    # Query will be automatically filtered by RLS
    data = db.query(OrganizationData).all()
    
    return data

@app.post("/api/data/cross-tenant-share")
async def share_cross_tenant(
    share_request: CrossTenantShareRequest,
    current_user: User = Depends(get_current_user_enhanced),
    db: Session = Depends(get_db)
):
    # Validate cross-tenant access
    security_manager = TenantSecurityManager()
    allowed = security_manager.validate_tenant_access(
        db,
        organization_id=current_user.organization_id,
        requested_org_id=share_request.target_org_id,
        user_id=current_user.id,
        resource_type="data_share",
        resource_id=share_request.resource_id
    )
    
    if not allowed:
        raise HTTPException(
            status_code=403,
            detail="Cross-tenant sharing not allowed"
        )
    
    # Process sharing...
```

### 5. API Security

```python
# app/api/public.py
from app.security_enhanced import (
    apply_api_security,
    RateLimitConfig,
    RequestValidationConfig
)

# Custom rate limits for specific endpoints
public_rate_limit = RateLimitConfig(
    requests_per_minute=20,  # Stricter for public endpoints
    requests_per_hour=200,
    strategy="sliding_window"
)

@app.post("/api/public/contact")
async def public_contact(
    contact_data: ContactRequest,
    request: Request,
    api_security = Depends(apply_api_security(
        rate_limit_config=public_rate_limit
    ))
):
    # Additional validation for public endpoints
    if len(contact_data.message) > 1000:
        raise HTTPException(status_code=400, detail="Message too long")
    
    # Process contact form...
    
    return {"message": "Contact form submitted"}

# API versioning example
@app.get("/api/v1/status")
async def status_v1():
    return {"version": "1.0", "status": "active"}

@app.get("/api/v2/status")
async def status_v2():
    return {
        "version": "2.0",
        "status": "active",
        "features": ["enhanced_security", "rbac", "mfa"]
    }
```

### 6. Compliance Implementation

```python
# app/api/compliance.py
from app.security_enhanced import (
    GDPRHandler,
    ComplianceManager,
    DataClassification,
    encrypt_pii,
    audit_data_access
)

@app.post("/api/gdpr/consent")
async def record_consent(
    consent_request: ConsentRequest,
    current_user: User = Depends(get_current_user_enhanced),
    request: Request,
    db: Session = Depends(get_db)
):
    # Record user consent
    gdpr = GDPRHandler()
    consent = await gdpr.record_consent(
        db,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        consent_type=consent_request.consent_type,
        granted=consent_request.granted,
        consent_text=consent_request.consent_text,
        version="1.0",
        ip_address=request.client.host,
        user_agent=request.headers.get("user-agent")
    )
    
    return {"consent_id": str(consent.id), "status": "recorded"}

@app.post("/api/gdpr/data-request")
async def data_subject_request(
    request_type: str,
    current_user: User = Depends(get_current_user_enhanced),
    db: Session = Depends(get_db)
):
    # Handle GDPR data request
    gdpr = GDPRHandler()
    data_request = await gdpr.handle_data_request(
        db,
        request_type=request_type,
        user_id=current_user.id,
        organization_id=current_user.organization_id
    )
    
    return {
        "request_id": str(data_request.id),
        "status": data_request.status,
        "message": f"Your {request_type} request has been received"
    }

@app.get("/api/users/{user_id}/pii")
@require_permission(ResourceType.USER, PermissionType.READ)
async def get_user_pii(
    user_id: UUID,
    current_user: User = Depends(get_current_user_enhanced),
    db: Session = Depends(get_db)
):
    # Audit PII access
    await audit_data_access(
        user_id=current_user.id,
        resource_type="user_pii",
        resource_id=str(user_id),
        action="read",
        classification=DataClassification.PII
    )
    
    # Get user data
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Return with encrypted sensitive fields
    return {
        "id": str(user.id),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "ssn": encrypt_pii(user.ssn) if user.ssn else None,
        "phone": encrypt_pii(user.phone) if user.phone else None
    }

@app.get("/api/compliance/report/{framework}")
@require_permission(ResourceType.AUDIT, PermissionType.READ)
async def generate_compliance_report(
    framework: str,
    current_user: User = Depends(get_current_user_enhanced),
    db: Session = Depends(get_db)
):
    # Generate compliance report
    compliance_manager = ComplianceManager()
    report = await compliance_manager.generate_compliance_report(
        db,
        organization_id=current_user.organization_id,
        framework=framework
    )
    
    return report
```

### 7. Security Monitoring

```python
# app/api/admin/security.py
from app.security_enhanced import (
    SecurityMonitor,
    create_security_alert,
    AlertSeverity,
    SecurityEvent
)

@app.get("/api/admin/security/events")
@require_permission(ResourceType.SECURITY, PermissionType.READ)
async def list_security_events(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    event_type: Optional[str] = None,
    current_admin: AdminUser = Depends(get_current_admin_enhanced),
    db: Session = Depends(get_db)
):
    # Query security events
    query = db.query(SecurityEvent)
    
    if start_date:
        query = query.filter(SecurityEvent.created_at >= start_date)
    if end_date:
        query = query.filter(SecurityEvent.created_at <= end_date)
    if event_type:
        query = query.filter(SecurityEvent.event_type == event_type)
    
    events = query.order_by(SecurityEvent.created_at.desc()).limit(1000).all()
    
    return events

@app.post("/api/admin/security/alerts")
@require_permission(ResourceType.SECURITY, PermissionType.WRITE)
async def create_manual_alert(
    alert_data: SecurityAlertRequest,
    current_admin: AdminUser = Depends(get_current_admin_enhanced)
):
    # Create manual security alert
    alert = await create_security_alert(
        severity=alert_data.severity,
        title=alert_data.title,
        description=alert_data.description,
        affected_resources=alert_data.affected_resources
    )
    
    return {"alert_id": str(alert.id), "status": "created"}

@app.get("/api/admin/security/metrics")
@require_permission(ResourceType.SECURITY, PermissionType.READ)
async def get_security_metrics(
    metric_name: str,
    time_range: str = "1h",
    db: Session = Depends(get_db)
):
    # Calculate time range
    now = datetime.utcnow()
    if time_range == "1h":
        start_time = now - timedelta(hours=1)
    elif time_range == "24h":
        start_time = now - timedelta(days=1)
    elif time_range == "7d":
        start_time = now - timedelta(days=7)
    else:
        start_time = now - timedelta(hours=1)
    
    # Query metrics
    metrics = db.query(SecurityMetric).filter(
        SecurityMetric.metric_name == metric_name,
        SecurityMetric.timestamp >= start_time
    ).order_by(SecurityMetric.timestamp).all()
    
    return {
        "metric_name": metric_name,
        "time_range": time_range,
        "data_points": [
            {
                "timestamp": m.timestamp.isoformat(),
                "value": m.value,
                "unit": m.unit,
                "tags": m.tags
            }
            for m in metrics
        ]
    }
```

### 8. FastUI Security Integration

```python
# app/ui/secure_components.py
from fastui import components as c
from fastui.forms import FormField
from app.security_enhanced import FastUISecurityBridge

def create_secure_user_form(
    security_bridge: FastUISecurityBridge,
    context: SecurityContext
) -> c.Form:
    """Create a secure user form with CSRF protection"""
    
    # Define form fields
    form_data = {
        "fields": [
            FormField(name="email", title="Email", type="email"),
            FormField(name="first_name", title="First Name"),
            FormField(name="last_name", title="Last Name"),
            FormField(name="ssn", title="SSN", type="password"),
            FormField(name="phone", title="Phone")
        ],
        "action": "/api/users",
        "method": "POST"
    }
    
    # Add security features
    secure_form_data = security_bridge.create_secure_form(form_data)
    
    # Create FastUI form
    return c.Form(
        fields=secure_form_data["fields"],
        submit_url=secure_form_data["action"],
        method=secure_form_data["method"],
        # CSRF token will be included automatically
    )

def create_secure_user_table(
    users: List[User],
    security_bridge: FastUISecurityBridge,
    context: SecurityContext
) -> c.Table:
    """Create a secure table with permission-based column filtering"""
    
    # Define table structure
    table_data = {
        "columns": [
            {"field": "id", "title": "ID"},
            {"field": "email", "title": "Email"},
            {"field": "first_name", "title": "First Name"},
            {"field": "last_name", "title": "Last Name"},
            {"field": "ssn", "title": "SSN"},  # Sensitive
            {"field": "salary", "title": "Salary"},  # Sensitive
            {"field": "created_at", "title": "Created"}
        ],
        "data": [user.dict() for user in users],
        "encrypted_columns": ["ssn"]
    }
    
    # Apply security filtering
    secure_table_data = security_bridge.create_secure_table(
        table_data, context
    )
    
    # Create FastUI table
    return c.Table(
        columns=secure_table_data["columns"],
        data=secure_table_data["data"]
    )

# Secure page example
def create_admin_dashboard(
    security_bridge: FastUISecurityBridge,
    context: SecurityContext
) -> List[c.AnyComponent]:
    """Create secure admin dashboard"""
    
    components = []
    
    # Check permissions for different sections
    if "security:read" in context.permissions:
        components.append(
            c.Card(
                title="Security Overview",
                content=[
                    c.Text("Failed Logins: 23"),
                    c.Text("Active Sessions: 145"),
                    c.Text("Security Alerts: 3")
                ]
            )
        )
    
    if "user:admin" in context.permissions:
        components.append(
            c.Card(
                title="User Management",
                content=[
                    c.Button(
                        text="Create User",
                        on_click=c.GoToEvent(url="/users/create")
                    ),
                    c.Button(
                        text="Manage Roles",
                        on_click=c.GoToEvent(url="/roles")
                    )
                ]
            )
        )
    
    if "audit:read" in context.permissions:
        components.append(
            c.Card(
                title="Compliance",
                content=[
                    c.Link(
                        text="GDPR Report",
                        url="/compliance/gdpr"
                    ),
                    c.Link(
                        text="SOC2 Assessment",
                        url="/compliance/soc2"
                    )
                ]
            )
        )
    
    return components
```

## Testing Security

### 1. Security Test Suite

```python
# tests/test_security.py
import pytest
from app.security_enhanced import (
    EnhancedJWTAuthentication,
    RBACManager,
    TenantSecurityManager
)

@pytest.fixture
def security_setup(db_session):
    """Setup security components for testing"""
    jwt_auth = EnhancedJWTAuthentication()
    rbac = RBACManager()
    tenant_manager = TenantSecurityManager()
    
    # Create test data
    rbac.create_default_roles(db_session)
    
    return {
        "jwt_auth": jwt_auth,
        "rbac": rbac,
        "tenant_manager": tenant_manager
    }

def test_jwt_token_lifecycle(security_setup):
    """Test JWT token creation, validation, and revocation"""
    jwt_auth = security_setup["jwt_auth"]
    
    # Create token
    token_data = {"user_id": "test-user-123"}
    access_token = jwt_auth.create_access_token(token_data)
    
    # Validate token
    payload = jwt.decode(access_token, settings.secret_key, algorithms=["HS256"])
    assert payload["user_id"] == "test-user-123"
    assert "jti" in payload
    
    # Revoke token
    assert jwt_auth.revoke_token(access_token) == True
    
    # Check blacklist
    assert jwt_auth.is_token_blacklisted(payload["jti"]) == True

def test_rbac_permissions(security_setup, db_session, test_user):
    """Test RBAC permission checking"""
    rbac = security_setup["rbac"]
    
    # Assign role to user
    user_role = db_session.query(Role).filter(
        Role.name == "User"
    ).first()
    
    rbac.assign_role_to_user(
        db_session,
        user_id=test_user.id,
        role_id=user_role.id,
        assigned_by=test_user.id,
        organization_id=test_user.organization_id
    )
    
    # Check permissions
    assert rbac.check_permission(
        db_session,
        test_user.id,
        ResourceType.USER,
        PermissionType.READ
    ) == True
    
    assert rbac.check_permission(
        db_session,
        test_user.id,
        ResourceType.USER,
        PermissionType.DELETE
    ) == False

def test_tenant_isolation(security_setup, db_session):
    """Test tenant isolation"""
    tenant_manager = security_setup["tenant_manager"]
    
    # Create two organizations
    org1 = create_test_organization(db_session, "Org1")
    org2 = create_test_organization(db_session, "Org2")
    
    # Setup isolation policies
    tenant_manager.setup_tenant_isolation(db_session, org1.id)
    tenant_manager.setup_tenant_isolation(db_session, org2.id)
    
    # Test isolation
    results = tenant_manager.test_tenant_isolation(
        db_session,
        org1.id,
        org2.id
    )
    
    assert results["test_passed"] == True
    for test in results["tests"]:
        assert test["passed"] == True

def test_rate_limiting(client, security_setup):
    """Test API rate limiting"""
    # Make requests up to limit
    for i in range(60):
        response = client.get("/api/public/status")
        assert response.status_code == 200
    
    # Next request should be rate limited
    response = client.get("/api/public/status")
    assert response.status_code == 429
    assert "Retry-After" in response.headers
```

### 2. Security Penetration Tests

```python
# tests/test_security_vulnerabilities.py

def test_sql_injection_protection(client, db_session):
    """Test SQL injection protection"""
    # Attempt SQL injection
    malicious_input = "'; DROP TABLE users; --"
    
    response = client.post("/api/users/search", json={
        "query": malicious_input
    })
    
    # Should be safely handled
    assert response.status_code in [200, 400]
    
    # Verify table still exists
    assert db_session.query(User).count() > 0

def test_xss_protection(client):
    """Test XSS protection"""
    # Attempt XSS
    malicious_script = "<script>alert('XSS')</script>"
    
    response = client.post("/api/users", json={
        "first_name": malicious_script,
        "last_name": "Test",
        "email": "test@example.com"
    })
    
    # Check response doesn't contain unescaped script
    assert malicious_script not in response.text
    
    # Verify security headers
    assert response.headers["X-XSS-Protection"] == "1; mode=block"
    assert response.headers["X-Content-Type-Options"] == "nosniff"

def test_csrf_protection(client):
    """Test CSRF protection"""
    # Attempt request without CSRF token
    response = client.post("/api/users", json={
        "email": "test@example.com"
    })
    
    # Should be rejected
    assert response.status_code == 403
    assert "CSRF" in response.json()["detail"]

def test_path_traversal_protection(client):
    """Test path traversal protection"""
    # Attempt path traversal
    malicious_path = "../../etc/passwd"
    
    response = client.get(f"/api/files/{malicious_path}")
    
    # Should be blocked
    assert response.status_code in [400, 404]
    
def test_authentication_bypass_attempts(client):
    """Test authentication bypass protection"""
    # Attempt to access protected endpoint without auth
    response = client.get("/api/admin/users")
    assert response.status_code == 401
    
    # Attempt with invalid token
    response = client.get("/api/admin/users", headers={
        "Authorization": "Bearer invalid-token"
    })
    assert response.status_code == 401
    
    # Attempt with expired token
    expired_token = create_expired_token()
    response = client.get("/api/admin/users", headers={
        "Authorization": f"Bearer {expired_token}"
    })
    assert response.status_code == 401
```

## Production Deployment Checklist

### Security Configuration

- [ ] Set strong `SECRET_KEY` (min 32 characters)
- [ ] Configure Redis for production use
- [ ] Set `ENVIRONMENT=production`
- [ ] Set `SECURITY_LEVEL=high` or `paranoid`
- [ ] Enable all required compliance frameworks
- [ ] Configure email alerts for security events
- [ ] Set appropriate rate limits
- [ ] Enable MFA for all admin accounts
- [ ] Configure backup and disaster recovery

### Database Security

- [ ] Enable SSL/TLS for database connections
- [ ] Use strong database passwords
- [ ] Enable database audit logging
- [ ] Configure automated backups
- [ ] Test restore procedures
- [ ] Enable RLS policies
- [ ] Review database permissions

### Infrastructure Security

- [ ] Use HTTPS with valid certificates
- [ ] Configure WAF (Web Application Firewall)
- [ ] Enable DDoS protection
- [ ] Configure security monitoring
- [ ] Set up log aggregation
- [ ] Enable intrusion detection
- [ ] Configure automated security scanning
- [ ] Implement network segmentation

### Compliance Requirements

- [ ] Review GDPR compliance checklist
- [ ] Complete SOC2 control assessment
- [ ] Document security policies
- [ ] Train staff on security procedures
- [ ] Schedule security audits
- [ ] Prepare incident response plan
- [ ] Test data breach procedures
- [ ] Review data retention policies

## Monitoring and Alerts

### Key Metrics to Monitor

1. **Authentication Metrics**
   - Failed login attempts
   - Account lockouts
   - MFA adoption rate
   - Token expiration/refresh rates

2. **Authorization Metrics**
   - Permission denied events
   - Role assignment changes
   - Privilege escalation attempts

3. **API Security Metrics**
   - Rate limit violations
   - Request validation failures
   - API version usage
   - Response times

4. **Compliance Metrics**
   - GDPR request processing times
   - Consent rates
   - Data retention compliance
   - Audit log completeness

### Alert Thresholds

```python
# Configure in security settings
alert_rules = {
    "failed_logins": {
        "threshold": 5,
        "window": 300,  # 5 minutes
        "severity": "high"
    },
    "rate_limit_violations": {
        "threshold": 10,
        "window": 60,  # 1 minute
        "severity": "medium"
    },
    "tenant_violations": {
        "threshold": 1,
        "window": 0,  # Immediate
        "severity": "critical"
    }
}
```

## Troubleshooting

### Common Issues

1. **Redis Connection Failed**
   ```
   Solution: Check Redis URL and ensure Redis is running
   Fallback: System will use in-memory storage (not for production)
   ```

2. **Token Validation Failures**
   ```
   Check: Secret key consistency across deployments
   Check: Token expiration times
   Check: Clock synchronization between servers
   ```

3. **Permission Denied Errors**
   ```
   Check: User role assignments
   Check: Permission cache validity
   Check: Organization context
   Debug: Enable permission logging
   ```

4. **Rate Limit Too Restrictive**
   ```
   Adjust: Increase limits in security settings
   Consider: Different limits for authenticated users
   Monitor: Actual usage patterns
   ```

5. **MFA Setup Issues**
   ```
   Check: Time synchronization for TOTP
   Verify: QR code generation
   Test: Backup codes functionality
   ```

## Summary

The enhanced security system provides:

1. **Comprehensive Protection**: Multi-layered security from authentication to compliance
2. **Enterprise Ready**: Suitable for regulated industries and sensitive data
3. **Performance Optimized**: Minimal overhead with intelligent caching
4. **Highly Configurable**: Adaptable to various security requirements
5. **Compliance Built-in**: GDPR, SOC2, and HIPAA ready

For additional support or custom security requirements, consult the security team or refer to the detailed API documentation.