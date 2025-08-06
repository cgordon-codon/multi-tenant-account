"""
API load testing and performance tests.

Tests:
- API endpoint load testing
- Concurrent request handling
- Database performance under load
- Memory and CPU usage monitoring
- Response time analysis
"""

import pytest
import asyncio
import time
import statistics
from typing import List, Dict, Any
import concurrent.futures
import psutil
import requests
from dataclasses import dataclass

from tests.test_config import get_test_config


@dataclass
class LoadTestResult:
    """Load test result data."""
    endpoint: str
    total_requests: int
    successful_requests: int
    failed_requests: int
    avg_response_time: float
    min_response_time: float
    max_response_time: float
    p95_response_time: float
    p99_response_time: float
    requests_per_second: float
    error_rate: float
    duration: float


class LoadTestRunner:
    """Load test runner for API endpoints."""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.timeout = 30
    
    def run_load_test(self, endpoint: str, num_requests: int = 100, 
                     concurrent_users: int = 10, duration: int = None) -> LoadTestResult:
        """Run load test on an endpoint."""
        start_time = time.time()
        response_times = []
        errors = []
        
        if duration:
            # Duration-based test
            end_time = start_time + duration
            results = self._run_duration_test(endpoint, concurrent_users, end_time)
        else:
            # Request count-based test
            results = self._run_request_count_test(endpoint, num_requests, concurrent_users)
        
        response_times = results['response_times']
        errors = results['errors']
        
        end_time = time.time()
        total_duration = end_time - start_time
        
        # Calculate metrics
        total_requests = len(response_times) + len(errors)
        successful_requests = len(response_times)
        failed_requests = len(errors)
        
        if response_times:
            avg_response_time = statistics.mean(response_times)
            min_response_time = min(response_times)
            max_response_time = max(response_times)
            p95_response_time = self._percentile(response_times, 95)
            p99_response_time = self._percentile(response_times, 99)
        else:
            avg_response_time = min_response_time = max_response_time = 0
            p95_response_time = p99_response_time = 0
        
        requests_per_second = total_requests / total_duration if total_duration > 0 else 0
        error_rate = (failed_requests / total_requests) * 100 if total_requests > 0 else 0
        
        return LoadTestResult(
            endpoint=endpoint,
            total_requests=total_requests,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            avg_response_time=avg_response_time,
            min_response_time=min_response_time,
            max_response_time=max_response_time,
            p95_response_time=p95_response_time,
            p99_response_time=p99_response_time,
            requests_per_second=requests_per_second,
            error_rate=error_rate,
            duration=total_duration
        )
    
    def _run_request_count_test(self, endpoint: str, num_requests: int, 
                               concurrent_users: int) -> Dict[str, List]:
        """Run request count-based load test."""
        response_times = []
        errors = []
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrent_users) as executor:
            futures = []
            
            for _ in range(num_requests):
                future = executor.submit(self._make_request, endpoint)
                futures.append(future)
            
            for future in concurrent.futures.as_completed(futures):
                try:
                    response_time = future.result()
                    response_times.append(response_time)
                except Exception as e:
                    errors.append(str(e))
        
        return {'response_times': response_times, 'errors': errors}
    
    def _run_duration_test(self, endpoint: str, concurrent_users: int, 
                          end_time: float) -> Dict[str, List]:
        """Run duration-based load test."""
        response_times = []
        errors = []
        
        def worker():
            while time.time() < end_time:
                try:
                    response_time = self._make_request(endpoint)
                    response_times.append(response_time)
                except Exception as e:
                    errors.append(str(e))
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrent_users) as executor:
            futures = [executor.submit(worker) for _ in range(concurrent_users)]
            concurrent.futures.wait(futures)
        
        return {'response_times': response_times, 'errors': errors}
    
    def _make_request(self, endpoint: str) -> float:
        """Make a single request and return response time."""
        url = f"{self.base_url}{endpoint}"
        start_time = time.time()
        
        response = self.session.get(url)
        response.raise_for_status()
        
        end_time = time.time()
        return (end_time - start_time) * 1000  # Convert to milliseconds
    
    @staticmethod
    def _percentile(data: List[float], percentile: int) -> float:
        """Calculate percentile of data."""
        if not data:
            return 0
        sorted_data = sorted(data)
        index = (percentile / 100) * (len(sorted_data) - 1)
        
        if index.is_integer():
            return sorted_data[int(index)]
        else:
            lower = sorted_data[int(index)]
            upper = sorted_data[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))


class PerformanceMonitor:
    """Monitor system performance during load tests."""
    
    def __init__(self):
        self.process = psutil.Process()
        self.monitoring = False
        self.metrics = []
    
    def start_monitoring(self):
        """Start performance monitoring."""
        self.monitoring = True
        self.metrics = []
        
        def monitor():
            while self.monitoring:
                try:
                    cpu_percent = self.process.cpu_percent()
                    memory_info = self.process.memory_info()
                    memory_percent = self.process.memory_percent()
                    
                    self.metrics.append({
                        'timestamp': time.time(),
                        'cpu_percent': cpu_percent,
                        'memory_rss': memory_info.rss,
                        'memory_vms': memory_info.vms,
                        'memory_percent': memory_percent,
                    })
                    
                    time.sleep(1)  # Sample every second
                except:
                    break
        
        import threading
        self.monitor_thread = threading.Thread(target=monitor)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
    
    def stop_monitoring(self) -> Dict[str, Any]:
        """Stop monitoring and return metrics."""
        self.monitoring = False
        
        if not self.metrics:
            return {}
        
        cpu_values = [m['cpu_percent'] for m in self.metrics]
        memory_values = [m['memory_percent'] for m in self.metrics]
        
        return {
            'avg_cpu_percent': statistics.mean(cpu_values),
            'max_cpu_percent': max(cpu_values),
            'avg_memory_percent': statistics.mean(memory_values),
            'max_memory_percent': max(memory_values),
            'peak_memory_rss': max(m['memory_rss'] for m in self.metrics),
            'sample_count': len(self.metrics)
        }


class TestAPILoadTesting:
    """Test API load testing scenarios."""
    
    @pytest.fixture
    def load_tester(self):
        """Create load test runner."""
        config = get_test_config()
        return LoadTestRunner(config.test_api_base_url)
    
    @pytest.fixture
    def performance_monitor(self):
        """Create performance monitor."""
        return PerformanceMonitor()
    
    @pytest.mark.performance
    def test_health_endpoint_load(self, load_tester: LoadTestRunner):
        """Test load on health endpoint."""
        result = load_tester.run_load_test(
            endpoint="/health",
            num_requests=100,
            concurrent_users=10
        )
        
        # Performance assertions
        assert result.error_rate < 5.0, f"Error rate too high: {result.error_rate}%"
        assert result.avg_response_time < 100, f"Average response time too slow: {result.avg_response_time}ms"
        assert result.p95_response_time < 200, f"95th percentile too slow: {result.p95_response_time}ms"
        assert result.requests_per_second > 50, f"Throughput too low: {result.requests_per_second} req/s"
        
        # Log results
        print(f"\nHealth Endpoint Load Test Results:")
        print(f"Total Requests: {result.total_requests}")
        print(f"Error Rate: {result.error_rate:.2f}%")
        print(f"Average Response Time: {result.avg_response_time:.2f}ms")
        print(f"95th Percentile: {result.p95_response_time:.2f}ms")
        print(f"Requests/Second: {result.requests_per_second:.2f}")
    
    @pytest.mark.performance
    @pytest.mark.slow
    def test_api_stress_test(self, load_tester: LoadTestRunner, performance_monitor: PerformanceMonitor):
        """Test API under stress conditions."""
        performance_monitor.start_monitoring()
        
        try:
            result = load_tester.run_load_test(
                endpoint="/health",
                num_requests=1000,
                concurrent_users=50
            )
            
            # Stress test assertions (more lenient than load test)
            assert result.error_rate < 10.0, f"Error rate too high under stress: {result.error_rate}%"
            assert result.avg_response_time < 500, f"Average response time too slow under stress: {result.avg_response_time}ms"
            
        finally:
            perf_metrics = performance_monitor.stop_monitoring()
        
        # Performance metrics assertions
        assert perf_metrics['max_cpu_percent'] < 90, f"CPU usage too high: {perf_metrics['max_cpu_percent']}%"
        assert perf_metrics['max_memory_percent'] < 80, f"Memory usage too high: {perf_metrics['max_memory_percent']}%"
        
        print(f"\nStress Test Results:")
        print(f"Error Rate: {result.error_rate:.2f}%")
        print(f"Max CPU Usage: {perf_metrics['max_cpu_percent']:.2f}%")
        print(f"Max Memory Usage: {perf_metrics['max_memory_percent']:.2f}%")
    
    @pytest.mark.performance
    def test_organizations_api_load(self, load_tester: LoadTestRunner):
        """Test load on organizations API."""
        result = load_tester.run_load_test(
            endpoint="/api/v1/organizations/",
            num_requests=50,
            concurrent_users=5
        )
        
        # Database-backed endpoint should be slower but still reasonable
        assert result.error_rate < 5.0, f"Error rate too high: {result.error_rate}%"
        assert result.avg_response_time < 500, f"Average response time too slow: {result.avg_response_time}ms"
        assert result.p95_response_time < 1000, f"95th percentile too slow: {result.p95_response_time}ms"
        
        print(f"\nOrganizations API Load Test Results:")
        print(f"Error Rate: {result.error_rate:.2f}%")
        print(f"Average Response Time: {result.avg_response_time:.2f}ms")
        print(f"95th Percentile: {result.p95_response_time:.2f}ms")
    
    @pytest.mark.performance
    @pytest.mark.slow
    def test_sustained_load(self, load_tester: LoadTestRunner):
        """Test sustained load over time."""
        duration = 60  # 1 minute
        
        result = load_tester.run_load_test(
            endpoint="/health",
            duration=duration,
            concurrent_users=10
        )
        
        # Sustained load should maintain performance
        assert result.error_rate < 1.0, f"Error rate too high during sustained load: {result.error_rate}%"
        assert result.avg_response_time < 150, f"Average response time degraded: {result.avg_response_time}ms"
        assert result.requests_per_second > 30, f"Throughput too low: {result.requests_per_second} req/s"
        
        print(f"\nSustained Load Test Results ({duration}s):")
        print(f"Total Requests: {result.total_requests}")
        print(f"Error Rate: {result.error_rate:.2f}%")
        print(f"Average Response Time: {result.avg_response_time:.2f}ms")
        print(f"Requests/Second: {result.requests_per_second:.2f}")


class TestDatabasePerformance:
    """Test database performance under load."""
    
    @pytest.fixture
    def load_tester(self):
        """Create load test runner."""
        config = get_test_config()
        return LoadTestRunner(config.test_api_base_url)
    
    @pytest.mark.performance
    def test_database_read_performance(self, load_tester: LoadTestRunner):
        """Test database read performance."""
        # Test endpoints that read from database
        endpoints = [
            "/api/v1/organizations/",
            "/api/v1/organizations/?page=1&size=10",
        ]
        
        for endpoint in endpoints:
            result = load_tester.run_load_test(
                endpoint=endpoint,
                num_requests=20,
                concurrent_users=5
            )
            
            # Database read operations should be reasonably fast
            assert result.error_rate < 5.0, f"Error rate too high for {endpoint}: {result.error_rate}%"
            assert result.avg_response_time < 300, f"DB read too slow for {endpoint}: {result.avg_response_time}ms"
            
            print(f"\nDatabase Read Performance - {endpoint}:")
            print(f"Average Response Time: {result.avg_response_time:.2f}ms")
            print(f"95th Percentile: {result.p95_response_time:.2f}ms")
    
    @pytest.mark.performance
    @pytest.mark.slow
    def test_database_concurrent_access(self, load_tester: LoadTestRunner):
        """Test database performance with concurrent access."""
        # Create a custom test that makes concurrent requests to different endpoints
        import concurrent.futures
        
        endpoints = [
            "/api/v1/organizations/",
            "/health",
        ]
        
        results = []
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(endpoints)) as executor:
            futures = []
            
            for endpoint in endpoints:
                future = executor.submit(
                    load_tester.run_load_test,
                    endpoint=endpoint,
                    num_requests=30,
                    concurrent_users=5
                )
                futures.append((endpoint, future))
            
            for endpoint, future in futures:
                result = future.result()
                results.append((endpoint, result))
        
        # All concurrent operations should succeed
        for endpoint, result in results:
            assert result.error_rate < 10.0, f"Error rate too high for {endpoint}: {result.error_rate}%"
            assert result.avg_response_time < 1000, f"Response time too slow for {endpoint}: {result.avg_response_time}ms"
            
            print(f"\nConcurrent Access - {endpoint}:")
            print(f"Error Rate: {result.error_rate:.2f}%")
            print(f"Average Response Time: {result.avg_response_time:.2f}ms")


class TestMemoryAndResourceUsage:
    """Test memory and resource usage under load."""
    
    @pytest.fixture
    def load_tester(self):
        """Create load test runner."""
        config = get_test_config()
        return LoadTestRunner(config.test_api_base_url)
    
    @pytest.mark.performance
    def test_memory_usage_under_load(self, load_tester: LoadTestRunner):
        """Test memory usage under load."""
        monitor = PerformanceMonitor()
        monitor.start_monitoring()
        
        try:
            # Run multiple load tests to stress memory
            for _ in range(3):
                load_tester.run_load_test(
                    endpoint="/health",
                    num_requests=100,
                    concurrent_users=10
                )
        
        finally:
            metrics = monitor.stop_monitoring()
        
        # Memory usage should be reasonable
        assert metrics['max_memory_percent'] < 70, f"Memory usage too high: {metrics['max_memory_percent']}%"
        assert metrics['avg_memory_percent'] < 50, f"Average memory usage too high: {metrics['avg_memory_percent']}%"
        
        print(f"\nMemory Usage Under Load:")
        print(f"Max Memory: {metrics['max_memory_percent']:.2f}%")
        print(f"Average Memory: {metrics['avg_memory_percent']:.2f}%")
        print(f"Peak RSS: {metrics['peak_memory_rss'] / 1024 / 1024:.2f} MB")
    
    @pytest.mark.performance
    def test_cpu_usage_under_load(self, load_tester: LoadTestRunner):
        """Test CPU usage under load."""
        monitor = PerformanceMonitor()
        monitor.start_monitoring()
        
        try:
            # CPU-intensive load test
            load_tester.run_load_test(
                endpoint="/health",
                num_requests=200,
                concurrent_users=20
            )
        
        finally:
            metrics = monitor.stop_monitoring()
        
        # CPU usage should be reasonable
        assert metrics['max_cpu_percent'] < 85, f"CPU usage too high: {metrics['max_cpu_percent']}%"
        assert metrics['avg_cpu_percent'] < 60, f"Average CPU usage too high: {metrics['avg_cpu_percent']}%"
        
        print(f"\nCPU Usage Under Load:")
        print(f"Max CPU: {metrics['max_cpu_percent']:.2f}%")
        print(f"Average CPU: {metrics['avg_cpu_percent']:.2f}%")


class TestResponseTimeAnalysis:
    """Test detailed response time analysis."""
    
    @pytest.fixture
    def load_tester(self):
        """Create load test runner."""
        config = get_test_config()
        return LoadTestRunner(config.test_api_base_url)
    
    @pytest.mark.performance
    def test_response_time_distribution(self, load_tester: LoadTestRunner):
        """Test response time distribution analysis."""
        result = load_tester.run_load_test(
            endpoint="/health",
            num_requests=100,
            concurrent_users=10
        )
        
        # Response time distribution should be reasonable
        assert result.min_response_time >= 0, "Minimum response time should be non-negative"
        assert result.max_response_time < 1000, f"Maximum response time too high: {result.max_response_time}ms"
        
        # 95th percentile should be close to average for consistent performance
        percentile_ratio = result.p95_response_time / result.avg_response_time if result.avg_response_time > 0 else 0
        assert percentile_ratio < 3.0, f"Response time too variable: 95th/avg = {percentile_ratio:.2f}"
        
        print(f"\nResponse Time Distribution:")
        print(f"Min: {result.min_response_time:.2f}ms")
        print(f"Avg: {result.avg_response_time:.2f}ms")
        print(f"95th: {result.p95_response_time:.2f}ms")
        print(f"99th: {result.p99_response_time:.2f}ms")
        print(f"Max: {result.max_response_time:.2f}ms")
    
    @pytest.mark.performance
    def test_latency_under_different_loads(self, load_tester: LoadTestRunner):
        """Test latency under different load levels."""
        load_levels = [
            (10, 2),   # Light load
            (50, 5),   # Medium load
            (100, 10), # Heavy load
        ]
        
        results = []
        
        for num_requests, concurrent_users in load_levels:
            result = load_tester.run_load_test(
                endpoint="/health",
                num_requests=num_requests,
                concurrent_users=concurrent_users
            )
            results.append((num_requests, concurrent_users, result))
        
        # Latency should not degrade too much with increased load
        light_load_latency = results[0][2].avg_response_time
        heavy_load_latency = results[-1][2].avg_response_time
        
        latency_increase = (heavy_load_latency - light_load_latency) / light_load_latency
        assert latency_increase < 2.0, f"Latency increased too much under load: {latency_increase * 100:.1f}%"
        
        print(f"\nLatency Under Different Loads:")
        for num_requests, concurrent_users, result in results:
            print(f"Load ({num_requests} req, {concurrent_users} users): {result.avg_response_time:.2f}ms avg")


class TestThroughputAnalysis:
    """Test throughput analysis."""
    
    @pytest.fixture
    def load_tester(self):
        """Create load test runner."""
        config = get_test_config()
        return LoadTestRunner(config.test_api_base_url)
    
    @pytest.mark.performance
    def test_maximum_throughput(self, load_tester: LoadTestRunner):
        """Test maximum achievable throughput."""
        # Test with increasing concurrent users
        user_counts = [5, 10, 20, 30]
        throughput_results = []
        
        for concurrent_users in user_counts:
            result = load_tester.run_load_test(
                endpoint="/health",
                num_requests=100,
                concurrent_users=concurrent_users
            )
            throughput_results.append((concurrent_users, result.requests_per_second))
        
        # Find peak throughput
        peak_throughput = max(rps for _, rps in throughput_results)
        assert peak_throughput > 50, f"Peak throughput too low: {peak_throughput} req/s"
        
        print(f"\nThroughput Analysis:")
        for users, rps in throughput_results:
            print(f"{users} concurrent users: {rps:.2f} req/s")
        print(f"Peak throughput: {peak_throughput:.2f} req/s")
    
    @pytest.mark.performance
    @pytest.mark.slow
    def test_sustained_throughput(self, load_tester: LoadTestRunner):
        """Test sustained throughput over time."""
        duration = 30  # 30 seconds
        
        result = load_tester.run_load_test(
            endpoint="/health",
            duration=duration,
            concurrent_users=10
        )
        
        # Sustained throughput should be consistent
        assert result.requests_per_second > 30, f"Sustained throughput too low: {result.requests_per_second} req/s"
        assert result.error_rate < 2.0, f"Error rate too high during sustained test: {result.error_rate}%"
        
        print(f"\nSustained Throughput ({duration}s):")
        print(f"Requests/Second: {result.requests_per_second:.2f}")
        print(f"Total Requests: {result.total_requests}")
        print(f"Error Rate: {result.error_rate:.2f}%")