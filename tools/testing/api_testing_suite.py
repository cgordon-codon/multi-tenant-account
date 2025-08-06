#!/usr/bin/env python3
"""
Comprehensive API Testing Suite for Multi-Tenant SaaS Platform

This testing suite demonstrates realistic API usage patterns with generated test data.
It validates the entire API pipeline including:

1. Organization Management with real credentials
2. User CRUD operations with pagination and filtering  
3. Authentication and authorization flows
4. Cross-tenant isolation validation
5. Performance testing with concurrent requests
6. Real-time features and WebSocket connections
7. Error handling and edge cases

Usage:
    python api_testing_suite.py --mode all
    python api_testing_suite.py --mode auth --concurrent 10
    python api_testing_suite.py --mode performance --load-test
"""

import asyncio
import aiohttp
import requests
import json
import time
import random
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple, Any
from urllib.parse import urljoin
import argparse
import sys
import logging
from pathlib import Path
import csv
import threading
from collections import defaultdict

import psycopg2
from psycopg2.extras import DictCursor
import websocket
from faker import Faker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    handlers=[
        logging.FileHandler(f'api_testing_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

fake = Faker()

@dataclass
class TestConfig:
    """Configuration for API testing."""
    backend_url: str = "http://localhost:8000"
    flask_ui_url: str = "http://localhost:5001" 
    websocket_url: str = "ws://localhost:8000/ws"
    db_url: str = "postgresql://postgres:dev_password_change_in_prod@localhost:5432/saas_platform"
    
    # Testing parameters
    concurrent_requests: int = 10
    load_test_duration: int = 60
    request_timeout: int = 30
    max_retries: int = 3
    
    # Pagination testing
    page_sizes: List[int] = None
    
    def __post_init__(self):
        if self.page_sizes is None:
            self.page_sizes = [1, 5, 10, 20, 50, 100]


@dataclass
class TestCredentials:
    """Test credentials for API authentication."""
    api_key: str
    api_secret: str
    org_id: str
    org_name: str


@dataclass 
class TestResult:
    """Result of a test execution."""
    test_name: str
    success: bool
    duration: float
    response_code: Optional[int] = None
    response_size: Optional[int] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class DatabaseHelper:
    """Helper class for database operations and test data retrieval."""
    
    def __init__(self, db_url: str):
        self.db_url = db_url
        self.connection = None
    
    def connect(self):
        """Establish database connection."""
        try:
            self.connection = psycopg2.connect(self.db_url)
            logger.info("✅ Database connection established")
            return True
        except Exception as e:
            logger.error(f"❌ Database connection failed: {e}")
            return False
    
    def disconnect(self):
        """Close database connection."""
        if self.connection:
            self.connection.close()
            logger.info("Database connection closed")
    
    def get_test_organizations(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieve test organizations with their credentials."""
        if not self.connection:
            return []
        
        try:
            with self.connection.cursor(cursor_factory=DictCursor) as cursor:
                cursor.execute("""
                    SELECT id, name, api_key, api_secret_hash, description, 
                           is_active, created_at, updated_at
                    FROM organizations 
                    WHERE is_active = true
                    ORDER BY created_at DESC
                    LIMIT %s
                """, (limit,))
                
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error retrieving organizations: {e}")
            return []
    
    def get_organization_users(self, org_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Retrieve users for a specific organization."""
        if not self.connection:
            return []
        
        try:
            with self.connection.cursor(cursor_factory=DictCursor) as cursor:
                cursor.execute("""
                    SELECT id, email, first_name, last_name, is_active, 
                           is_admin, created_at, last_login_at
                    FROM users 
                    WHERE organization_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                """, (org_id, limit))
                
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error retrieving users for org {org_id}: {e}")
            return []
    
    def get_admin_users(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Retrieve admin users for testing admin endpoints."""
        if not self.connection:
            return []
        
        try:
            with self.connection.cursor(cursor_factory=DictCursor) as cursor:
                cursor.execute("""
                    SELECT id, username, email, first_name, last_name, 
                           is_active, is_super_admin, created_at, last_login_at
                    FROM admin_users 
                    WHERE is_active = true
                    ORDER BY created_at DESC
                    LIMIT %s
                """, (limit,))
                
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error retrieving admin users: {e}")
            return []
    
    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics for reporting."""
        if not self.connection:
            return {}
        
        try:
            with self.connection.cursor(cursor_factory=DictCursor) as cursor:
                # Count records
                cursor.execute("""
                    SELECT 
                        (SELECT COUNT(*) FROM organizations) as org_count,
                        (SELECT COUNT(*) FROM organizations WHERE is_active = true) as active_orgs,
                        (SELECT COUNT(*) FROM users) as user_count,
                        (SELECT COUNT(*) FROM users WHERE is_active = true) as active_users,
                        (SELECT COUNT(*) FROM admin_users) as admin_count,
                        (SELECT COUNT(*) FROM admin_users WHERE is_active = true) as active_admins
                """)
                
                stats = dict(cursor.fetchone())
                
                # Get user distribution per org
                cursor.execute("""
                    SELECT organization_id, COUNT(*) as user_count
                    FROM users
                    GROUP BY organization_id
                    ORDER BY user_count DESC
                    LIMIT 10
                """)
                
                stats['top_orgs_by_users'] = [dict(row) for row in cursor.fetchall()]
                
                return stats
        except Exception as e:
            logger.error(f"Error retrieving database stats: {e}")
            return {}


class APITestClient:
    """Enhanced API test client with retry logic and metrics."""
    
    def __init__(self, config: TestConfig):
        self.config = config
        self.session = requests.Session()
        self.session.timeout = config.request_timeout
        self.metrics = defaultdict(list)
    
    def make_request(self, method: str, endpoint: str, 
                    credentials: Optional[TestCredentials] = None,
                    data: Optional[Dict] = None,
                    headers: Optional[Dict] = None,
                    params: Optional[Dict] = None) -> TestResult:
        """Make API request with retry logic and metrics collection."""
        start_time = time.time()
        
        # Prepare headers
        if headers is None:
            headers = {}
        
        if credentials:
            headers.update({
                'X-API-Key': credentials.api_key,
                'X-API-Secret': credentials.api_secret
            })
        
        headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'API-Testing-Suite/1.0'
        })
        
        url = urljoin(self.config.backend_url, endpoint)
        
        # Retry logic
        last_exception = None
        for attempt in range(self.config.max_retries):
            try:
                response = self.session.request(
                    method=method,
                    url=url,
                    json=data,
                    headers=headers,
                    params=params,
                    timeout=self.config.request_timeout
                )
                
                duration = time.time() - start_time
                
                # Collect metrics
                self.metrics['response_times'].append(duration)
                self.metrics['status_codes'].append(response.status_code)
                
                response_size = len(response.content) if response.content else 0
                self.metrics['response_sizes'].append(response_size)
                
                return TestResult(
                    test_name=f"{method} {endpoint}",
                    success=200 <= response.status_code < 400,
                    duration=duration,
                    response_code=response.status_code,
                    response_size=response_size,
                    metadata={
                        'attempt': attempt + 1,
                        'response_data': response.json() if response.content else None
                    }
                )
                
            except requests.exceptions.RequestException as e:
                last_exception = e
                if attempt < self.config.max_retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                    logger.warning(f"Request failed (attempt {attempt + 1}): {e}")
                    continue
        
        duration = time.time() - start_time
        return TestResult(
            test_name=f"{method} {endpoint}",
            success=False,
            duration=duration,
            error_message=str(last_exception)
        )
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get summary of collected metrics."""
        if not self.metrics['response_times']:
            return {}
        
        return {
            'total_requests': len(self.metrics['response_times']),
            'response_time_stats': {
                'min': min(self.metrics['response_times']),
                'max': max(self.metrics['response_times']),
                'avg': statistics.mean(self.metrics['response_times']),
                'median': statistics.median(self.metrics['response_times']),
                'p95': statistics.quantiles(self.metrics['response_times'], n=20)[18] if len(self.metrics['response_times']) > 1 else 0
            },
            'status_code_distribution': dict(
                zip(*zip(*[(code, self.metrics['status_codes'].count(code)) 
                          for code in set(self.metrics['status_codes'])]))
            ),
            'response_size_stats': {
                'min': min(self.metrics['response_sizes']),
                'max': max(self.metrics['response_sizes']),
                'avg': statistics.mean(self.metrics['response_sizes']),
                'total': sum(self.metrics['response_sizes'])
            }
        }


class OrganizationTestSuite:
    """Test suite for organization management endpoints."""
    
    def __init__(self, client: APITestClient, db_helper: DatabaseHelper):
        self.client = client
        self.db_helper = db_helper
        self.admin_token = None
    
    def authenticate_admin(self) -> bool:
        """Authenticate as admin user for organization creation."""
        # Get admin user from database
        admin_users = self.db_helper.get_admin_users(limit=1)
        if not admin_users:
            logger.error("No admin users found for testing")
            return False
        
        admin_user = admin_users[0]
        
        # Admin login (simplified - in real testing would use proper login)
        # For now, assume we have a way to get admin token
        logger.info(f"Using admin user: {admin_user['username']}")
        self.admin_token = "test_admin_token"  # Placeholder
        return True
    
    def test_organization_creation(self) -> TestResult:
        """Test organization creation with admin authentication."""
        if not self.admin_token:
            return TestResult(
                test_name="Organization Creation",
                success=False,
                duration=0.0,
                error_message="Admin authentication required"
            )
        
        org_data = {
            "name": f"Test Org {fake.company()}",
            "description": f"Generated test organization for API testing - {fake.bs()}"
        }
        
        headers = {"Authorization": f"Bearer {self.admin_token}"}
        
        result = self.client.make_request(
            "POST", "/orgs/",
            data=org_data,
            headers=headers
        )
        
        if result.success and result.metadata.get('response_data'):
            response_data = result.metadata['response_data']
            logger.info(f"Created organization: {response_data.get('name')} (ID: {response_data.get('id')})")
        
        return result
    
    def test_organization_list(self, credentials: TestCredentials) -> TestResult:
        """Test organization listing with proper authentication."""
        result = self.client.make_request(
            "GET", "/orgs/",
            credentials=credentials
        )
        
        if result.success and result.metadata.get('response_data'):
            orgs = result.metadata['response_data']
            logger.info(f"Retrieved {len(orgs)} organizations")
        
        return result


class UserTestSuite:
    """Test suite for user management endpoints."""
    
    def __init__(self, client: APITestClient, db_helper: DatabaseHelper):
        self.client = client
        self.db_helper = db_helper
    
    def test_user_creation(self, credentials: TestCredentials) -> TestResult:
        """Test user creation within an organization."""
        user_data = {
            "email": fake.email(),
            "password": "TestPassword123!",
            "first_name": fake.first_name(),
            "last_name": fake.last_name()
        }
        
        result = self.client.make_request(
            "POST", f"/orgs/{credentials.org_id}/users/",
            credentials=credentials,
            data=user_data
        )
        
        if result.success and result.metadata.get('response_data'):
            user = result.metadata['response_data']
            logger.info(f"Created user: {user.get('email')} in org {credentials.org_name}")
        
        return result
    
    def test_user_listing(self, credentials: TestCredentials, 
                         page_size: int = 20, page: int = 1) -> TestResult:
        """Test user listing with pagination."""
        params = {"page": page, "page_size": page_size}
        
        result = self.client.make_request(
            "GET", "/users/",
            credentials=credentials,
            params=params
        )
        
        if result.success and result.metadata.get('response_data'):
            users = result.metadata['response_data']
            logger.info(f"Retrieved {len(users)} users (page {page}, size {page_size})")
        
        return result
    
    def test_pagination_performance(self, credentials: TestCredentials) -> List[TestResult]:
        """Test pagination with various page sizes."""
        results = []
        
        for page_size in [1, 10, 50, 100]:
            result = self.test_user_listing(credentials, page_size=page_size)
            result.test_name = f"User Listing (page_size={page_size})"
            results.append(result)
        
        return results


class AuthenticationTestSuite:
    """Test suite for authentication and authorization."""
    
    def __init__(self, client: APITestClient, db_helper: DatabaseHelper):
        self.client = client
        self.db_helper = db_helper
    
    def test_valid_authentication(self, credentials: TestCredentials) -> TestResult:
        """Test valid API key authentication."""
        result = self.client.make_request(
            "GET", "/users/",
            credentials=credentials
        )
        
        result.test_name = "Valid Authentication"
        return result
    
    def test_invalid_api_key(self) -> TestResult:
        """Test authentication with invalid API key."""
        invalid_creds = TestCredentials(
            api_key="invalid_key",
            api_secret="invalid_secret",
            org_id="invalid_id",
            org_name="Invalid Org"
        )
        
        result = self.client.make_request(
            "GET", "/users/",
            credentials=invalid_creds
        )
        
        result.test_name = "Invalid API Key"
        # For this test, we expect failure (401)
        result.success = result.response_code == 401
        return result
    
    def test_missing_credentials(self) -> TestResult:
        """Test request without credentials."""
        result = self.client.make_request(
            "GET", "/users/"
        )
        
        result.test_name = "Missing Credentials"
        # Expect 401 Unauthorized
        result.success = result.response_code == 401
        return result
    
    def test_cross_tenant_isolation(self, credentials_list: List[TestCredentials]) -> TestResult:
        """Test that organizations cannot access each other's data."""
        if len(credentials_list) < 2:
            return TestResult(
                test_name="Cross-tenant Isolation",
                success=False,
                duration=0.0,
                error_message="Need at least 2 organizations for isolation testing"
            )
        
        org1_creds, org2_creds = credentials_list[0], credentials_list[1]
        
        # Try to access org2's users using org1's credentials
        result = self.client.make_request(
            "POST", f"/orgs/{org2_creds.org_id}/users/",
            credentials=org1_creds,
            data={
                "email": fake.email(),
                "password": "TestPassword123!",
                "first_name": fake.first_name(),
                "last_name": fake.last_name()
            }
        )
        
        result.test_name = "Cross-tenant Isolation"
        # Should fail with 403 Forbidden
        result.success = result.response_code == 403
        return result


class PerformanceTestSuite:
    """Test suite for performance and load testing."""
    
    def __init__(self, client: APITestClient, db_helper: DatabaseHelper):
        self.client = client
        self.db_helper = db_helper
    
    def test_concurrent_requests(self, credentials_list: List[TestCredentials], 
                               concurrent_count: int = 10) -> List[TestResult]:
        """Test concurrent API requests."""
        results = []
        
        def make_concurrent_request(creds: TestCredentials) -> TestResult:
            return self.client.make_request(
                "GET", "/users/",
                credentials=creds,
                params={"page": 1, "page_size": 10}
            )
        
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=concurrent_count) as executor:
            # Submit requests
            future_to_creds = {
                executor.submit(make_concurrent_request, random.choice(credentials_list)): i 
                for i in range(concurrent_count)
            }
            
            # Collect results
            for future in as_completed(future_to_creds):
                try:
                    result = future.result()
                    result.test_name = f"Concurrent Request #{future_to_creds[future] + 1}"
                    results.append(result)
                except Exception as e:
                    results.append(TestResult(
                        test_name=f"Concurrent Request #{future_to_creds[future] + 1}",
                        success=False,
                        duration=0.0,
                        error_message=str(e)
                    ))
        
        total_duration = time.time() - start_time
        logger.info(f"Completed {concurrent_count} concurrent requests in {total_duration:.2f}s")
        
        return results
    
    def test_load_performance(self, credentials_list: List[TestCredentials], 
                            duration_seconds: int = 60) -> Dict[str, Any]:
        """Test sustained load performance."""
        start_time = time.time()
        end_time = start_time + duration_seconds
        
        request_count = 0
        errors = 0
        response_times = []
        
        logger.info(f"Starting {duration_seconds}s load test...")
        
        while time.time() < end_time:
            creds = random.choice(credentials_list)
            
            result = self.client.make_request(
                "GET", "/users/",
                credentials=creds,
                params={"page": random.randint(1, 3), "page_size": random.choice([10, 20, 50])}
            )
            
            request_count += 1
            if result.success:
                response_times.append(result.duration)
            else:
                errors += 1
            
            # Brief pause to simulate realistic usage
            time.sleep(random.uniform(0.1, 0.5))
        
        total_duration = time.time() - start_time
        
        return {
            "test_duration": total_duration,
            "total_requests": request_count,
            "successful_requests": request_count - errors,
            "failed_requests": errors,
            "requests_per_second": request_count / total_duration,
            "error_rate": errors / request_count if request_count > 0 else 0,
            "avg_response_time": statistics.mean(response_times) if response_times else 0,
            "p95_response_time": statistics.quantiles(response_times, n=20)[18] if len(response_times) > 1 else 0
        }


class WebSocketTestSuite:
    """Test suite for real-time WebSocket features."""
    
    def __init__(self, config: TestConfig):
        self.config = config
        self.messages_received = []
        self.connection_established = False
    
    def on_message(self, ws, message):
        """Handle WebSocket message."""
        self.messages_received.append({
            "timestamp": datetime.now().isoformat(),
            "message": message
        })
        logger.info(f"WebSocket message received: {message[:100]}...")
    
    def on_error(self, ws, error):
        """Handle WebSocket error."""
        logger.error(f"WebSocket error: {error}")
    
    def on_close(self, ws, close_status_code, close_msg):
        """Handle WebSocket close."""
        logger.info("WebSocket connection closed")
    
    def on_open(self, ws):
        """Handle WebSocket open."""
        logger.info("WebSocket connection established")
        self.connection_established = True
    
    def test_websocket_connection(self) -> TestResult:
        """Test WebSocket connection establishment."""
        start_time = time.time()
        
        try:
            ws = websocket.WebSocketApp(
                self.config.websocket_url,
                on_message=self.on_message,
                on_error=self.on_error,
                on_close=self.on_close,
                on_open=self.on_open
            )
            
            # Run for 5 seconds
            ws.run_forever(timeout=5)
            
            duration = time.time() - start_time
            
            return TestResult(
                test_name="WebSocket Connection",
                success=self.connection_established,
                duration=duration,
                metadata={
                    "messages_received": len(self.messages_received),
                    "messages": self.messages_received
                }
            )
            
        except Exception as e:
            duration = time.time() - start_time
            return TestResult(
                test_name="WebSocket Connection",
                success=False,
                duration=duration,
                error_message=str(e)
            )


class TestReportGenerator:
    """Generate comprehensive test reports."""
    
    def __init__(self):
        self.results = []
        self.metrics = {}
        self.start_time = datetime.now()
    
    def add_result(self, result: TestResult):
        """Add a test result."""
        self.results.append(result)
    
    def add_results(self, results: List[TestResult]):
        """Add multiple test results."""
        self.results.extend(results)
    
    def add_metrics(self, name: str, metrics: Dict[str, Any]):
        """Add metrics data."""
        self.metrics[name] = metrics
    
    def generate_summary(self) -> Dict[str, Any]:
        """Generate test summary statistics."""
        if not self.results:
            return {}
        
        successful = [r for r in self.results if r.success]
        failed = [r for r in self.results if not r.success]
        
        durations = [r.duration for r in self.results if r.duration > 0]
        
        return {
            "test_execution": {
                "start_time": self.start_time.isoformat(),
                "end_time": datetime.now().isoformat(),
                "total_duration": (datetime.now() - self.start_time).total_seconds()
            },
            "results": {
                "total_tests": len(self.results),
                "successful": len(successful),
                "failed": len(failed),
                "success_rate": len(successful) / len(self.results) if self.results else 0
            },
            "performance": {
                "avg_response_time": statistics.mean(durations) if durations else 0,
                "min_response_time": min(durations) if durations else 0,
                "max_response_time": max(durations) if durations else 0,
                "p95_response_time": statistics.quantiles(durations, n=20)[18] if len(durations) > 1 else 0
            },
            "metrics": self.metrics
        }
    
    def print_summary(self):
        """Print formatted summary to console."""
        summary = self.generate_summary()
        
        print("\n" + "="*70)
        print("🧪 API TESTING SUITE - RESULTS SUMMARY")
        print("="*70)
        
        if "results" in summary:
            results = summary["results"]
            print(f"\n📊 TEST RESULTS:")
            print(f"   Total Tests: {results['total_tests']:,}")
            print(f"   Successful:  {results['successful']:,} ({results['success_rate']:.1%})")
            print(f"   Failed:      {results['failed']:,}")
        
        if "performance" in summary:
            perf = summary["performance"]
            print(f"\n⚡ PERFORMANCE METRICS:")
            print(f"   Avg Response Time: {perf['avg_response_time']:.3f}s")
            print(f"   Min Response Time: {perf['min_response_time']:.3f}s")
            print(f"   Max Response Time: {perf['max_response_time']:.3f}s")
            print(f"   P95 Response Time: {perf['p95_response_time']:.3f}s")
        
        if "test_execution" in summary:
            exec_info = summary["test_execution"]
            print(f"\n⏱️  EXECUTION INFO:")
            print(f"   Total Duration: {exec_info['total_duration']:.1f}s")
        
        # Show failed tests
        failed_tests = [r for r in self.results if not r.success]
        if failed_tests:
            print(f"\n❌ FAILED TESTS:")
            for test in failed_tests[:10]:  # Show first 10 failures
                print(f"   - {test.test_name}: {test.error_message or 'Unknown error'}")
            
            if len(failed_tests) > 10:
                print(f"   ... and {len(failed_tests) - 10} more failures")
        
        print("\n" + "="*70)
    
    def save_detailed_report(self, filename: str = None) -> str:
        """Save detailed report to file."""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"api_test_report_{timestamp}.json"
        
        report_data = {
            "summary": self.generate_summary(),
            "detailed_results": [
                {
                    "test_name": r.test_name,
                    "success": r.success,
                    "duration": r.duration,
                    "response_code": r.response_code,
                    "response_size": r.response_size,
                    "error_message": r.error_message,
                    "metadata": r.metadata
                }
                for r in self.results
            ]
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"📄 Detailed report saved to: {filename}")
        return filename
    
    def save_csv_report(self, filename: str = None) -> str:
        """Save results as CSV for analysis."""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"api_test_results_{timestamp}.csv"
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = [
                'test_name', 'success', 'duration', 'response_code', 
                'response_size', 'error_message'
            ]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for result in self.results:
                writer.writerow({
                    'test_name': result.test_name,
                    'success': result.success,
                    'duration': result.duration,
                    'response_code': result.response_code,
                    'response_size': result.response_size,
                    'error_message': result.error_message
                })
        
        logger.info(f"📊 CSV report saved to: {filename}")
        return filename


def main():
    """Main function to run the API testing suite."""
    parser = argparse.ArgumentParser(description="Comprehensive API Testing Suite")
    parser.add_argument("--mode", choices=["all", "auth", "crud", "performance", "websocket"], 
                       default="all", help="Test mode to run")
    parser.add_argument("--concurrent", type=int, default=10, 
                       help="Number of concurrent requests for performance testing")
    parser.add_argument("--load-test", action="store_true", 
                       help="Run sustained load testing")
    parser.add_argument("--duration", type=int, default=60, 
                       help="Duration for load testing (seconds)")
    parser.add_argument("--backend-url", default="http://localhost:8000", 
                       help="Backend API URL")
    parser.add_argument("--flask-ui-url", default="http://localhost:5001", 
                       help="Flask UI URL")
    
    args = parser.parse_args()
    
    # Initialize configuration
    config = TestConfig(
        backend_url=args.backend_url,
        flask_ui_url=args.flask_ui_url,
        concurrent_requests=args.concurrent,
        load_test_duration=args.duration
    )
    
    # Initialize components
    db_helper = DatabaseHelper(config.db_url)
    if not db_helper.connect():
        logger.error("Cannot connect to database. Exiting.")
        return 1
    
    client = APITestClient(config)
    report = TestReportGenerator()
    
    try:
        # Load test data
        logger.info("Loading test data from database...")
        organizations = db_helper.get_test_organizations(limit=20)
        
        if not organizations:
            logger.error("No test organizations found. Run data generation first.")
            return 1
        
        # Create credentials for testing
        credentials_list = []
        for org in organizations[:10]:  # Use first 10 orgs for testing
            # In a real scenario, we would need the actual API secret
            # For testing, we'll assume we can retrieve it or use a test secret
            creds = TestCredentials(
                api_key=org['api_key'],
                api_secret="test_secret_placeholder",  # Would be actual secret
                org_id=str(org['id']),
                org_name=org['name']
            )
            credentials_list.append(creds)
        
        logger.info(f"Loaded {len(credentials_list)} test organizations")
        
        # Initialize test suites
        org_suite = OrganizationTestSuite(client, db_helper)
        user_suite = UserTestSuite(client, db_helper)
        auth_suite = AuthenticationTestSuite(client, db_helper)
        perf_suite = PerformanceTestSuite(client, db_helper)
        ws_suite = WebSocketTestSuite(config)
        
        # Run tests based on mode
        if args.mode in ["all", "auth"]:
            logger.info("🔐 Running authentication tests...")
            
            # Test valid authentication
            if credentials_list:
                result = auth_suite.test_valid_authentication(credentials_list[0])
                report.add_result(result)
            
            # Test invalid credentials
            result = auth_suite.test_invalid_api_key()
            report.add_result(result)
            
            result = auth_suite.test_missing_credentials()
            report.add_result(result)
            
            # Test cross-tenant isolation
            if len(credentials_list) >= 2:
                result = auth_suite.test_cross_tenant_isolation(credentials_list)
                report.add_result(result)
        
        if args.mode in ["all", "crud"]:
            logger.info("📝 Running CRUD operation tests...")
            
            if credentials_list:
                creds = credentials_list[0]
                
                # Test user operations
                result = user_suite.test_user_creation(creds)
                report.add_result(result)
                
                result = user_suite.test_user_listing(creds)
                report.add_result(result)
                
                # Test pagination
                pagination_results = user_suite.test_pagination_performance(creds)
                report.add_results(pagination_results)
        
        if args.mode in ["all", "performance"]:
            logger.info("⚡ Running performance tests...")
            
            if credentials_list:
                # Test concurrent requests
                concurrent_results = perf_suite.test_concurrent_requests(
                    credentials_list, args.concurrent
                )
                report.add_results(concurrent_results)
                
                if args.load_test:
                    # Run load test
                    load_metrics = perf_suite.test_load_performance(
                        credentials_list, args.duration
                    )
                    report.add_metrics("load_test", load_metrics)
        
        if args.mode in ["all", "websocket"]:
            logger.info("🔌 Running WebSocket tests...")
            
            ws_result = ws_suite.test_websocket_connection()
            report.add_result(ws_result)
        
        # Add client metrics
        client_metrics = client.get_metrics_summary()
        if client_metrics:
            report.add_metrics("client_metrics", client_metrics)
        
        # Add database stats
        db_stats = db_helper.get_database_stats()
        if db_stats:
            report.add_metrics("database_stats", db_stats)
        
        # Generate reports
        report.print_summary()
        json_report = report.save_detailed_report()
        csv_report = report.save_csv_report()
        
        logger.info(f"📊 Test reports saved:")
        logger.info(f"  - JSON: {json_report}")
        logger.info(f"  - CSV:  {csv_report}")
        
        # Return success/failure based on results
        summary = report.generate_summary()
        success_rate = summary.get("results", {}).get("success_rate", 0)
        
        if success_rate >= 0.8:  # 80% success threshold
            logger.info("✅ Testing completed successfully!")
            return 0
        else:
            logger.warning(f"⚠️  Testing completed with {success_rate:.1%} success rate")
            return 1
    
    except KeyboardInterrupt:
        logger.info("\n⏹️  Testing interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"❌ Fatal error during testing: {e}", exc_info=True)
        return 1
    finally:
        db_helper.disconnect()


if __name__ == "__main__":
    sys.exit(main())