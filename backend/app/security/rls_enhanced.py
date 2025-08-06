"""
Enhanced Row-Level Security (RLS) policies and management.

This module provides:
- Advanced RLS policy definitions
- Dynamic policy generation
- RLS monitoring and validation
- Policy versioning and migration
"""

from typing import Dict, List, Optional, Any
from uuid import UUID
from datetime import datetime
import logging

from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from ..core import get_db, settings

logger = logging.getLogger(__name__)


class RLSPolicy:
    """Base class for RLS policy definitions."""
    
    def __init__(self, table_name: str, policy_name: str):
        self.table_name = table_name
        self.policy_name = policy_name
        self.created_at = datetime.utcnow()
    
    def get_create_sql(self) -> str:
        """Get SQL to create the policy."""
        raise NotImplementedError
    
    def get_drop_sql(self) -> str:
        """Get SQL to drop the policy."""
        return f"DROP POLICY IF EXISTS {self.policy_name} ON {self.table_name};"


class TenantIsolationPolicy(RLSPolicy):
    """Standard tenant isolation policy."""
    
    def __init__(
        self,
        table_name: str,
        tenant_column: str = "organization_id",
        policy_suffix: str = ""
    ):
        policy_name = f"tenant_isolation_{table_name}{policy_suffix}"
        super().__init__(table_name, policy_name)
        self.tenant_column = tenant_column
    
    def get_create_sql(self) -> str:
        """Create tenant isolation policy."""
        return f"""
        CREATE POLICY {self.policy_name} ON {self.table_name}
        FOR ALL
        USING ({self.tenant_column} = current_setting('app.current_tenant_id')::uuid)
        WITH CHECK ({self.tenant_column} = current_setting('app.current_tenant_id')::uuid);
        """


class UserAccessPolicy(RLSPolicy):
    """User-specific access policy."""
    
    def __init__(self, table_name: str, user_column: str = "user_id"):
        policy_name = f"user_access_{table_name}"
        super().__init__(table_name, policy_name)
        self.user_column = user_column
    
    def get_create_sql(self) -> str:
        """Create user access policy."""
        return f"""
        CREATE POLICY {self.policy_name} ON {self.table_name}
        FOR ALL
        USING (
            {self.user_column} = current_setting('app.current_user_id')::uuid
            OR EXISTS (
                SELECT 1 FROM users
                WHERE id = current_setting('app.current_user_id')::uuid
                AND is_admin = true
                AND organization_id = {self.table_name}.organization_id
            )
        );
        """


class TimeBasedPolicy(RLSPolicy):
    """Time-based access policy."""
    
    def __init__(
        self,
        table_name: str,
        start_column: str,
        end_column: str,
        policy_suffix: str = ""
    ):
        policy_name = f"time_based_{table_name}{policy_suffix}"
        super().__init__(table_name, policy_name)
        self.start_column = start_column
        self.end_column = end_column
    
    def get_create_sql(self) -> str:
        """Create time-based policy."""
        return f"""
        CREATE POLICY {self.policy_name} ON {self.table_name}
        FOR SELECT
        USING (
            CURRENT_TIMESTAMP BETWEEN {self.start_column} AND {self.end_column}
            AND organization_id = current_setting('app.current_tenant_id')::uuid
        );
        """


class DataClassificationPolicy(RLSPolicy):
    """Policy based on data classification levels."""
    
    def __init__(
        self,
        table_name: str,
        classification_column: str = "data_classification"
    ):
        policy_name = f"data_classification_{table_name}"
        super().__init__(table_name, policy_name)
        self.classification_column = classification_column
    
    def get_create_sql(self) -> str:
        """Create data classification policy."""
        return f"""
        CREATE POLICY {self.policy_name} ON {self.table_name}
        FOR ALL
        USING (
            CASE 
                WHEN {self.classification_column} = 'public' THEN true
                WHEN {self.classification_column} = 'internal' THEN 
                    EXISTS (
                        SELECT 1 FROM users
                        WHERE id = current_setting('app.current_user_id')::uuid
                        AND organization_id = {self.table_name}.organization_id
                    )
                WHEN {self.classification_column} = 'confidential' THEN
                    EXISTS (
                        SELECT 1 FROM users
                        WHERE id = current_setting('app.current_user_id')::uuid
                        AND organization_id = {self.table_name}.organization_id
                        AND is_admin = true
                    )
                WHEN {self.classification_column} = 'restricted' THEN
                    EXISTS (
                        SELECT 1 FROM user_permissions
                        WHERE user_id = current_setting('app.current_user_id')::uuid
                        AND permission = 'view_restricted_data'
                    )
                ELSE false
            END
        );
        """


class RLSPolicyManager:
    """Manage RLS policies across the database."""
    
    def __init__(self, db: Session):
        self.db = db
        self.policies: List[RLSPolicy] = []
    
    def add_policy(self, policy: RLSPolicy):
        """Add a policy to be managed."""
        self.policies.append(policy)
    
    def create_all_policies(self) -> Dict[str, bool]:
        """Create all registered policies."""
        results = {}
        
        for policy in self.policies:
            try:
                # Enable RLS on table first
                self.db.execute(
                    text(f"ALTER TABLE {policy.table_name} ENABLE ROW LEVEL SECURITY;")
                )
                
                # Create the policy
                self.db.execute(text(policy.get_create_sql()))
                self.db.commit()
                
                results[policy.policy_name] = True
                logger.info(f"Created RLS policy: {policy.policy_name}")
                
            except SQLAlchemyError as e:
                self.db.rollback()
                results[policy.policy_name] = False
                logger.error(f"Failed to create policy {policy.policy_name}: {e}")
        
        return results
    
    def drop_all_policies(self) -> Dict[str, bool]:
        """Drop all registered policies."""
        results = {}
        
        for policy in self.policies:
            try:
                self.db.execute(text(policy.get_drop_sql()))
                self.db.commit()
                results[policy.policy_name] = True
                logger.info(f"Dropped RLS policy: {policy.policy_name}")
                
            except SQLAlchemyError as e:
                self.db.rollback()
                results[policy.policy_name] = False
                logger.error(f"Failed to drop policy {policy.policy_name}: {e}")
        
        return results
    
    def validate_policies(self) -> Dict[str, Any]:
        """Validate all policies are properly configured."""
        validation_results = {
            "timestamp": datetime.utcnow().isoformat(),
            "policies": {},
            "tables": {}
        }
        
        # Check each policy exists
        for policy in self.policies:
            try:
                result = self.db.execute(
                    text("""
                        SELECT EXISTS (
                            SELECT 1 FROM pg_policies
                            WHERE tablename = :table_name
                            AND policyname = :policy_name
                        )
                    """),
                    {
                        "table_name": policy.table_name,
                        "policy_name": policy.policy_name
                    }
                ).scalar()
                
                validation_results["policies"][policy.policy_name] = {
                    "exists": bool(result),
                    "table": policy.table_name
                }
                
            except SQLAlchemyError as e:
                validation_results["policies"][policy.policy_name] = {
                    "error": str(e)
                }
        
        # Check RLS is enabled on tables
        tables = set(p.table_name for p in self.policies)
        for table in tables:
            try:
                result = self.db.execute(
                    text("""
                        SELECT relrowsecurity
                        FROM pg_class
                        WHERE relname = :table_name
                    """),
                    {"table_name": table}
                ).scalar()
                
                validation_results["tables"][table] = {
                    "rls_enabled": bool(result)
                }
                
                # Count policies on table
                policy_count = self.db.execute(
                    text("""
                        SELECT COUNT(*)
                        FROM pg_policies
                        WHERE tablename = :table_name
                    """),
                    {"table_name": table}
                ).scalar()
                
                validation_results["tables"][table]["policy_count"] = policy_count
                
            except SQLAlchemyError as e:
                validation_results["tables"][table] = {
                    "error": str(e)
                }
        
        # Overall validation
        all_policies_exist = all(
            p.get("exists", False)
            for p in validation_results["policies"].values()
        )
        
        all_tables_secured = all(
            t.get("rls_enabled", False) and t.get("policy_count", 0) > 0
            for t in validation_results["tables"].values()
        )
        
        validation_results["valid"] = all_policies_exist and all_tables_secured
        
        return validation_results
    
    def get_policy_definitions(self) -> List[Dict[str, Any]]:
        """Get all policy definitions from database."""
        try:
            results = self.db.execute(
                text("""
                    SELECT 
                        schemaname,
                        tablename,
                        policyname,
                        permissive,
                        roles,
                        cmd,
                        qual,
                        with_check
                    FROM pg_policies
                    ORDER BY tablename, policyname
                """)
            ).fetchall()
            
            return [
                {
                    "schema": row.schemaname,
                    "table": row.tablename,
                    "policy": row.policyname,
                    "permissive": row.permissive,
                    "roles": row.roles,
                    "command": row.cmd,
                    "using": row.qual,
                    "with_check": row.with_check
                }
                for row in results
            ]
            
        except SQLAlchemyError as e:
            logger.error(f"Failed to get policy definitions: {e}")
            return []
    
    def test_policy_effectiveness(
        self,
        tenant_id: UUID,
        user_id: Optional[UUID] = None
    ) -> Dict[str, Any]:
        """Test RLS policy effectiveness."""
        test_results = {
            "tenant_id": str(tenant_id),
            "user_id": str(user_id) if user_id else None,
            "timestamp": datetime.utcnow().isoformat(),
            "tests": []
        }
        
        # Set RLS context
        try:
            self.db.execute(
                text("SET LOCAL app.current_tenant_id = :tenant_id"),
                {"tenant_id": str(tenant_id)}
            )
            
            if user_id:
                self.db.execute(
                    text("SET LOCAL app.current_user_id = :user_id"),
                    {"user_id": str(user_id)}
                )
            
            # Test each table
            for table in set(p.table_name for p in self.policies):
                try:
                    # Count visible rows
                    count = self.db.execute(
                        text(f"SELECT COUNT(*) FROM {table}")
                    ).scalar()
                    
                    # Count total rows (bypass RLS)
                    total_count = self.db.execute(
                        text(f"""
                            SELECT COUNT(*) FROM {table}
                            WHERE organization_id = :tenant_id
                        """),
                        {"tenant_id": tenant_id}
                    ).scalar()
                    
                    test_results["tests"].append({
                        "table": table,
                        "visible_rows": count,
                        "expected_rows": total_count,
                        "match": count == total_count,
                        "status": "pass" if count == total_count else "fail"
                    })
                    
                except SQLAlchemyError as e:
                    test_results["tests"].append({
                        "table": table,
                        "error": str(e),
                        "status": "error"
                    })
            
            # Reset context
            self.db.execute(text("RESET app.current_tenant_id"))
            if user_id:
                self.db.execute(text("RESET app.current_user_id"))
            
        except SQLAlchemyError as e:
            test_results["error"] = str(e)
        
        return test_results


class RLSPolicyBuilder:
    """Build complex RLS policies programmatically."""
    
    def __init__(self, table_name: str):
        self.table_name = table_name
        self.conditions = []
        self.policy_name = None
        self.operation = "ALL"
    
    def with_name(self, name: str):
        """Set policy name."""
        self.policy_name = name
        return self
    
    def for_operation(self, operation: str):
        """Set operation (ALL, SELECT, INSERT, UPDATE, DELETE)."""
        self.operation = operation
        return self
    
    def add_tenant_condition(self, column: str = "organization_id"):
        """Add tenant isolation condition."""
        self.conditions.append(
            f"{column} = current_setting('app.current_tenant_id')::uuid"
        )
        return self
    
    def add_user_condition(self, column: str = "user_id"):
        """Add user-specific condition."""
        self.conditions.append(
            f"{column} = current_setting('app.current_user_id')::uuid"
        )
        return self
    
    def add_role_condition(self, role: str):
        """Add role-based condition."""
        self.conditions.append(f"""
            EXISTS (
                SELECT 1 FROM user_roles
                WHERE user_id = current_setting('app.current_user_id')::uuid
                AND role = '{role}'
            )
        """)
        return self
    
    def add_custom_condition(self, condition: str):
        """Add custom SQL condition."""
        self.conditions.append(condition)
        return self
    
    def build(self) -> str:
        """Build the policy SQL."""
        if not self.policy_name:
            self.policy_name = f"custom_policy_{self.table_name}"
        
        if not self.conditions:
            raise ValueError("No conditions specified for policy")
        
        using_clause = " AND ".join(f"({cond})" for cond in self.conditions)
        
        sql = f"""
        CREATE POLICY {self.policy_name} ON {self.table_name}
        FOR {self.operation}
        USING ({using_clause})
        """
        
        if self.operation in ["ALL", "INSERT", "UPDATE"]:
            sql += f"\nWITH CHECK ({using_clause})"
        
        sql += ";"
        
        return sql


# Default policy configurations

def get_default_policies() -> List[RLSPolicy]:
    """Get default RLS policies for standard tables."""
    policies = []
    
    # User table policies
    policies.append(TenantIsolationPolicy("users"))
    
    # Add policies for other tables
    # Example: policies.append(TenantIsolationPolicy("data_table"))
    
    return policies


def setup_rls_policies(db: Session) -> Dict[str, Any]:
    """Setup all RLS policies."""
    manager = RLSPolicyManager(db)
    
    # Add default policies
    for policy in get_default_policies():
        manager.add_policy(policy)
    
    # Create policies
    create_results = manager.create_all_policies()
    
    # Validate
    validation_results = manager.validate_policies()
    
    return {
        "created": create_results,
        "validation": validation_results
    }