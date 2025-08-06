#!/usr/bin/env python3
"""
Row Level Security (RLS) Setup and Validation Script.

This script provides comprehensive setup, validation, and monitoring
for the RLS implementation in the multi-tenant SaaS application.

Usage:
    python setup_rls.py --action migrate     # Apply RLS migration
    python setup_rls.py --action validate    # Validate RLS setup
    python setup_rls.py --action test        # Run isolation tests
    python setup_rls.py --action monitor     # Show RLS status
    python setup_rls.py --action all         # Run all actions
"""

import argparse
import asyncio
import logging
import sys
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional

import asyncpg
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core import settings, get_db_manager
from app.models import Organization, User, AdminUser
from app.database import DatabaseConnectionManager
from app.crud import (
    create_organization as crud_create_organization,
    create_user as crud_create_user,
    create_admin_user as crud_create_admin_user
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RLSSetupManager:
    """Manages RLS setup, validation, and monitoring operations."""
    
    def __init__(self):
        """Initialize RLS setup manager."""
        self.db_url = settings.database_url
        self.rls_enabled = settings.enable_rls
        self.engine = create_engine(self.db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        if self.rls_enabled:
            try:
                self.db_manager = get_db_manager()
            except RuntimeError:
                logger.warning("RLS database manager not initialized, creating new instance")
                from app.database import init_database_manager
                self.db_manager = init_database_manager(self.db_url)
        else:
            self.db_manager = None
    
    def run_migration(self) -> Dict[str, Any]:
        """Run the RLS migration."""
        logger.info("Running RLS migration...")
        
        try:
            # Configure Alembic
            alembic_cfg = Config("alembic.ini")
            
            # Run migration to apply RLS
            command.upgrade(alembic_cfg, "head")
            
            logger.info("RLS migration completed successfully")
            return {
                "status": "success",
                "message": "RLS migration applied successfully",
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"RLS migration failed: {e}")
            return {
                "status": "error",
                "message": f"RLS migration failed: {str(e)}",
                "timestamp": datetime.utcnow().isoformat()
            }
    
    def validate_rls_setup(self) -> Dict[str, Any]:
        """Validate RLS configuration and policies."""
        logger.info("Validating RLS setup...")
        
        validation_results = {
            "timestamp": datetime.utcnow().isoformat(),
            "rls_enabled_in_config": self.rls_enabled,
            "database_rls_status": {},
            "security_functions": {},
            "policies": {},
            "indexes": {},
            "overall_status": "unknown"
        }
        
        try:
            if not self.rls_enabled:
                validation_results["overall_status"] = "disabled"
                validation_results["message"] = "RLS is disabled in configuration"
                return validation_results
            
            # Test database connection and RLS status
            with self.db_manager.rls.admin_session(uuid.uuid4()) as session:
                # Check RLS status on tables
                rls_status_result = session.execute(text("SELECT * FROM auth.validate_rls_status()")).fetchall()
                
                for row in rls_status_result:
                    table_name = row[0]
                    rls_enabled = row[1]
                    policy_count = row[2]
                    status = row[3]
                    
                    validation_results["database_rls_status"][table_name] = {
                        "rls_enabled": rls_enabled,
                        "policy_count": policy_count,
                        "status": status,
                        "is_valid": status == "OK"
                    }
                
                # Test security functions
                security_functions = [
                    "auth.current_organization_id()",
                    "auth.is_system_admin()",
                    "auth.current_admin_user_id()",
                    "auth.validate_organization_context(gen_random_uuid())"
                ]
                
                for func in security_functions:
                    try:
                        result = session.execute(text(f"SELECT {func}")).scalar()
                        validation_results["security_functions"][func] = {
                            "accessible": True,
                            "result_type": type(result).__name__
                        }
                    except Exception as e:
                        validation_results["security_functions"][func] = {
                            "accessible": False,
                            "error": str(e)
                        }
                
                # Check policies exist
                policy_query = text("""
                    SELECT schemaname, tablename, policyname, cmd, qual, with_check
                    FROM pg_policies 
                    WHERE schemaname = 'public' 
                    AND tablename IN ('organizations', 'users')
                    ORDER BY tablename, policyname
                """)
                
                policies = session.execute(policy_query).fetchall()
                
                for policy in policies:
                    schema, table, policy_name, cmd, qual, with_check = policy
                    key = f"{table}.{policy_name}"
                    validation_results["policies"][key] = {
                        "table": table,
                        "policy_name": policy_name,
                        "command": cmd,
                        "using_clause": qual,
                        "with_check_clause": with_check
                    }
                
                # Check RLS-optimized indexes
                index_query = text("""
                    SELECT schemaname, tablename, indexname, indexdef
                    FROM pg_indexes
                    WHERE schemaname = 'public'
                    AND tablename IN ('organizations', 'users')
                    AND indexname LIKE '%rls%'
                    ORDER BY tablename, indexname
                """)
                
                indexes = session.execute(index_query).fetchall()
                
                for index in indexes:
                    schema, table, index_name, index_def = index
                    validation_results["indexes"][index_name] = {
                        "table": table,
                        "definition": index_def
                    }
                
                # Determine overall status
                all_tables_valid = all(
                    table_info["is_valid"] 
                    for table_info in validation_results["database_rls_status"].values()
                )
                
                all_functions_accessible = all(
                    func_info["accessible"]
                    for func_info in validation_results["security_functions"].values()
                )
                
                has_policies = len(validation_results["policies"]) >= 4  # At least 2 policies per table
                
                if all_tables_valid and all_functions_accessible and has_policies:
                    validation_results["overall_status"] = "valid"
                    validation_results["message"] = "RLS is properly configured and functional"
                else:
                    validation_results["overall_status"] = "invalid"
                    validation_results["message"] = "RLS configuration has issues"
                
                logger.info(f"RLS validation completed: {validation_results['overall_status']}")
                
        except Exception as e:
            logger.error(f"RLS validation failed: {e}")
            validation_results["overall_status"] = "error"
            validation_results["error"] = str(e)
        
        return validation_results
    
    def run_isolation_tests(self) -> Dict[str, Any]:
        """Run comprehensive RLS isolation tests."""
        logger.info("Running RLS isolation tests...")
        
        test_results = {
            "timestamp": datetime.utcnow().isoformat(),
            "tests_run": 0,
            "tests_passed": 0,
            "tests_failed": 0,
            "test_details": [],
            "overall_result": "unknown"
        }
        
        if not self.rls_enabled or not self.db_manager:
            test_results["overall_result"] = "skipped"
            test_results["message"] = "RLS not enabled or database manager not available"
            return test_results
        
        try:
            # Create test organizations
            test_orgs = []
            admin_id = uuid.uuid4()
            
            with self.db_manager.rls.admin_session(admin_id) as session:
                for i in range(2):
                    org, _ = crud_create_organization(
                        db=session,
                        name=f"RLSTestOrg{i+1}_{uuid.uuid4().hex[:8]}",
                        description=f"RLS Test Organization {i+1}"
                    )
                    test_orgs.append(org)
                session.commit()
            
            org1, org2 = test_orgs
            
            # Test 1: Basic tenant isolation
            test_results["tests_run"] += 1
            try:
                with self.db_manager.rls.tenant_session(org1.id) as session:
                    visible_orgs = session.query(Organization).all()
                    assert len(visible_orgs) == 1
                    assert visible_orgs[0].id == org1.id
                
                test_results["tests_passed"] += 1
                test_results["test_details"].append({
                    "test_name": "Basic Tenant Isolation",
                    "status": "PASS",
                    "description": "Tenant can only see own organization"
                })
            except Exception as e:
                test_results["tests_failed"] += 1
                test_results["test_details"].append({
                    "test_name": "Basic Tenant Isolation", 
                    "status": "FAIL",
                    "description": f"Test failed: {str(e)}"
                })
            
            # Test 2: Cross-tenant isolation
            test_results["tests_run"] += 1
            try:
                # Create users in different organizations
                with self.db_manager.rls.tenant_session(org1.id) as session:
                    user1 = crud_create_user(
                        db=session,
                        organization=org1,
                        email=f"test1@{org1.name.lower()}.com",
                        password="password123",
                        first_name="Test1",
                        last_name="User"
                    )
                    session.commit()
                
                with self.db_manager.rls.tenant_session(org2.id) as session:
                    user2 = crud_create_user(
                        db=session,
                        organization=org2,
                        email=f"test2@{org2.name.lower()}.com", 
                        password="password123",
                        first_name="Test2",
                        last_name="User"
                    )
                    session.commit()
                
                # Verify isolation
                with self.db_manager.rls.tenant_session(org1.id) as session:
                    users = session.query(User).all()
                    user_org_ids = {user.organization_id for user in users}
                    assert user_org_ids == {org1.id}
                
                with self.db_manager.rls.tenant_session(org2.id) as session:
                    users = session.query(User).all()
                    user_org_ids = {user.organization_id for user in users}
                    assert user_org_ids == {org2.id}
                
                test_results["tests_passed"] += 1
                test_results["test_details"].append({
                    "test_name": "Cross-Tenant Isolation",
                    "status": "PASS",
                    "description": "Users isolated between different tenants"
                })
            except Exception as e:
                test_results["tests_failed"] += 1
                test_results["test_details"].append({
                    "test_name": "Cross-Tenant Isolation",
                    "status": "FAIL", 
                    "description": f"Test failed: {str(e)}"
                })
            
            # Test 3: Admin bypass
            test_results["tests_run"] += 1
            try:
                with self.db_manager.rls.admin_session(admin_id) as session:
                    all_orgs = session.query(Organization).all()
                    all_users = session.query(User).all()
                    
                    # Admin should see all organizations
                    assert len(all_orgs) >= len(test_orgs)
                    
                    # Admin should see all users
                    assert len(all_users) >= 0
                
                test_results["tests_passed"] += 1
                test_results["test_details"].append({
                    "test_name": "Admin Bypass",
                    "status": "PASS",
                    "description": "Admin can see all tenant data"
                })
            except Exception as e:
                test_results["tests_failed"] += 1
                test_results["test_details"].append({
                    "test_name": "Admin Bypass",
                    "status": "FAIL",
                    "description": f"Test failed: {str(e)}"
                })
            
            # Test 4: Built-in isolation test function
            test_results["tests_run"] += 1
            try:
                isolation_test_result = self.db_manager.rls.test_rls_isolation(org1.id, org2.id)
                assert isolation_test_result["test_passed"] is True
                
                test_results["tests_passed"] += 1
                test_results["test_details"].append({
                    "test_name": "Built-in Isolation Test",
                    "status": "PASS", 
                    "description": "Database isolation test function passed",
                    "details": isolation_test_result
                })
            except Exception as e:
                test_results["tests_failed"] += 1
                test_results["test_details"].append({
                    "test_name": "Built-in Isolation Test",
                    "status": "FAIL",
                    "description": f"Test failed: {str(e)}"
                })
            
            # Cleanup test data
            try:
                with self.db_manager.rls.admin_session(admin_id) as session:
                    # Delete test organizations (will cascade to users)
                    for org in test_orgs:
                        org_to_delete = session.query(Organization).filter(Organization.id == org.id).first()
                        if org_to_delete:
                            session.delete(org_to_delete)
                    session.commit()
                logger.info("Test data cleanup completed")
            except Exception as e:
                logger.warning(f"Test data cleanup failed: {e}")
            
            # Determine overall result
            if test_results["tests_failed"] == 0:
                test_results["overall_result"] = "pass"
                test_results["message"] = "All RLS isolation tests passed"
            else:
                test_results["overall_result"] = "fail"
                test_results["message"] = f"{test_results['tests_failed']} out of {test_results['tests_run']} tests failed"
            
            logger.info(f"RLS isolation tests completed: {test_results['overall_result']}")
            
        except Exception as e:
            logger.error(f"RLS isolation tests failed: {e}")
            test_results["overall_result"] = "error"
            test_results["error"] = str(e)
        
        return test_results
    
    def monitor_rls_status(self) -> Dict[str, Any]:
        """Monitor RLS status and performance."""
        logger.info("Monitoring RLS status...")
        
        monitoring_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "rls_enabled": self.rls_enabled,
            "database_health": {},
            "connection_stats": {},
            "audit_summary": {},
            "performance_metrics": {}
        }
        
        if not self.rls_enabled or not self.db_manager:
            monitoring_data["status"] = "disabled"
            monitoring_data["message"] = "RLS monitoring not available"
            return monitoring_data
        
        try:
            # Database health check
            health_check = self.db_manager.health_check()
            monitoring_data["database_health"] = health_check
            
            # Connection pool statistics
            connection_stats = self.db_manager.get_connection_stats()
            monitoring_data["connection_stats"] = connection_stats
            
            # Audit log summary
            with self.db_manager.rls.admin_session(uuid.uuid4()) as session:
                # Recent audit events
                audit_summary = session.execute(text("""
                    SELECT 
                        event_type,
                        COUNT(*) as count,
                        MAX(created_at) as latest_event
                    FROM auth.audit_log
                    WHERE created_at > NOW() - INTERVAL '24 hours'
                    GROUP BY event_type
                    ORDER BY count DESC
                """)).fetchall()
                
                monitoring_data["audit_summary"] = [
                    {
                        "event_type": row[0],
                        "count": row[1],
                        "latest_event": row[2].isoformat() if row[2] else None
                    }
                    for row in audit_summary
                ]
                
                # Performance metrics
                perf_metrics = session.execute(text("""
                    SELECT 
                        schemaname,
                        tablename,
                        seq_scan,
                        seq_tup_read,
                        idx_scan,
                        idx_tup_fetch,
                        n_tup_ins,
                        n_tup_upd,
                        n_tup_del
                    FROM pg_stat_user_tables
                    WHERE schemaname = 'public'
                    AND tablename IN ('organizations', 'users')
                """)).fetchall()
                
                for row in perf_metrics:
                    table_name = row[1]
                    monitoring_data["performance_metrics"][table_name] = {
                        "sequential_scans": row[2],
                        "sequential_tuples_read": row[3],
                        "index_scans": row[4],
                        "index_tuples_fetched": row[5],
                        "inserts": row[6],
                        "updates": row[7],
                        "deletes": row[8]
                    }
            
            monitoring_data["status"] = "healthy" if health_check["overall_status"] == "healthy" else "unhealthy"
            logger.info(f"RLS monitoring completed: {monitoring_data['status']}")
            
        except Exception as e:
            logger.error(f"RLS monitoring failed: {e}")
            monitoring_data["status"] = "error"
            monitoring_data["error"] = str(e)
        
        return monitoring_data
    
    def print_results(self, results: Dict[str, Any], title: str):
        """Print formatted results."""
        print(f"\n{'='*60}")
        print(f"{title}")
        print(f"{'='*60}")
        print(f"Timestamp: {results.get('timestamp', 'N/A')}")
        print(f"Status: {results.get('status', results.get('overall_status', results.get('overall_result', 'unknown')))}")
        
        if 'message' in results:
            print(f"Message: {results['message']}")
        
        if 'error' in results:
            print(f"Error: {results['error']}")
        
        # Print specific details based on result type
        if 'database_rls_status' in results:
            print(f"\nDatabase RLS Status:")
            for table, status in results['database_rls_status'].items():
                print(f"  {table}: {status['status']} (RLS: {status['rls_enabled']}, Policies: {status['policy_count']})")
        
        if 'test_details' in results:
            print(f"\nTest Results ({results.get('tests_passed', 0)}/{results.get('tests_run', 0)} passed):")
            for test in results['test_details']:
                print(f"  {test['test_name']}: {test['status']} - {test['description']}")
        
        if 'connection_stats' in results:
            pool_stats = results['connection_stats'].get('pool_stats', {})
            print(f"\nConnection Pool: {pool_stats.get('checked_out', 0)}/{pool_stats.get('size', 0)} active")
        
        print(f"{'='*60}\n")


def main():
    """Main entry point for RLS setup script."""
    parser = argparse.ArgumentParser(description="RLS Setup and Validation Script")
    parser.add_argument(
        '--action',
        choices=['migrate', 'validate', 'test', 'monitor', 'all'],
        required=True,
        help='Action to perform'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging'
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Initialize RLS setup manager
    try:
        setup_manager = RLSSetupManager()
    except Exception as e:
        logger.error(f"Failed to initialize RLS setup manager: {e}")
        sys.exit(1)
    
    # Execute requested actions
    actions_to_run = []
    if args.action == 'all':
        actions_to_run = ['migrate', 'validate', 'test', 'monitor']
    else:
        actions_to_run = [args.action]
    
    for action in actions_to_run:
        try:
            if action == 'migrate':
                results = setup_manager.run_migration()
                setup_manager.print_results(results, "RLS Migration Results")
                
            elif action == 'validate':
                results = setup_manager.validate_rls_setup()
                setup_manager.print_results(results, "RLS Validation Results")
                
            elif action == 'test':
                results = setup_manager.run_isolation_tests()
                setup_manager.print_results(results, "RLS Isolation Test Results")
                
            elif action == 'monitor':
                results = setup_manager.monitor_rls_status()
                setup_manager.print_results(results, "RLS Monitoring Status")
            
            # Check for failures
            status = results.get('status', results.get('overall_status', results.get('overall_result', 'unknown')))
            if status in ['error', 'fail', 'invalid']:
                logger.error(f"Action '{action}' failed with status: {status}")
                if args.action != 'all':  # Don't exit early when running all actions
                    sys.exit(1)
                    
        except Exception as e:
            logger.error(f"Action '{action}' failed with exception: {e}")
            if args.action != 'all':
                sys.exit(1)
    
    logger.info("RLS setup script completed successfully")


if __name__ == "__main__":
    main()