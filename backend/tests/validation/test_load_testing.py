"""
Load Testing and Scalability Validation

Comprehensive load testing for multi-tenant SaaS platform including:
- Concurrent user simulation
- API endpoint stress testing
- Database connection pooling validation
- Performance benchmarks under load
- Resource usage monitoring
- Scalability limits identification
"""

import pytest
import asyncio
import time
import threading
import multiprocessing
import statistics
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from typing import Dict, Any, List, Tuple
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import psutil
import os
import json
import uuid

from conftest import BASE_API_URL


@pytest.mark.performance
@pytest.mark.load
@pytest.mark.slow
class TestLoadTesting:
    """Load testing suite for API endpoints."""

    @pytest.fixture
    def load_test_session(self):
        """Create optimized session for load testing."""
        session = requests.Session()
        
        # Configure connection pooling
        adapter = HTTPAdapter(
            pool_connections=100,
            pool_maxsize=100,
            max_retries=Retry(
                total=3,
                backoff_factor=0.1,
                status_forcelist=[429, 500, 502, 503, 504],
            )
        )
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Set reasonable timeout
        session.timeout = 30
        
        return session

    def test_health_endpoint_load(self, load_test_session, performance_timer):
        """Test health endpoint under load."""
        
        def make_health_request():
            try:
                start_time = time.time()
                response = load_test_session.get(f"{BASE_API_URL}/health")
                end_time = time.time()
                
                return {
                    "status_code": response.status_code,
                    "response_time": end_time - start_time,
                    "success": response.status_code == 200
                }
            except Exception as e:
                return {
                    "status_code": 0,
                    "response_time": float('inf'),
                    "success": False,
                    "error": str(e)
                }
        
        # Test with increasing load
        concurrent_users = [10, 25, 50]
        requests_per_user = 20
        
        for users in concurrent_users:
            print(f"\nTesting health endpoint with {users} concurrent users...")
            
            performance_timer.start()
            
            with ThreadPoolExecutor(max_workers=users) as executor:
                futures = []
                for _ in range(users):
                    for _ in range(requests_per_user):
                        future = executor.submit(make_health_request)
                        futures.append(future)
                
                results = [future.result() for future in as_completed(futures)]
            
            performance_timer.stop()
            
            # Analyze results
            successful_requests = [r for r in results if r["success"]]
            failed_requests = [r for r in results if not r["success"]]
            
            success_rate = len(successful_requests) / len(results)
            
            # Success rate should be high
            assert success_rate >= 0.95, f"Success rate too low: {success_rate} with {users} users"
            
            # Average response time should be reasonable
            avg_response_time = statistics.mean(r["response_time"] for r in successful_requests)
            assert avg_response_time < 1.0, f"Average response time too high: {avg_response_time}s"
            
            # 95th percentile should be acceptable
            response_times = [r["response_time"] for r in successful_requests]
            p95_response_time = statistics.quantiles(response_times, n=20)[18]  # 95th percentile
            assert p95_response_time < 2.0, f"95th percentile response time too high: {p95_response_time}s"
            
            print(f"  Success rate: {success_rate:.2%}")
            print(f"  Average response time: {avg_response_time:.3f}s")
            print(f"  95th percentile: {p95_response_time:.3f}s")
            print(f"  Failed requests: {len(failed_requests)}")

    def test_organization_creation_load(self, load_test_session, organization_factory):
        """Test organization creation under load."""
        
        def create_organization():
            try:
                org_data = organization_factory()
                start_time = time.time()
                response = load_test_session.post(f"{BASE_API_URL}/orgs/", json=org_data)
                end_time = time.time()
                
                return {
                    "status_code": response.status_code,
                    "response_time": end_time - start_time,
                    "success": response.status_code == 201,
                    "org_id": response.json().get("id") if response.status_code == 201 else None
                }
            except Exception as e:
                return {
                    "status_code": 0,
                    "response_time": float('inf'),
                    "success": False,
                    "error": str(e)
                }
        
        # Test concurrent organization creation
        concurrent_creations = 20
        
        with ThreadPoolExecutor(max_workers=concurrent_creations) as executor:
            futures = [executor.submit(create_organization) for _ in range(concurrent_creations)]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_creations = [r for r in results if r["success"]]
        failed_creations = [r for r in results if not r["success"]]
        
        success_rate = len(successful_creations) / len(results)
        
        # Most creations should succeed
        assert success_rate >= 0.85, f"Organization creation success rate too low: {success_rate}"
        
        # Response times should be reasonable
        avg_response_time = statistics.mean(r["response_time"] for r in successful_creations)
        assert avg_response_time < 5.0, f"Average creation time too high: {avg_response_time}s"
        
        # All successful creations should have unique IDs
        org_ids = [r["org_id"] for r in successful_creations if r["org_id"]]
        assert len(set(org_ids)) == len(org_ids), "Duplicate organization IDs created"

    def test_user_creation_load(self, clean_api_client, organization_factory, user_factory):
        """Test user creation under load within organization."""
        
        # Create test organization
        org_data = organization_factory()
        response = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org_data)
        assert response.status_code == 201
        org = response.json()
        
        # Create authenticated session
        session = requests.Session()
        session.headers.update({
            "X-API-Key": org["api_key"],
            "X-API-Secret": org["api_secret"]
        })
        
        def create_user():
            try:
                user_data = user_factory()
                start_time = time.time()
                response = session.post(f"{BASE_API_URL}/orgs/{org['id']}/users/", json=user_data)
                end_time = time.time()
                
                return {
                    "status_code": response.status_code,
                    "response_time": end_time - start_time,
                    "success": response.status_code == 201,
                    "user_email": user_data["email"]
                }
            except Exception as e:
                return {
                    "status_code": 0,
                    "response_time": float('inf'),
                    "success": False,
                    "error": str(e)
                }
        
        # Test concurrent user creation
        concurrent_users = 15
        
        with ThreadPoolExecutor(max_workers=concurrent_users) as executor:
            futures = [executor.submit(create_user) for _ in range(concurrent_users)]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_creations = [r for r in results if r["success"]]
        
        success_rate = len(successful_creations) / len(results)
        assert success_rate >= 0.80, f"User creation success rate too low: {success_rate}"
        
        # Verify users were actually created
        list_response = session.get(f"{BASE_API_URL}/orgs/{org['id']}/users/")
        assert list_response.status_code == 200
        
        users_list = list_response.json()
        if isinstance(users_list, list):
            created_count = len(users_list)
        else:
            created_count = len(users_list.get("items", []))
        
        assert created_count >= len(successful_creations), "User count mismatch after creation"

    def test_mixed_workload_simulation(self, load_test_session, organization_factory, user_factory):
        """Test mixed workload with different operation types."""
        
        # Create base organization for user operations
        org_data = organization_factory()
        response = load_test_session.post(f"{BASE_API_URL}/orgs/", json=org_data)
        assert response.status_code == 201
        base_org = response.json()
        
        # Create authenticated session
        auth_session = requests.Session()
        auth_session.headers.update({
            "X-API-Key": base_org["api_key"],
            "X-API-Secret": base_org["api_secret"]
        })
        
        def health_check_operation():
            try:
                start_time = time.time()
                response = load_test_session.get(f"{BASE_API_URL}/health")
                end_time = time.time()
                return {
                    "operation": "health_check",
                    "success": response.status_code == 200,
                    "response_time": end_time - start_time
                }
            except:
                return {"operation": "health_check", "success": False, "response_time": float('inf')}
        
        def create_org_operation():
            try:
                org_data = organization_factory()
                start_time = time.time()
                response = load_test_session.post(f"{BASE_API_URL}/orgs/", json=org_data)
                end_time = time.time()
                return {
                    "operation": "create_org",
                    "success": response.status_code == 201,
                    "response_time": end_time - start_time
                }
            except:
                return {"operation": "create_org", "success": False, "response_time": float('inf')}
        
        def create_user_operation():
            try:
                user_data = user_factory()
                start_time = time.time()
                response = auth_session.post(f"{BASE_API_URL}/orgs/{base_org['id']}/users/", json=user_data)
                end_time = time.time()
                return {
                    "operation": "create_user",
                    "success": response.status_code == 201,
                    "response_time": end_time - start_time
                }
            except:
                return {"operation": "create_user", "success": False, "response_time": float('inf')}
        
        def list_users_operation():
            try:
                start_time = time.time()
                response = auth_session.get(f"{BASE_API_URL}/orgs/{base_org['id']}/users/")
                end_time = time.time()
                return {
                    "operation": "list_users",
                    "success": response.status_code == 200,
                    "response_time": end_time - start_time
                }
            except:
                return {"operation": "list_users", "success": False, "response_time": float('inf')}
        
        # Define workload distribution
        operations = [
            (health_check_operation, 0.4),  # 40% health checks
            (create_user_operation, 0.3),   # 30% user creation
            (list_users_operation, 0.2),    # 20% user listing
            (create_org_operation, 0.1),    # 10% org creation
        ]
        
        # Generate operation list
        total_operations = 100
        operation_list = []
        
        for operation_func, ratio in operations:
            count = int(total_operations * ratio)
            operation_list.extend([operation_func] * count)
        
        # Execute mixed workload
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(op) for op in operation_list]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results by operation type
        operation_stats = {}
        
        for result in results:
            op_type = result["operation"]
            if op_type not in operation_stats:
                operation_stats[op_type] = {"successes": 0, "failures": 0, "response_times": []}
            
            if result["success"]:
                operation_stats[op_type]["successes"] += 1
                if result["response_time"] != float('inf'):
                    operation_stats[op_type]["response_times"].append(result["response_time"])
            else:
                operation_stats[op_type]["failures"] += 1
        
        # Validate performance for each operation type
        for op_type, stats in operation_stats.items():
            total = stats["successes"] + stats["failures"]
            success_rate = stats["successes"] / total if total > 0 else 0
            
            print(f"\n{op_type.upper()} Statistics:")
            print(f"  Success rate: {success_rate:.2%}")
            print(f"  Successful operations: {stats['successes']}")
            print(f"  Failed operations: {stats['failures']}")
            
            # Success rate thresholds by operation type
            min_success_rates = {
                "health_check": 0.98,
                "list_users": 0.95,
                "create_user": 0.85,
                "create_org": 0.80
            }
            
            min_success_rate = min_success_rates.get(op_type, 0.85)
            assert success_rate >= min_success_rate, f"{op_type} success rate {success_rate} below threshold {min_success_rate}"
            
            # Response time analysis
            if stats["response_times"]:
                avg_response_time = statistics.mean(stats["response_times"])
                print(f"  Average response time: {avg_response_time:.3f}s")
                
                # Response time thresholds by operation type
                max_avg_response_times = {
                    "health_check": 0.5,
                    "list_users": 1.0,
                    "create_user": 3.0,
                    "create_org": 3.0
                }
                
                max_avg_response_time = max_avg_response_times.get(op_type, 2.0)
                assert avg_response_time <= max_avg_response_time, \
                    f"{op_type} avg response time {avg_response_time}s exceeds threshold {max_avg_response_time}s"


@pytest.mark.performance
@pytest.mark.scaling
@pytest.mark.slow
class TestScalabilityValidation:
    """Scalability validation and limits identification."""

    def test_concurrent_user_scaling(self, load_test_session):
        """Test system behavior with increasing concurrent users."""
        
        def make_request_batch(num_requests=10):
            """Make a batch of requests and return statistics."""
            results = []
            
            for _ in range(num_requests):
                try:
                    start_time = time.time()
                    response = load_test_session.get(f"{BASE_API_URL}/health")
                    end_time = time.time()
                    
                    results.append({
                        "success": response.status_code == 200,
                        "response_time": end_time - start_time
                    })
                except:
                    results.append({
                        "success": False,
                        "response_time": float('inf')
                    })
            
            return results
        
        # Test scaling from 1 to 100 concurrent users
        user_counts = [1, 5, 10, 20, 50, 100]
        scaling_results = []
        
        for user_count in user_counts:
            print(f"\nTesting with {user_count} concurrent users...")
            
            start_time = time.time()
            
            with ThreadPoolExecutor(max_workers=user_count) as executor:
                futures = [executor.submit(make_request_batch) for _ in range(user_count)]
                batch_results = [future.result() for future in as_completed(futures)]
            
            end_time = time.time()
            
            # Flatten results
            all_results = []
            for batch in batch_results:
                all_results.extend(batch)
            
            # Calculate metrics
            successful_requests = [r for r in all_results if r["success"]]
            success_rate = len(successful_requests) / len(all_results)
            
            avg_response_time = 0
            p95_response_time = 0
            
            if successful_requests:
                response_times = [r["response_time"] for r in successful_requests]
                avg_response_time = statistics.mean(response_times)
                if len(response_times) >= 20:
                    p95_response_time = statistics.quantiles(response_times, n=20)[18]
                else:
                    p95_response_time = max(response_times)
            
            total_duration = end_time - start_time
            throughput = len(all_results) / total_duration  # requests per second
            
            scaling_results.append({
                "users": user_count,
                "success_rate": success_rate,
                "avg_response_time": avg_response_time,
                "p95_response_time": p95_response_time,
                "throughput": throughput,
                "total_requests": len(all_results)
            })
            
            print(f"  Success rate: {success_rate:.2%}")
            print(f"  Avg response time: {avg_response_time:.3f}s")
            print(f"  95th percentile: {p95_response_time:.3f}s")
            print(f"  Throughput: {throughput:.1f} req/s")
            
            # Basic scalability assertions
            assert success_rate >= 0.90, f"Success rate dropped to {success_rate} with {user_count} users"
            assert avg_response_time <= 5.0, f"Response time too high: {avg_response_time}s with {user_count} users"
        
        # Analyze scaling behavior
        print("\nScaling Analysis:")
        for i, result in enumerate(scaling_results):
            print(f"  {result['users']} users: {result['throughput']:.1f} req/s, "
                  f"{result['avg_response_time']:.3f}s avg")
        
        # Check that throughput increases reasonably with more users (up to a point)
        max_throughput = max(r["throughput"] for r in scaling_results)
        min_throughput = min(r["throughput"] for r in scaling_results)
        
        # Throughput should scale reasonably
        assert max_throughput >= min_throughput * 2, "Throughput doesn't scale with concurrent users"

    def test_database_connection_scaling(self, clean_api_client, organization_factory):
        """Test database connection handling under load."""
        
        def create_and_query_org():
            """Create an organization and immediately query it."""
            try:
                # Create organization
                org_data = organization_factory()
                create_response = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org_data)
                
                if create_response.status_code != 201:
                    return {"success": False, "stage": "create"}
                
                org = create_response.json()
                
                # Immediately query the organization
                query_response = clean_api_client.get(f"{BASE_API_URL}/orgs/{org['id']}/")
                
                return {
                    "success": query_response.status_code == 200,
                    "stage": "query" if create_response.status_code == 201 else "create",
                    "org_id": org["id"]
                }
                
            except Exception as e:
                return {"success": False, "stage": "error", "error": str(e)}
        
        # Test with many concurrent database operations
        concurrent_operations = 50
        
        with ThreadPoolExecutor(max_workers=concurrent_operations) as executor:
            futures = [executor.submit(create_and_query_org) for _ in range(concurrent_operations)]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_operations = [r for r in results if r["success"]]
        success_rate = len(successful_operations) / len(results)
        
        print(f"Database scaling test: {success_rate:.2%} success rate with {concurrent_operations} concurrent operations")
        
        # Should handle concurrent database operations well
        assert success_rate >= 0.85, f"Database connection handling failed: {success_rate} success rate"
        
        # Check for specific failure patterns
        create_failures = [r for r in results if not r["success"] and r.get("stage") == "create"]
        query_failures = [r for r in results if not r["success"] and r.get("stage") == "query"]
        
        print(f"  Create failures: {len(create_failures)}")
        print(f"  Query failures: {len(query_failures)}")
        
        # Most failures should not be at the create stage (indicates connection issues)
        if len(results) - len(successful_operations) > 0:
            create_failure_rate = len(create_failures) / (len(results) - len(successful_operations))
            assert create_failure_rate <= 0.5, "Too many database connection failures during creation"

    def test_memory_usage_under_load(self, load_test_session):
        """Test memory usage during sustained load."""
        
        import psutil
        import gc
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        def sustained_load_worker():
            """Worker that makes continuous requests."""
            request_count = 0
            for _ in range(20):  # Each worker makes 20 requests
                try:
                    response = load_test_session.get(f"{BASE_API_URL}/health")
                    if response.status_code == 200:
                        request_count += 1
                    time.sleep(0.1)  # Small delay between requests
                except:
                    pass
            return request_count
        
        # Monitor memory during sustained load
        memory_samples = []
        
        def memory_monitor():
            """Monitor memory usage during the test."""
            start_time = time.time()
            while time.time() - start_time < 30:  # Monitor for 30 seconds
                current_memory = process.memory_info().rss / 1024 / 1024
                memory_samples.append(current_memory - initial_memory)
                time.sleep(2)  # Sample every 2 seconds
        
        # Start memory monitoring
        monitor_thread = threading.Thread(target=memory_monitor)
        monitor_thread.start()
        
        # Run sustained load test
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(sustained_load_worker) for _ in range(20)]
            results = [future.result() for future in as_completed(futures)]
        
        # Wait for monitoring to complete
        monitor_thread.join()
        
        # Analyze memory usage
        if memory_samples:
            max_memory_increase = max(memory_samples)
            avg_memory_increase = statistics.mean(memory_samples)
            
            print(f"Memory usage during load test:")
            print(f"  Initial memory: {initial_memory:.1f} MB")
            print(f"  Max increase: {max_memory_increase:.1f} MB")
            print(f"  Average increase: {avg_memory_increase:.1f} MB")
            
            # Memory increase should be reasonable
            assert max_memory_increase < 200, f"Memory increase too high: {max_memory_increase} MB"
            
            # Memory should not continuously grow (no major leaks)
            if len(memory_samples) > 5:
                early_samples = memory_samples[:len(memory_samples)//2]
                late_samples = memory_samples[len(memory_samples)//2:]
                
                early_avg = statistics.mean(early_samples)
                late_avg = statistics.mean(late_samples)
                
                memory_growth = late_avg - early_avg
                assert memory_growth < 50, f"Potential memory leak detected: {memory_growth} MB growth"
        
        # Force garbage collection and check final memory
        gc.collect()
        time.sleep(1)
        final_memory = process.memory_info().rss / 1024 / 1024
        final_increase = final_memory - initial_memory
        
        print(f"  Final memory increase: {final_increase:.1f} MB")
        assert final_increase < 100, f"Final memory increase too high: {final_increase} MB"

    def test_response_time_under_sustained_load(self, load_test_session):
        """Test response time degradation under sustained load."""
        
        def timed_request():
            try:
                start_time = time.time()
                response = load_test_session.get(f"{BASE_API_URL}/health")
                end_time = time.time()
                
                return {
                    "success": response.status_code == 200,
                    "response_time": end_time - start_time,
                    "timestamp": start_time
                }
            except:
                return {
                    "success": False,
                    "response_time": float('inf'),
                    "timestamp": time.time()
                }
        
        # Run sustained load for 60 seconds
        results = []
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=30) as executor:
            while time.time() - start_time < 60:  # Run for 1 minute
                # Submit batch of requests
                futures = [executor.submit(timed_request) for _ in range(10)]
                batch_results = [future.result() for future in as_completed(futures)]
                results.extend(batch_results)
                
                time.sleep(0.5)  # Brief pause between batches
        
        # Analyze response time trends
        successful_results = [r for r in results if r["success"]]
        
        if len(successful_results) < 20:
            pytest.skip("Not enough successful requests for trend analysis")
        
        # Split results into time buckets for trend analysis
        bucket_size = 10  # 10-second buckets
        time_buckets = {}
        
        for result in successful_results:
            bucket = int((result["timestamp"] - start_time) // bucket_size)
            if bucket not in time_buckets:
                time_buckets[bucket] = []
            time_buckets[bucket].append(result["response_time"])
        
        # Calculate average response time per bucket
        bucket_averages = {}
        for bucket, times in time_buckets.items():
            if times:  # Only process non-empty buckets
                bucket_averages[bucket] = statistics.mean(times)
        
        if len(bucket_averages) < 3:
            pytest.skip("Not enough time buckets for trend analysis")
        
        # Check for response time degradation
        sorted_buckets = sorted(bucket_averages.keys())
        first_bucket_avg = bucket_averages[sorted_buckets[0]]
        last_bucket_avg = bucket_averages[sorted_buckets[-1]]
        
        response_time_increase = last_bucket_avg - first_bucket_avg
        degradation_ratio = response_time_increase / first_bucket_avg if first_bucket_avg > 0 else 0
        
        print(f"Response time trend analysis:")
        print(f"  First bucket average: {first_bucket_avg:.3f}s")
        print(f"  Last bucket average: {last_bucket_avg:.3f}s")
        print(f"  Degradation: {response_time_increase:.3f}s ({degradation_ratio:.1%})")
        
        # Response time should not degrade significantly over time
        assert degradation_ratio <= 0.5, f"Response time degraded by {degradation_ratio:.1%} over time"
        assert last_bucket_avg <= 3.0, f"Response time became too slow: {last_bucket_avg}s"


@pytest.mark.performance
@pytest.mark.stress
@pytest.mark.slow
class TestStressTesting:
    """Stress testing to find breaking points."""

    def test_maximum_concurrent_connections(self, load_test_session):
        """Test maximum concurrent connections the system can handle."""
        
        def connection_test():
            try:
                response = load_test_session.get(f"{BASE_API_URL}/health", timeout=10)
                return {"success": response.status_code == 200}
            except:
                return {"success": False}
        
        # Test increasing levels of concurrent connections
        connection_levels = [50, 100, 200, 300, 500]
        max_successful_connections = 0
        
        for level in connection_levels:
            print(f"\nTesting {level} concurrent connections...")
            
            with ThreadPoolExecutor(max_workers=level) as executor:
                futures = [executor.submit(connection_test) for _ in range(level)]
                results = [future.result() for future in as_completed(futures)]
            
            successful_connections = sum(1 for r in results if r["success"])
            success_rate = successful_connections / len(results)
            
            print(f"  Successful connections: {successful_connections}/{level} ({success_rate:.1%})")
            
            if success_rate >= 0.90:
                max_successful_connections = level
            else:
                print(f"  System stressed at {level} concurrent connections")
                break
        
        print(f"\nMaximum concurrent connections with >90% success: {max_successful_connections}")
        
        # Should handle at least 100 concurrent connections
        assert max_successful_connections >= 100, \
            f"System cannot handle minimum required concurrent connections: {max_successful_connections}"

    def test_request_rate_limits(self, load_test_session):
        """Test request rate limits and throttling."""
        
        def rapid_request_burst():
            results = []
            start_time = time.time()
            
            # Make rapid requests for 5 seconds
            while time.time() - start_time < 5:
                try:
                    response = load_test_session.get(f"{BASE_API_URL}/health", timeout=5)
                    results.append({
                        "status_code": response.status_code,
                        "timestamp": time.time() - start_time
                    })
                except:
                    results.append({
                        "status_code": 0,
                        "timestamp": time.time() - start_time
                    })
                
                # No delay - maximum rate
            
            return results
        
        # Test rapid request bursts
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(rapid_request_burst) for _ in range(5)]
            all_results = []
            for future in as_completed(futures):
                all_results.extend(future.result())
        
        # Analyze rate limiting behavior
        status_codes = [r["status_code"] for r in all_results]
        success_responses = sum(1 for code in status_codes if code == 200)
        rate_limited_responses = sum(1 for code in status_codes if code == 429)
        error_responses = sum(1 for code in status_codes if code >= 500 or code == 0)
        
        total_requests = len(all_results)
        
        print(f"Rate limiting test results:")
        print(f"  Total requests: {total_requests}")
        print(f"  Successful (200): {success_responses}")
        print(f"  Rate limited (429): {rate_limited_responses}")
        print(f"  Errors (5xx/0): {error_responses}")
        
        # System should either process requests or properly rate limit them
        proper_responses = success_responses + rate_limited_responses
        proper_response_rate = proper_responses / total_requests
        
        assert proper_response_rate >= 0.85, \
            f"Too many errors during rate limiting test: {proper_response_rate:.1%} proper responses"
        
        # If rate limiting is implemented, should see 429 responses under heavy load
        if rate_limited_responses > 0:
            print("  Rate limiting detected and working properly")

    def test_large_request_payload_handling(self, load_test_session, organization_factory):
        """Test handling of large request payloads."""
        
        def create_large_org_payload():
            org_data = organization_factory()
            
            # Create large description
            org_data["description"] = "Large description: " + "x" * 10000  # ~10KB description
            
            try:
                response = load_test_session.post(f"{BASE_API_URL}/orgs/", json=org_data, timeout=15)
                return {
                    "success": response.status_code in [201, 400, 413],  # 201=success, 400/413=rejected properly
                    "status_code": response.status_code
                }
            except:
                return {"success": False, "status_code": 0}
        
        # Test multiple large payloads concurrently
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(create_large_org_payload) for _ in range(20)]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze handling of large payloads
        successful_handling = sum(1 for r in results if r["success"])
        success_rate = successful_handling / len(results)
        
        status_codes = [r["status_code"] for r in results]
        accepted_requests = sum(1 for code in status_codes if code == 201)
        rejected_requests = sum(1 for code in status_codes if code in [400, 413])
        
        print(f"Large payload test results:")
        print(f"  Requests handled properly: {successful_handling}/{len(results)} ({success_rate:.1%})")
        print(f"  Accepted (201): {accepted_requests}")
        print(f"  Rejected (400/413): {rejected_requests}")
        
        # System should handle large payloads gracefully (accept or properly reject)
        assert success_rate >= 0.90, f"Poor large payload handling: {success_rate:.1%} success rate"

    def test_sustained_high_load(self, load_test_session):
        """Test system stability under sustained high load."""
        
        def sustained_worker():
            success_count = 0
            error_count = 0
            
            for _ in range(50):  # Each worker makes 50 requests
                try:
                    response = load_test_session.get(f"{BASE_API_URL}/health", timeout=10)
                    if response.status_code == 200:
                        success_count += 1
                    else:
                        error_count += 1
                except:
                    error_count += 1
                
                time.sleep(0.2)  # 200ms between requests
            
            return {"success": success_count, "error": error_count}
        
        print("Starting sustained high load test (2+ minutes)...")
        
        # Run sustained load with 25 workers for extended period
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=25) as executor:
            futures = [executor.submit(sustained_worker) for _ in range(25)]
            results = [future.result() for future in as_completed(futures)]
        
        end_time = time.time()
        duration = end_time - start_time
        
        # Analyze sustained load results
        total_success = sum(r["success"] for r in results)
        total_errors = sum(r["error"] for r in results)
        total_requests = total_success + total_errors
        
        success_rate = total_success / total_requests if total_requests > 0 else 0
        requests_per_second = total_requests / duration
        
        print(f"Sustained load test completed:")
        print(f"  Duration: {duration:.1f} seconds")
        print(f"  Total requests: {total_requests}")
        print(f"  Success rate: {success_rate:.2%}")
        print(f"  Throughput: {requests_per_second:.1f} req/s")
        
        # System should maintain reasonable performance under sustained load
        assert success_rate >= 0.95, f"Success rate dropped under sustained load: {success_rate:.2%}"
        assert requests_per_second >= 10, f"Throughput too low under sustained load: {requests_per_second:.1f} req/s"
        
        # Test should run for at least 2 minutes to be meaningful
        assert duration >= 100, f"Test duration too short for sustained load test: {duration:.1f}s"