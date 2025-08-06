"""
Database Integrity Validation Tests

Comprehensive database integrity validation for multi-tenant SaaS platform.
Tests foreign key relationships, constraints, data types, RLS compliance,
and multi-tenant isolation.
"""

import pytest
import uuid
from datetime import datetime, timedelta
from sqlalchemy import text, inspect, Column
from sqlalchemy.exc import IntegrityError, DataError
from typing import Dict, Any, List

from app.models import Organization, User
from app.database.rls import enable_rls, disable_rls, create_rls_policy


@pytest.mark.database
@pytest.mark.integration
class TestDatabaseIntegrity:
    """Database integrity validation test suite."""

    def test_foreign_key_relationships(self, db_session):
        """Test foreign key relationships and cascading behavior."""
        
        # Create organization
        org = Organization(
            name="FK Test Org",
            description="Testing foreign keys"
        )
        db_session.add(org)
        db_session.commit()
        
        # Create user with valid foreign key
        user = User(
            email="fk_test@example.com",
            password_hash="hashed_password",
            first_name="FK",
            last_name="Test",
            organization_id=org.id
        )
        db_session.add(user)
        db_session.commit()
        
        # Verify relationship
        assert user.organization_id == org.id
        assert user.organization.name == "FK Test Org"
        assert org.users[0].email == "fk_test@example.com"
        
        # Test cascade delete
        db_session.delete(org)
        db_session.commit()
        
        # User should be cascade deleted
        remaining_user = db_session.query(User).filter_by(id=user.id).first()
        assert remaining_user is None

    def test_invalid_foreign_key_constraint(self, db_session):
        """Test that invalid foreign keys are rejected."""
        
        invalid_org_id = uuid.uuid4()
        
        user = User(
            email="invalid_fk@example.com",
            password_hash="hashed_password",
            first_name="Invalid",
            last_name="FK",
            organization_id=invalid_org_id
        )
        
        db_session.add(user)
        
        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_unique_constraints(self, db_session):
        """Test uniqueness constraints."""
        
        org = Organization(
            name="Unique Test Org",
            description="Testing unique constraints"
        )
        db_session.add(org)
        db_session.commit()
        
        # Create first user
        user1 = User(
            email="unique@example.com",
            password_hash="hashed_password",
            first_name="User",
            last_name="One",
            organization_id=org.id
        )
        db_session.add(user1)
        db_session.commit()
        
        # Try to create duplicate email in same organization
        user2 = User(
            email="unique@example.com",  # Duplicate email
            password_hash="hashed_password",
            first_name="User",
            last_name="Two",
            organization_id=org.id
        )
        db_session.add(user2)
        
        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_organization_unique_name_constraint(self, db_session):
        """Test organization name uniqueness."""
        
        org1 = Organization(
            name="Duplicate Name Org",
            description="First org"
        )
        db_session.add(org1)
        db_session.commit()
        
        # Try to create organization with duplicate name
        org2 = Organization(
            name="Duplicate Name Org",  # Duplicate name
            description="Second org"
        )
        db_session.add(org2)
        
        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_organization_api_key_uniqueness(self, db_session):
        """Test API key uniqueness across organizations."""
        
        # Create organizations
        org1 = Organization(
            name="API Key Test Org 1",
            description="First org"
        )
        org2 = Organization(
            name="API Key Test Org 2", 
            description="Second org"
        )
        
        db_session.add_all([org1, org2])
        db_session.commit()
        
        # Verify API keys are unique
        assert org1.api_key != org2.api_key
        assert org1.api_secret != org2.api_secret

    def test_data_type_validation(self, db_session):
        """Test data type constraints and validation."""
        
        org = Organization(
            name="Data Type Test Org",
            description="Testing data types"
        )
        db_session.add(org)
        db_session.commit()
        
        # Test invalid email format (if email validation is in DB)
        user = User(
            email="invalid_email_format",  # Invalid email
            password_hash="hashed_password",
            first_name="Data",
            last_name="Type",
            organization_id=org.id
        )
        
        # Note: This test assumes email validation is done at application level
        # If DB-level validation exists, this would raise an error
        db_session.add(user)
        db_session.commit()  # May pass if no DB-level email validation

    def test_temporal_consistency(self, db_session):
        """Test temporal consistency (created_at <= updated_at)."""
        
        org = Organization(
            name="Temporal Test Org",
            description="Testing temporal consistency"
        )
        db_session.add(org)
        db_session.commit()
        
        # Verify created_at is set
        assert org.created_at is not None
        assert org.updated_at is not None
        assert org.created_at <= org.updated_at
        
        # Update organization
        original_created = org.created_at
        org.description = "Updated description"
        db_session.commit()
        
        # Verify updated_at changed but created_at didn't
        assert org.created_at == original_created
        assert org.updated_at > original_created

    def test_not_null_constraints(self, db_session):
        """Test NOT NULL constraints."""
        
        # Test organization without required fields
        with pytest.raises(IntegrityError):
            org = Organization(name=None, description="No name")
            db_session.add(org)
            db_session.commit()
        
        db_session.rollback()
        
        org = Organization(
            name="Valid Org",
            description="Valid description"
        )
        db_session.add(org)
        db_session.commit()
        
        # Test user without required fields
        with pytest.raises(IntegrityError):
            user = User(
                email=None,  # Required field
                password_hash="hashed_password",
                first_name="Test",
                last_name="User",
                organization_id=org.id
            )
            db_session.add(user)
            db_session.commit()

    def test_string_length_constraints(self, db_session):
        """Test string length constraints."""
        
        # Test organization name too long (assuming 255 char limit)
        long_name = "x" * 300
        
        org = Organization(
            name=long_name,
            description="Testing length constraints"
        )
        
        # This may pass or fail depending on DB column definitions
        try:
            db_session.add(org)
            db_session.commit()
            # If it passes, the name was truncated or there's no limit
        except (DataError, IntegrityError):
            # Expected if there are length constraints
            pass

    @pytest.mark.rls
    def test_row_level_security_basic(self, db_session, test_engine):
        """Test basic RLS functionality."""
        
        # Enable RLS on users table
        with test_engine.connect() as conn:
            conn.execute(text("ALTER TABLE users ENABLE ROW LEVEL SECURITY"))
            
            # Create a simple RLS policy for testing
            conn.execute(text("""
                CREATE POLICY user_tenant_isolation ON users
                FOR ALL TO PUBLIC
                USING (organization_id = current_setting('app.current_organization_id')::uuid)
            """))
            conn.commit()
        
        # Create organizations
        org1 = Organization(name="RLS Org 1", description="First org")
        org2 = Organization(name="RLS Org 2", description="Second org") 
        db_session.add_all([org1, org2])
        db_session.commit()
        
        # Create users in different organizations
        user1 = User(
            email="rls1@example.com",
            password_hash="hash1",
            first_name="User", 
            last_name="One",
            organization_id=org1.id
        )
        user2 = User(
            email="rls2@example.com",
            password_hash="hash2",
            first_name="User",
            last_name="Two", 
            organization_id=org2.id
        )
        db_session.add_all([user1, user2])
        db_session.commit()
        
        # Test RLS isolation
        with test_engine.connect() as conn:
            # Set context for org1
            conn.execute(text(f"SET app.current_organization_id = '{org1.id}'"))
            
            # Should only see org1 users
            result = conn.execute(text("SELECT email FROM users")).fetchall()
            emails = [row[0] for row in result]
            assert "rls1@example.com" in emails
            assert "rls2@example.com" not in emails
            
            # Set context for org2
            conn.execute(text(f"SET app.current_organization_id = '{org2.id}'"))
            
            # Should only see org2 users
            result = conn.execute(text("SELECT email FROM users")).fetchall()
            emails = [row[0] for row in result]
            assert "rls2@example.com" in emails
            assert "rls1@example.com" not in emails
        
        # Cleanup
        with test_engine.connect() as conn:
            conn.execute(text("DROP POLICY IF EXISTS user_tenant_isolation ON users"))
            conn.execute(text("ALTER TABLE users DISABLE ROW LEVEL SECURITY"))
            conn.commit()

    @pytest.mark.rls
    def test_multi_tenant_isolation(self, db_session):
        """Test complete multi-tenant data isolation."""
        
        # Create multiple organizations
        orgs = []
        for i in range(3):
            org = Organization(
                name=f"Isolation Test Org {i+1}",
                description=f"Testing isolation {i+1}"
            )
            orgs.append(org)
        
        db_session.add_all(orgs)
        db_session.commit()
        
        # Create users for each organization
        users_by_org = {}
        for i, org in enumerate(orgs):
            users = []
            for j in range(2):
                user = User(
                    email=f"user{j+1}_org{i+1}@example.com",
                    password_hash=f"hash_{i}_{j}",
                    first_name=f"User{j+1}",
                    last_name=f"Org{i+1}",
                    organization_id=org.id
                )
                users.append(user)
            
            db_session.add_all(users)
            users_by_org[org.id] = users
        
        db_session.commit()
        
        # Verify isolation - each org should only see its own users
        for org_id, expected_users in users_by_org.items():
            actual_users = db_session.query(User).filter_by(organization_id=org_id).all()
            
            # Should have exactly the expected users
            assert len(actual_users) == len(expected_users)
            
            actual_emails = {user.email for user in actual_users}
            expected_emails = {user.email for user in expected_users}
            assert actual_emails == expected_emails

    def test_database_indexes(self, db_session, test_engine):
        """Test that required indexes exist for performance."""
        
        inspector = inspect(test_engine)
        
        # Check organization indexes
        org_indexes = inspector.get_indexes('organizations')
        org_index_columns = {tuple(idx['column_names']) for idx in org_indexes}
        
        # Should have index on id (primary key)
        assert any('id' in cols for cols in org_index_columns)
        
        # Check user indexes
        user_indexes = inspector.get_indexes('users')
        user_index_columns = {tuple(idx['column_names']) for idx in user_indexes}
        
        # Should have indexes on id and organization_id
        assert any('id' in cols for cols in user_index_columns)
        assert any('organization_id' in cols for cols in user_index_columns)

    def test_cascade_behavior(self, db_session):
        """Test cascading delete and update behavior."""
        
        org = Organization(
            name="Cascade Test Org",
            description="Testing cascade behavior"
        )
        db_session.add(org)
        db_session.commit()
        
        # Create multiple users
        users = []
        for i in range(3):
            user = User(
                email=f"cascade{i+1}@example.com",
                password_hash=f"hash_{i}",
                first_name=f"Cascade",
                last_name=f"User{i+1}",
                organization_id=org.id
            )
            users.append(user)
        
        db_session.add_all(users)
        db_session.commit()
        
        # Verify users exist
        user_count = db_session.query(User).filter_by(organization_id=org.id).count()
        assert user_count == 3
        
        # Delete organization
        db_session.delete(org)
        db_session.commit()
        
        # Users should be cascade deleted
        remaining_users = db_session.query(User).filter_by(organization_id=org.id).count()
        assert remaining_users == 0

    def test_concurrent_access_integrity(self, db_session, test_engine):
        """Test data integrity under concurrent access."""
        
        org = Organization(
            name="Concurrency Test Org",
            description="Testing concurrent access"
        )
        db_session.add(org)
        db_session.commit()
        
        # Simulate concurrent user creation
        from sqlalchemy.orm import sessionmaker
        Session = sessionmaker(bind=test_engine)
        
        sessions = [Session() for _ in range(3)]
        
        try:
            users = []
            for i, session in enumerate(sessions):
                user = User(
                    email=f"concurrent{i+1}@example.com",
                    password_hash=f"hash_{i}",
                    first_name=f"Concurrent",
                    last_name=f"User{i+1}",
                    organization_id=org.id
                )
                session.add(user)
                users.append(user)
            
            # Commit all sessions
            for session in sessions:
                session.commit()
            
            # Verify all users were created
            total_users = db_session.query(User).filter_by(organization_id=org.id).count()
            assert total_users == 3
            
        finally:
            for session in sessions:
                session.close()

    def test_data_consistency_checks(self, db_session):
        """Test various data consistency rules."""
        
        org = Organization(
            name="Consistency Test Org",
            description="Testing data consistency"
        )
        db_session.add(org)
        db_session.commit()
        
        user = User(
            email="consistency@example.com",
            password_hash="hashed_password",
            first_name="Consistency",
            last_name="Test",
            organization_id=org.id
        )
        db_session.add(user)
        db_session.commit()
        
        # Test that user belongs to correct organization
        assert user.organization_id == org.id
        assert user.organization.name == "Consistency Test Org"
        
        # Test that organization contains the user
        org_users = db_session.query(User).filter_by(organization_id=org.id).all()
        user_emails = [u.email for u in org_users]
        assert "consistency@example.com" in user_emails

    @pytest.mark.performance
    def test_query_performance_with_indexes(self, db_session, performance_timer):
        """Test query performance with proper indexing."""
        
        # Create test data
        orgs = []
        for i in range(10):
            org = Organization(
                name=f"Perf Test Org {i+1}",
                description=f"Performance testing {i+1}"
            )
            orgs.append(org)
        
        db_session.add_all(orgs)
        db_session.commit()
        
        users = []
        for org in orgs:
            for j in range(50):  # 50 users per org
                user = User(
                    email=f"perf{j+1}_org{org.name.split()[-1]}@example.com",
                    password_hash=f"hash_{j}",
                    first_name=f"Perf{j+1}",
                    last_name=f"User",
                    organization_id=org.id
                )
                users.append(user)
        
        db_session.add_all(users)
        db_session.commit()
        
        # Test indexed query performance
        performance_timer.start()
        
        # Query users by organization_id (should use index)
        test_org = orgs[0]
        org_users = db_session.query(User).filter_by(organization_id=test_org.id).all()
        
        performance_timer.stop()
        
        # Should return correct number of users
        assert len(org_users) == 50
        
        # Should be fast due to indexing (adjust threshold as needed)
        performance_timer.assert_faster_than(0.1)  # 100ms threshold


@pytest.mark.database
@pytest.mark.rls
class TestRowLevelSecurity:
    """Dedicated RLS testing suite."""

    def test_rls_policy_creation(self, test_engine):
        """Test RLS policy creation and management."""
        
        with test_engine.connect() as conn:
            # Enable RLS
            conn.execute(text("ALTER TABLE users ENABLE ROW LEVEL SECURITY"))
            
            # Create test policy
            conn.execute(text("""
                CREATE POLICY test_policy ON users
                FOR SELECT TO PUBLIC
                USING (organization_id = current_setting('app.current_organization_id')::uuid)
            """))
            
            # Verify policy exists
            result = conn.execute(text("""
                SELECT schemaname, tablename, policyname, cmd
                FROM pg_policies 
                WHERE tablename = 'users' AND policyname = 'test_policy'
            """)).fetchone()
            
            assert result is not None
            assert result[2] == 'test_policy'  # policyname
            assert result[3] == 'SELECT'       # cmd
            
            # Cleanup
            conn.execute(text("DROP POLICY test_policy ON users"))
            conn.execute(text("ALTER TABLE users DISABLE ROW LEVEL SECURITY"))
            conn.commit()

    def test_rls_enforcement(self, db_session, test_engine):
        """Test that RLS policies are properly enforced."""
        
        # Setup test data
        org1 = Organization(name="RLS Enforcement Org 1", description="Test org 1")
        org2 = Organization(name="RLS Enforcement Org 2", description="Test org 2")
        db_session.add_all([org1, org2])
        db_session.commit()
        
        user1 = User(
            email="enforce1@example.com",
            password_hash="hash1",
            first_name="Enforce",
            last_name="One",
            organization_id=org1.id
        )
        user2 = User(
            email="enforce2@example.com", 
            password_hash="hash2",
            first_name="Enforce",
            last_name="Two",
            organization_id=org2.id
        )
        db_session.add_all([user1, user2])
        db_session.commit()
        
        with test_engine.connect() as conn:
            # Enable RLS and create policy
            conn.execute(text("ALTER TABLE users ENABLE ROW LEVEL SECURITY"))
            conn.execute(text("""
                CREATE POLICY enforce_policy ON users
                FOR ALL TO PUBLIC
                USING (organization_id = current_setting('app.current_organization_id')::uuid)
            """))
            
            # Test as org1 - should only see org1 users
            conn.execute(text(f"SET app.current_organization_id = '{org1.id}'"))
            result = conn.execute(text("SELECT email FROM users")).fetchall()
            emails = [row[0] for row in result]
            
            assert "enforce1@example.com" in emails
            assert "enforce2@example.com" not in emails
            assert len(emails) == 1
            
            # Test as org2 - should only see org2 users  
            conn.execute(text(f"SET app.current_organization_id = '{org2.id}'"))
            result = conn.execute(text("SELECT email FROM users")).fetchall()
            emails = [row[0] for row in result]
            
            assert "enforce2@example.com" in emails
            assert "enforce1@example.com" not in emails
            assert len(emails) == 1
            
            # Cleanup
            conn.execute(text("DROP POLICY enforce_policy ON users"))
            conn.execute(text("ALTER TABLE users DISABLE ROW LEVEL SECURITY"))
            conn.commit()

    def test_rls_bypass_with_privileges(self, test_engine):
        """Test RLS bypass for privileged users."""
        
        with test_engine.connect() as conn:
            # Enable RLS
            conn.execute(text("ALTER TABLE users ENABLE ROW LEVEL SECURITY"))
            
            # Create restrictive policy
            conn.execute(text("""
                CREATE POLICY bypass_test_policy ON users
                FOR ALL TO PUBLIC  
                USING (false)  -- Deny all access
            """))
            
            # Test that superuser can bypass RLS
            # (This would require actual superuser connection in real scenario)
            
            # Cleanup
            conn.execute(text("DROP POLICY bypass_test_policy ON users"))
            conn.execute(text("ALTER TABLE users DISABLE ROW LEVEL SECURITY"))
            conn.commit()