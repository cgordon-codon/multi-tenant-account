"""
Testing utility functions and helpers.

Provides:
- Common test data generators
- API testing utilities
- Database testing helpers
- File and data manipulation utilities
- Performance testing helpers
"""

import json
import time
import uuid
import random
import string
from typing import Dict, Any, List, Optional, Union
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import csv
import pandas as pd
from faker import Faker

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import text

fake = Faker()


class TestDataGenerator:
    """Generate test data for various scenarios."""
    
    @staticmethod
    def generate_organization_data(**overrides) -> Dict[str, Any]:
        """Generate organization test data."""
        data = {
            "name": fake.company(),
            "description": fake.catch_phrase(),
            "contact_email": fake.email(),
            "phone": fake.phone_number(),
            "address": fake.address(),
            "website": fake.url(),
            "industry": fake.random_element([
                "Technology", "Healthcare", "Finance", "Education", 
                "Manufacturing", "Retail", "Consulting"
            ]),
            "size": fake.random_element(["Small", "Medium", "Large", "Enterprise"]),
            "timezone": fake.timezone(),
            "currency": fake.currency_code(),
        }
        data.update(overrides)
        return data
    
    @staticmethod
    def generate_user_data(**overrides) -> Dict[str, Any]:
        """Generate user test data."""
        data = {
            "email": fake.email(),
            "password": "TestPassword123!",
            "first_name": fake.first_name(),
            "last_name": fake.last_name(),
            "phone": fake.phone_number(),
            "job_title": fake.job(),
            "department": fake.random_element([
                "Engineering", "Sales", "Marketing", "HR", "Finance", "Operations"
            ]),
            "date_of_birth": fake.date_of_birth(minimum_age=18, maximum_age=80),
            "hire_date": fake.date_between(start_date="-5y", end_date="today"),
            "salary": fake.random_int(min=30000, max=200000),
            "address": fake.address(),
            "emergency_contact": fake.name(),
            "emergency_phone": fake.phone_number(),
        }
        data.update(overrides)
        return data
    
    @staticmethod
    def generate_api_credentials() -> Dict[str, str]:
        """Generate API credentials for testing."""
        return {
            "api_key": fake.sha256()[:32],
            "api_secret": fake.sha256()[:64],
        }
    
    @staticmethod
    def generate_bulk_users(count: int, organization_id: str = None) -> List[Dict[str, Any]]:
        """Generate bulk user data."""
        users = []
        for _ in range(count):
            user_data = TestDataGenerator.generate_user_data()
            if organization_id:
                user_data["organization_id"] = organization_id
            users.append(user_data)
        return users
    
    @staticmethod
    def generate_csv_data(rows: int = 1000, columns: List[str] = None) -> str:
        """Generate CSV data for testing."""
        if columns is None:
            columns = ["id", "name", "email", "age", "salary", "department", "hire_date"]
        
        data = []
        for i in range(rows):
            row = {
                "id": i + 1,
                "name": fake.name(),
                "email": fake.email(),
                "age": fake.random_int(min=22, max=65),
                "salary": fake.random_int(min=30000, max=150000),
                "department": fake.random_element([
                    "Engineering", "Sales", "Marketing", "HR", "Finance"
                ]),
                "hire_date": fake.date_between(start_date="-10y", end_date="today").isoformat(),
            }
            data.append(row)
        
        # Convert to CSV string
        output = []
        output.append(",".join(columns))
        
        for row in data:
            csv_row = [str(row.get(col, "")) for col in columns]
            output.append(",".join(csv_row))
        
        return "\n".join(output)
    
    @staticmethod
    def create_test_file(content: str, file_extension: str = ".csv", prefix: str = "test_") -> Path:
        """Create temporary test file."""
        with tempfile.NamedTemporaryFile(
            mode='w', 
            suffix=file_extension, 
            prefix=prefix,
            delete=False
        ) as f:
            f.write(content)
            return Path(f.name)


class APITestHelper:
    """Helper utilities for API testing."""
    
    def __init__(self, client: TestClient):
        self.client = client
        self.auth_token = None
        self.api_credentials = None
    
    def authenticate_user(self, email: str, password: str) -> Dict[str, Any]:
        """Authenticate user and store token."""
        response = self.client.post("/auth/login", data={
            "username": email,
            "password": password
        })
        
        if response.status_code == 200:
            token_data = response.json()
            self.auth_token = token_data["access_token"]
            self.client.headers.update({
                "Authorization": f"Bearer {self.auth_token}"
            })
            return token_data
        else:
            raise Exception(f"Authentication failed: {response.text}")
    
    def set_api_credentials(self, api_key: str, api_secret: str):
        """Set API credentials for requests."""
        self.api_credentials = {"api_key": api_key, "api_secret": api_secret}
        self.client.headers.update({
            "X-API-Key": api_key,
            "X-API-Secret": api_secret
        })
    
    def clear_auth(self):
        """Clear authentication headers."""
        headers_to_remove = ["Authorization", "X-API-Key", "X-API-Secret"]
        for header in headers_to_remove:
            self.client.headers.pop(header, None)
        self.auth_token = None
        self.api_credentials = None
    
    def create_organization(self, org_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """Create test organization."""
        if org_data is None:
            org_data = TestDataGenerator.generate_organization_data()
        
        response = self.client.post("/api/v1/organizations/", json=org_data)
        
        if response.status_code == 201:
            return response.json()
        else:
            raise Exception(f"Organization creation failed: {response.text}")
    
    def create_user(self, organization_id: str, user_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """Create test user."""
        if user_data is None:
            user_data = TestDataGenerator.generate_user_data()
        
        response = self.client.post(
            f"/api/v1/organizations/{organization_id}/users/",
            json=user_data
        )
        
        if response.status_code == 201:
            return response.json()
        else:
            raise Exception(f"User creation failed: {response.text}")
    
    def assert_response_status(self, response, expected_status: int, message: str = None):
        """Assert response status with detailed error info."""
        if response.status_code != expected_status:
            error_msg = f"Expected status {expected_status}, got {response.status_code}"
            if message:
                error_msg = f"{message}: {error_msg}"
            error_msg += f"\nResponse: {response.text}"
            raise AssertionError(error_msg)
    
    def assert_response_contains(self, response, key: str, expected_value: Any = None):
        """Assert response contains specific key/value."""
        data = response.json()
        
        if key not in data:
            raise AssertionError(f"Response missing key '{key}': {data}")
        
        if expected_value is not None and data[key] != expected_value:
            raise AssertionError(
                f"Key '{key}' has value '{data[key]}', expected '{expected_value}'"
            )
    
    def paginate_all_results(self, endpoint: str, page_size: int = 50) -> List[Dict[str, Any]]:
        """Get all paginated results from an endpoint."""
        all_items = []
        page = 1
        
        while True:
            response = self.client.get(
                f"{endpoint}?page={page}&size={page_size}"
            )
            
            if response.status_code != 200:
                break
            
            data = response.json()
            items = data.get("items", [])
            
            if not items:
                break
            
            all_items.extend(items)
            
            # Check if we've reached the end
            if len(items) < page_size:
                break
            
            page += 1
        
        return all_items
    
    def wait_for_async_operation(self, operation_id: str, 
                                timeout: int = 60, 
                                check_interval: int = 2) -> Dict[str, Any]:
        """Wait for async operation to complete."""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            response = self.client.get(f"/api/v1/operations/{operation_id}")
            
            if response.status_code == 200:
                operation_data = response.json()
                status = operation_data.get("status")
                
                if status in ["completed", "success"]:
                    return operation_data
                elif status in ["failed", "error"]:
                    raise Exception(f"Operation failed: {operation_data}")
            
            time.sleep(check_interval)
        
        raise TimeoutError(f"Operation {operation_id} did not complete within {timeout} seconds")


class DatabaseTestHelper:
    """Helper utilities for database testing."""
    
    def __init__(self, db_session: Session):
        self.db = db_session
    
    def count_records(self, table_name: str, where_clause: str = None) -> int:
        """Count records in a table."""
        query = f"SELECT COUNT(*) FROM {table_name}"
        if where_clause:
            query += f" WHERE {where_clause}"
        
        result = self.db.execute(text(query))
        return result.scalar()
    
    def insert_test_data(self, table_name: str, data: List[Dict[str, Any]]):
        """Insert test data into table."""
        if not data:
            return
        
        columns = list(data[0].keys())
        placeholders = ", ".join([f":{col}" for col in columns])
        
        query = f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({placeholders})"
        
        for row in data:
            self.db.execute(text(query), row)
        
        self.db.commit()
    
    def truncate_table(self, table_name: str):
        """Truncate table data."""
        self.db.execute(text(f"TRUNCATE TABLE {table_name} CASCADE"))
        self.db.commit()
    
    def get_table_columns(self, table_name: str) -> List[str]:
        """Get column names for a table."""
        query = """
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name = :table_name
        ORDER BY ordinal_position
        """
        
        result = self.db.execute(text(query), {"table_name": table_name})
        return [row[0] for row in result]
    
    def check_foreign_key_constraints(self, table_name: str) -> List[Dict[str, str]]:
        """Check foreign key constraints for a table."""
        query = """
        SELECT
            tc.constraint_name,
            tc.table_name,
            kcu.column_name,
            ccu.table_name AS foreign_table_name,
            ccu.column_name AS foreign_column_name
        FROM
            information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
              ON tc.constraint_name = kcu.constraint_name
              AND tc.table_schema = kcu.table_schema
            JOIN information_schema.constraint_column_usage AS ccu
              ON ccu.constraint_name = tc.constraint_name
              AND ccu.table_schema = tc.table_schema
        WHERE tc.constraint_type = 'FOREIGN KEY'
          AND tc.table_name = :table_name
        """
        
        result = self.db.execute(text(query), {"table_name": table_name})
        return [dict(row) for row in result]
    
    def simulate_database_error(self, error_type: str = "connection"):
        """Simulate database error for testing."""
        if error_type == "connection":
            # Simulate connection loss
            self.db.execute(text("SELECT pg_terminate_backend(pg_backend_pid())"))
        elif error_type == "timeout":
            # Simulate timeout
            self.db.execute(text("SELECT pg_sleep(30)"))
        elif error_type == "deadlock":
            # This would require more complex setup
            pass
    
    def create_test_indexes(self, table_name: str, columns: List[str]):
        """Create test indexes for performance testing."""
        for i, column in enumerate(columns):
            index_name = f"test_idx_{table_name}_{column}_{i}"
            query = f"CREATE INDEX IF NOT EXISTS {index_name} ON {table_name} ({column})"
            self.db.execute(text(query))
        
        self.db.commit()
    
    def analyze_query_performance(self, query: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Analyze query performance."""
        explain_query = f"EXPLAIN ANALYZE {query}"
        
        start_time = time.time()
        result = self.db.execute(text(explain_query), params or {})
        end_time = time.time()
        
        execution_plan = [row[0] for row in result]
        
        return {
            "execution_time": end_time - start_time,
            "execution_plan": execution_plan,
            "query": query,
            "params": params
        }


class PerformanceTestHelper:
    """Helper utilities for performance testing."""
    
    @staticmethod
    def measure_execution_time(func, *args, **kwargs) -> Dict[str, Any]:
        """Measure function execution time."""
        start_time = time.time()
        start_memory = PerformanceTestHelper._get_memory_usage()
        
        try:
            result = func(*args, **kwargs)
            success = True
            error = None
        except Exception as e:
            result = None
            success = False
            error = str(e)
        
        end_time = time.time()
        end_memory = PerformanceTestHelper._get_memory_usage()
        
        return {
            "execution_time": end_time - start_time,
            "memory_used": end_memory - start_memory,
            "success": success,
            "error": error,
            "result": result
        }
    
    @staticmethod
    def _get_memory_usage() -> int:
        """Get current memory usage in bytes."""
        try:
            import psutil
            import os
            process = psutil.Process(os.getpid())
            return process.memory_info().rss
        except ImportError:
            return 0
    
    @staticmethod
    def run_load_test(func, num_iterations: int, concurrent: bool = False) -> Dict[str, Any]:
        """Run load test on a function."""
        execution_times = []
        errors = []
        
        if concurrent:
            import concurrent.futures
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                futures = [executor.submit(func) for _ in range(num_iterations)]
                
                for future in concurrent.futures.as_completed(futures):
                    try:
                        start_time = time.time()
                        future.result()
                        end_time = time.time()
                        execution_times.append(end_time - start_time)
                    except Exception as e:
                        errors.append(str(e))
        else:
            for _ in range(num_iterations):
                try:
                    start_time = time.time()
                    func()
                    end_time = time.time()
                    execution_times.append(end_time - start_time)
                except Exception as e:
                    errors.append(str(e))
        
        if execution_times:
            avg_time = sum(execution_times) / len(execution_times)
            min_time = min(execution_times)
            max_time = max(execution_times)
        else:
            avg_time = min_time = max_time = 0
        
        return {
            "total_iterations": num_iterations,
            "successful_iterations": len(execution_times),
            "failed_iterations": len(errors),
            "average_time": avg_time,
            "min_time": min_time,
            "max_time": max_time,
            "errors": errors
        }
    
    @staticmethod
    def assert_performance_threshold(measurement: Dict[str, Any], 
                                   max_time: float, 
                                   max_memory: int = None):
        """Assert performance meets threshold requirements."""
        if measurement["execution_time"] > max_time:
            raise AssertionError(
                f"Execution time {measurement['execution_time']:.3f}s exceeds threshold {max_time}s"
            )
        
        if max_memory and measurement["memory_used"] > max_memory:
            raise AssertionError(
                f"Memory usage {measurement['memory_used']} bytes exceeds threshold {max_memory} bytes"
            )


class FileTestHelper:
    """Helper utilities for file testing."""
    
    @staticmethod
    def create_temp_directory() -> Path:
        """Create temporary directory for testing."""
        temp_dir = Path(tempfile.mkdtemp())
        return temp_dir
    
    @staticmethod
    def create_test_csv(file_path: Path, rows: int = 100, columns: List[str] = None):
        """Create test CSV file."""
        if columns is None:
            columns = ["id", "name", "value", "category", "date"]
        
        with open(file_path, 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(columns)
            
            for i in range(rows):
                row = [
                    i + 1,
                    fake.name(),
                    fake.random_int(min=1, max=1000),
                    fake.random_element(["A", "B", "C", "D"]),
                    fake.date().isoformat()
                ]
                writer.writerow(row)
    
    @staticmethod
    def create_test_json(file_path: Path, data: Dict[str, Any]):
        """Create test JSON file."""
        with open(file_path, 'w') as jsonfile:
            json.dump(data, jsonfile, indent=2, default=str)
    
    @staticmethod
    def validate_csv_structure(file_path: Path, 
                             expected_columns: List[str] = None,
                             min_rows: int = 0) -> Dict[str, Any]:
        """Validate CSV file structure."""
        try:
            df = pd.read_csv(file_path)
            
            validation_result = {
                "valid": True,
                "row_count": len(df),
                "column_count": len(df.columns),
                "columns": list(df.columns),
                "errors": []
            }
            
            if expected_columns:
                missing_columns = set(expected_columns) - set(df.columns)
                if missing_columns:
                    validation_result["valid"] = False
                    validation_result["errors"].append(
                        f"Missing columns: {missing_columns}"
                    )
            
            if len(df) < min_rows:
                validation_result["valid"] = False
                validation_result["errors"].append(
                    f"Expected at least {min_rows} rows, got {len(df)}"
                )
            
            return validation_result
            
        except Exception as e:
            return {
                "valid": False,
                "error": str(e),
                "row_count": 0,
                "column_count": 0,
                "columns": [],
                "errors": [str(e)]
            }
    
    @staticmethod
    def compare_files(file1: Path, file2: Path) -> Dict[str, Any]:
        """Compare two files for differences."""
        try:
            with open(file1, 'r') as f1, open(file2, 'r') as f2:
                content1 = f1.read()
                content2 = f2.read()
            
            are_identical = content1 == content2
            
            if not are_identical:
                # Calculate simple diff stats
                lines1 = content1.splitlines()
                lines2 = content2.splitlines()
                
                diff_lines = 0
                for i, (line1, line2) in enumerate(zip(lines1, lines2)):
                    if line1 != line2:
                        diff_lines += 1
                
                return {
                    "identical": False,
                    "file1_size": len(content1),
                    "file2_size": len(content2),
                    "file1_lines": len(lines1),
                    "file2_lines": len(lines2),
                    "diff_lines": diff_lines
                }
            
            return {
                "identical": True,
                "file_size": len(content1),
                "line_count": len(content1.splitlines())
            }
            
        except Exception as e:
            return {
                "identical": False,
                "error": str(e)
            }


class MockServiceHelper:
    """Helper utilities for mocking services."""
    
    @staticmethod
    def create_mock_response(status_code: int = 200, 
                           data: Dict[str, Any] = None,
                           headers: Dict[str, str] = None):
        """Create mock HTTP response."""
        from unittest.mock import Mock
        
        mock_response = Mock()
        mock_response.status_code = status_code
        mock_response.json.return_value = data or {}
        mock_response.headers = headers or {}
        mock_response.text = json.dumps(data or {})
        
        return mock_response
    
    @staticmethod
    def create_mock_database_session():
        """Create mock database session."""
        from unittest.mock import Mock
        
        mock_session = Mock()
        mock_session.query.return_value = mock_session
        mock_session.filter.return_value = mock_session
        mock_session.filter_by.return_value = mock_session
        mock_session.first.return_value = None
        mock_session.all.return_value = []
        mock_session.count.return_value = 0
        mock_session.add.return_value = None
        mock_session.commit.return_value = None
        mock_session.rollback.return_value = None
        mock_session.close.return_value = None
        
        return mock_session
    
    @staticmethod
    def create_mock_redis_client():
        """Create mock Redis client."""
        from unittest.mock import Mock
        
        mock_redis = Mock()
        mock_redis.get.return_value = None
        mock_redis.set.return_value = True
        mock_redis.delete.return_value = 1
        mock_redis.exists.return_value = False
        mock_redis.expire.return_value = True
        mock_redis.flushdb.return_value = True
        
        # Mock hash operations
        mock_redis.hget.return_value = None
        mock_redis.hset.return_value = True
        mock_redis.hgetall.return_value = {}
        mock_redis.hdel.return_value = 1
        
        # Mock list operations
        mock_redis.lpush.return_value = 1
        mock_redis.rpop.return_value = None
        mock_redis.llen.return_value = 0
        
        return mock_redis


class AssertionHelper:
    """Custom assertion helpers for testing."""
    
    @staticmethod
    def assert_dict_contains(actual: Dict[str, Any], 
                           expected: Dict[str, Any], 
                           message: str = None):
        """Assert that actual dict contains all expected key-value pairs."""
        for key, value in expected.items():
            if key not in actual:
                raise AssertionError(
                    f"{message or ''} Missing key '{key}' in actual dict"
                )
            
            if actual[key] != value:
                raise AssertionError(
                    f"{message or ''} Key '{key}': expected '{value}', got '{actual[key]}'"
                )
    
    @staticmethod
    def assert_list_contains_item(actual_list: List[Any], 
                                expected_item: Any,
                                key_func=None,
                                message: str = None):
        """Assert that list contains specific item."""
        if key_func:
            actual_keys = [key_func(item) for item in actual_list]
            expected_key = key_func(expected_item)
            
            if expected_key not in actual_keys:
                raise AssertionError(
                    f"{message or ''} Item with key '{expected_key}' not found in list"
                )
        else:
            if expected_item not in actual_list:
                raise AssertionError(
                    f"{message or ''} Item '{expected_item}' not found in list"
                )
    
    @staticmethod
    def assert_datetime_close(actual: datetime, 
                            expected: datetime, 
                            delta_seconds: int = 60,
                            message: str = None):
        """Assert that datetime values are close within delta."""
        diff = abs((actual - expected).total_seconds())
        
        if diff > delta_seconds:
            raise AssertionError(
                f"{message or ''} Datetime difference {diff}s exceeds {delta_seconds}s tolerance"
            )
    
    @staticmethod
    def assert_email_format(email: str, message: str = None):
        """Assert that string is valid email format."""
        import re
        
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        
        if not re.match(email_pattern, email):
            raise AssertionError(
                f"{message or ''} Invalid email format: '{email}'"
            )
    
    @staticmethod
    def assert_uuid_format(uuid_string: str, message: str = None):
        """Assert that string is valid UUID format."""
        try:
            uuid.UUID(uuid_string)
        except ValueError:
            raise AssertionError(
                f"{message or ''} Invalid UUID format: '{uuid_string}'"
            )
    
    @staticmethod
    def assert_json_schema(data: Dict[str, Any], 
                          schema: Dict[str, Any],
                          message: str = None):
        """Assert that data matches JSON schema."""
        try:
            import jsonschema
            jsonschema.validate(data, schema)
        except ImportError:
            # If jsonschema not available, do basic validation
            AssertionHelper._basic_schema_validation(data, schema, message)
        except jsonschema.ValidationError as e:
            raise AssertionError(f"{message or ''} Schema validation failed: {e}")
    
    @staticmethod
    def _basic_schema_validation(data: Dict[str, Any], 
                               schema: Dict[str, Any],
                               message: str = None):
        """Basic schema validation without jsonschema library."""
        required = schema.get("required", [])
        properties = schema.get("properties", {})
        
        # Check required fields
        for field in required:
            if field not in data:
                raise AssertionError(
                    f"{message or ''} Required field '{field}' missing"
                )
        
        # Check field types
        for field, field_schema in properties.items():
            if field in data:
                expected_type = field_schema.get("type")
                actual_value = data[field]
                
                if expected_type == "string" and not isinstance(actual_value, str):
                    raise AssertionError(
                        f"{message or ''} Field '{field}' should be string, got {type(actual_value)}"
                    )
                elif expected_type == "integer" and not isinstance(actual_value, int):
                    raise AssertionError(
                        f"{message or ''} Field '{field}' should be integer, got {type(actual_value)}"
                    )
                elif expected_type == "boolean" and not isinstance(actual_value, bool):
                    raise AssertionError(
                        f"{message or ''} Field '{field}' should be boolean, got {type(actual_value)}"
                    )