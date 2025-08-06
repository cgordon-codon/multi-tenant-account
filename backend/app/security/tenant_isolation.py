"""
Multi-tenant security controls and isolation.

This module provides:
- Enhanced RLS enforcement
- Tenant data isolation validation
- Cross-tenant access prevention
- Tenant-specific security policies
"""

from typing import Dict, Any, List, Optional, Tuple
from uuid import UUID
from datetime import datetime
import logging
import hashlib

from sqlalchemy.orm import Session
from sqlalchemy import text, and_, or_, select, inspect
from sqlalchemy.exc import SQLAlchemyError
from fastapi import HTTPException

from ..models import Organization, User
from ..core import get_db, settings
from .monitoring import SecurityEventLogger, SecurityEventType
from .encryption import DataEncryptor

logger = logging.getLogger(__name__)


class TenantIsolationError(Exception):
    """Exception for tenant isolation violations."""
    def __init__(self, message: str, tenant_id: UUID, violation_type: str):
        self.message = message
        self.tenant_id = tenant_id
        self.violation_type = violation_type
        super().__init__(self.message)


class TenantSecurityManager:
    """Manage tenant-specific security policies and isolation."""
    
    def __init__(self, db: Session, event_logger: Optional[SecurityEventLogger] = None):
        self.db = db
        self.event_logger = event_logger or SecurityEventLogger()
        self.encryptor = DataEncryptor()
    
    def validate_tenant_access(
        self,
        user: User,
        resource_tenant_id: UUID,
        action: str = "access"
    ) -> bool:
        """Validate user has access to tenant resource."""
        # User can only access their own tenant's resources
        if user.organization_id != resource_tenant_id:
            self.event_logger.log_event(
                SecurityEventType.TENANT_ISOLATION_VIOLATION,
                user_id=user.id,
                organization_id=user.organization_id,
                details={
                    "attempted_tenant_id": str(resource_tenant_id),
                    "action": action,
                    "violation_type": "cross_tenant_access"
                }
            )
            raise TenantIsolationError(
                "Cross-tenant access attempted",
                resource_tenant_id,
                "cross_tenant_access"
            )
        
        return True
    
    def enforce_rls_context(self, db: Session, organization_id: UUID) -> Session:
        """Set RLS context for database session."""
        try:
            # Set the RLS context
            db.execute(
                text("SET LOCAL app.current_tenant_id = :tenant_id"),
                {"tenant_id": str(organization_id)}
            )
            
            # Verify RLS is enabled
            result = db.execute(text("SHOW row_level_security")).scalar()
            if result != "on":
                logger.warning("Row Level Security is not enabled!")
                
        except SQLAlchemyError as e:
            logger.error(f"Failed to set RLS context: {e}")
            raise
        
        return db
    
    def validate_rls_policies(self, organization_id: UUID) -> Dict[str, bool]:
        """Validate RLS policies are properly configured."""
        validation_results = {}
        
        # Check if RLS is enabled on critical tables
        critical_tables = ["users", "organizations", "data_tables"]  # Add your tables
        
        for table in critical_tables:
            try:
                # Check if RLS is enabled on table
                result = self.db.execute(
                    text("""
                        SELECT relrowsecurity 
                        FROM pg_class 
                        WHERE relname = :table_name
                    """),
                    {"table_name": table}
                ).scalar()
                
                validation_results[f"{table}_rls_enabled"] = bool(result)
                
                # Check if policies exist
                policy_count = self.db.execute(
                    text("""
                        SELECT COUNT(*) 
                        FROM pg_policies 
                        WHERE tablename = :table_name
                    """),
                    {"table_name": table}
                ).scalar()
                
                validation_results[f"{table}_policies_exist"] = policy_count > 0
                
            except SQLAlchemyError as e:
                logger.error(f"Error validating RLS for {table}: {e}")
                validation_results[f"{table}_validation_error"] = str(e)
        
        return validation_results
    
    def test_tenant_isolation(
        self,
        tenant1_id: UUID,
        tenant2_id: UUID
    ) -> Dict[str, Any]:
        """Test isolation between two tenants."""
        results = {
            "test_timestamp": datetime.utcnow().isoformat(),
            "tenant1_id": str(tenant1_id),
            "tenant2_id": str(tenant2_id),
            "isolation_tests": []
        }
        
        # Test 1: Direct query isolation
        try:
            # Set context to tenant1
            self.enforce_rls_context(self.db, tenant1_id)
            
            # Try to query tenant2 users (should return empty)
            tenant2_users = self.db.query(User).filter(
                User.organization_id == tenant2_id
            ).count()
            
            results["isolation_tests"].append({
                "test": "direct_query_isolation",
                "passed": tenant2_users == 0,
                "details": f"Found {tenant2_users} users from tenant2 in tenant1 context"
            })
            
        except Exception as e:
            results["isolation_tests"].append({
                "test": "direct_query_isolation",
                "passed": False,
                "error": str(e)
            })
        
        # Test 2: Join query isolation
        try:
            # Test joins don't leak data
            query = text("""
                SELECT COUNT(*) 
                FROM users u
                JOIN organizations o ON u.organization_id = o.id
                WHERE o.id = :other_tenant_id
            """)
            
            count = self.db.execute(
                query,
                {"other_tenant_id": str(tenant2_id)}
            ).scalar()
            
            results["isolation_tests"].append({
                "test": "join_query_isolation",
                "passed": count == 0,
                "details": f"Join query returned {count} records"
            })
            
        except Exception as e:
            results["isolation_tests"].append({
                "test": "join_query_isolation",
                "passed": False,
                "error": str(e)
            })
        
        # Test 3: Subquery isolation
        try:
            subquery_test = text("""
                SELECT COUNT(*) FROM users 
                WHERE organization_id IN (
                    SELECT id FROM organizations WHERE id = :other_tenant_id
                )
            """)
            
            count = self.db.execute(
                subquery_test,
                {"other_tenant_id": str(tenant2_id)}
            ).scalar()
            
            results["isolation_tests"].append({
                "test": "subquery_isolation",
                "passed": count == 0,
                "details": f"Subquery returned {count} records"
            })
            
        except Exception as e:
            results["isolation_tests"].append({
                "test": "subquery_isolation",
                "passed": False,
                "error": str(e)
            })
        
        # Calculate overall result
        all_passed = all(
            test.get("passed", False) 
            for test in results["isolation_tests"]
        )
        
        results["all_tests_passed"] = all_passed
        results["security_score"] = sum(
            1 for test in results["isolation_tests"] 
            if test.get("passed", False)
        ) / len(results["isolation_tests"]) * 100
        
        # Log the test
        self.event_logger.log_event(
            SecurityEventType.SECURITY_SCAN_COMPLETED,
            details={
                "test_type": "tenant_isolation",
                "result": "passed" if all_passed else "failed",
                "score": results["security_score"]
            }
        )
        
        return results
    
    def encrypt_tenant_data(
        self,
        tenant_id: UUID,
        data: Dict[str, Any],
        pii_fields: List[str]
    ) -> Dict[str, Any]:
        """Encrypt tenant-specific PII data."""
        # Use tenant-specific encryption key
        tenant_key = f"tenant:{tenant_id}"
        
        encrypted_data = data.copy()
        for field in pii_fields:
            if field in data and data[field]:
                encrypted_data[f"{field}_encrypted"] = self.encryptor.encrypt_field(
                    str(data[field]),
                    f"{tenant_key}:{field}"
                )
                del encrypted_data[field]
        
        return encrypted_data
    
    def get_tenant_security_status(self, tenant_id: UUID) -> Dict[str, Any]:
        """Get comprehensive security status for a tenant."""
        status = {
            "tenant_id": str(tenant_id),
            "timestamp": datetime.utcnow().isoformat(),
            "security_checks": {}
        }
        
        # Check organization status
        org = self.db.query(Organization).filter(
            Organization.id == tenant_id
        ).first()
        
        if not org:
            status["error"] = "Organization not found"
            return status
        
        status["organization"] = {
            "name": org.name,
            "is_active": org.is_active,
            "created_at": org.created_at.isoformat()
        }
        
        # Check RLS configuration
        status["security_checks"]["rls_validation"] = self.validate_rls_policies(tenant_id)
        
        # Check user counts and status
        user_stats = self.db.execute(
            text("""
                SELECT 
                    COUNT(*) as total_users,
                    COUNT(*) FILTER (WHERE is_active = true) as active_users,
                    COUNT(*) FILTER (WHERE is_admin = true) as admin_users,
                    COUNT(*) FILTER (WHERE mfa_enabled = true) as mfa_enabled_users
                FROM users
                WHERE organization_id = :tenant_id
            """),
            {"tenant_id": str(tenant_id)}
        ).first()
        
        status["security_checks"]["user_statistics"] = {
            "total_users": user_stats.total_users,
            "active_users": user_stats.active_users,
            "admin_users": user_stats.admin_users,
            "mfa_enabled_users": user_stats.mfa_enabled_users,
            "mfa_adoption_rate": (
                user_stats.mfa_enabled_users / user_stats.total_users * 100
                if user_stats.total_users > 0 else 0
            )
        }
        
        # Check recent security events
        # TODO: Query security events for this tenant
        
        # Calculate security score
        security_score = self._calculate_tenant_security_score(status)
        status["security_score"] = security_score
        status["security_grade"] = self._get_security_grade(security_score)
        
        return status
    
    def _calculate_tenant_security_score(self, status: Dict[str, Any]) -> float:
        """Calculate security score for tenant."""
        score = 0.0
        max_score = 0.0
        
        # RLS validation (30 points)
        rls_checks = status.get("security_checks", {}).get("rls_validation", {})
        for check, passed in rls_checks.items():
            max_score += 10
            if passed:
                score += 10
        
        # User security (40 points)
        user_stats = status.get("security_checks", {}).get("user_statistics", {})
        
        # MFA adoption (20 points)
        mfa_rate = user_stats.get("mfa_adoption_rate", 0)
        max_score += 20
        score += (mfa_rate / 100) * 20
        
        # Active monitoring (20 points for having admins)
        if user_stats.get("admin_users", 0) > 0:
            score += 20
        max_score += 20
        
        # Organization active status (10 points)
        if status.get("organization", {}).get("is_active"):
            score += 10
        max_score += 10
        
        return (score / max_score * 100) if max_score > 0 else 0
    
    def _get_security_grade(self, score: float) -> str:
        """Convert security score to grade."""
        if score >= 90:
            return "A"
        elif score >= 80:
            return "B"
        elif score >= 70:
            return "C"
        elif score >= 60:
            return "D"
        else:
            return "F"


class TenantDataValidator:
    """Validate data belongs to correct tenant."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def validate_query_results(
        self,
        results: List[Any],
        expected_tenant_id: UUID,
        tenant_field: str = "organization_id"
    ) -> Tuple[bool, List[Any]]:
        """Validate all query results belong to expected tenant."""
        violations = []
        
        for result in results:
            # Get tenant ID from result
            if hasattr(result, tenant_field):
                result_tenant_id = getattr(result, tenant_field)
            elif isinstance(result, dict) and tenant_field in result:
                result_tenant_id = result[tenant_field]
            else:
                violations.append({
                    "result": str(result),
                    "reason": f"Missing {tenant_field} field"
                })
                continue
            
            # Check if tenant ID matches
            if str(result_tenant_id) != str(expected_tenant_id):
                violations.append({
                    "result": str(result),
                    "found_tenant_id": str(result_tenant_id),
                    "expected_tenant_id": str(expected_tenant_id)
                })
        
        return len(violations) == 0, violations
    
    def create_tenant_hash(self, tenant_id: UUID, data: str) -> str:
        """Create hash of data with tenant ID for integrity."""
        combined = f"{tenant_id}:{data}"
        return hashlib.sha256(combined.encode()).hexdigest()
    
    def verify_tenant_hash(
        self,
        tenant_id: UUID,
        data: str,
        hash_value: str
    ) -> bool:
        """Verify data hash belongs to tenant."""
        expected_hash = self.create_tenant_hash(tenant_id, data)
        return expected_hash == hash_value


# Middleware for automatic tenant context

class TenantContextMiddleware:
    """Middleware to automatically set tenant context."""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            # Extract tenant context from request
            # This would typically come from authenticated user
            # or API key organization
            
            # For now, pass through
            await self.app(scope, receive, send)


# Utility functions

def enforce_tenant_isolation(
    db: Session,
    user: User,
    resource_tenant_id: UUID
) -> None:
    """Enforce tenant isolation for a request."""
    manager = TenantSecurityManager(db)
    manager.validate_tenant_access(user, resource_tenant_id)


def set_tenant_context(db: Session, tenant_id: UUID) -> Session:
    """Set tenant context for database session."""
    manager = TenantSecurityManager(db)
    return manager.enforce_rls_context(db, tenant_id)


def validate_tenant_data(
    db: Session,
    data: List[Any],
    tenant_id: UUID
) -> bool:
    """Validate data belongs to tenant."""
    validator = TenantDataValidator(db)
    valid, violations = validator.validate_query_results(data, tenant_id)
    
    if not valid:
        logger.error(f"Tenant data validation failed: {violations}")
    
    return valid