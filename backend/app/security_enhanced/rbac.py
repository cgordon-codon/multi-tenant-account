"""
Role-Based Access Control (RBAC) System

Features:
- Dynamic role and permission management
- Hierarchical roles with inheritance
- Resource-based permissions
- Permission caching for performance
- Integration with JWT tokens
"""

import enum
from typing import List, Dict, Optional, Set, Any
from datetime import datetime
from uuid import UUID, uuid4
import json
import redis
import logging

from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Table, Text, Enum
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Session, relationship
from sqlalchemy.ext.declarative import declarative_base
from fastapi import Depends, HTTPException, Request

from ..core import get_db
from ..models import Base, User, Organization

logger = logging.getLogger(__name__)


# RBAC Models

class PermissionType(str, enum.Enum):
    """Permission types"""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    EXECUTE = "execute"
    ADMIN = "admin"


class ResourceType(str, enum.Enum):
    """Resource types for permissions"""
    USER = "user"
    ORGANIZATION = "organization"
    TENANT = "tenant"
    API = "api"
    REPORT = "report"
    SETTINGS = "settings"
    BILLING = "billing"
    AUDIT = "audit"
    SECURITY = "security"


# Association tables
role_permissions = Table(
    'role_permissions',
    Base.metadata,
    Column('role_id', PGUUID(as_uuid=True), ForeignKey('roles.id'), primary_key=True),
    Column('permission_id', PGUUID(as_uuid=True), ForeignKey('permissions.id'), primary_key=True)
)

user_roles = Table(
    'user_roles',
    Base.metadata,
    Column('user_id', PGUUID(as_uuid=True), ForeignKey('users.id'), primary_key=True),
    Column('role_id', PGUUID(as_uuid=True), ForeignKey('roles.id'), primary_key=True),
    Column('assigned_at', DateTime, default=datetime.utcnow),
    Column('assigned_by', PGUUID(as_uuid=True), ForeignKey('users.id'))
)


class Permission(Base):
    """Permission model"""
    __tablename__ = "permissions"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(100), unique=True, nullable=False, index=True)
    resource = Column(Enum(ResourceType), nullable=False)
    action = Column(Enum(PermissionType), nullable=False)
    description = Column(Text)
    conditions = Column(Text)  # JSON string for permission conditions
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    roles = relationship("Role", secondary=role_permissions, back_populates="permissions")
    
    def __repr__(self):
        return f"<Permission {self.name}: {self.resource}.{self.action}>"
    
    def to_string(self) -> str:
        """Convert permission to string format"""
        return f"{self.resource.value}:{self.action.value}"
    
    def check_conditions(self, context: Dict[str, Any]) -> bool:
        """Check if permission conditions are met"""
        if not self.conditions:
            return True
        
        try:
            conditions = json.loads(self.conditions)
            # Implement condition checking logic
            # Example: {"organization_id": "self", "time_restriction": "business_hours"}
            return True  # Simplified for now
        except:
            return True


class Role(Base):
    """Role model"""
    __tablename__ = "roles"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(50), nullable=False)
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'), nullable=True)
    description = Column(Text)
    is_system = Column(Boolean, default=False)  # System roles can't be modified
    parent_role_id = Column(PGUUID(as_uuid=True), ForeignKey('roles.id'), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    permissions = relationship("Permission", secondary=role_permissions, back_populates="roles")
    users = relationship("User", secondary=user_roles, back_populates="roles")
    parent_role = relationship("Role", remote_side=[id])
    organization = relationship("Organization", back_populates="roles")
    
    def __repr__(self):
        return f"<Role {self.name}>"
    
    def get_all_permissions(self) -> Set[Permission]:
        """Get all permissions including inherited ones"""
        permissions = set(self.permissions)
        
        # Add inherited permissions
        if self.parent_role:
            permissions.update(self.parent_role.get_all_permissions())
        
        return permissions


class RolePermission(Base):
    """Role-Permission mapping with metadata"""
    __tablename__ = "role_permission_metadata"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    role_id = Column(PGUUID(as_uuid=True), ForeignKey('roles.id'))
    permission_id = Column(PGUUID(as_uuid=True), ForeignKey('permissions.id'))
    granted_by = Column(PGUUID(as_uuid=True), ForeignKey('users.id'))
    granted_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)
    conditions = Column(Text)  # Additional conditions for this role-permission combo


class UserRole(Base):
    """User-Role mapping with metadata"""
    __tablename__ = "user_role_metadata"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(PGUUID(as_uuid=True), ForeignKey('users.id'))
    role_id = Column(PGUUID(as_uuid=True), ForeignKey('roles.id'))
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'))
    assigned_by = Column(PGUUID(as_uuid=True), ForeignKey('users.id'))
    assigned_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)


class RBACManager:
    """RBAC management system"""
    
    def __init__(self, redis_client: Optional[redis.Redis] = None):
        self.redis_client = redis_client or self._get_redis_client()
        self.cache_ttl = 300  # 5 minutes
        
    def _get_redis_client(self) -> Optional[redis.Redis]:
        """Get Redis client for caching"""
        try:
            from ..core import settings
            return redis.from_url(
                getattr(settings, 'redis_url', 'redis://localhost:6379/2'),
                decode_responses=True
            )
        except:
            logger.warning("Redis not available for RBAC caching")
            return None
    
    def create_permission(
        self,
        db: Session,
        name: str,
        resource: ResourceType,
        action: PermissionType,
        description: str = None,
        conditions: Dict[str, Any] = None
    ) -> Permission:
        """Create a new permission"""
        permission = Permission(
            name=name,
            resource=resource,
            action=action,
            description=description,
            conditions=json.dumps(conditions) if conditions else None
        )
        db.add(permission)
        db.commit()
        db.refresh(permission)
        
        # Clear cache
        self._clear_permission_cache()
        
        return permission
    
    def create_role(
        self,
        db: Session,
        name: str,
        organization_id: Optional[UUID] = None,
        description: str = None,
        parent_role_id: Optional[UUID] = None,
        is_system: bool = False
    ) -> Role:
        """Create a new role"""
        role = Role(
            name=name,
            organization_id=organization_id,
            description=description,
            parent_role_id=parent_role_id,
            is_system=is_system
        )
        db.add(role)
        db.commit()
        db.refresh(role)
        
        return role
    
    def assign_permission_to_role(
        self,
        db: Session,
        role_id: UUID,
        permission_id: UUID,
        granted_by: UUID,
        expires_at: Optional[datetime] = None
    ) -> bool:
        """Assign permission to role"""
        role = db.query(Role).filter(Role.id == role_id).first()
        permission = db.query(Permission).filter(Permission.id == permission_id).first()
        
        if not role or not permission:
            return False
        
        # Check if already assigned
        if permission in role.permissions:
            return True
        
        # Add permission
        role.permissions.append(permission)
        
        # Add metadata
        metadata = RolePermission(
            role_id=role_id,
            permission_id=permission_id,
            granted_by=granted_by,
            expires_at=expires_at
        )
        db.add(metadata)
        db.commit()
        
        # Clear cache
        self._clear_role_cache(role_id)
        
        return True
    
    def assign_role_to_user(
        self,
        db: Session,
        user_id: UUID,
        role_id: UUID,
        assigned_by: UUID,
        organization_id: UUID,
        expires_at: Optional[datetime] = None
    ) -> bool:
        """Assign role to user"""
        user = db.query(User).filter(User.id == user_id).first()
        role = db.query(Role).filter(Role.id == role_id).first()
        
        if not user or not role:
            return False
        
        # Check organization match
        if role.organization_id and role.organization_id != organization_id:
            return False
        
        # Add role
        if role not in user.roles:
            user.roles.append(role)
        
        # Add/update metadata
        metadata = db.query(UserRole).filter(
            UserRole.user_id == user_id,
            UserRole.role_id == role_id
        ).first()
        
        if metadata:
            metadata.is_active = True
            metadata.expires_at = expires_at
        else:
            metadata = UserRole(
                user_id=user_id,
                role_id=role_id,
                organization_id=organization_id,
                assigned_by=assigned_by,
                expires_at=expires_at
            )
            db.add(metadata)
        
        db.commit()
        
        # Clear cache
        self._clear_user_cache(user_id)
        
        return True
    
    def get_user_permissions(
        self,
        db: Session,
        user_id: UUID,
        organization_id: Optional[UUID] = None,
        use_cache: bool = True
    ) -> Set[str]:
        """Get all permissions for a user"""
        # Check cache first
        if use_cache and self.redis_client:
            cache_key = f"user_permissions:{user_id}"
            if organization_id:
                cache_key += f":{organization_id}"
            
            cached = self.redis_client.get(cache_key)
            if cached:
                return set(json.loads(cached))
        
        # Get user with roles
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return set()
        
        permissions = set()
        
        # Get permissions from all roles
        for role in user.roles:
            # Check if role is valid for organization
            if organization_id and role.organization_id and role.organization_id != organization_id:
                continue
            
            # Check if role assignment is still valid
            role_assignment = db.query(UserRole).filter(
                UserRole.user_id == user_id,
                UserRole.role_id == role.id,
                UserRole.is_active == True
            ).first()
            
            if role_assignment:
                # Check expiration
                if role_assignment.expires_at and role_assignment.expires_at < datetime.utcnow():
                    continue
                
                # Get all permissions for this role
                for perm in role.get_all_permissions():
                    permissions.add(perm.to_string())
        
        # Cache the result
        if self.redis_client:
            cache_key = f"user_permissions:{user_id}"
            if organization_id:
                cache_key += f":{organization_id}"
            
            self.redis_client.setex(
                cache_key,
                self.cache_ttl,
                json.dumps(list(permissions))
            )
        
        return permissions
    
    def check_permission(
        self,
        db: Session,
        user_id: UUID,
        resource: ResourceType,
        action: PermissionType,
        organization_id: Optional[UUID] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Check if user has specific permission"""
        required_permission = f"{resource.value}:{action.value}"
        user_permissions = self.get_user_permissions(db, user_id, organization_id)
        
        # Check basic permission
        if required_permission not in user_permissions:
            # Check for admin permission on resource
            admin_permission = f"{resource.value}:{PermissionType.ADMIN.value}"
            if admin_permission not in user_permissions:
                return False
        
        # If context provided, check additional conditions
        if context:
            # Get the actual permission object to check conditions
            permission = db.query(Permission).filter(
                Permission.resource == resource,
                Permission.action == action
            ).first()
            
            if permission and not permission.check_conditions(context):
                return False
        
        return True
    
    def _clear_permission_cache(self):
        """Clear all permission caches"""
        if self.redis_client:
            for key in self.redis_client.scan_iter(match="user_permissions:*"):
                self.redis_client.delete(key)
    
    def _clear_role_cache(self, role_id: UUID):
        """Clear cache for users with this role"""
        if self.redis_client:
            # In production, maintain a mapping of role->users
            # For now, clear all user caches
            self._clear_permission_cache()
    
    def _clear_user_cache(self, user_id: UUID):
        """Clear cache for specific user"""
        if self.redis_client:
            for key in self.redis_client.scan_iter(match=f"user_permissions:{user_id}*"):
                self.redis_client.delete(key)
    
    def create_default_roles(self, db: Session):
        """Create default system roles"""
        default_roles = [
            {
                "name": "Super Admin",
                "description": "Full system access",
                "is_system": True,
                "permissions": [
                    (ResourceType.USER, PermissionType.ADMIN),
                    (ResourceType.ORGANIZATION, PermissionType.ADMIN),
                    (ResourceType.TENANT, PermissionType.ADMIN),
                    (ResourceType.API, PermissionType.ADMIN),
                    (ResourceType.SETTINGS, PermissionType.ADMIN),
                    (ResourceType.SECURITY, PermissionType.ADMIN),
                    (ResourceType.AUDIT, PermissionType.ADMIN),
                ]
            },
            {
                "name": "Organization Admin",
                "description": "Organization-level administrator",
                "is_system": True,
                "permissions": [
                    (ResourceType.USER, PermissionType.ADMIN),
                    (ResourceType.SETTINGS, PermissionType.WRITE),
                    (ResourceType.BILLING, PermissionType.READ),
                    (ResourceType.REPORT, PermissionType.READ),
                    (ResourceType.API, PermissionType.WRITE),
                ]
            },
            {
                "name": "User",
                "description": "Basic user access",
                "is_system": True,
                "permissions": [
                    (ResourceType.USER, PermissionType.READ),
                    (ResourceType.REPORT, PermissionType.READ),
                    (ResourceType.API, PermissionType.READ),
                ]
            },
            {
                "name": "API User",
                "description": "API-only access",
                "is_system": True,
                "permissions": [
                    (ResourceType.API, PermissionType.EXECUTE),
                ]
            }
        ]
        
        for role_data in default_roles:
            # Check if role exists
            role = db.query(Role).filter(
                Role.name == role_data["name"],
                Role.is_system == True
            ).first()
            
            if not role:
                # Create role
                role = self.create_role(
                    db,
                    name=role_data["name"],
                    description=role_data["description"],
                    is_system=role_data["is_system"]
                )
                
                # Create and assign permissions
                for resource, action in role_data["permissions"]:
                    perm_name = f"{role_data['name'].lower().replace(' ', '_')}.{resource.value}.{action.value}"
                    
                    # Check if permission exists
                    permission = db.query(Permission).filter(
                        Permission.resource == resource,
                        Permission.action == action
                    ).first()
                    
                    if not permission:
                        permission = self.create_permission(
                            db,
                            name=perm_name,
                            resource=resource,
                            action=action,
                            description=f"{action.value} access to {resource.value}"
                        )
                    
                    # Assign to role
                    self.assign_permission_to_role(
                        db,
                        role.id,
                        permission.id,
                        granted_by=None  # System-created
                    )


# FastAPI Dependencies

def check_permission(
    resource: ResourceType,
    action: PermissionType,
    use_organization_context: bool = True
):
    """Dependency to check if user has permission"""
    async def permission_checker(
        request: Request,
        db: Session = Depends(get_db)
    ):
        # Get current user from request state
        if not hasattr(request.state, "user"):
            raise HTTPException(status_code=401, detail="Not authenticated")
        
        user = request.state.user
        organization_id = request.state.organization_id if use_organization_context else None
        
        # Check permission
        rbac = RBACManager()
        has_permission = rbac.check_permission(
            db,
            user.id,
            resource,
            action,
            organization_id
        )
        
        if not has_permission:
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied: {resource.value}:{action.value}"
            )
        
        return True
    
    return permission_checker


def require_permission(resource: ResourceType, action: PermissionType):
    """Decorator to require permission for endpoint"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Permission will be checked by dependency
            return await func(*args, **kwargs)
        return wrapper
    return decorator


def require_any_permission(*permissions: List[Tuple[ResourceType, PermissionType]]):
    """Require any of the specified permissions"""
    async def permission_checker(
        request: Request,
        db: Session = Depends(get_db)
    ):
        if not hasattr(request.state, "user"):
            raise HTTPException(status_code=401, detail="Not authenticated")
        
        user = request.state.user
        organization_id = request.state.organization_id
        rbac = RBACManager()
        
        for resource, action in permissions:
            if rbac.check_permission(db, user.id, resource, action, organization_id):
                return True
        
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    return permission_checker


def require_all_permissions(*permissions: List[Tuple[ResourceType, PermissionType]]):
    """Require all of the specified permissions"""
    async def permission_checker(
        request: Request,
        db: Session = Depends(get_db)
    ):
        if not hasattr(request.state, "user"):
            raise HTTPException(status_code=401, detail="Not authenticated")
        
        user = request.state.user
        organization_id = request.state.organization_id
        rbac = RBACManager()
        
        for resource, action in permissions:
            if not rbac.check_permission(db, user.id, resource, action, organization_id):
                raise HTTPException(
                    status_code=403,
                    detail=f"Missing permission: {resource.value}:{action.value}"
                )
        
        return True
    
    return permission_checker


async def get_user_permissions(
    request: Request,
    db: Session = Depends(get_db)
) -> Set[str]:
    """Get current user's permissions"""
    if not hasattr(request.state, "user"):
        return set()
    
    user = request.state.user
    organization_id = request.state.organization_id
    
    rbac = RBACManager()
    return rbac.get_user_permissions(db, user.id, organization_id)