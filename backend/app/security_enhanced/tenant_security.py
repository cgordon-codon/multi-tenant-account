"""
Enhanced Multi-tenant Security and Isolation

Features:
- Advanced Row-Level Security (RLS) policies
- Tenant isolation enforcement
- Cross-tenant access prevention
- Tenant-specific encryption
- Data segregation validation
"""

import hashlib
import secrets
from typing import Optional, Dict, Any, List, Set, Tuple
from datetime import datetime
from uuid import UUID
import logging
import json

from sqlalchemy import event, text, Column, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Session
from sqlalchemy.pool import Pool
from fastapi import HTTPException, Request, Depends

from ..core import get_db, Base
from ..models import Organization

logger = logging.getLogger(__name__)


class TenantIsolationPolicy(Base):
    """Tenant isolation policies"""
    __tablename__ = "tenant_isolation_policies"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True)
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'), unique=True)
    policy_name = Column(String(100), nullable=False)
    isolation_level = Column(String(50), default="strict")  # strict, moderate, minimal
    data_encryption = Column(Boolean, default=True)
    audit_access = Column(Boolean, default=True)
    cross_tenant_allowed = Column(Boolean, default=False)
    allowed_tenant_ids = Column(Text)  # JSON list of allowed tenant IDs
    ip_whitelist = Column(Text)  # JSON list of whitelisted IPs
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TenantAccessLog(Base):
    """Log tenant data access for audit"""
    __tablename__ = "tenant_access_logs"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True)
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'))
    user_id = Column(PGUUID(as_uuid=True), ForeignKey('users.id'), nullable=True)
    admin_id = Column(PGUUID(as_uuid=True), ForeignKey('admin_users.id'), nullable=True)
    resource_type = Column(String(50))
    resource_id = Column(String(100))
    action = Column(String(50))
    ip_address = Column(String(45))
    user_agent = Column(Text)
    success = Column(Boolean, default=True)
    error_message = Column(Text, nullable=True)
    accessed_at = Column(DateTime, default=datetime.utcnow)


class TenantSecurityManager:
    """Manage tenant security and isolation"""
    
    def __init__(self):
        self.encryption_keys: Dict[UUID, bytes] = {}
        
    def setup_tenant_isolation(self, db: Session, organization_id: UUID) -> TenantIsolationPolicy:
        """Setup isolation policy for new tenant"""
        policy = TenantIsolationPolicy(
            id=organization_id,  # Use org ID as policy ID
            organization_id=organization_id,
            policy_name=f"policy_{organization_id}",
            isolation_level="strict",
            data_encryption=True,
            audit_access=True,
            cross_tenant_allowed=False
        )
        
        db.add(policy)
        db.commit()
        
        # Generate tenant-specific encryption key
        self._generate_tenant_key(organization_id)
        
        # Create RLS policies
        self._create_rls_policies(db, organization_id)
        
        return policy
    
    def _generate_tenant_key(self, organization_id: UUID) -> bytes:
        """Generate tenant-specific encryption key"""
        # In production, use a proper key management service
        key = secrets.token_bytes(32)
        self.encryption_keys[organization_id] = key
        return key
    
    def _create_rls_policies(self, db: Session, organization_id: UUID):
        """Create PostgreSQL RLS policies for tenant"""
        policy_name = f"tenant_{organization_id}_isolation"
        
        # List of tables that need RLS
        tables = ['users', 'api_logs', 'audit_logs', 'tenant_data']
        
        for table in tables:
            try:
                # Enable RLS on table
                db.execute(text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
                
                # Create policy for tenant isolation
                policy_sql = f"""
                CREATE POLICY {policy_name}_{table}
                ON {table}
                FOR ALL
                TO application_role
                USING (organization_id = current_setting('app.current_tenant')::uuid)
                WITH CHECK (organization_id = current_setting('app.current_tenant')::uuid)
                """
                
                db.execute(text(policy_sql))
                db.commit()
                
                logger.info(f"Created RLS policy for {table} for tenant {organization_id}")
                
            except Exception as e:
                logger.error(f"Error creating RLS policy for {table}: {e}")
                # Continue with other tables
    
    def validate_tenant_access(
        self,
        db: Session,
        organization_id: UUID,
        requested_org_id: UUID,
        user_id: Optional[UUID] = None,
        admin_id: Optional[UUID] = None,
        resource_type: str = "unknown",
        resource_id: str = "unknown"
    ) -> bool:
        """Validate tenant access request"""
        # Get isolation policy
        policy = db.query(TenantIsolationPolicy).filter(
            TenantIsolationPolicy.organization_id == organization_id
        ).first()
        
        if not policy:
            logger.error(f"No isolation policy found for organization {organization_id}")
            return False
        
        # Check if same tenant
        if organization_id == requested_org_id:
            return True
        
        # Check if cross-tenant access is allowed
        if not policy.cross_tenant_allowed:
            self._log_access_violation(
                db, organization_id, requested_org_id,
                user_id, admin_id, resource_type, resource_id,
                "Cross-tenant access not allowed"
            )
            return False
        
        # Check allowed tenants list
        if policy.allowed_tenant_ids:
            allowed_tenants = json.loads(policy.allowed_tenant_ids)
            if str(requested_org_id) not in allowed_tenants:
                self._log_access_violation(
                    db, organization_id, requested_org_id,
                    user_id, admin_id, resource_type, resource_id,
                    "Tenant not in allowed list"
                )
                return False
        
        return True
    
    def _log_access_violation(
        self,
        db: Session,
        organization_id: UUID,
        requested_org_id: UUID,
        user_id: Optional[UUID],
        admin_id: Optional[UUID],
        resource_type: str,
        resource_id: str,
        error_message: str
    ):
        """Log access violation attempt"""
        log_entry = TenantAccessLog(
            organization_id=organization_id,
            user_id=user_id,
            admin_id=admin_id,
            resource_type=resource_type,
            resource_id=resource_id,
            action=f"access_violation:{requested_org_id}",
            success=False,
            error_message=error_message
        )
        
        db.add(log_entry)
        db.commit()
        
        logger.warning(
            f"Tenant access violation: org={organization_id} tried to access "
            f"org={requested_org_id}, resource={resource_type}:{resource_id}, "
            f"error={error_message}"
        )
    
    def encrypt_tenant_data(
        self,
        organization_id: UUID,
        data: str,
        data_type: str = "general"
    ) -> str:
        """Encrypt data for tenant"""
        # Get tenant key
        key = self.encryption_keys.get(organization_id)
        if not key:
            key = self._generate_tenant_key(organization_id)
        
        # In production, use proper encryption (AES-256-GCM)
        # This is a simplified example
        from cryptography.fernet import Fernet
        import base64
        
        # Derive Fernet key from tenant key
        fernet_key = base64.urlsafe_b64encode(key[:32])
        f = Fernet(fernet_key)
        
        # Add metadata to encrypted data
        metadata = {
            "org_id": str(organization_id),
            "type": data_type,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        payload = json.dumps({
            "data": data,
            "metadata": metadata
        })
        
        encrypted = f.encrypt(payload.encode())
        return base64.b64encode(encrypted).decode()
    
    def decrypt_tenant_data(
        self,
        organization_id: UUID,
        encrypted_data: str
    ) -> Tuple[str, Dict[str, Any]]:
        """Decrypt tenant data"""
        # Get tenant key
        key = self.encryption_keys.get(organization_id)
        if not key:
            raise ValueError("No encryption key found for tenant")
        
        from cryptography.fernet import Fernet
        import base64
        
        # Derive Fernet key
        fernet_key = base64.urlsafe_b64encode(key[:32])
        f = Fernet(fernet_key)
        
        # Decrypt
        encrypted_bytes = base64.b64decode(encrypted_data)
        decrypted = f.decrypt(encrypted_bytes)
        
        payload = json.loads(decrypted.decode())
        
        # Verify metadata
        metadata = payload["metadata"]
        if metadata["org_id"] != str(organization_id):
            raise ValueError("Data belongs to different tenant")
        
        return payload["data"], metadata
    
    def test_tenant_isolation(
        self,
        db: Session,
        org1_id: UUID,
        org2_id: UUID
    ) -> Dict[str, Any]:
        """Test tenant isolation between two organizations"""
        results = {
            "test_passed": True,
            "tests": []
        }
        
        # Test 1: Direct query isolation
        try:
            # Set tenant context for org1
            db.execute(text("SET app.current_tenant = :tenant_id"), {"tenant_id": str(org1_id)})
            
            # Try to query org2 users
            result = db.execute(text(
                "SELECT COUNT(*) FROM users WHERE organization_id = :org_id"
            ), {"org_id": str(org2_id)})
            
            count = result.scalar()
            
            test_result = {
                "test": "direct_query_isolation",
                "passed": count == 0,
                "message": f"Org1 querying Org2 users: found {count} (should be 0)"
            }
            
            results["tests"].append(test_result)
            if count > 0:
                results["test_passed"] = False
                
        except Exception as e:
            results["tests"].append({
                "test": "direct_query_isolation",
                "passed": False,
                "error": str(e)
            })
            results["test_passed"] = False
        
        # Test 2: RLS policy enforcement
        try:
            # Create test data
            test_user_id = str(UUID('00000000-0000-0000-0000-000000000001'))
            
            # Try to insert user for org2 while context is org1
            db.execute(text("SET app.current_tenant = :tenant_id"), {"tenant_id": str(org1_id)})
            
            try:
                db.execute(text(
                    "INSERT INTO users (id, organization_id, email) "
                    "VALUES (:id, :org_id, :email)"
                ), {
                    "id": test_user_id,
                    "org_id": str(org2_id),
                    "email": "test@isolation.com"
                })
                
                # If we get here, RLS failed
                results["tests"].append({
                    "test": "rls_insert_protection",
                    "passed": False,
                    "message": "RLS allowed cross-tenant insert"
                })
                results["test_passed"] = False
                
                # Clean up
                db.rollback()
                
            except Exception as e:
                # This is expected - RLS should block
                results["tests"].append({
                    "test": "rls_insert_protection",
                    "passed": True,
                    "message": "RLS correctly blocked cross-tenant insert"
                })
                db.rollback()
                
        except Exception as e:
            results["tests"].append({
                "test": "rls_insert_protection",
                "passed": False,
                "error": str(e)
            })
            results["test_passed"] = False
        
        # Reset tenant context
        db.execute(text("RESET app.current_tenant"))
        
        return results


class TenantAccessControl:
    """Tenant access control utilities"""
    
    @staticmethod
    def get_tenant_context(request: Request) -> Optional[UUID]:
        """Get current tenant context from request"""
        if hasattr(request.state, "organization_id"):
            return request.state.organization_id
        return None
    
    @staticmethod
    def set_tenant_context(db: Session, organization_id: UUID):
        """Set PostgreSQL tenant context"""
        if organization_id:
            db.execute(
                text("SET LOCAL app.current_tenant = :tenant_id"),
                {"tenant_id": str(organization_id)}
            )
    
    @staticmethod
    def clear_tenant_context(db: Session):
        """Clear PostgreSQL tenant context"""
        db.execute(text("RESET app.current_tenant"))


# SQLAlchemy event listeners for automatic tenant context

@event.listens_for(Pool, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Set connection parameters"""
    # For PostgreSQL, we might want to set default parameters
    pass


@event.listens_for(Session, "after_begin")
def set_tenant_context_on_session(session, transaction, connection):
    """Automatically set tenant context when session begins"""
    # Check if we have tenant context in the session info
    if hasattr(session, 'info') and 'tenant_id' in session.info:
        tenant_id = session.info['tenant_id']
        connection.execute(
            text("SET LOCAL app.current_tenant = :tenant_id"),
            {"tenant_id": str(tenant_id)}
        )


# FastAPI Dependencies

async def validate_tenant_access(
    request: Request,
    organization_id: UUID,
    db: Session = Depends(get_db)
) -> bool:
    """Validate tenant access for request"""
    # Get current tenant context
    current_org_id = TenantAccessControl.get_tenant_context(request)
    
    if not current_org_id:
        raise HTTPException(status_code=401, detail="No tenant context")
    
    # Use tenant security manager
    security_manager = TenantSecurityManager()
    
    # Get user/admin info from request
    user_id = getattr(request.state, "user_id", None)
    admin_id = getattr(request.state, "admin_user_id", None)
    
    # Validate access
    allowed = security_manager.validate_tenant_access(
        db,
        current_org_id,
        organization_id,
        user_id=user_id,
        admin_id=admin_id,
        resource_type=request.url.path,
        resource_id=str(organization_id)
    )
    
    if not allowed:
        raise HTTPException(
            status_code=403,
            detail="Cross-tenant access denied"
        )
    
    return True


def enforce_tenant_isolation(organization_id_param: str = "organization_id"):
    """Decorator to enforce tenant isolation on endpoints"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Get request from args
            request = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
            
            if not request:
                raise ValueError("Request not found in arguments")
            
            # Get organization ID from kwargs
            org_id = kwargs.get(organization_id_param)
            if not org_id:
                raise HTTPException(status_code=400, detail="Organization ID required")
            
            # Validate access
            db = next(get_db())
            try:
                await validate_tenant_access(request, org_id, db)
                return await func(*args, **kwargs)
            finally:
                db.close()
        
        return wrapper
    return decorator


def get_tenant_context(request: Request) -> UUID:
    """Get current tenant context"""
    org_id = TenantAccessControl.get_tenant_context(request)
    if not org_id:
        raise HTTPException(status_code=401, detail="No tenant context")
    return org_id