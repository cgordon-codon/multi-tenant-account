#!/usr/bin/env python3
"""
API Endpoint Testing Script
Tests the new enhanced API endpoints for functionality and integration.
"""

import requests
import json
import time
from datetime import datetime
from typing import Dict, Any

class APITester:
    """Test suite for enhanced API endpoints"""
    
    def __init__(self, base_url: str = 'http://localhost:5000'):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.test_results = []
    
    def log_test(self, test_name: str, success: bool, details: str = None):
        """Log test result"""
        result = {
            'test': test_name,
            'success': success,
            'timestamp': datetime.now().isoformat(),
            'details': details
        }
        self.test_results.append(result)
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
        if details and not success:
            print(f"   Details: {details}")
    
    def test_health_endpoints(self):
        """Test health and status endpoints"""
        try:
            # Test main health endpoint
            response = self.session.get(f"{self.base_url}/health")
            success = response.status_code == 200
            self.log_test("Health Endpoint", success, 
                         f"Status: {response.status_code}")
            
            # Test API status endpoint
            response = self.session.get(f"{self.base_url}/api/status")
            # This might return 503 if backend is not available, which is expected
            success = response.status_code in [200, 503]
            self.log_test("API Status Endpoint", success,
                         f"Status: {response.status_code}")
            
        except Exception as e:
            self.log_test("Health Endpoints", False, str(e))
    
    def test_analytics_endpoints_unauthorized(self):
        """Test analytics endpoints without authentication (should fail)"""
        endpoints = [
            '/api/analytics/dashboard',
            '/api/analytics/usage',
            '/api/analytics/performance',
            '/api/analytics/security'
        ]
        
        for endpoint in endpoints:
            try:
                response = self.session.get(f"{self.base_url}{endpoint}")
                success = response.status_code == 401  # Should require auth
                self.log_test(f"Unauthorized Access: {endpoint}", success,
                             f"Expected 401, got {response.status_code}")
            except Exception as e:
                self.log_test(f"Unauthorized Access: {endpoint}", False, str(e))
    
    def test_sdv_endpoints_unauthorized(self):
        """Test SDV endpoints without authentication (should fail)"""
        endpoints = [
            '/api/sdv/history',
            '/api/sdv/progress/test-job-id'
        ]
        
        for endpoint in endpoints:
            try:
                response = self.session.get(f"{self.base_url}{endpoint}")
                success = response.status_code == 401  # Should require auth
                self.log_test(f"Unauthorized SDV Access: {endpoint}", success,
                             f"Expected 401, got {response.status_code}")
            except Exception as e:
                self.log_test(f"Unauthorized SDV Access: {endpoint}", False, str(e))
    
    def test_data_endpoints_unauthorized(self):
        """Test data management endpoints without authentication"""
        endpoints = [
            '/api/users/search',
            '/api/organizations/stats',
            '/api/notifications',
            '/api/activity',
            '/api/preferences'
        ]
        
        for endpoint in endpoints:
            try:
                response = self.session.get(f"{self.base_url}{endpoint}")
                success = response.status_code == 401  # Should require auth
                self.log_test(f"Unauthorized Data Access: {endpoint}", success,
                             f"Expected 401, got {response.status_code}")
            except Exception as e:
                self.log_test(f"Unauthorized Data Access: {endpoint}", False, str(e))
    
    def test_post_endpoints_csrf_protection(self):
        """Test POST endpoints for CSRF protection"""
        endpoints = [
            '/api/sdv/generate',
            '/api/sdv/export',
            '/api/users/bulk',
            '/api/data/export',
            '/api/preferences',
            '/api/feedback'
        ]
        
        for endpoint in endpoints:
            try:
                response = self.session.post(f"{self.base_url}{endpoint}")
                # Should fail with 401 (unauthorized) or 400 (CSRF/bad request)
                success = response.status_code in [400, 401, 403]
                self.log_test(f"CSRF Protection: {endpoint}", success,
                             f"Expected 400/401/403, got {response.status_code}")
            except Exception as e:
                self.log_test(f"CSRF Protection: {endpoint}", False, str(e))
    
    def test_sse_endpoints(self):
        """Test Server-Sent Events endpoints"""
        sse_endpoints = [
            '/api/stream/dashboard',
            '/api/stream/notifications'
        ]
        
        for endpoint in sse_endpoints:
            try:
                # SSE endpoints should require authentication
                response = self.session.get(f"{self.base_url}{endpoint}")
                success = response.status_code == 401
                self.log_test(f"SSE Endpoint Auth: {endpoint}", success,
                             f"Expected 401, got {response.status_code}")
            except Exception as e:
                self.log_test(f"SSE Endpoint: {endpoint}", False, str(e))
    
    def test_admin_endpoints_unauthorized(self):
        """Test admin-only endpoints without admin auth"""
        endpoints = [
            '/api/analytics/organizations'
        ]
        
        for endpoint in endpoints:
            try:
                response = self.session.get(f"{self.base_url}{endpoint}")
                success = response.status_code == 401  # Should require admin auth
                self.log_test(f"Admin-Only Access: {endpoint}", success,
                             f"Expected 401, got {response.status_code}")
            except Exception as e:
                self.log_test(f"Admin-Only Access: {endpoint}", False, str(e))
    
    def test_route_registration(self):
        """Test that new routes are properly registered"""
        # Test some basic Flask routes that should exist
        routes_to_test = [
            ('/', 200),  # Home page
            ('/admin/login', 200),  # Admin login page
            ('/org/login', 200),  # Org login page
            ('/nonexistent-route', 404)  # Should return 404
        ]
        
        for route, expected_status in routes_to_test:
            try:
                response = self.session.get(f"{self.base_url}{route}")
                success = response.status_code == expected_status
                self.log_test(f"Route Registration: {route}", success,
                             f"Expected {expected_status}, got {response.status_code}")
            except Exception as e:
                self.log_test(f"Route Registration: {route}", False, str(e))
    
    def test_content_type_headers(self):
        """Test that API endpoints return proper content types"""
        # These should return JSON
        json_endpoints = [
            '/health',
            '/api/status'
        ]
        
        for endpoint in json_endpoints:
            try:
                response = self.session.get(f"{self.base_url}{endpoint}")
                if response.status_code == 200:
                    content_type = response.headers.get('content-type', '')
                    success = 'application/json' in content_type
                    self.log_test(f"JSON Content-Type: {endpoint}", success,
                                 f"Content-Type: {content_type}")
                else:
                    self.log_test(f"JSON Content-Type: {endpoint}", True,
                                 f"Skipped (status {response.status_code})")
            except Exception as e:
                self.log_test(f"JSON Content-Type: {endpoint}", False, str(e))
    
    def run_all_tests(self):
        """Run all test suites"""
        print("🚀 Starting Enhanced API Test Suite")
        print("=" * 50)
        
        # Run test suites
        self.test_health_endpoints()
        self.test_route_registration()
        self.test_content_type_headers()
        self.test_analytics_endpoints_unauthorized()
        self.test_sdv_endpoints_unauthorized()
        self.test_data_endpoints_unauthorized()
        self.test_admin_endpoints_unauthorized()
        self.test_post_endpoints_csrf_protection()
        self.test_sse_endpoints()
        
        # Summary
        print("\n" + "=" * 50)
        print("📊 Test Summary")
        print("=" * 50)
        
        passed = sum(1 for result in self.test_results if result['success'])
        failed = len(self.test_results) - passed
        
        print(f"Total Tests: {len(self.test_results)}")
        print(f"✅ Passed: {passed}")
        print(f"❌ Failed: {failed}")
        print(f"Success Rate: {passed/len(self.test_results)*100:.1f}%")
        
        if failed > 0:
            print(f"\n🔍 Failed Tests:")
            for result in self.test_results:
                if not result['success']:
                    print(f"  - {result['test']}: {result['details']}")
        
        return passed, failed

def main():
    """Main test runner"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Test Enhanced API Endpoints')
    parser.add_argument('--url', default='http://localhost:5000',
                       help='Base URL for the Flask application')
    parser.add_argument('--output', help='Save results to JSON file')
    
    args = parser.parse_args()
    
    # Run tests
    tester = APITester(args.url)
    passed, failed = tester.run_all_tests()
    
    # Save results if requested
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(tester.test_results, f, indent=2)
        print(f"\n💾 Results saved to {args.output}")
    
    # Exit with appropriate code
    exit(0 if failed == 0 else 1)

if __name__ == '__main__':
    main()