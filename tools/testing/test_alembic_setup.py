#!/usr/bin/env python3
"""
Test script for Alembic database migration setup.

This script validates that all components of the Alembic setup are working correctly:
- Configuration loading
- Model imports
- Migration generation
- SQL output validation
"""

import sys
import subprocess
from pathlib import Path

def test_configuration():
    """Test that all configuration components load correctly."""
    print("🧪 Testing configuration loading...")
    
    try:
        # Test imports
        from alembic.config import Config
        from app.models import Base
        from app.core import settings
        
        # Test alembic config
        config = Config('alembic.ini')
        print("  ✅ Alembic configuration loaded")
        
        # Test models
        tables = list(Base.metadata.tables.keys())
        expected_tables = ['organizations', 'users']
        
        for table in expected_tables:
            assert table in tables, f"Missing table: {table}"
        
        print(f"  ✅ Models loaded ({len(tables)} tables: {', '.join(tables)})")
        
        # Test settings
        assert settings.database_url.startswith('postgresql'), "Invalid database URL"
        print(f"  ✅ Settings loaded (DB: {settings.database_url.split('@')[0]}@...)")
        
        return True
        
    except Exception as e:
        print(f"  ❌ Configuration test failed: {e}")
        return False


def test_migration_sql():
    """Test that migrations can generate SQL correctly."""
    print("\n🧪 Testing migration SQL generation...")
    
    try:
        # Test upgrade SQL
        result = subprocess.run(
            ['alembic', 'upgrade', 'head', '--sql'],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            print(f"  ❌ Upgrade SQL failed: {result.stderr}")
            return False
        
        upgrade_sql = result.stdout
        
        # Validate upgrade SQL contains expected elements
        expected_elements = [
            'CREATE TABLE organizations',
            'CREATE TABLE users',
            'CREATE INDEX idx_user_org_email',
            'CREATE INDEX idx_org_name_active',
            'FOREIGN KEY(organization_id) REFERENCES organizations',
            'update_updated_at_column()'
        ]
        
        for element in expected_elements:
            if element not in upgrade_sql:
                print(f"  ❌ Missing element in upgrade SQL: {element}")
                return False
        
        print("  ✅ Upgrade SQL generated successfully")
        
        # Test downgrade SQL
        result = subprocess.run(
            ['alembic', 'downgrade', '001:base', '--sql'],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            print(f"  ❌ Downgrade SQL failed: {result.stderr}")
            return False
        
        downgrade_sql = result.stdout
        
        # Validate downgrade SQL contains expected elements
        expected_elements = [
            'DROP TABLE users',
            'DROP TABLE organizations',
            'DROP TRIGGER',
            'DROP FUNCTION'
        ]
        
        for element in expected_elements:
            if element not in downgrade_sql:
                print(f"  ❌ Missing element in downgrade SQL: {element}")
                return False
        
        print("  ✅ Downgrade SQL generated successfully")
        
        return True
        
    except subprocess.TimeoutExpired:
        print("  ❌ Migration SQL test timed out")
        return False
    except Exception as e:
        print(f"  ❌ Migration SQL test failed: {e}")
        return False


def test_alembic_commands():
    """Test that basic Alembic commands work."""
    print("\n🧪 Testing Alembic commands...")
    
    commands_to_test = [
        (['alembic', '--help'], "Help command"),
        (['alembic', 'history'], "History command"),
        (['alembic', 'heads'], "Heads command"),
    ]
    
    for cmd, description in commands_to_test:
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0:
                print(f"  ❌ {description} failed: {result.stderr}")
                return False
            
            print(f"  ✅ {description} works")
            
        except subprocess.TimeoutExpired:
            print(f"  ❌ {description} timed out")
            return False
        except Exception as e:
            print(f"  ❌ {description} failed: {e}")
            return False
    
    return True


def test_utilities():
    """Test the alembic_utils.py utilities."""
    print("\n🧪 Testing utility functions...")
    
    try:
        # Import utilities
        import alembic_utils
        
        # Test configuration function
        config = alembic_utils.get_alembic_config()
        assert config is not None, "Failed to get Alembic config"
        print("  ✅ Alembic config utility works")
        
        # Test CLI is available
        from alembic_utils import cli
        assert cli is not None, "CLI not available"
        print("  ✅ Utility CLI available")
        
        return True
        
    except Exception as e:
        print(f"  ❌ Utilities test failed: {e}")
        return False


def test_file_structure():
    """Test that all required files exist."""
    print("\n🧪 Testing file structure...")
    
    required_files = [
        'alembic.ini',
        'alembic/env.py',
        'alembic/script.py.mako',
        'alembic/versions/001_initial_schema.py',
        'alembic_utils.py',
        'app/models.py',
        'app/core.py'
    ]
    
    for file_path in required_files:
        if not Path(file_path).exists():
            print(f"  ❌ Missing file: {file_path}")
            return False
        print(f"  ✅ Found: {file_path}")
    
    return True


def main():
    """Run all tests."""
    print("🚀 Starting Alembic setup tests...\n")
    
    tests = [
        ("File Structure", test_file_structure),
        ("Configuration", test_configuration),
        ("Alembic Commands", test_alembic_commands),
        ("Migration SQL", test_migration_sql),
        ("Utilities", test_utilities),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"📋 Running {test_name} test...")
        success = test_func()
        results.append((test_name, success))
        
        if success:
            print(f"✅ {test_name} test passed\n")
        else:
            print(f"❌ {test_name} test failed\n")
    
    # Summary
    print("=" * 50)
    print("📊 TEST SUMMARY")
    print("=" * 50)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\n🎯 Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Alembic setup is ready.")
        return 0
    else:
        print("💥 Some tests failed. Check the output above for details.")
        return 1


if __name__ == '__main__':
    sys.exit(main())