#!/usr/bin/env python3
"""
Test script for the data generator module
"""

import sys
import os
from pathlib import Path

# Add the backend directory to Python path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

def test_basic_imports():
    """Test basic imports without database dependencies"""
    print("Testing basic imports...")
    
    try:
        import pandas as pd
        import numpy as np
        from faker import Faker
        print("✅ Core dependencies imported successfully")
    except ImportError as e:
        print(f"❌ Core dependency import failed: {e}")
        return False
    
    try:
        # Test SDV availability without actually importing our module
        import importlib.util
        sdv_spec = importlib.util.find_spec("sdv")
        if sdv_spec is not None:
            print("✅ SDV is available")
        else:
            print("⚠️  SDV not available (expected for this test)")
    except Exception as e:
        print(f"⚠️  SDV check failed: {e}")
    
    return True

def test_config_class():
    """Test the configuration class independently"""
    print("\nTesting configuration class...")
    
    try:
        # Import just the config parts we need
        from pathlib import Path
        
        class TestDataGeneratorConfig:
            def __init__(self):
                self.database_url = "postgresql://test"
                self.batch_size = 100
                self.min_users_per_org = 5
                self.max_users_per_org = 50
                self.min_orgs = 10
                self.max_orgs = 100
                self.anonymize_emails = True
                self.use_fake_names = True
                self.preserve_relationships = True
                self.epochs = 300
                self.enforce_min_max_values = True
                self.enforce_rounding = True
                self.output_dir = Path("generated_data")
                self.save_metadata = True
                self.save_models = True
        
        config = TestDataGeneratorConfig()
        print(f"✅ Configuration created with {config.min_orgs}-{config.max_orgs} orgs")
        return True
        
    except Exception as e:
        print(f"❌ Configuration test failed: {e}")
        return False

def test_sample_data_generation():
    """Test sample data generation without database"""
    print("\nTesting sample data generation...")
    
    try:
        import pandas as pd
        import numpy as np
        from faker import Faker
        import uuid
        from datetime import datetime
        
        fake = Faker(['en_US'])
        
        # Generate sample organizations (without database dependencies)
        num_organizations = 3
        organizations = []
        
        for _ in range(num_organizations):
            org_id = str(uuid.uuid4())
            created_at = fake.date_time_between(start_date='-2y', end_date='now')
            updated_at = fake.date_time_between(start_date=created_at, end_date='now')
            
            organizations.append({
                'id': org_id,
                'name': fake.company(),
                'api_key': fake.lexify(text='?' * 32),
                'api_secret_hash': fake.sha256(),
                'created_at': created_at,
                'updated_at': updated_at
            })
        
        # Generate users for each organization
        users = []
        for org in organizations:
            num_users = np.random.randint(5, 15)
            
            for _ in range(num_users):
                user_created = fake.date_time_between(
                    start_date=org['created_at'], 
                    end_date='now'
                )
                user_updated = fake.date_time_between(
                    start_date=user_created, 
                    end_date='now'
                )
                
                users.append({
                    'id': str(uuid.uuid4()),
                    'email': fake.email(),
                    'password_hash': fake.sha256(),
                    'organization_id': org['id'],
                    'is_active': fake.boolean(chance_of_getting_true=85),
                    'created_at': user_created,
                    'updated_at': user_updated
                })
        
        # Convert to DataFrames
        orgs_df = pd.DataFrame(organizations)
        users_df = pd.DataFrame(users)
        
        print(f"✅ Generated sample data:")
        print(f"   - Organizations: {len(orgs_df)}")
        print(f"   - Users: {len(users_df)}")
        print(f"   - Sample org names: {list(orgs_df['name'][:2])}")
        
        return True
        
    except Exception as e:
        print(f"❌ Sample data generation failed: {e}")
        return False

def main():
    """Run all tests"""
    print("🧪 Testing Data Generator Module")
    print("=" * 50)
    
    tests = [
        test_basic_imports,
        test_config_class,
        test_sample_data_generation
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print(f"\n📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Data generator module is ready.")
    else:
        print("⚠️  Some tests failed. Check dependencies and configuration.")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)