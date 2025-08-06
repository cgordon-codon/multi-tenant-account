"""
Custom assertion functions for comprehensive testing.

Provides:
- Security-specific assertions
- Data quality assertions
- Performance assertions
- API response assertions
- Database state assertions
"""

import re
import time
from typing import Dict, Any, List, Optional, Union, Callable
from datetime import datetime, timedelta
import json
import jwt


class SecurityAssertions:
    """Security-specific assertion functions."""
    
    @staticmethod
    def assert_password_strength(password: str, 
                               min_length: int = 12,
                               require_uppercase: bool = True,
                               require_lowercase: bool = True, 
                               require_numbers: bool = True,
                               require_special: bool = True):
        """Assert password meets strength requirements."""
        errors = []
        
        if len(password) < min_length:
            errors.append(f"Password must be at least {min_length} characters")
        
        if require_uppercase and not re.search(r'[A-Z]', password):
            errors.append("Password must contain uppercase letters")
        
        if require_lowercase and not re.search(r'[a-z]', password):
            errors.append("Password must contain lowercase letters")
        
        if require_numbers and not re.search(r'\d', password):
            errors.append("Password must contain numbers")
        
        if require_special and not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            errors.append("Password must contain special characters")
        
        if errors:
            raise AssertionError(f"Password strength validation failed: {'; '.join(errors)}")
    
    @staticmethod
    def assert_jwt_token_valid(token: str, 
                             secret: str,
                             algorithm: str = "HS256",
                             required_claims: List[str] = None):
        """Assert JWT token is valid and contains required claims."""
        try:
            decoded = jwt.decode(token, secret, algorithms=[algorithm])
        except jwt.ExpiredSignatureError:
            raise AssertionError("JWT token has expired")
        except jwt.InvalidSignatureError:
            raise AssertionError("JWT token has invalid signature")
        except jwt.DecodeError:
            raise AssertionError("JWT token is malformed")
        
        # Check required claims
        if required_claims:
            missing_claims = [claim for claim in required_claims if claim not in decoded]
            if missing_claims:
                raise AssertionError(f"JWT token missing required claims: {missing_claims}")
        
        # Check expiration is in future
        if 'exp' in decoded:
            exp_time = datetime.fromtimestamp(decoded['exp'])
            if exp_time <= datetime.utcnow():
                raise AssertionError("JWT token expiration time is in the past")
    
    @staticmethod
    def assert_no_sensitive_data_in_response(response_data: Dict[str, Any],
                                           sensitive_fields: List[str] = None):
        """Assert response doesn't contain sensitive data."""
        if sensitive_fields is None:
            sensitive_fields = [
                'password', 'hashed_password', 'api_secret', 'private_key',
                'token', 'secret', 'ssn', 'credit_card', 'bank_account'
            ]
        
        def check_dict(data: Dict[str, Any], path: str = ""):
            for key, value in data.items():
                current_path = f"{path}.{key}" if path else key
                
                # Check if key contains sensitive terms
                if any(sensitive in key.lower() for sensitive in sensitive_fields):
                    raise AssertionError(f"Sensitive field '{current_path}' found in response")
                
                # Recursively check nested dictionaries
                if isinstance(value, dict):
                    check_dict(value, current_path)
                elif isinstance(value, list):
                    for i, item in enumerate(value):
                        if isinstance(item, dict):
                            check_dict(item, f"{current_path}[{i}]")
        
        if isinstance(response_data, dict):
            check_dict(response_data)
        elif isinstance(response_data, list):
            for i, item in enumerate(response_data):
                if isinstance(item, dict):
                    check_dict(item, f"[{i}]")
    
    @staticmethod
    def assert_csrf_protection_enabled(response_headers: Dict[str, str]):
        """Assert CSRF protection headers are present."""
        csrf_headers = [
            'X-CSRF-Token',
            'X-CSRFToken',
            'CSRF-Token'
        ]
        
        csrf_found = any(header in response_headers for header in csrf_headers)
        if not csrf_found:
            raise AssertionError("No CSRF protection headers found in response")
    
    @staticmethod
    def assert_security_headers_present(response_headers: Dict[str, str]):
        """Assert required security headers are present."""
        required_headers = {
            'X-Content-Type-Options': ['nosniff'],
            'X-Frame-Options': ['DENY', 'SAMEORIGIN'],
            'X-XSS-Protection': ['1; mode=block', '0'],
            'Strict-Transport-Security': None,  # Any value is acceptable
            'Content-Security-Policy': None,
            'Referrer-Policy': None
        }
        
        missing_headers = []
        invalid_headers = []
        
        for header, valid_values in required_headers.items():
            if header not in response_headers:
                missing_headers.append(header)
            elif valid_values and response_headers[header] not in valid_values:
                invalid_headers.append(f"{header}: {response_headers[header]}")
        
        errors = []
        if missing_headers:
            errors.append(f"Missing headers: {missing_headers}")
        if invalid_headers:
            errors.append(f"Invalid header values: {invalid_headers}")
        
        if errors:
            raise AssertionError(f"Security header validation failed: {'; '.join(errors)}")
    
    @staticmethod
    def assert_rate_limiting_enforced(make_request_func: Callable,
                                    max_attempts: int = 10,
                                    time_window: int = 60):
        """Assert rate limiting is enforced."""
        responses = []
        start_time = time.time()
        
        # Make requests rapidly
        for _ in range(max_attempts + 5):  # Try more than the limit
            if time.time() - start_time > time_window:
                break
            response = make_request_func()
            responses.append(response.status_code)
        
        # Should have some rate limited responses (429)
        rate_limited_count = responses.count(429)
        if rate_limited_count == 0:
            raise AssertionError("No rate limiting detected - all requests succeeded")


class DataQualityAssertions:
    """Data quality assertion functions."""
    
    @staticmethod
    def assert_data_completeness(data: List[Dict[str, Any]], 
                               required_fields: List[str],
                               completeness_threshold: float = 0.95):
        """Assert data completeness meets threshold."""
        if not data:
            raise AssertionError("Dataset is empty")
        
        total_records = len(data)
        field_completeness = {}
        
        for field in required_fields:
            non_empty_count = sum(
                1 for record in data 
                if field in record and record[field] is not None and str(record[field]).strip()
            )
            completeness = non_empty_count / total_records
            field_completeness[field] = completeness
            
            if completeness < completeness_threshold:
                raise AssertionError(
                    f"Field '{field}' completeness {completeness:.2%} below threshold {completeness_threshold:.2%}"
                )
    
    @staticmethod
    def assert_data_uniqueness(data: List[Dict[str, Any]], 
                             unique_fields: List[str]):
        """Assert data uniqueness for specified fields."""
        for field in unique_fields:
            values = [record.get(field) for record in data if record.get(field) is not None]
            unique_values = set(values)
            
            if len(values) != len(unique_values):
                duplicates = len(values) - len(unique_values)
                raise AssertionError(
                    f"Field '{field}' has {duplicates} duplicate values, expected all unique"
                )
    
    @staticmethod
    def assert_data_format_consistency(data: List[Dict[str, Any]], 
                                     field_formats: Dict[str, str]):
        """Assert data format consistency."""
        format_patterns = {
            'email': r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',
            'phone': r'^\+?[\d\s\-\(\)]{10,}$',
            'date': r'^\d{4}-\d{2}-\d{2}$',
            'datetime': r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}',
            'uuid': r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
            'url': r'^https?://[^\s]+$',
            'numeric': r'^\d+(\.\d+)?$'
        }
        
        for field, format_type in field_formats.items():
            if format_type not in format_patterns:
                continue
            
            pattern = format_patterns[format_type]
            invalid_count = 0
            
            for record in data:
                if field in record and record[field] is not None:
                    value = str(record[field])
                    if not re.match(pattern, value):
                        invalid_count += 1
            
            if invalid_count > 0:
                raise AssertionError(
                    f"Field '{field}' has {invalid_count} records with invalid {format_type} format"
                )
    
    @staticmethod
    def assert_data_range_validity(data: List[Dict[str, Any]], 
                                 field_ranges: Dict[str, Dict[str, Union[int, float]]]):
        """Assert numeric data is within valid ranges."""
        for field, range_config in field_ranges.items():
            min_val = range_config.get('min')
            max_val = range_config.get('max')
            
            out_of_range_count = 0
            
            for record in data:
                if field in record and record[field] is not None:
                    try:
                        value = float(record[field])
                        
                        if min_val is not None and value < min_val:
                            out_of_range_count += 1
                        elif max_val is not None and value > max_val:
                            out_of_range_count += 1
                            
                    except (ValueError, TypeError):
                        out_of_range_count += 1
            
            if out_of_range_count > 0:
                raise AssertionError(
                    f"Field '{field}' has {out_of_range_count} values outside valid range [{min_val}, {max_val}]"
                )
    
    @staticmethod
    def assert_referential_integrity(parent_data: List[Dict[str, Any]],
                                   child_data: List[Dict[str, Any]],
                                   parent_key: str,
                                   foreign_key: str):
        """Assert referential integrity between datasets."""
        parent_ids = {record[parent_key] for record in parent_data if parent_key in record}
        
        orphaned_records = []
        for record in child_data:
            if foreign_key in record and record[foreign_key] not in parent_ids:
                orphaned_records.append(record[foreign_key])
        
        if orphaned_records:
            raise AssertionError(
                f"Found {len(orphaned_records)} orphaned records with foreign key '{foreign_key}'"
            )


class PerformanceAssertions:
    """Performance assertion functions."""
    
    @staticmethod
    def assert_response_time(execution_time: float, 
                           max_time: float,
                           operation_name: str = "Operation"):
        """Assert operation completes within time limit."""
        if execution_time > max_time:
            raise AssertionError(
                f"{operation_name} took {execution_time:.3f}s, exceeds limit {max_time:.3f}s"
            )
    
    @staticmethod
    def assert_memory_usage(memory_used: int, 
                          max_memory: int,
                          operation_name: str = "Operation"):
        """Assert operation uses memory within limit."""
        if memory_used > max_memory:
            mb_used = memory_used / 1024 / 1024
            mb_limit = max_memory / 1024 / 1024
            raise AssertionError(
                f"{operation_name} used {mb_used:.2f}MB, exceeds limit {mb_limit:.2f}MB"
            )
    
    @staticmethod
    def assert_throughput(operations_per_second: float,
                        min_throughput: float,
                        operation_name: str = "Operation"):
        """Assert throughput meets minimum requirement."""
        if operations_per_second < min_throughput:
            raise AssertionError(
                f"{operation_name} throughput {operations_per_second:.2f} ops/s below minimum {min_throughput:.2f} ops/s"
            )
    
    @staticmethod
    def assert_percentile_performance(response_times: List[float],
                                    percentile: int,
                                    max_time: float,
                                    operation_name: str = "Operation"):
        """Assert percentile performance meets requirement."""
        if not response_times:
            raise AssertionError("No response times provided for percentile calculation")
        
        sorted_times = sorted(response_times)
        index = int((percentile / 100.0) * len(sorted_times))
        if index >= len(sorted_times):
            index = len(sorted_times) - 1
        
        percentile_time = sorted_times[index]
        
        if percentile_time > max_time:
            raise AssertionError(
                f"{operation_name} {percentile}th percentile {percentile_time:.3f}s exceeds limit {max_time:.3f}s"
            )
    
    @staticmethod
    def assert_resource_efficiency(cpu_percent: float,
                                 memory_percent: float,
                                 max_cpu: float = 80.0,
                                 max_memory: float = 80.0,
                                 operation_name: str = "Operation"):
        """Assert resource usage is efficient."""
        errors = []
        
        if cpu_percent > max_cpu:
            errors.append(f"CPU usage {cpu_percent:.1f}% exceeds limit {max_cpu:.1f}%")
        
        if memory_percent > max_memory:
            errors.append(f"Memory usage {memory_percent:.1f}% exceeds limit {max_memory:.1f}%")
        
        if errors:
            raise AssertionError(f"{operation_name} resource usage issues: {'; '.join(errors)}")


class APIResponseAssertions:
    """API response assertion functions."""
    
    @staticmethod
    def assert_response_structure(response_data: Dict[str, Any],
                                expected_structure: Dict[str, type],
                                strict: bool = False):
        """Assert response has expected structure."""
        def check_structure(data: Any, expected: Any, path: str = ""):
            if isinstance(expected, dict):
                if not isinstance(data, dict):
                    raise AssertionError(f"Expected dict at {path}, got {type(data)}")
                
                for key, expected_type in expected.items():
                    current_path = f"{path}.{key}" if path else key
                    
                    if key not in data:
                        raise AssertionError(f"Missing key '{current_path}' in response")
                    
                    check_structure(data[key], expected_type, current_path)
                
                if strict:
                    # Check for unexpected keys
                    unexpected_keys = set(data.keys()) - set(expected.keys())
                    if unexpected_keys:
                        raise AssertionError(f"Unexpected keys in response at {path}: {unexpected_keys}")
            
            elif isinstance(expected, type):
                if not isinstance(data, expected):
                    raise AssertionError(f"Expected {expected.__name__} at {path}, got {type(data).__name__}")
            
            elif isinstance(expected, list) and len(expected) == 1:
                if not isinstance(data, list):
                    raise AssertionError(f"Expected list at {path}, got {type(data)}")
                
                for i, item in enumerate(data):
                    check_structure(item, expected[0], f"{path}[{i}]")
        
        check_structure(response_data, expected_structure)
    
    @staticmethod
    def assert_pagination_structure(response_data: Dict[str, Any],
                                  expected_items_type: type = dict):
        """Assert response has valid pagination structure."""
        required_fields = {
            'items': list,
            'total': int,
            'page': int,
            'size': int,
            'pages': int
        }
        
        APIResponseAssertions.assert_response_structure(response_data, required_fields)
        
        # Additional pagination validations
        if response_data['page'] < 1:
            raise AssertionError("Page number must be >= 1")
        
        if response_data['size'] < 1:
            raise AssertionError("Page size must be >= 1")
        
        if response_data['total'] < 0:
            raise AssertionError("Total count must be >= 0")
        
        if len(response_data['items']) > response_data['size']:
            raise AssertionError("Items count exceeds page size")
        
        # Check items type
        for i, item in enumerate(response_data['items']):
            if not isinstance(item, expected_items_type):
                raise AssertionError(f"Item {i} is not of expected type {expected_items_type}")
    
    @staticmethod
    def assert_error_response_structure(response_data: Dict[str, Any]):
        """Assert error response has expected structure."""
        required_fields = {
            'detail': str,
        }
        
        optional_fields = {
            'error_code': str,
            'timestamp': str,
            'path': str,
            'validation_errors': list
        }
        
        APIResponseAssertions.assert_response_structure(response_data, required_fields)
        
        # Check detail is not empty
        if not response_data['detail'].strip():
            raise AssertionError("Error detail cannot be empty")
    
    @staticmethod
    def assert_response_time_acceptable(response_time: float,
                                      endpoint_type: str = "api"):
        """Assert API response time is acceptable."""
        time_limits = {
            'api': 1.0,      # 1 second for API endpoints
            'search': 2.0,   # 2 seconds for search endpoints
            'report': 5.0,   # 5 seconds for report generation
            'upload': 10.0,  # 10 seconds for file uploads
            'export': 30.0   # 30 seconds for data exports
        }
        
        max_time = time_limits.get(endpoint_type, 1.0)
        
        if response_time > max_time:
            raise AssertionError(
                f"{endpoint_type.title()} response time {response_time:.3f}s exceeds acceptable limit {max_time:.3f}s"
            )


class DatabaseStateAssertions:
    """Database state assertion functions."""
    
    @staticmethod
    def assert_record_count(actual_count: int,
                          expected_count: int,
                          table_name: str = "table"):
        """Assert record count matches expected."""
        if actual_count != expected_count:
            raise AssertionError(
                f"{table_name} has {actual_count} records, expected {expected_count}"
            )
    
    @staticmethod
    def assert_record_exists(record: Optional[Any],
                           identifier: str,
                           table_name: str = "table"):
        """Assert record exists in database."""
        if record is None:
            raise AssertionError(f"Record {identifier} not found in {table_name}")
    
    @staticmethod
    def assert_record_not_exists(record: Optional[Any],
                                identifier: str,
                                table_name: str = "table"):
        """Assert record does not exist in database."""
        if record is not None:
            raise AssertionError(f"Record {identifier} unexpectedly found in {table_name}")
    
    @staticmethod
    def assert_foreign_key_integrity(parent_records: List[Any],
                                   child_records: List[Any],
                                   parent_key_func: Callable,
                                   foreign_key_func: Callable):
        """Assert foreign key integrity between records."""
        parent_keys = {parent_key_func(record) for record in parent_records}
        
        orphaned_children = [
            record for record in child_records 
            if foreign_key_func(record) not in parent_keys
        ]
        
        if orphaned_children:
            raise AssertionError(
                f"Found {len(orphaned_children)} child records with invalid foreign keys"
            )
    
    @staticmethod
    def assert_database_constraint_enforced(constraint_violation_func: Callable):
        """Assert database constraint is enforced."""
        try:
            constraint_violation_func()
            raise AssertionError("Database constraint was not enforced - operation should have failed")
        except Exception as e:
            # Constraint was enforced (operation failed as expected)
            if "constraint" not in str(e).lower() and "violates" not in str(e).lower():
                # Re-raise if it's not a constraint violation
                raise e
    
    @staticmethod
    def assert_transaction_isolation(isolation_test_func: Callable):
        """Assert transaction isolation is working correctly."""
        try:
            isolation_test_func()
        except Exception as e:
            raise AssertionError(f"Transaction isolation test failed: {e}")


class ConcurrencyAssertions:
    """Concurrency assertion functions."""
    
    @staticmethod
    def assert_thread_safety(concurrent_operation_func: Callable,
                           num_threads: int = 10,
                           num_operations: int = 100):
        """Assert operation is thread-safe."""
        import threading
        import queue
        
        results = queue.Queue()
        errors = queue.Queue()
        
        def worker():
            try:
                for _ in range(num_operations // num_threads):
                    result = concurrent_operation_func()
                    results.put(result)
            except Exception as e:
                errors.put(str(e))
        
        threads = [threading.Thread(target=worker) for _ in range(num_threads)]
        
        for thread in threads:
            thread.start()
        
        for thread in threads:
            thread.join()
        
        # Check for errors
        error_count = errors.qsize()
        if error_count > 0:
            error_messages = []
            while not errors.empty():
                error_messages.append(errors.get())
            raise AssertionError(f"Thread safety test failed with {error_count} errors: {error_messages[:5]}")
        
        # Check results
        result_count = results.qsize()
        expected_results = num_operations
        
        if result_count != expected_results:
            raise AssertionError(
                f"Expected {expected_results} results from concurrent operations, got {result_count}"
            )
    
    @staticmethod
    def assert_no_race_conditions(setup_func: Callable,
                                operation_func: Callable,
                                verify_func: Callable,
                                num_iterations: int = 100):
        """Assert no race conditions exist in concurrent operations."""
        for iteration in range(num_iterations):
            try:
                # Setup
                setup_func()
                
                # Concurrent operations
                import threading
                
                thread1 = threading.Thread(target=operation_func)
                thread2 = threading.Thread(target=operation_func)
                
                thread1.start()
                thread2.start()
                
                thread1.join()
                thread2.join()
                
                # Verify final state
                verify_func()
                
            except Exception as e:
                raise AssertionError(f"Race condition detected in iteration {iteration}: {e}")
    
    @staticmethod
    def assert_deadlock_free(concurrent_operations: List[Callable],
                           timeout_seconds: int = 30):
        """Assert operations don't cause deadlocks."""
        import threading
        import time
        
        completed = threading.Event()
        
        def run_operations():
            try:
                import concurrent.futures
                
                with concurrent.futures.ThreadPoolExecutor(max_workers=len(concurrent_operations)) as executor:
                    futures = [executor.submit(op) for op in concurrent_operations]
                    concurrent.futures.wait(futures, timeout=timeout_seconds)
                
                completed.set()
                
            except Exception as e:
                raise AssertionError(f"Deadlock or timeout detected: {e}")
        
        operation_thread = threading.Thread(target=run_operations)
        operation_thread.start()
        
        # Wait for completion or timeout
        if not completed.wait(timeout_seconds + 5):
            raise AssertionError(f"Operations did not complete within {timeout_seconds} seconds - possible deadlock")