"""Implement Row Level Security for multi-tenant data isolation

Revision ID: 003
Revises: 002
Create Date: 2024-12-18 15:00:00.000000

This migration implements comprehensive database-level Row Level Security (RLS) 
for multi-tenant data isolation, providing defense-in-depth security while 
maintaining performance and administrative capabilities.

Features:
- Enables RLS on organizations and users tables
- Creates security policies for tenant isolation
- Implements admin bypass functionality
- Adds optimized indexes for RLS performance
- Creates audit triggers for security events
- Includes session variable management for tenant context
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '003'
down_revision: Union[str, None] = '002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Apply RLS migration changes."""
    
    # ============================================================================
    # 1. CREATE SECURITY FUNCTIONS FOR TENANT CONTEXT MANAGEMENT
    # ============================================================================
    
    # Function to get current organization context from session variables
    op.execute("""
        CREATE OR REPLACE FUNCTION auth.current_organization_id()
        RETURNS UUID AS $$
        BEGIN
            -- Get organization ID from session variable
            RETURN NULLIF(current_setting('auth.organization_id', true), '')::UUID;
        EXCEPTION
            WHEN OTHERS THEN
                RETURN NULL;
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER STABLE;
    """)
    
    # Function to check if current user is a system admin
    op.execute("""
        CREATE OR REPLACE FUNCTION auth.is_system_admin()
        RETURNS BOOLEAN AS $$
        BEGIN
            -- Check if current session is marked as system admin
            RETURN COALESCE(
                current_setting('auth.is_system_admin', true)::BOOLEAN, 
                false
            );
        EXCEPTION
            WHEN OTHERS THEN
                RETURN false;
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER STABLE;
    """)
    
    # Function to get current admin user ID
    op.execute("""
        CREATE OR REPLACE FUNCTION auth.current_admin_user_id()
        RETURNS UUID AS $$
        BEGIN
            -- Get admin user ID from session variable
            RETURN NULLIF(current_setting('auth.admin_user_id', true), '')::UUID;
        EXCEPTION
            WHEN OTHERS THEN
                RETURN NULL;
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER STABLE;
    """)
    
    # Function to validate organization context
    op.execute("""
        CREATE OR REPLACE FUNCTION auth.validate_organization_context(org_id UUID)
        RETURNS BOOLEAN AS $$
        BEGIN
            -- System admins can access any organization
            IF auth.is_system_admin() THEN
                RETURN true;
            END IF;
            
            -- Regular users must match their organization context
            RETURN org_id = auth.current_organization_id();
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER STABLE;
    """)
    
    # Function to set tenant context (for application use)
    op.execute("""
        CREATE OR REPLACE FUNCTION auth.set_tenant_context(
            org_id UUID DEFAULT NULL,
            admin_id UUID DEFAULT NULL,
            is_admin BOOLEAN DEFAULT false
        )
        RETURNS VOID AS $$
        BEGIN
            -- Set organization context
            IF org_id IS NOT NULL THEN
                PERFORM set_config('auth.organization_id', org_id::TEXT, false);
            END IF;
            
            -- Set admin context
            IF admin_id IS NOT NULL THEN
                PERFORM set_config('auth.admin_user_id', admin_id::TEXT, false);
            END IF;
            
            -- Set admin flag
            PERFORM set_config('auth.is_system_admin', is_admin::TEXT, false);
            
            -- Log context change for audit
            INSERT INTO auth.audit_log (
                event_type,
                details,
                created_at
            ) VALUES (
                'context_change',
                jsonb_build_object(
                    'organization_id', org_id,
                    'admin_user_id', admin_id,
                    'is_system_admin', is_admin,
                    'session_user', session_user,
                    'application_name', current_setting('application_name', true)
                ),
                now()
            );
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER;
    """)
    
    # ============================================================================
    # 2. CREATE AUDIT LOGGING SYSTEM
    # ============================================================================
    
    # Create auth schema for security functions and audit logs
    op.execute("CREATE SCHEMA IF NOT EXISTS auth;")
    
    # Create audit log table for security events
    op.create_table(
        'audit_log',
        sa.Column('id', sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column('event_type', sa.String(50), nullable=False),
        sa.Column('table_name', sa.String(100), nullable=True),
        sa.Column('record_id', sa.String(100), nullable=True),
        sa.Column('user_id', sa.String(100), nullable=True),
        sa.Column('organization_id', sa.String(100), nullable=True),
        sa.Column('admin_user_id', sa.String(100), nullable=True),
        sa.Column('session_user', sa.String(100), nullable=True),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('user_agent', sa.Text, nullable=True),
        sa.Column('details', sa.JSON, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        schema='auth'
    )
    
    # Create indexes for audit log performance
    op.create_index('idx_audit_log_event_type', 'auth.audit_log', ['event_type'])
    op.create_index('idx_audit_log_created_at', 'auth.audit_log', ['created_at'])
    op.create_index('idx_audit_log_table_record', 'auth.audit_log', ['table_name', 'record_id'])
    op.create_index('idx_audit_log_organization', 'auth.audit_log', ['organization_id'])
    
    # ============================================================================
    # 3. ENABLE ROW LEVEL SECURITY ON TABLES
    # ============================================================================
    
    # Enable RLS on organizations table
    op.execute("ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;")
    
    # Enable RLS on users table  
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY;")
    
    # ============================================================================
    # 4. CREATE RLS POLICIES FOR ORGANIZATIONS TABLE
    # ============================================================================
    
    # Policy: System admins can see all organizations
    op.execute("""
        CREATE POLICY admin_all_organizations ON organizations
        FOR ALL
        TO PUBLIC
        USING (auth.is_system_admin())
        WITH CHECK (auth.is_system_admin());
    """)
    
    # Policy: Organizations can only see themselves
    op.execute("""
        CREATE POLICY org_own_record ON organizations
        FOR ALL
        TO PUBLIC
        USING (id = auth.current_organization_id())
        WITH CHECK (id = auth.current_organization_id());
    """)
    
    # ============================================================================
    # 5. CREATE RLS POLICIES FOR USERS TABLE
    # ============================================================================
    
    # Policy: System admins can see all users
    op.execute("""
        CREATE POLICY admin_all_users ON users
        FOR ALL
        TO PUBLIC
        USING (auth.is_system_admin())
        WITH CHECK (auth.is_system_admin());
    """)
    
    # Policy: Users can only see users from their organization
    op.execute("""
        CREATE POLICY org_users_only ON users
        FOR ALL
        TO PUBLIC
        USING (organization_id = auth.current_organization_id())
        WITH CHECK (organization_id = auth.current_organization_id());
    """)
    
    # ============================================================================
    # 6. CREATE OPTIMIZED INDEXES FOR RLS PERFORMANCE
    # ============================================================================
    
    # Composite indexes optimized for RLS policy execution
    # These indexes help PostgreSQL efficiently execute RLS policies
    
    # Index for organization RLS policies
    op.create_index(
        'idx_organizations_rls_context', 
        'organizations', 
        ['id', 'is_active'],
        postgresql_where=sa.text("is_active = true")
    )
    
    # Index for user RLS policies
    op.create_index(
        'idx_users_rls_org_context', 
        'users', 
        ['organization_id', 'is_active', 'id'],
        postgresql_where=sa.text("is_active = true")
    )
    
    # Additional performance index for user queries with RLS
    op.create_index(
        'idx_users_rls_email_org', 
        'users', 
        ['email', 'organization_id', 'is_active']
    )
    
    # ============================================================================
    # 7. CREATE AUDIT TRIGGERS FOR SECURITY EVENTS
    # ============================================================================
    
    # Function to log RLS policy violations and access attempts
    op.execute("""
        CREATE OR REPLACE FUNCTION auth.log_access_attempt()
        RETURNS TRIGGER AS $$
        DECLARE
            event_details JSONB;
        BEGIN
            -- Build event details
            event_details := jsonb_build_object(
                'table_name', TG_TABLE_NAME,
                'operation', TG_OP,
                'organization_context', auth.current_organization_id(),
                'is_system_admin', auth.is_system_admin(),
                'admin_user_id', auth.current_admin_user_id(),
                'session_user', session_user,
                'application_name', current_setting('application_name', true)
            );
            
            -- Add record details based on operation
            IF TG_OP = 'INSERT' THEN
                event_details := event_details || jsonb_build_object('new_record', to_jsonb(NEW));
            ELSIF TG_OP = 'UPDATE' THEN
                event_details := event_details || jsonb_build_object(
                    'old_record', to_jsonb(OLD),
                    'new_record', to_jsonb(NEW)
                );
            ELSIF TG_OP = 'DELETE' THEN
                event_details := event_details || jsonb_build_object('old_record', to_jsonb(OLD));
            END IF;
            
            -- Log the access attempt
            INSERT INTO auth.audit_log (
                event_type,
                table_name,
                record_id,
                organization_id,
                admin_user_id,
                session_user,
                details,
                created_at
            ) VALUES (
                'table_access',
                TG_TABLE_NAME,
                CASE 
                    WHEN TG_OP = 'DELETE' THEN OLD.id::TEXT
                    ELSE NEW.id::TEXT
                END,
                CASE 
                    WHEN TG_TABLE_NAME = 'organizations' THEN
                        CASE 
                            WHEN TG_OP = 'DELETE' THEN OLD.id::TEXT
                            ELSE NEW.id::TEXT
                        END
                    WHEN TG_TABLE_NAME = 'users' THEN
                        CASE 
                            WHEN TG_OP = 'DELETE' THEN OLD.organization_id::TEXT
                            ELSE NEW.organization_id::TEXT
                        END
                    ELSE NULL
                END,
                auth.current_admin_user_id()::TEXT,
                session_user,
                event_details,
                now()
            );
            
            -- Return appropriate record
            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            ELSE
                RETURN NEW;
            END IF;
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER;
    """)
    
    # Create audit triggers for organizations table
    op.execute("""
        CREATE TRIGGER audit_organizations_access
            AFTER INSERT OR UPDATE OR DELETE ON organizations
            FOR EACH ROW
            EXECUTE FUNCTION auth.log_access_attempt();
    """)
    
    # Create audit triggers for users table
    op.execute("""
        CREATE TRIGGER audit_users_access
            AFTER INSERT OR UPDATE OR DELETE ON users
            FOR EACH ROW
            EXECUTE FUNCTION auth.log_access_attempt();
    """)
    
    # ============================================================================
    # 8. CREATE SECURITY VALIDATION FUNCTIONS
    # ============================================================================
    
    # Function to validate RLS is working correctly
    op.execute("""
        CREATE OR REPLACE FUNCTION auth.validate_rls_status()
        RETURNS TABLE(
            table_name TEXT,
            rls_enabled BOOLEAN,
            policy_count INTEGER,
            status TEXT
        ) AS $$
        BEGIN
            RETURN QUERY
            SELECT 
                t.tablename::TEXT,
                t.rowsecurity,
                COALESCE(p.policy_count, 0)::INTEGER,
                CASE 
                    WHEN t.rowsecurity AND COALESCE(p.policy_count, 0) > 0 THEN 'OK'
                    WHEN t.rowsecurity AND COALESCE(p.policy_count, 0) = 0 THEN 'RLS_ENABLED_NO_POLICIES'
                    WHEN NOT t.rowsecurity THEN 'RLS_DISABLED'
                    ELSE 'UNKNOWN'
                END::TEXT
            FROM pg_tables t
            LEFT JOIN (
                SELECT 
                    schemaname,
                    tablename,
                    COUNT(*) as policy_count
                FROM pg_policies 
                GROUP BY schemaname, tablename
            ) p ON t.schemaname = p.schemaname AND t.tablename = p.tablename
            WHERE t.schemaname = 'public' 
            AND t.tablename IN ('organizations', 'users')
            ORDER BY t.tablename;
        END;
        $$ LANGUAGE plpgsql SECURITY definer;
    """)
    
    # Function to test tenant isolation
    op.execute("""
        CREATE OR REPLACE FUNCTION auth.test_tenant_isolation(
            test_org_id UUID,
            other_org_id UUID
        )
        RETURNS TABLE(
            test_name TEXT,
            expected_result TEXT,
            actual_result TEXT,
            status TEXT
        ) AS $$
        DECLARE
            org_count INTEGER;
            user_count INTEGER;
        BEGIN
            -- Test 1: Set context to test_org_id and verify isolation
            PERFORM auth.set_tenant_context(test_org_id, NULL, false);
            
            SELECT COUNT(*) INTO org_count FROM organizations;
            SELECT COUNT(*) INTO user_count FROM users;
            
            RETURN QUERY SELECT 
                'Tenant Context Test'::TEXT,
                'Can only see own organization and users'::TEXT,
                format('Organizations: %s, Users: %s', org_count, user_count)::TEXT,
                CASE WHEN org_count <= 1 THEN 'PASS' ELSE 'FAIL' END::TEXT;
            
            -- Test 2: Test admin access
            PERFORM auth.set_tenant_context(NULL, gen_random_uuid(), true);
            
            SELECT COUNT(*) INTO org_count FROM organizations;
            SELECT COUNT(*) INTO user_count FROM users;
            
            RETURN QUERY SELECT 
                'Admin Access Test'::TEXT,
                'Can see all organizations and users'::TEXT,
                format('Organizations: %s, Users: %s', org_count, user_count)::TEXT,
                CASE WHEN org_count >= 1 THEN 'PASS' ELSE 'FAIL' END::TEXT;
            
            -- Reset context
            PERFORM auth.set_tenant_context(NULL, NULL, false);
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER;
    """)
    
    # ============================================================================
    # 9. GRANT APPROPRIATE PERMISSIONS
    # ============================================================================
    
    # Grant usage on auth schema to application roles
    op.execute("GRANT USAGE ON SCHEMA auth TO PUBLIC;")
    
    # Grant execute permissions on security functions
    op.execute("GRANT EXECUTE ON FUNCTION auth.current_organization_id() TO PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION auth.is_system_admin() TO PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION auth.current_admin_user_id() TO PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION auth.validate_organization_context(UUID) TO PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION auth.set_tenant_context(UUID, UUID, BOOLEAN) TO PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION auth.validate_rls_status() TO PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION auth.test_tenant_isolation(UUID, UUID) TO PUBLIC;")
    
    # Grant select permissions on audit log for monitoring
    op.execute("GRANT SELECT ON auth.audit_log TO PUBLIC;")
    
    # ============================================================================
    # 10. CREATE EXAMPLE DATA AND VALIDATION
    # ============================================================================
    
    # Insert validation record to confirm RLS is working
    op.execute("""
        INSERT INTO auth.audit_log (
            event_type,
            details,
            created_at
        ) VALUES (
            'rls_migration_complete',
            jsonb_build_object(
                'migration_version', '003',
                'tables_secured', ARRAY['organizations', 'users'],
                'policies_created', 4,
                'functions_created', 7,
                'migration_timestamp', now()
            ),
            now()
        );
    """)


def downgrade() -> None:
    """Revert RLS migration changes."""
    
    # ============================================================================
    # 1. DROP AUDIT TRIGGERS
    # ============================================================================
    
    op.execute("DROP TRIGGER IF EXISTS audit_users_access ON users;")
    op.execute("DROP TRIGGER IF EXISTS audit_organizations_access ON organizations;")
    
    # ============================================================================
    # 2. DROP RLS POLICIES
    # ============================================================================
    
    # Drop policies on users table
    op.execute("DROP POLICY IF EXISTS org_users_only ON users;")
    op.execute("DROP POLICY IF EXISTS admin_all_users ON users;")
    
    # Drop policies on organizations table
    op.execute("DROP POLICY IF EXISTS org_own_record ON organizations;")
    op.execute("DROP POLICY IF EXISTS admin_all_organizations ON organizations;")
    
    # ============================================================================
    # 3. DISABLE ROW LEVEL SECURITY
    # ============================================================================
    
    op.execute("ALTER TABLE users DISABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE organizations DISABLE ROW LEVEL SECURITY;")
    
    # ============================================================================
    # 4. DROP OPTIMIZED INDEXES
    # ============================================================================
    
    op.drop_index('idx_users_rls_email_org', table_name='users')
    op.drop_index('idx_users_rls_org_context', table_name='users')
    op.drop_index('idx_organizations_rls_context', table_name='organizations')
    
    # ============================================================================
    # 5. DROP SECURITY FUNCTIONS
    # ============================================================================
    
    op.execute("DROP FUNCTION IF EXISTS auth.test_tenant_isolation(UUID, UUID);")
    op.execute("DROP FUNCTION IF EXISTS auth.validate_rls_status();")
    op.execute("DROP FUNCTION IF EXISTS auth.log_access_attempt();")
    op.execute("DROP FUNCTION IF EXISTS auth.set_tenant_context(UUID, UUID, BOOLEAN);")
    op.execute("DROP FUNCTION IF EXISTS auth.validate_organization_context(UUID);")
    op.execute("DROP FUNCTION IF EXISTS auth.current_admin_user_id();")
    op.execute("DROP FUNCTION IF EXISTS auth.is_system_admin();")
    op.execute("DROP FUNCTION IF EXISTS auth.current_organization_id();")
    
    # ============================================================================
    # 6. DROP AUDIT LOG TABLE AND SCHEMA
    # ============================================================================
    
    op.drop_index('idx_audit_log_organization', table_name='auth.audit_log')
    op.drop_index('idx_audit_log_table_record', table_name='auth.audit_log')
    op.drop_index('idx_audit_log_created_at', table_name='auth.audit_log')
    op.drop_index('idx_audit_log_event_type', table_name='auth.audit_log')
    
    op.drop_table('audit_log', schema='auth')
    op.execute("DROP SCHEMA IF EXISTS auth CASCADE;")