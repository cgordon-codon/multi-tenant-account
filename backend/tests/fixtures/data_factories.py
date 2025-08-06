"""
Data factories for generating test data using Factory Boy and Faker.

Provides:
- Organization factories
- User factories
- SDV data generation testing
- Bulk data creation utilities
- Realistic test data generation
"""

import factory
import factory.fuzzy
from faker import Faker
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import uuid
import pytest

from app.models import Organization, User
from tests.test_config import get_test_config

fake = Faker()


class OrganizationFactory(factory.alchemy.SQLAlchemyModelFactory):
    """Factory for creating Organization instances."""
    
    class Meta:
        model = Organization
        sqlalchemy_session_persistence = "commit"
    
    id = factory.LazyFunction(lambda: str(uuid.uuid4()))
    name = factory.Faker("company")
    description = factory.Faker("catch_phrase")
    api_key = factory.LazyFunction(lambda: fake.sha256()[:32])
    api_secret = factory.LazyFunction(lambda: fake.sha256()[:64])
    is_active = True
    created_at = factory.LazyFunction(datetime.utcnow)
    updated_at = factory.LazyFunction(datetime.utcnow)


class UserFactory(factory.alchemy.SQLAlchemyModelFactory):
    """Factory for creating User instances."""
    
    class Meta:
        model = User
        sqlalchemy_session_persistence = "commit"
    
    id = factory.LazyFunction(lambda: str(uuid.uuid4()))
    email = factory.Faker("email")
    hashed_password = factory.LazyFunction(lambda: fake.sha256())
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    is_active = True
    is_superuser = False
    created_at = factory.LazyFunction(datetime.utcnow)
    updated_at = factory.LazyFunction(datetime.utcnow)
    
    # Foreign key relationship
    organization = factory.SubFactory(OrganizationFactory)


class AdminUserFactory(UserFactory):
    """Factory for creating admin users."""
    
    is_superuser = True
    email = factory.Sequence(lambda n: f"admin{n}@test.example.com")
    organization = None  # Admins don't belong to specific organizations


class TenantUserFactory(UserFactory):
    """Factory for creating tenant users."""
    
    is_superuser = False
    email = factory.Sequence(lambda n: f"user{n}@test.example.com")


@pytest.fixture
def organization_factory():
    """Provide organization factory."""
    return OrganizationFactory


@pytest.fixture
def user_factory():
    """Provide user factory."""
    return UserFactory


@pytest.fixture
def admin_user_factory():
    """Provide admin user factory."""
    return AdminUserFactory


@pytest.fixture
def tenant_user_factory():
    """Provide tenant user factory."""
    return TenantUserFactory


@pytest.fixture
def test_data_generator():
    """Comprehensive test data generator."""
    
    class TestDataGenerator:
        def __init__(self, db_session):
            self.db = db_session
            self.fake = Faker()
        
        def create_organizations(self, count: int = 5) -> List[Organization]:
            """Create multiple test organizations."""
            organizations = []
            for _ in range(count):
                org = OrganizationFactory.build()
                self.db.add(org)
                organizations.append(org)
            
            self.db.commit()
            return organizations
        
        def create_users_for_organization(self, organization: Organization, 
                                        count: int = 10, 
                                        admin_count: int = 1) -> List[User]:
            """Create users for a specific organization."""
            users = []
            
            # Create admin users
            for _ in range(admin_count):
                user = AdminUserFactory.build(organization=organization)
                self.db.add(user)
                users.append(user)
            
            # Create regular users
            for _ in range(count):
                user = TenantUserFactory.build(organization=organization)
                self.db.add(user)
                users.append(user)
            
            self.db.commit()
            return users
        
        def create_complete_test_scenario(self, org_count: int = 3, 
                                        users_per_org: int = 10) -> Dict[str, Any]:
            """Create complete test scenario with organizations and users."""
            scenario = {
                "organizations": [],
                "users": [],
                "admin_users": [],
            }
            
            # Create organizations
            for _ in range(org_count):
                org = OrganizationFactory.build()
                self.db.add(org)
                scenario["organizations"].append(org)
                
                # Create users for each organization
                users = self.create_users_for_organization(org, users_per_org, 1)
                scenario["users"].extend([u for u in users if not u.is_superuser])
                scenario["admin_users"].extend([u for u in users if u.is_superuser])
            
            self.db.commit()
            return scenario
        
        def create_user_with_profile(self, organization: Organization = None, 
                                   **overrides) -> User:
            """Create user with detailed profile information."""
            profile_data = {
                "first_name": self.fake.first_name(),
                "last_name": self.fake.last_name(),
                "email": self.fake.email(),
                "is_active": True,
                "is_superuser": False,
            }
            profile_data.update(overrides)
            
            if organization:
                user = TenantUserFactory.build(organization=organization, **profile_data)
            else:
                user = UserFactory.build(**profile_data)
            
            self.db.add(user)
            self.db.commit()
            return user
        
        def create_organization_with_api_credentials(self, **overrides) -> Organization:
            """Create organization with valid API credentials."""
            org_data = {
                "name": self.fake.company(),
                "description": self.fake.catch_phrase(),
                "api_key": self.fake.sha256()[:32],
                "api_secret": self.fake.sha256()[:64],
                "is_active": True,
            }
            org_data.update(overrides)
            
            org = OrganizationFactory.build(**org_data)
            self.db.add(org)
            self.db.commit()
            return org
        
        def generate_bulk_test_data(self, organizations: int = 10, 
                                  users_per_org: int = 50) -> Dict[str, int]:
            """Generate bulk test data for performance testing."""
            stats = {"organizations": 0, "users": 0}
            
            for _ in range(organizations):
                org = OrganizationFactory.build()
                self.db.add(org)
                stats["organizations"] += 1
                
                # Batch insert users
                users = []
                for _ in range(users_per_org):
                    user = TenantUserFactory.build(organization=org)
                    users.append(user)
                    stats["users"] += 1
                
                self.db.add_all(users)
            
            self.db.commit()
            return stats
        
        def cleanup_all_test_data(self):
            """Clean up all generated test data."""
            self.db.query(User).delete()
            self.db.query(Organization).delete()
            self.db.commit()
    
    return TestDataGenerator


@pytest.fixture
def sdv_test_data_generator():
    """SDV-specific test data generator."""
    
    class SDVTestDataGenerator:
        def __init__(self):
            self.fake = Faker()
        
        def generate_tabular_data(self, rows: int = 1000, 
                                columns: List[str] = None) -> Dict[str, Any]:
            """Generate tabular data for SDV testing."""
            import pandas as pd
            
            if columns is None:
                columns = ["id", "name", "email", "age", "salary", "department"]
            
            data = []
            for i in range(rows):
                row = {
                    "id": i + 1,
                    "name": self.fake.name(),
                    "email": self.fake.email(),
                    "age": self.fake.random_int(min=18, max=65),
                    "salary": self.fake.random_int(min=30000, max=150000),
                    "department": self.fake.random_element(
                        elements=["Engineering", "Sales", "Marketing", "HR", "Finance"]
                    ),
                }
                data.append(row)
            
            return pd.DataFrame(data)
        
        def generate_time_series_data(self, days: int = 365) -> Dict[str, Any]:
            """Generate time series data for SDV testing."""
            import pandas as pd
            
            start_date = datetime.now() - timedelta(days=days)
            dates = [start_date + timedelta(days=i) for i in range(days)]
            
            data = []
            for date in dates:
                row = {
                    "date": date,
                    "user_id": self.fake.random_int(min=1, max=1000),
                    "metric_value": self.fake.random_int(min=0, max=100),
                    "category": self.fake.random_element(
                        elements=["A", "B", "C", "D"]
                    ),
                }
                data.append(row)
            
            return pd.DataFrame(data)
        
        def generate_relational_data(self) -> Dict[str, Any]:
            """Generate relational data for SDV testing."""
            import pandas as pd
            
            # Parent table
            parents = []
            for i in range(100):
                parent = {
                    "parent_id": i + 1,
                    "parent_name": self.fake.company(),
                    "parent_type": self.fake.random_element(
                        elements=["Type A", "Type B", "Type C"]
                    ),
                }
                parents.append(parent)
            
            # Child table
            children = []
            for i in range(500):
                child = {
                    "child_id": i + 1,
                    "parent_id": self.fake.random_int(min=1, max=100),
                    "child_name": self.fake.name(),
                    "child_value": self.fake.random_int(min=1, max=1000),
                }
                children.append(child)
            
            return {
                "parents": pd.DataFrame(parents),
                "children": pd.DataFrame(children),
            }
        
        def create_test_metadata(self, data_type: str = "tabular") -> Dict[str, Any]:
            """Create test metadata for SDV configuration."""
            metadata_configs = {
                "tabular": {
                    "primary_key": "id",
                    "columns": {
                        "id": {"sdtype": "id"},
                        "name": {"sdtype": "categorical"},
                        "email": {"sdtype": "email"},
                        "age": {"sdtype": "numerical", "computer_representation": "Int64"},
                        "salary": {"sdtype": "numerical", "computer_representation": "Float"},
                        "department": {"sdtype": "categorical"},
                    }
                },
                "time_series": {
                    "sequence_key": "user_id",
                    "sequence_index": "date",
                    "columns": {
                        "user_id": {"sdtype": "id"},
                        "date": {"sdtype": "datetime"},
                        "metric_value": {"sdtype": "numerical"},
                        "category": {"sdtype": "categorical"},
                    }
                },
                "relational": {
                    "tables": {
                        "parents": {
                            "primary_key": "parent_id",
                            "columns": {
                                "parent_id": {"sdtype": "id"},
                                "parent_name": {"sdtype": "categorical"},
                                "parent_type": {"sdtype": "categorical"},
                            }
                        },
                        "children": {
                            "primary_key": "child_id",
                            "columns": {
                                "child_id": {"sdtype": "id"},
                                "parent_id": {"sdtype": "id"},
                                "child_name": {"sdtype": "categorical"},
                                "child_value": {"sdtype": "numerical"},
                            }
                        }
                    },
                    "relationships": [
                        {
                            "parent_table_name": "parents",
                            "child_table_name": "children",
                            "parent_primary_key": "parent_id",
                            "child_foreign_key": "parent_id"
                        }
                    ]
                }
            }
            
            return metadata_configs.get(data_type, metadata_configs["tabular"])
    
    return SDVTestDataGenerator()


@pytest.fixture
def performance_data_generator():
    """Data generator for performance testing."""
    
    class PerformanceDataGenerator:
        def __init__(self, db_session):
            self.db = db_session
            self.fake = Faker()
        
        def generate_large_dataset(self, org_count: int = 100, 
                                 users_per_org: int = 1000) -> Dict[str, int]:
            """Generate large dataset for performance testing."""
            stats = {"organizations": 0, "users": 0}
            
            # Use batch processing for better performance
            batch_size = 1000
            
            # Create organizations in batches
            for batch_start in range(0, org_count, batch_size):
                batch_end = min(batch_start + batch_size, org_count)
                org_batch = []
                
                for _ in range(batch_end - batch_start):
                    org = OrganizationFactory.build()
                    org_batch.append(org)
                    stats["organizations"] += 1
                
                self.db.add_all(org_batch)
                self.db.commit()
                
                # Create users for each organization in this batch
                for org in org_batch:
                    user_batch = []
                    for _ in range(users_per_org):
                        user = TenantUserFactory.build(organization=org)
                        user_batch.append(user)
                        stats["users"] += 1
                    
                    self.db.add_all(user_batch)
                    self.db.commit()
            
            return stats
        
        def simulate_concurrent_data_creation(self, concurrent_count: int = 10) -> List[Dict[str, Any]]:
            """Simulate concurrent data creation for testing."""
            import threading
            import time
            
            results = []
            
            def create_data_worker(worker_id: int):
                start_time = time.time()
                
                # Create organization
                org = OrganizationFactory.build()
                self.db.add(org)
                self.db.commit()
                
                # Create users
                users = []
                for _ in range(10):
                    user = TenantUserFactory.build(organization=org)
                    users.append(user)
                
                self.db.add_all(users)
                self.db.commit()
                
                end_time = time.time()
                
                results.append({
                    "worker_id": worker_id,
                    "duration": end_time - start_time,
                    "organizations_created": 1,
                    "users_created": len(users),
                })
            
            # Start concurrent workers
            threads = []
            for i in range(concurrent_count):
                thread = threading.Thread(target=create_data_worker, args=(i,))
                threads.append(thread)
                thread.start()
            
            # Wait for all workers to complete
            for thread in threads:
                thread.join()
            
            return results
    
    return PerformanceDataGenerator