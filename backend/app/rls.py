"""
Row Level Security (RLS) implementation for multi-tenant data isolation.

This module provides:
- Database-level tenant isolation
- Query filters for multi-tenant access
- Policy enforcement utilities
"""

from typing import Type, Optional, Any
from uuid import UUID
import logging

from sqlalchemy import event, and_, or_, text
from sqlalchemy.orm import Query, Session
from sqlalchemy.orm.attributes import InstrumentedAttribute
from sqlalchemy.ext.declarative import DeclarativeMeta

from .models import Base, Organization, User

logger = logging.getLogger(__name__)


class TenantContext:
    """Thread-local storage for current tenant context."""
    
    def __init__(self):
        self._organization_id: Optional[UUID] = None
        self._bypass_rls: bool = False
    
    @property
    def organization_id(self) -> Optional[UUID]:
        return self._organization_id
    
    @organization_id.setter
    def organization_id(self, value: Optional[UUID]):
        self._organization_id = value
        logger.debug(f"Tenant context set to: {value}")
    
    @property
    def bypass_rls(self) -> bool:
        return self._bypass_rls
    
    @bypass_rls.setter
    def bypass_rls(self, value: bool):
        self._bypass_rls = value
        if value:
            logger.warning("RLS bypass enabled - use with caution")
    
    def clear(self):
        """Clear the tenant context."""
        self._organization_id = None
        self._bypass_rls = False


# Global tenant context (in production, use proper thread-local or context vars)
tenant_context = TenantContext()


class TenantFilteredQuery(Query):
    """Custom Query class that automatically applies tenant filters."""
    
    def __new__(cls, entities, session=None):
        query = super().__new__(cls)
        query.__init__(entities, session)
        return query._apply_tenant_filter()
    
    def _apply_tenant_filter(self):
        """Apply tenant filter to the query."""
        # Skip if RLS is bypassed or no tenant context
        if tenant_context.bypass_rls or not tenant_context.organization_id:
            return self
        
        # Check if any entity in the query has organization_id column
        for entity in self._mapper_zero().iterate_to_root():
            if hasattr(entity.entity, 'organization_id'):
                logger.debug(f"Applying tenant filter to {entity.entity.__name__}")
                return self.filter(
                    entity.entity.organization_id == tenant_context.organization_id
                )
        
        return self


def enable_rls_for_session(session: Session, organization_id: UUID):
    """Enable RLS for a database session."""
    tenant_context.organization_id = organization_id
    
    # For PostgreSQL, we could also set session variables
    # session.execute(text("SET app.current_tenant = :org_id"), {"org_id": str(organization_id)})


def disable_rls_for_session(session: Session):
    """Disable RLS for a database session (admin operations)."""
    tenant_context.bypass_rls = True
    logger.warning("RLS disabled for session - admin mode")


def with_tenant_context(organization_id: UUID):
    """Decorator to set tenant context for a function."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            old_org_id = tenant_context.organization_id
            old_bypass = tenant_context.bypass_rls
            
            try:
                tenant_context.organization_id = organization_id
                tenant_context.bypass_rls = False
                return func(*args, **kwargs)
            finally:
                tenant_context.organization_id = old_org_id
                tenant_context.bypass_rls = old_bypass
        
        return wrapper
    return decorator


def create_rls_policies(engine):
    """
    Create PostgreSQL RLS policies for multi-tenant tables.
    
    This should be run during database initialization.
    """
    with engine.connect() as conn:
        # Enable RLS on tables
        conn.execute(text("""
            -- Enable RLS on users table
            ALTER TABLE users ENABLE ROW LEVEL SECURITY;
            
            -- Drop existing policies if any
            DROP POLICY IF EXISTS users_tenant_isolation ON users;
            
            -- Create policy for users table
            CREATE POLICY users_tenant_isolation ON users
            FOR ALL
            USING (
                organization_id::text = current_setting('app.current_tenant', true)
                OR current_setting('app.current_tenant', true) IS NULL
            );
            
            -- Create similar policies for other tenant-scoped tables
            -- Example for a hypothetical 'projects' table:
            -- ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
            -- CREATE POLICY projects_tenant_isolation ON projects
            -- FOR ALL
            -- USING (organization_id::text = current_setting('app.current_tenant', true));
        """))
        
        conn.commit()
        logger.info("RLS policies created successfully")


class TenantMixin:
    """Mixin for models that belong to a tenant."""
    
    @classmethod
    def query_with_tenant(cls, session: Session, organization_id: UUID):
        """Query with explicit tenant filter."""
        return session.query(cls).filter(cls.organization_id == organization_id)
    
    @classmethod
    def get_for_tenant(cls, session: Session, organization_id: UUID, id: Any):
        """Get a single record ensuring it belongs to the tenant."""
        return session.query(cls).filter(
            and_(
                cls.id == id,
                cls.organization_id == organization_id
            )
        ).first()
    
    def belongs_to_tenant(self, organization_id: UUID) -> bool:
        """Check if this record belongs to a specific tenant."""
        return self.organization_id == organization_id


def apply_tenant_filter(query: Query, organization_id: UUID) -> Query:
    """Manually apply tenant filter to a query."""
    # Get the primary entity being queried
    entity = query.column_descriptions[0]['entity']
    
    # Check if entity has organization_id
    if hasattr(entity, 'organization_id'):
        return query.filter(entity.organization_id == organization_id)
    
    return query


def validate_tenant_access(record: Any, organization_id: UUID) -> bool:
    """
    Validate that a record belongs to the specified tenant.
    
    Args:
        record: The database record to check
        organization_id: The organization ID to validate against
        
    Returns:
        bool: True if access is allowed, False otherwise
    """
    if not hasattr(record, 'organization_id'):
        # Record doesn't have tenant isolation
        return True
    
    return record.organization_id == organization_id


def setup_tenant_listeners():
    """Set up SQLAlchemy event listeners for tenant isolation."""
    
    @event.listens_for(Session, "after_bulk_insert")
    def receive_after_bulk_insert(mapper, connection, **kwargs):
        """Ensure bulk inserts respect tenant context."""
        if tenant_context.organization_id and not tenant_context.bypass_rls:
            logger.warning("Bulk insert performed with active tenant context")
    
    @event.listens_for(Session, "after_bulk_delete")
    def receive_after_bulk_delete(mapper, connection, **kwargs):
        """Log bulk deletes for audit."""
        logger.warning(f"Bulk delete performed on {mapper.class_.__name__}")


class TenantScopedSession:
    """Context manager for tenant-scoped database operations."""
    
    def __init__(self, session: Session, organization_id: UUID):
        self.session = session
        self.organization_id = organization_id
        self.old_org_id = None
        self.old_bypass = None
    
    def __enter__(self):
        self.old_org_id = tenant_context.organization_id
        self.old_bypass = tenant_context.bypass_rls
        
        tenant_context.organization_id = self.organization_id
        tenant_context.bypass_rls = False
        
        # Set PostgreSQL session variable
        self.session.execute(
            text("SET LOCAL app.current_tenant = :org_id"),
            {"org_id": str(self.organization_id)}
        )
        
        return self.session
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        # Reset context
        tenant_context.organization_id = self.old_org_id
        tenant_context.bypass_rls = self.old_bypass
        
        # Reset PostgreSQL session variable
        self.session.execute(text("RESET app.current_tenant"))


def check_cross_tenant_reference(
    session: Session,
    source_model: Type[Base],
    source_id: Any,
    target_model: Type[Base],
    target_id: Any
) -> bool:
    """
    Check if a cross-reference between two records is allowed.
    
    This prevents creating references between records of different tenants.
    """
    # Get source record
    source = session.query(source_model).filter(
        source_model.id == source_id
    ).first()
    
    if not source:
        return False
    
    # Get target record
    target = session.query(target_model).filter(
        target_model.id == target_id
    ).first()
    
    if not target:
        return False
    
    # Check if both have organization_id
    if hasattr(source, 'organization_id') and hasattr(target, 'organization_id'):
        return source.organization_id == target.organization_id
    
    # If one doesn't have organization_id, allow (e.g., reference to global data)
    return True