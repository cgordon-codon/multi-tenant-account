"""
Role-based access control (RBAC) and authorization system.

This module provides:
- Granular permission management
- Role definitions and hierarchies
- Resource-based access control
- Dynamic permission evaluation
"""

from typing import List, Dict, Any, Optional, Set
from enum import Enum
from dataclasses import dataclass
from functools import wraps
from uuid import UUID
import logging

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from fastapi import Depends, HTTPException, Request

from ..models import User, Organization, AdminUser
from ..core import get_db
from .monitoring import SecurityEventLogger, SecurityEventType

logger = logging.getLogger(__name__)


class Permission(str, Enum):
    """System-wide permissions."""
    
    # Organization permissions
    ORG_VIEW = "org:view"
    ORG_EDIT = "org:edit"
    ORG_DELETE = "org:delete"
    ORG_MANAGE_USERS = "org:manage_users"
    ORG_MANAGE_API_KEYS = "org:manage_api_keys"
    ORG_VIEW_BILLING = "org:view_billing"
    ORG_MANAGE_BILLING = "org:manage_billing"
    
    # User permissions
    USER_VIEW = "user:view"
    USER_CREATE = "user:create"
    USER_EDIT = "user:edit"
    USER_DELETE = "user:delete"
    USER_MANAGE_ROLES = "user:manage_roles"
    
    # Data permissions
    DATA_VIEW = "data:view"
    DATA_CREATE = "data:create"
    DATA_EDIT = "data:edit"
    DATA_DELETE = "data:delete"
    DATA_EXPORT = "data:export"
    DATA_IMPORT = "data:import"
    
    # Analytics permissions
    ANALYTICS_VIEW = "analytics:view"
    ANALYTICS_EXPORT = "analytics:export"
    
    # API permissions
    API_ACCESS = "api:access"
    API_ADMIN = "api:admin"
    
    # System permissions (admin only)
    SYSTEM_ADMIN = "system:admin"
    SYSTEM_VIEW_LOGS = "system:view_logs"
    SYSTEM_MANAGE_SECURITY = "system:manage_security"
    SYSTEM_MANAGE_TENANTS = "system:manage_tenants"


class Role(str, Enum):
    """Pre-defined roles with permission sets."""
    
    # Organization roles
    ORG_OWNER = "org_owner"
    ORG_ADMIN = "org_admin"
    ORG_MEMBER = "org_member"
    ORG_VIEWER = "org_viewer"
    
    # System roles
    SYSTEM_ADMIN = "system_admin"
    SYSTEM_AUDITOR = "system_auditor"
    
    # API roles
    API_FULL_ACCESS = "api_full_access"
    API_READ_ONLY = "api_read_only"


# Role to permissions mapping
ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    Role.ORG_OWNER: {
        Permission.ORG_VIEW,
        Permission.ORG_EDIT,
        Permission.ORG_DELETE,
        Permission.ORG_MANAGE_USERS,
        Permission.ORG_MANAGE_API_KEYS,
        Permission.ORG_VIEW_BILLING,
        Permission.ORG_MANAGE_BILLING,
        Permission.USER_VIEW,
        Permission.USER_CREATE,
        Permission.USER_EDIT,
        Permission.USER_DELETE,
        Permission.USER_MANAGE_ROLES,
        Permission.DATA_VIEW,
        Permission.DATA_CREATE,
        Permission.DATA_EDIT,
        Permission.DATA_DELETE,
        Permission.DATA_EXPORT,
        Permission.DATA_IMPORT,
        Permission.ANALYTICS_VIEW,
        Permission.ANALYTICS_EXPORT,
        Permission.API_ACCESS,
        Permission.API_ADMIN,
    },
    Role.ORG_ADMIN: {
        Permission.ORG_VIEW,
        Permission.ORG_EDIT,
        Permission.ORG_MANAGE_USERS,
        Permission.ORG_MANAGE_API_KEYS,
        Permission.USER_VIEW,
        Permission.USER_CREATE,
        Permission.USER_EDIT,
        Permission.USER_DELETE,
        Permission.DATA_VIEW,
        Permission.DATA_CREATE,
        Permission.DATA_EDIT,
        Permission.DATA_DELETE,
        Permission.DATA_EXPORT,
        Permission.DATA_IMPORT,
        Permission.ANALYTICS_VIEW,
        Permission.ANALYTICS_EXPORT,
        Permission.API_ACCESS,
    },
    Role.ORG_MEMBER: {
        Permission.ORG_VIEW,
        Permission.USER_VIEW,
        Permission.DATA_VIEW,
        Permission.DATA_CREATE,
        Permission.DATA_EDIT,
        Permission.ANALYTICS_VIEW,
        Permission.API_ACCESS,
    },
    Role.ORG_VIEWER: {
        Permission.ORG_VIEW,
        Permission.USER_VIEW,
        Permission.DATA_VIEW,
        Permission.ANALYTICS_VIEW,
    },
    Role.SYSTEM_ADMIN: {
        # System admins have all permissions
        permission for permission in Permission
    },
    Role.SYSTEM_AUDITOR: {
        Permission.ORG_VIEW,
        Permission.USER_VIEW,
        Permission.DATA_VIEW,
        Permission.ANALYTICS_VIEW,
        Permission.SYSTEM_VIEW_LOGS,
    },
    Role.API_FULL_ACCESS: {
        Permission.API_ACCESS,
        Permission.DATA_VIEW,
        Permission.DATA_CREATE,
        Permission.DATA_EDIT,
        Permission.DATA_DELETE,
        Permission.DATA_EXPORT,
    },
    Role.API_READ_ONLY: {
        Permission.API_ACCESS,
        Permission.DATA_VIEW,
    },
}


@dataclass
class AuthorizationContext:
    """Context for authorization decisions."""
    user: Optional[User] = None
    admin_user: Optional[AdminUser] = None
    organization: Optional[Organization] = None
    resource_type: Optional[str] = None
    resource_id: Optional[UUID] = None
    action: Optional[str] = None
    request_context: Dict[str, Any] = None


class PermissionEvaluator:
    """Evaluate permissions based on roles and context."""
    
    def __init__(self, db: Session, event_logger: Optional[SecurityEventLogger] = None):
        self.db = db
        self.event_logger = event_logger or SecurityEventLogger()
    
    def has_permission(
        self,
        context: AuthorizationContext,
        required_permission: Permission
    ) -> bool:
        """Check if user has required permission."""
        # System admin always has permission
        if context.admin_user and context.admin_user.is_super_admin:
            return True
        
        # Get user's permissions
        user_permissions = self._get_user_permissions(context)
        
        # Check permission
        has_perm = required_permission in user_permissions
        
        # Log authorization attempt
        self._log_authorization_attempt(context, required_permission, has_perm)
        
        return has_perm
    
    def has_any_permission(
        self,
        context: AuthorizationContext,
        permissions: List[Permission]
    ) -> bool:
        """Check if user has any of the required permissions."""
        user_permissions = self._get_user_permissions(context)
        return any(perm in user_permissions for perm in permissions)
    
    def has_all_permissions(
        self,
        context: AuthorizationContext,
        permissions: List[Permission]
    ) -> bool:
        """Check if user has all required permissions."""
        user_permissions = self._get_user_permissions(context)
        return all(perm in user_permissions for perm in permissions)
    
    def can_access_resource(
        self,
        context: AuthorizationContext,
        resource_type: str,
        resource_id: UUID,
        action: str
    ) -> bool:
        """Check if user can perform action on resource."""
        context.resource_type = resource_type
        context.resource_id = resource_id
        context.action = action
        
        # Map action to permission
        permission = self._map_action_to_permission(resource_type, action)
        if not permission:
            return False
        
        # Check base permission
        if not self.has_permission(context, permission):
            return False
        
        # Additional resource-specific checks
        return self._check_resource_access(context)
    
    def _get_user_permissions(self, context: AuthorizationContext) -> Set[Permission]:
        """Get all permissions for user."""
        permissions = set()
        
        if context.user:
            # Get user's roles and map to permissions
            user_roles = self._get_user_roles(context.user)
            for role in user_roles:
                permissions.update(ROLE_PERMISSIONS.get(role, set()))
        
        elif context.admin_user:
            # Admin users get system permissions
            if context.admin_user.is_super_admin:
                permissions.update(Permission)
            else:
                permissions.add(Permission.SYSTEM_VIEW_LOGS)
        
        return permissions
    
    def _get_user_roles(self, user: User) -> List[Role]:
        """Get user's roles."""
        # TODO: Implement role retrieval from database
        # For now, use basic role assignment based on is_admin flag
        if user.is_admin:
            return [Role.ORG_ADMIN]
        else:
            return [Role.ORG_MEMBER]
    
    def _map_action_to_permission(self, resource_type: str, action: str) -> Optional[Permission]:
        """Map resource action to permission."""
        mapping = {
            "user": {
                "view": Permission.USER_VIEW,
                "create": Permission.USER_CREATE,
                "edit": Permission.USER_EDIT,
                "delete": Permission.USER_DELETE,
            },
            "data": {
                "view": Permission.DATA_VIEW,
                "create": Permission.DATA_CREATE,
                "edit": Permission.DATA_EDIT,
                "delete": Permission.DATA_DELETE,
                "export": Permission.DATA_EXPORT,
                "import": Permission.DATA_IMPORT,
            },
            "organization": {
                "view": Permission.ORG_VIEW,
                "edit": Permission.ORG_EDIT,
                "delete": Permission.ORG_DELETE,
            },
            "analytics": {
                "view": Permission.ANALYTICS_VIEW,
                "export": Permission.ANALYTICS_EXPORT,
            },
        }
        
        return mapping.get(resource_type, {}).get(action)
    
    def _check_resource_access(self, context: AuthorizationContext) -> bool:
        """Additional resource-specific access checks."""
        # Ensure user can only access resources in their organization
        if context.user and context.organization:
            if context.user.organization_id != context.organization.id:
                return False
        
        # Additional checks based on resource type
        if context.resource_type == "user":
            # Users can edit their own profile
            if context.action == "edit" and context.user:
                if str(context.user.id) == str(context.resource_id):
                    return True
        
        return True
    
    def _log_authorization_attempt(
        self,
        context: AuthorizationContext,
        permission: Permission,
        granted: bool
    ):
        """Log authorization attempt."""
        details = {
            "permission": permission.value,
            "granted": granted,
            "resource_type": context.resource_type,
            "resource_id": str(context.resource_id) if context.resource_id else None,
            "action": context.action,
        }
        
        event_type = (
            SecurityEventType.AUTHORIZATION_SUCCESS
            if granted
            else SecurityEventType.AUTHORIZATION_FAILED
        )
        
        self.event_logger.log_event(
            event_type,
            user_id=context.user.id if context.user else None,
            organization_id=context.organization.id if context.organization else None,
            details=details
        )


class PolicyEngine:
    """Advanced policy engine for complex authorization rules."""
    
    def __init__(self, db: Session):
        self.db = db
        self.evaluator = PermissionEvaluator(db)
    
    def evaluate_policy(
        self,
        context: AuthorizationContext,
        policy: Dict[str, Any]
    ) -> bool:
        """Evaluate complex authorization policy."""
        policy_type = policy.get("type", "simple")
        
        if policy_type == "simple":
            return self._evaluate_simple_policy(context, policy)
        elif policy_type == "abac":  # Attribute-based access control
            return self._evaluate_abac_policy(context, policy)
        elif policy_type == "time_based":
            return self._evaluate_time_based_policy(context, policy)
        elif policy_type == "conditional":
            return self._evaluate_conditional_policy(context, policy)
        
        return False
    
    def _evaluate_simple_policy(
        self,
        context: AuthorizationContext,
        policy: Dict[str, Any]
    ) -> bool:
        """Evaluate simple permission-based policy."""
        required_permission = policy.get("permission")
        if required_permission:
            return self.evaluator.has_permission(
                context,
                Permission(required_permission)
            )
        return False
    
    def _evaluate_abac_policy(
        self,
        context: AuthorizationContext,
        policy: Dict[str, Any]
    ) -> bool:
        """Evaluate attribute-based access control policy."""
        # Check user attributes
        user_attributes = policy.get("user_attributes", {})
        if context.user:
            for attr, value in user_attributes.items():
                if not hasattr(context.user, attr) or getattr(context.user, attr) != value:
                    return False
        
        # Check resource attributes
        resource_attributes = policy.get("resource_attributes", {})
        # TODO: Implement resource attribute checking
        
        # Check environment attributes (time, location, etc.)
        environment_attributes = policy.get("environment_attributes", {})
        # TODO: Implement environment attribute checking
        
        return True
    
    def _evaluate_time_based_policy(
        self,
        context: AuthorizationContext,
        policy: Dict[str, Any]
    ) -> bool:
        """Evaluate time-based access policy."""
        # TODO: Implement time-based restrictions
        # e.g., business hours only, temporary access windows
        return True
    
    def _evaluate_conditional_policy(
        self,
        context: AuthorizationContext,
        policy: Dict[str, Any]
    ) -> bool:
        """Evaluate conditional policy with multiple rules."""
        operator = policy.get("operator", "AND")
        conditions = policy.get("conditions", [])
        
        if operator == "AND":
            return all(
                self.evaluate_policy(context, condition)
                for condition in conditions
            )
        elif operator == "OR":
            return any(
                self.evaluate_policy(context, condition)
                for condition in conditions
            )
        elif operator == "NOT":
            return not self.evaluate_policy(context, conditions[0])
        
        return False


# Decorators for FastAPI routes

def require_permission(permission: Permission):
    """Decorator to require specific permission for endpoint."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get request and user from kwargs
            request = kwargs.get("request")
            current_user = kwargs.get("current_user")
            
            if not request or not current_user:
                raise HTTPException(
                    status_code=500,
                    detail="Authorization context not available"
                )
            
            # Get database session
            db = next(get_db())
            
            # Create authorization context
            context = AuthorizationContext(
                user=current_user,
                organization=current_user.organization
            )
            
            # Check permission
            evaluator = PermissionEvaluator(db)
            if not evaluator.has_permission(context, permission):
                raise HTTPException(
                    status_code=403,
                    detail=f"Permission denied. Required: {permission.value}"
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator


def require_any_permission(*permissions: Permission):
    """Decorator to require any of the specified permissions."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            request = kwargs.get("request")
            current_user = kwargs.get("current_user")
            
            if not request or not current_user:
                raise HTTPException(
                    status_code=500,
                    detail="Authorization context not available"
                )
            
            db = next(get_db())
            context = AuthorizationContext(
                user=current_user,
                organization=current_user.organization
            )
            
            evaluator = PermissionEvaluator(db)
            if not evaluator.has_any_permission(context, list(permissions)):
                raise HTTPException(
                    status_code=403,
                    detail=f"Permission denied. Required any of: {[p.value for p in permissions]}"
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator


def require_resource_access(resource_type: str, action: str):
    """Decorator to check resource-level access."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            request = kwargs.get("request")
            current_user = kwargs.get("current_user")
            resource_id = kwargs.get("resource_id") or kwargs.get("id")
            
            if not request or not current_user:
                raise HTTPException(
                    status_code=500,
                    detail="Authorization context not available"
                )
            
            db = next(get_db())
            context = AuthorizationContext(
                user=current_user,
                organization=current_user.organization
            )
            
            evaluator = PermissionEvaluator(db)
            if not evaluator.can_access_resource(
                context,
                resource_type,
                resource_id,
                action
            ):
                raise HTTPException(
                    status_code=403,
                    detail=f"Access denied to {resource_type}:{resource_id}"
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator


# Utility functions

def check_permission(
    user: User,
    permission: Permission,
    db: Session
) -> bool:
    """Check if user has permission."""
    context = AuthorizationContext(
        user=user,
        organization=user.organization
    )
    evaluator = PermissionEvaluator(db)
    return evaluator.has_permission(context, permission)


def get_user_permissions(user: User, db: Session) -> List[str]:
    """Get list of user's permissions."""
    context = AuthorizationContext(
        user=user,
        organization=user.organization
    )
    evaluator = PermissionEvaluator(db)
    permissions = evaluator._get_user_permissions(context)
    return [p.value for p in permissions]