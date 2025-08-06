"""
Row Level Security (RLS) Context Management for Multi-Tenant Database Connections.

This module provides comprehensive RLS context management for secure multi-tenant
database operations with defense-in-depth security.

Features:
- Automatic tenant context setting on database connections
- Admin vs organization user connection handling
- Connection pooling with RLS context isolation
- Security validation and monitoring
- Performance optimization for RLS queries
"""

import logging
import uuid
from contextlib import contextmanager
from typing import Optional, Dict, Any, Union
from functools import wraps
from datetime import datetime

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.engine import Engine
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import SQLAlchemyError

from ..config import get_config

logger = logging.getLogger(__name__)


class RLSContextManager:
    """
    Manages Row Level Security context for database connections.
    
    Provides secure context switching between tenant and admin modes with
    comprehensive audit logging and validation.
    """
    
    def __init__(self, engine: Engine):
        self.engine = engine
        self._session_factory = sessionmaker(bind=engine)
        self._context_cache: Dict[str, Dict[str, Any]] = {}
        
    def create_session(self, 
                      organization_id: Optional[uuid.UUID] = None,
                      admin_user_id: Optional[uuid.UUID] = None,
                      is_system_admin: bool = False,
                      validate_context: bool = True) -> Session:
        """
        Create a new database session with RLS context.
        
        Args:
            organization_id: Tenant organization ID for RLS context
            admin_user_id: Admin user ID for system-level operations  
            is_system_admin: Whether session has system admin privileges
            validate_context: Whether to validate RLS context after setting
            
        Returns:
            SQLAlchemy session with RLS context configured
            
        Raises:
            ValueError: If context parameters are invalid
            SQLAlchemyError: If database connection or context setting fails
        """
        try:
            session = self._session_factory()
            
            # Set RLS context for the session
            self._set_session_context(
                session=session,
                organization_id=organization_id,
                admin_user_id=admin_user_id,
                is_system_admin=is_system_admin
            )
            
            # Validate context if requested
            if validate_context:
                self._validate_session_context(session, organization_id, is_system_admin)
            
            # Log context creation for audit
            self._log_context_creation(session, organization_id, admin_user_id, is_system_admin)
            
            return session
            
        except Exception as e:
            logger.error(f"Failed to create RLS session: {e}")
            if 'session' in locals():
                session.close()
            raise
    
    def _set_session_context(self,
                           session: Session,
                           organization_id: Optional[uuid.UUID],
                           admin_user_id: Optional[uuid.UUID],
                           is_system_admin: bool) -> None:
        """Set RLS context variables for the session."""
        try:
            # Use the auth.set_tenant_context function from migration
            session.execute(
                text("SELECT auth.set_tenant_context(:org_id, :admin_id, :is_admin)"),
                {
                    'org_id': organization_id,
                    'admin_id': admin_user_id,
                    'is_admin': is_system_admin
                }
            )
            session.commit()
            
        except SQLAlchemyError as e:
            logger.error(f"Failed to set RLS context: {e}")
            session.rollback()
            raise
    
    def _validate_session_context(self,
                                session: Session,
                                expected_org_id: Optional[uuid.UUID],
                                expected_admin: bool) -> None:
        """Validate that RLS context was set correctly."""
        try:
            # Check current context
            result = session.execute(text("""
                SELECT 
                    auth.current_organization_id() as org_id,
                    auth.is_system_admin() as is_admin
            """)).fetchone()
            
            if result:
                actual_org_id = result.org_id
                actual_admin = result.is_admin
                
                # Validate organization context
                if expected_org_id and actual_org_id != expected_org_id:
                    raise ValueError(
                        f"RLS context mismatch: expected org {expected_org_id}, "
                        f"got {actual_org_id}"
                    )
                
                # Validate admin context
                if actual_admin != expected_admin:
                    raise ValueError(
                        f"RLS admin context mismatch: expected {expected_admin}, "
                        f"got {actual_admin}"
                    )
                    
        except SQLAlchemyError as e:
            logger.error(f"Failed to validate RLS context: {e}")
            raise
    
    def _log_context_creation(self,
                            session: Session,
                            organization_id: Optional[uuid.UUID],
                            admin_user_id: Optional[uuid.UUID],
                            is_system_admin: bool) -> None:
        """Log RLS context creation for audit purposes."""
        try:
            session.execute(
                text("""
                    INSERT INTO auth.audit_log (
                        event_type, details, created_at
                    ) VALUES (
                        'rls_context_created',
                        :details,
                        now()
                    )
                """),
                {
                    'details': {
                        'organization_id': str(organization_id) if organization_id else None,
                        'admin_user_id': str(admin_user_id) if admin_user_id else None,
                        'is_system_admin': is_system_admin,
                        'session_id': str(uuid.uuid4()),
                        'created_at': datetime.utcnow().isoformat()
                    }
                }
            )
            session.commit()
            
        except SQLAlchemyError as e:
            logger.warning(f"Failed to log RLS context creation: {e}")
            # Don't raise - audit logging failure shouldn't break session creation
    
    @contextmanager
    def tenant_session(self, organization_id: uuid.UUID):
        """
        Context manager for tenant-scoped database session.
        
        Args:
            organization_id: Tenant organization ID
            
        Yields:
            SQLAlchemy session with tenant RLS context
        """
        session = None
        try:
            session = self.create_session(organization_id=organization_id)
            yield session
        finally:
            if session:
                session.close()
    
    @contextmanager
    def admin_session(self, admin_user_id: uuid.UUID):
        """
        Context manager for system admin database session.
        
        Args:
            admin_user_id: System admin user ID
            
        Yields:
            SQLAlchemy session with admin RLS context
        """
        session = None
        try:
            session = self.create_session(
                admin_user_id=admin_user_id,
                is_system_admin=True
            )
            yield session
        finally:
            if session:
                session.close()
    
    def test_rls_isolation(self, org1_id: uuid.UUID, org2_id: uuid.UUID) -> Dict[str, Any]:
        """
        Test RLS tenant isolation between two organizations.
        
        Args:
            org1_id: First organization ID for testing
            org2_id: Second organization ID for testing
            
        Returns:
            Dict containing test results and validation status
        """
        results = {
            'timestamp': datetime.utcnow().isoformat(),
            'test_passed': False,
            'details': {}
        }
        
        try:
            # Test organization isolation
            with self.tenant_session(org1_id) as session:
                result = session.execute(
                    text("SELECT auth.test_tenant_isolation(:org1, :org2)"),
                    {'org1': org1_id, 'org2': org2_id}
                ).fetchall()
                
                results['details']['isolation_test'] = [
                    {
                        'test_name': row[0],
                        'expected': row[1],
                        'actual': row[2],
                        'status': row[3]
                    }
                    for row in result
                ]
            
            # Test admin access
            with self.admin_session(uuid.uuid4()) as session:
                org_count = session.execute(text("SELECT COUNT(*) FROM organizations")).scalar()
                user_count = session.execute(text("SELECT COUNT(*) FROM users")).scalar()
                
                results['details']['admin_access'] = {
                    'organizations_visible': org_count,
                    'users_visible': user_count,
                    'has_full_access': org_count > 0 and user_count >= 0
                }
            
            # Determine overall test status
            isolation_passed = all(
                test['status'] == 'PASS' 
                for test in results['details']['isolation_test']
            )
            admin_passed = results['details']['admin_access']['has_full_access']
            
            results['test_passed'] = isolation_passed and admin_passed
            
        except Exception as e:
            logger.error(f"RLS isolation test failed: {e}")
            results['error'] = str(e)
        
        return results
    
    def validate_rls_status(self) -> Dict[str, Any]:
        """
        Validate that RLS is properly configured and active.
        
        Returns:
            Dict containing RLS status and configuration details
        """
        status = {
            'timestamp': datetime.utcnow().isoformat(),
            'rls_configured': False,
            'tables': {}
        }
        
        try:
            with self.admin_session(uuid.uuid4()) as session:
                result = session.execute(text("SELECT * FROM auth.validate_rls_status()")).fetchall()
                
                for row in result:
                    table_name = row[0]
                    rls_enabled = row[1]
                    policy_count = row[2]
                    table_status = row[3]
                    
                    status['tables'][table_name] = {
                        'rls_enabled': rls_enabled,
                        'policy_count': policy_count,
                        'status': table_status,
                        'configured_correctly': table_status == 'OK'
                    }
                
                status['rls_configured'] = all(
                    table['configured_correctly'] 
                    for table in status['tables'].values()
                )
        
        except Exception as e:
            logger.error(f"RLS status validation failed: {e}")
            status['error'] = str(e)
        
        return status


class DatabaseConnectionManager:
    """
    Enhanced database connection manager with RLS support.
    
    Provides connection pooling, context management, and monitoring
    for multi-tenant database operations with Row Level Security.
    """
    
    def __init__(self, database_url: str, **engine_kwargs):
        """
        Initialize database connection manager.
        
        Args:
            database_url: Database connection URL
            **engine_kwargs: Additional SQLAlchemy engine parameters
        """
        self.database_url = database_url
        
        # Configure connection pool for RLS context isolation
        pool_kwargs = {
            'poolclass': QueuePool,
            'pool_size': engine_kwargs.pop('pool_size', 20),
            'max_overflow': engine_kwargs.pop('max_overflow', 30),
            'pool_timeout': engine_kwargs.pop('pool_timeout', 30),
            'pool_recycle': engine_kwargs.pop('pool_recycle', 3600),
            'pool_pre_ping': engine_kwargs.pop('pool_pre_ping', True),
        }
        
        # Create engine with connection pooling
        self.engine = create_engine(
            database_url,
            **pool_kwargs,
            **engine_kwargs
        )
        
        # Initialize RLS context manager
        self.rls = RLSContextManager(self.engine)
        
        # Connection monitoring
        self._connection_stats = {
            'total_connections': 0,
            'active_connections': 0,
            'failed_connections': 0,
            'context_switches': 0
        }
    
    def get_tenant_session(self, organization_id: uuid.UUID) -> Session:
        """
        Get database session with tenant RLS context.
        
        Args:
            organization_id: Tenant organization ID
            
        Returns:
            SQLAlchemy session configured for tenant access
        """
        self._connection_stats['total_connections'] += 1
        self._connection_stats['context_switches'] += 1
        
        try:
            return self.rls.create_session(organization_id=organization_id)
        except Exception:
            self._connection_stats['failed_connections'] += 1
            raise
    
    def get_admin_session(self, admin_user_id: uuid.UUID) -> Session:
        """
        Get database session with admin RLS context.
        
        Args:
            admin_user_id: System admin user ID
            
        Returns:
            SQLAlchemy session configured for admin access
        """
        self._connection_stats['total_connections'] += 1
        self._connection_stats['context_switches'] += 1
        
        try:
            return self.rls.create_session(
                admin_user_id=admin_user_id,
                is_system_admin=True
            )
        except Exception:
            self._connection_stats['failed_connections'] += 1
            raise
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """Get connection pool and RLS statistics."""
        pool = self.engine.pool
        
        return {
            'pool_stats': {
                'size': pool.size(),
                'checked_in': pool.checkedin(),
                'checked_out': pool.checkedout(),
                'overflow': pool.overflow(),
                'invalid': pool.invalid()
            },
            'rls_stats': self._connection_stats.copy(),
            'timestamp': datetime.utcnow().isoformat()
        }
    
    def health_check(self) -> Dict[str, Any]:
        """
        Perform comprehensive database and RLS health check.
        
        Returns:
            Dict containing health status and diagnostic information
        """
        health = {
            'timestamp': datetime.utcnow().isoformat(),
            'database_connected': False,
            'rls_configured': False,
            'connection_pool_healthy': False,
            'overall_status': 'unhealthy'
        }
        
        try:
            # Test basic database connectivity
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                health['database_connected'] = True
            
            # Test RLS configuration
            rls_status = self.rls.validate_rls_status()
            health['rls_configured'] = rls_status['rls_configured']
            health['rls_details'] = rls_status
            
            # Check connection pool health
            stats = self.get_connection_stats()
            pool_stats = stats['pool_stats']
            pool_healthy = (
                pool_stats['checked_out'] < pool_stats['size'] * 0.9 and
                pool_stats['invalid'] == 0
            )
            health['connection_pool_healthy'] = pool_healthy
            health['connection_stats'] = stats
            
            # Determine overall health
            health['overall_status'] = (
                'healthy' if all([
                    health['database_connected'],
                    health['rls_configured'],
                    health['connection_pool_healthy']
                ]) else 'unhealthy'
            )
            
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            health['error'] = str(e)
        
        return health


def with_tenant_context(organization_id_key: str = 'organization_id'):
    """
    Decorator to automatically inject tenant RLS context into database operations.
    
    Args:
        organization_id_key: Key name for organization ID in function arguments
        
    Returns:
        Decorator function
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Extract organization ID from arguments
            org_id = kwargs.get(organization_id_key)
            if not org_id:
                raise ValueError(f"Missing {organization_id_key} for tenant context")
            
            # Get database manager from application context or kwargs
            db_manager = kwargs.get('db_manager')
            if not db_manager:
                raise ValueError("Database manager not available in context")
            
            # Execute function with tenant session
            with db_manager.rls.tenant_session(org_id) as session:
                kwargs['session'] = session
                return func(*args, **kwargs)
        
        return wrapper
    return decorator


def with_admin_context(admin_user_id_key: str = 'admin_user_id'):
    """
    Decorator to automatically inject admin RLS context into database operations.
    
    Args:
        admin_user_id_key: Key name for admin user ID in function arguments
        
    Returns:
        Decorator function
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Extract admin user ID from arguments
            admin_id = kwargs.get(admin_user_id_key)
            if not admin_id:
                raise ValueError(f"Missing {admin_user_id_key} for admin context")
            
            # Get database manager from application context or kwargs
            db_manager = kwargs.get('db_manager')
            if not db_manager:
                raise ValueError("Database manager not available in context")
            
            # Execute function with admin session
            with db_manager.rls.admin_session(admin_id) as session:
                kwargs['session'] = session
                return func(*args, **kwargs)
        
        return wrapper
    return decorator


# Global database manager instance
_db_manager: Optional[DatabaseConnectionManager] = None


def init_database_manager(database_url: str, **kwargs) -> DatabaseConnectionManager:
    """
    Initialize global database manager with RLS support.
    
    Args:
        database_url: Database connection URL
        **kwargs: Additional engine configuration
        
    Returns:
        DatabaseConnectionManager instance
    """
    global _db_manager
    _db_manager = DatabaseConnectionManager(database_url, **kwargs)
    return _db_manager


def get_database_manager() -> DatabaseConnectionManager:
    """
    Get global database manager instance.
    
    Returns:
        DatabaseConnectionManager instance
        
    Raises:
        RuntimeError: If database manager not initialized
    """
    if _db_manager is None:
        raise RuntimeError("Database manager not initialized. Call init_database_manager() first.")
    return _db_manager