#!/usr/bin/env python3
"""
Comprehensive API Test Runner

This script orchestrates the complete API testing pipeline:
1. Generates test data if needed
2. Validates Docker services are running
3. Runs basic API tests
4. Runs enhanced feature tests
5. Generates comprehensive reports
6. Validates all components work together

Usage:
    python run_comprehensive_api_tests.py
    python run_comprehensive_api_tests.py --quick
    python run_comprehensive_api_tests.py --full --generate-data
"""

import subprocess
import sys
import time
import json
import logging
import argparse
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import requests
import psycopg2
from psycopg2.extras import DictCursor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'comprehensive_api_tests_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class TestOrchestrator:
    """Orchestrates the comprehensive API testing process."""
    
    def __init__(self):
        self.backend_url = "http://localhost:8000"
        self.flask_ui_url = "http://localhost:5001"
        self.db_url = "postgresql://postgres:dev_password_change_in_prod@localhost:5432/saas_platform"
        self.results = {}
    
    def check_docker_services(self) -> bool:
        """Check if required Docker services are running."""
        logger.info("🐳 Checking Docker services...")
        
        required_services = [
            "saas-backend-dev",
            "saas-postgres-dev", 
            "saas-redis-dev"
        ]
        
        try:
            # Check if containers are running
            result = subprocess.run(
                ["docker", "ps", "--format", "table {{.Names}}\\t{{.Status}}"],
                capture_output=True, text=True, check=True
            )
            
            running_containers = result.stdout
            
            all_running = True
            for service in required_services:
                if service not in running_containers:
                    logger.error(f"❌ Service {service} is not running")
                    all_running = False
                else:
                    logger.info(f"✅ Service {service} is running")
            
            if not all_running:
                logger.error("Required Docker services are not running. Please run: docker-compose up -d")
                return False
            
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Error checking Docker services: {e}")
            return False
        except FileNotFoundError:
            logger.error("Docker command not found. Please install Docker.")
            return False
    
    def wait_for_services(self, timeout: int = 120) -> bool:
        """Wait for services to be ready."""
        logger.info("⏳ Waiting for services to be ready...")
        
        start_time = time.time()
        
        services_to_check = [
            {
                "name": "Backend API", 
                "url": f"{self.backend_url}/health",
                "expected_status": 200
            },
            {
                "name": "Flask UI",
                "url": f"{self.flask_ui_url}/health", 
                "expected_status": 200
            },
            {
                "name": "Database",
                "check": self._check_database_connection
            }
        ]
        
        while time.time() - start_time < timeout:
            all_ready = True
            
            for service in services_to_check:
                if "url" in service:
                    if not self._check_http_service(service["url"], service["expected_status"]):
                        all_ready = False
                        logger.info(f"⏳ Waiting for {service['name']}...")
                        break
                elif "check" in service:
                    if not service["check"]():
                        all_ready = False
                        logger.info(f"⏳ Waiting for {service['name']}...")
                        break
            
            if all_ready:
                logger.info("✅ All services are ready!")
                return True
            
            time.sleep(5)
        
        logger.error(f"❌ Services did not become ready within {timeout} seconds")
        return False
    
    def _check_http_service(self, url: str, expected_status: int) -> bool:
        """Check if HTTP service is responding."""
        try:
            response = requests.get(url, timeout=5)
            return response.status_code == expected_status
        except:
            return False
    
    def _check_database_connection(self) -> bool:
        """Check if database is accessible."""
        try:
            conn = psycopg2.connect(self.db_url)
            conn.close()
            return True
        except:
            return False
    
    def check_test_data(self) -> Tuple[bool, Dict[str, int]]:
        """Check if test data exists and get counts."""
        logger.info("📊 Checking test data availability...")
        
        try:
            conn = psycopg2.connect(self.db_url)
            cursor = conn.cursor(cursor_factory=DictCursor)
            
            # Get data counts
            cursor.execute("""
                SELECT 
                    (SELECT COUNT(*) FROM organizations) as org_count,
                    (SELECT COUNT(*) FROM organizations WHERE is_active = true) as active_orgs,
                    (SELECT COUNT(*) FROM users) as user_count,
                    (SELECT COUNT(*) FROM users WHERE is_active = true) as active_users,
                    (SELECT COUNT(*) FROM admin_users) as admin_count
            """)
            
            counts = dict(cursor.fetchone())
            
            cursor.close()
            conn.close()
            
            # Check if we have sufficient data
            sufficient_data = (
                counts['org_count'] >= 10 and
                counts['active_orgs'] >= 5 and
                counts['user_count'] >= 100 and
                counts['active_users'] >= 50 and
                counts['admin_count'] >= 2
            )
            
            if sufficient_data:
                logger.info("✅ Sufficient test data found:")
            else:
                logger.warning("⚠️  Insufficient test data found:")
            
            logger.info(f"   Organizations: {counts['org_count']:,} ({counts['active_orgs']:,} active)")
            logger.info(f"   Users: {counts['user_count']:,} ({counts['active_users']:,} active)")
            logger.info(f"   Admin Users: {counts['admin_count']:,}")
            
            return sufficient_data, counts
            
        except Exception as e:
            logger.error(f"Error checking test data: {e}")
            return False, {}
    
    def generate_test_data(self) -> bool:
        """Generate test data using the comprehensive data generator."""
        logger.info("🔄 Generating test data...")
        
        try:
            # Run the comprehensive data generator
            result = subprocess.run(
                [sys.executable, "comprehensive_test_data_generator.py"],
                capture_output=True,
                text=True,
                timeout=600  # 10 minutes timeout
            )
            
            if result.returncode == 0:
                logger.info("✅ Test data generation completed successfully")
                logger.info("Generated data summary:")
                # Print last few lines of output which contain the summary
                output_lines = result.stdout.strip().split('\n')
                for line in output_lines[-10:]:
                    if line.strip():
                        logger.info(f"   {line}")
                return True
            else:
                logger.error(f"❌ Test data generation failed: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("❌ Test data generation timed out after 10 minutes")
            return False
        except Exception as e:
            logger.error(f"❌ Error running test data generation: {e}")
            return False
    
    def run_basic_api_tests(self, quick_mode: bool = False) -> Dict[str, any]:
        """Run basic API tests."""
        logger.info("🧪 Running basic API tests...")
        
        cmd = [sys.executable, "api_testing_suite.py", "--mode", "all"]
        
        if quick_mode:
            cmd.extend(["--concurrent", "5", "--duration", "30"])
        else:
            cmd.extend(["--concurrent", "10", "--duration", "60"])
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600  # 10 minutes
            )
            
            # Try to extract results from output
            test_results = {
                "success": result.returncode == 0,
                "output": result.stdout,
                "error": result.stderr,
                "return_code": result.returncode
            }
            
            if result.returncode == 0:
                logger.info("✅ Basic API tests completed successfully")
            else:
                logger.warning(f"⚠️  Basic API tests completed with issues (return code: {result.returncode})")
            
            return test_results
            
        except subprocess.TimeoutExpired:
            logger.error("❌ Basic API tests timed out")
            return {"success": False, "error": "Test execution timed out", "return_code": -1}
        except Exception as e:
            logger.error(f"❌ Error running basic API tests: {e}")
            return {"success": False, "error": str(e), "return_code": -1}
    
    def run_enhanced_api_tests(self, quick_mode: bool = False) -> Dict[str, any]:
        """Run enhanced API tests with advanced features.""" 
        logger.info("🚀 Running enhanced API tests...")
        
        cmd = [sys.executable, "enhanced_api_testing.py", "--mode", "all"]
        
        if not quick_mode:
            cmd.extend([
                "--test-sdv",
                "--load-test", 
                "--generate-charts"
            ])
            cmd.extend(["--concurrent", "20", "--duration", "300"])
        else:
            cmd.extend(["--concurrent", "5", "--duration", "60"])
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=900  # 15 minutes
            )
            
            test_results = {
                "success": result.returncode == 0,
                "output": result.stdout,
                "error": result.stderr,
                "return_code": result.returncode
            }
            
            if result.returncode == 0:
                logger.info("✅ Enhanced API tests completed successfully")
            else:
                logger.warning(f"⚠️  Enhanced API tests completed with issues (return code: {result.returncode})")
            
            return test_results
            
        except subprocess.TimeoutExpired:
            logger.error("❌ Enhanced API tests timed out")
            return {"success": False, "error": "Test execution timed out", "return_code": -1}
        except Exception as e:
            logger.error(f"❌ Error running enhanced API tests: {e}")
            return {"success": False, "error": str(e), "return_code": -1}
    
    def run_integration_validation(self) -> Dict[str, any]:
        """Run end-to-end integration validation."""
        logger.info("🔗 Running integration validation...")
        
        validation_results = {
            "backend_health": False,
            "flask_ui_health": False,
            "ui_backend_integration": False,
            "database_connectivity": False,
            "api_authentication": False,
            "cross_tenant_isolation": False
        }
        
        # Test backend health
        try:
            response = requests.get(f"{self.backend_url}/health/detailed", timeout=10)
            validation_results["backend_health"] = response.status_code == 200
            if validation_results["backend_health"]:
                logger.info("✅ Backend health check passed")
            else:
                logger.error(f"❌ Backend health check failed: {response.status_code}")
        except Exception as e:
            logger.error(f"❌ Backend health check failed: {e}")
        
        # Test Flask UI health
        try:
            response = requests.get(f"{self.flask_ui_url}/health", timeout=10)
            validation_results["flask_ui_health"] = response.status_code == 200
            if validation_results["flask_ui_health"]:
                logger.info("✅ Flask UI health check passed")
            else:
                logger.error(f"❌ Flask UI health check failed: {response.status_code}")
        except Exception as e:
            logger.error(f"❌ Flask UI health check failed: {e}")
        
        # Test UI-Backend integration
        try:
            response = requests.get(f"{self.flask_ui_url}/api/status", timeout=10)
            if response.status_code == 200:
                data = response.json()
                validation_results["ui_backend_integration"] = data.get("backend_api") == "healthy"
            
            if validation_results["ui_backend_integration"]:
                logger.info("✅ UI-Backend integration check passed")
            else:
                logger.error("❌ UI-Backend integration check failed")
        except Exception as e:
            logger.error(f"❌ UI-Backend integration check failed: {e}")
        
        # Test database connectivity
        validation_results["database_connectivity"] = self._check_database_connection()
        if validation_results["database_connectivity"]:
            logger.info("✅ Database connectivity check passed")
        else:
            logger.error("❌ Database connectivity check failed")
        
        # Test RLS (Row Level Security) status
        try:
            response = requests.get(f"{self.backend_url}/rls/status", timeout=10)
            if response.status_code == 200:
                rls_data = response.json()
                logger.info(f"✅ RLS status check passed: {rls_data.get('rls_enabled', False)}")
            else:
                logger.warning(f"⚠️  RLS status check returned: {response.status_code}")
        except Exception as e:
            logger.error(f"❌ RLS status check failed: {e}")
        
        return validation_results
    
    def generate_final_report(self) -> str:
        """Generate comprehensive final report."""
        logger.info("📊 Generating final comprehensive report...")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = f"comprehensive_api_test_final_report_{timestamp}.json"
        
        report_data = {
            "test_execution": {
                "timestamp": datetime.now().isoformat(),
                "test_type": "comprehensive_api_testing",
                "version": "1.0"
            },
            "environment": {
                "backend_url": self.backend_url,
                "flask_ui_url": self.flask_ui_url,
                "database_url": self.db_url.split("@")[1] if "@" in self.db_url else "localhost"
            },
            "results": self.results
        }
        
        # Calculate overall success metrics
        basic_success = self.results.get("basic_tests", {}).get("success", False)
        enhanced_success = self.results.get("enhanced_tests", {}).get("success", False) 
        integration_results = self.results.get("integration_validation", {})
        
        integration_success_count = sum(1 for v in integration_results.values() if v)
        integration_total = len(integration_results)
        integration_success_rate = integration_success_count / integration_total if integration_total > 0 else 0
        
        report_data["summary"] = {
            "basic_tests_passed": basic_success,
            "enhanced_tests_passed": enhanced_success,
            "integration_success_rate": integration_success_rate,
            "overall_success": basic_success and enhanced_success and integration_success_rate >= 0.8
        }
        
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"📄 Final report saved to: {report_file}")
        return report_file
    
    def print_final_summary(self):
        """Print final test summary."""
        print("\n" + "="*80)
        print("🏁 COMPREHENSIVE API TESTING COMPLETED")
        print("="*80)
        
        if "basic_tests" in self.results:
            basic_success = self.results["basic_tests"]["success"]
            print(f"Basic API Tests:      {'✅ PASSED' if basic_success else '❌ FAILED'}")
        
        if "enhanced_tests" in self.results:
            enhanced_success = self.results["enhanced_tests"]["success"]
            print(f"Enhanced API Tests:   {'✅ PASSED' if enhanced_success else '❌ FAILED'}")
        
        if "integration_validation" in self.results:
            integration_results = self.results["integration_validation"]
            passed_count = sum(1 for v in integration_results.values() if v)
            total_count = len(integration_results)
            print(f"Integration Tests:    {passed_count}/{total_count} PASSED")
            
            for test_name, passed in integration_results.items():
                status = "✅ PASSED" if passed else "❌ FAILED"
                print(f"  - {test_name}: {status}")
        
        if "data_counts" in self.results:
            counts = self.results["data_counts"]
            print(f"\nTest Data Summary:")
            print(f"  Organizations: {counts.get('org_count', 0):,}")
            print(f"  Users:         {counts.get('user_count', 0):,}")
            print(f"  Admin Users:   {counts.get('admin_count', 0):,}")
        
        # Overall assessment
        basic_success = self.results.get("basic_tests", {}).get("success", False)
        enhanced_success = self.results.get("enhanced_tests", {}).get("success", False)
        
        if basic_success and enhanced_success:
            print(f"\n🎉 OVERALL STATUS: ALL TESTS PASSED")
            print("✅ The multi-tenant SaaS platform is working correctly!")
        else:
            print(f"\n⚠️  OVERALL STATUS: SOME TESTS FAILED")
            print("❌ Please review the logs and fix issues before deployment.")
        
        print("="*80)


def main():
    """Main function to orchestrate comprehensive API testing."""
    parser = argparse.ArgumentParser(description="Comprehensive API Test Runner")
    parser.add_argument("--quick", action="store_true", help="Run quick tests (shorter duration)")
    parser.add_argument("--full", action="store_true", help="Run full test suite (longer duration)")
    parser.add_argument("--generate-data", action="store_true", help="Force regeneration of test data")
    parser.add_argument("--skip-services-check", action="store_true", help="Skip Docker services check")
    
    args = parser.parse_args()
    
    orchestrator = TestOrchestrator()
    
    try:
        # Step 1: Check Docker services
        if not args.skip_services_check:
            if not orchestrator.check_docker_services():
                logger.error("Docker services check failed. Exiting.")
                return 1
            
            # Wait for services to be ready
            if not orchestrator.wait_for_services():
                logger.error("Services failed to become ready. Exiting.")
                return 1
        
        # Step 2: Check/Generate test data
        has_sufficient_data, data_counts = orchestrator.check_test_data()
        orchestrator.results["data_counts"] = data_counts
        
        if not has_sufficient_data or args.generate_data:
            if not orchestrator.generate_test_data():
                logger.error("Test data generation failed. Exiting.")
                return 1
            
            # Recheck data after generation
            has_sufficient_data, data_counts = orchestrator.check_test_data()
            orchestrator.results["data_counts"] = data_counts
            
            if not has_sufficient_data:
                logger.error("Insufficient test data even after generation. Exiting.")
                return 1
        
        # Step 3: Run basic API tests
        basic_results = orchestrator.run_basic_api_tests(quick_mode=args.quick)
        orchestrator.results["basic_tests"] = basic_results
        
        # Step 4: Run enhanced API tests
        enhanced_results = orchestrator.run_enhanced_api_tests(quick_mode=args.quick)
        orchestrator.results["enhanced_tests"] = enhanced_results
        
        # Step 5: Run integration validation
        integration_results = orchestrator.run_integration_validation()
        orchestrator.results["integration_validation"] = integration_results
        
        # Step 6: Generate final report
        report_file = orchestrator.generate_final_report()
        
        # Step 7: Print summary
        orchestrator.print_final_summary()
        
        # Determine exit code based on results
        basic_success = basic_results.get("success", False)
        enhanced_success = enhanced_results.get("success", False)
        
        if basic_success and enhanced_success:
            logger.info(f"🎉 All tests completed successfully! Report: {report_file}")
            return 0
        else:
            logger.warning(f"⚠️  Some tests failed. Report: {report_file}")
            return 1
    
    except KeyboardInterrupt:
        logger.info("\n⏹️  Testing interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"❌ Fatal error during test orchestration: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())