#!/usr/bin/env python3
"""
Docker-based API Testing Runner

This script provides Docker-aware API testing with the following features:
1. Automatically starts required Docker services
2. Waits for services to be healthy  
3. Generates test data if needed
4. Runs comprehensive API tests
5. Collects logs and generates reports
6. Handles cleanup and service management

Usage:
    python docker_test_runner.py --start-services
    python docker_test_runner.py --test-only
    python docker_test_runner.py --full-pipeline
"""

import subprocess
import sys
import time
import json
import logging
import argparse
import yaml
import os
import signal
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import requests
import psycopg2
from psycopg2.extras import DictCursor
import docker
from contextlib import contextmanager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    handlers=[
        logging.FileHandler(f'docker_api_tests_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class DockerTestRunner:
    """Docker-aware API test runner with service management."""
    
    def __init__(self):
        self.docker_client = None
        self.containers = {}
        self.started_services = []
        self.backend_url = "http://localhost:8000"
        self.flask_ui_url = "http://localhost:5001"
        self.db_url = "postgresql://postgres:dev_password_change_in_prod@localhost:5432/saas_platform"
        self.compose_file = "docker-compose.yml"
        self.test_results = {}
    
    def initialize_docker_client(self) -> bool:
        """Initialize Docker client."""
        try:
            self.docker_client = docker.from_env()
            # Test connection
            self.docker_client.ping()
            logger.info("✅ Docker client initialized successfully")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to initialize Docker client: {e}")
            return False
    
    def check_docker_compose_file(self) -> bool:
        """Check if docker-compose.yml exists and is valid."""
        if not Path(self.compose_file).exists():
            logger.error(f"❌ Docker compose file not found: {self.compose_file}")
            return False
        
        try:
            with open(self.compose_file, 'r') as f:
                compose_config = yaml.safe_load(f)
            
            required_services = ["backend", "postgres", "redis"]
            available_services = list(compose_config.get("services", {}).keys())
            
            missing_services = [svc for svc in required_services if svc not in available_services]
            if missing_services:
                logger.error(f"❌ Missing required services in compose file: {missing_services}")
                return False
            
            logger.info(f"✅ Docker compose file is valid with services: {available_services}")
            return True
            
        except yaml.YAMLError as e:
            logger.error(f"❌ Invalid Docker compose file: {e}")
            return False
        except Exception as e:
            logger.error(f"❌ Error reading Docker compose file: {e}")
            return False
    
    def start_docker_services(self, services: Optional[List[str]] = None) -> bool:
        """Start Docker services using docker-compose."""
        logger.info("🐳 Starting Docker services...")
        
        cmd = ["docker-compose", "up", "-d"]
        if services:
            cmd.extend(services)
        
        try:
            # Stop any existing services first
            logger.info("Stopping any existing services...")
            subprocess.run(
                ["docker-compose", "down"], 
                capture_output=True, 
                text=True,
                timeout=60
            )
            
            # Start services
            logger.info("Starting services...")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes
            )
            
            if result.returncode != 0:
                logger.error(f"❌ Failed to start Docker services: {result.stderr}")
                return False
            
            logger.info("✅ Docker services started successfully")
            self.started_services = services or ["all"]
            return True
            
        except subprocess.TimeoutExpired:
            logger.error("❌ Docker service startup timed out")
            return False
        except Exception as e:
            logger.error(f"❌ Error starting Docker services: {e}")
            return False
    
    def get_service_status(self) -> Dict[str, Dict[str, str]]:
        """Get status of Docker services."""
        try:
            result = subprocess.run(
                ["docker-compose", "ps", "--format", "json"],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode != 0:
                logger.error(f"Error getting service status: {result.stderr}")
                return {}
            
            services = {}
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    try:
                        service_info = json.loads(line)
                        service_name = service_info.get('Service', 'unknown')
                        services[service_name] = {
                            'state': service_info.get('State', 'unknown'),
                            'status': service_info.get('Status', 'unknown'),
                            'health': service_info.get('Health', 'unknown')
                        }
                    except json.JSONDecodeError:
                        continue
            
            return services
            
        except Exception as e:
            logger.error(f"Error getting service status: {e}")
            return {}
    
    def wait_for_services_healthy(self, timeout: int = 300) -> bool:
        """Wait for services to be healthy."""
        logger.info("⏳ Waiting for services to be healthy...")
        
        start_time = time.time()
        
        health_checks = [
            {
                "name": "Backend API",
                "check": lambda: self._check_http_endpoint(f"{self.backend_url}/health", 200),
                "required": True
            },
            {
                "name": "Backend API Detailed",
                "check": lambda: self._check_http_endpoint(f"{self.backend_url}/health/detailed", 200),
                "required": True
            },
            {
                "name": "Flask UI",
                "check": lambda: self._check_http_endpoint(f"{self.flask_ui_url}/health", 200),
                "required": False  # Flask UI might not be running
            },
            {
                "name": "Database",
                "check": self._check_database_connection,
                "required": True
            }
        ]
        
        while time.time() - start_time < timeout:
            service_status = self.get_service_status()
            
            # Log service status
            for service_name, status in service_status.items():
                state = status.get('state', 'unknown')
                health = status.get('health', 'unknown')
                logger.info(f"   {service_name}: {state} ({health})")
            
            # Check health endpoints
            all_healthy = True
            for check in health_checks:
                try:
                    if check["check"]():
                        logger.info(f"✅ {check['name']} is healthy")
                    else:
                        if check["required"]:
                            all_healthy = False
                        logger.info(f"⏳ Waiting for {check['name']}...")
                except Exception as e:
                    if check["required"]:
                        all_healthy = False
                    logger.debug(f"Health check failed for {check['name']}: {e}")
            
            if all_healthy:
                logger.info("✅ All required services are healthy!")
                return True
            
            time.sleep(10)
        
        logger.error(f"❌ Services did not become healthy within {timeout} seconds")
        return False
    
    def _check_http_endpoint(self, url: str, expected_status: int) -> bool:
        """Check if HTTP endpoint responds with expected status."""
        try:
            response = requests.get(url, timeout=5)
            return response.status_code == expected_status
        except:
            return False
    
    def _check_database_connection(self) -> bool:
        """Check database connectivity."""
        try:
            conn = psycopg2.connect(self.db_url)
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.close()
            conn.close()
            return True
        except:
            return False
    
    def collect_service_logs(self, output_dir: str = "logs") -> Dict[str, str]:
        """Collect logs from Docker services."""
        logger.info("📋 Collecting service logs...")
        
        Path(output_dir).mkdir(exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        log_files = {}
        
        try:
            # Get list of services
            result = subprocess.run(
                ["docker-compose", "ps", "--services"],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode != 0:
                logger.error("Failed to get service list")
                return log_files
            
            services = result.stdout.strip().split('\n')
            
            for service in services:
                if not service.strip():
                    continue
                
                try:
                    # Get logs for this service
                    log_result = subprocess.run(
                        ["docker-compose", "logs", "--tail=1000", service],
                        capture_output=True,
                        text=True,
                        timeout=60
                    )
                    
                    if log_result.returncode == 0:
                        log_file = Path(output_dir) / f"{service}_logs_{timestamp}.txt"
                        with open(log_file, 'w', encoding='utf-8') as f:
                            f.write(f"Service: {service}\n")
                            f.write(f"Collected at: {datetime.now().isoformat()}\n")
                            f.write("=" * 50 + "\n")
                            f.write(log_result.stdout)
                        
                        log_files[service] = str(log_file)
                        logger.info(f"✅ Collected logs for {service}: {log_file}")
                    
                except subprocess.TimeoutExpired:
                    logger.warning(f"⚠️  Timeout collecting logs for {service}")
                except Exception as e:
                    logger.warning(f"⚠️  Error collecting logs for {service}: {e}")
        
        except Exception as e:
            logger.error(f"Error collecting service logs: {e}")
        
        return log_files
    
    def run_data_generation(self) -> bool:
        """Run test data generation."""
        logger.info("🔄 Running test data generation...")
        
        try:
            result = subprocess.run(
                [sys.executable, "comprehensive_test_data_generator.py"],
                capture_output=True,
                text=True,
                timeout=600  # 10 minutes
            )
            
            if result.returncode == 0:
                logger.info("✅ Test data generation completed successfully")
                return True
            else:
                logger.error(f"❌ Test data generation failed: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("❌ Test data generation timed out")
            return False
        except Exception as e:
            logger.error(f"❌ Error running test data generation: {e}")
            return False
    
    def run_api_tests(self, test_type: str = "comprehensive") -> Dict[str, any]:
        """Run API tests."""
        logger.info(f"🧪 Running {test_type} API tests...")
        
        if test_type == "basic":
            cmd = [sys.executable, "api_testing_suite.py", "--mode", "all"]
        elif test_type == "enhanced":
            cmd = [sys.executable, "enhanced_api_testing.py", "--mode", "all", "--test-sdv"]
        elif test_type == "comprehensive":
            cmd = [sys.executable, "run_comprehensive_api_tests.py", "--skip-services-check"]
        else:
            logger.error(f"Unknown test type: {test_type}")
            return {"success": False, "error": "Unknown test type"}
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=1200  # 20 minutes
            )
            
            test_results = {
                "success": result.returncode == 0,
                "output": result.stdout,
                "error": result.stderr,
                "return_code": result.returncode,
                "test_type": test_type
            }
            
            if result.returncode == 0:
                logger.info(f"✅ {test_type.title()} API tests completed successfully")
            else:
                logger.warning(f"⚠️  {test_type.title()} API tests completed with issues")
            
            return test_results
            
        except subprocess.TimeoutExpired:
            logger.error(f"❌ {test_type.title()} API tests timed out")
            return {"success": False, "error": "Test execution timed out", "test_type": test_type}
        except Exception as e:
            logger.error(f"❌ Error running {test_type} API tests: {e}")
            return {"success": False, "error": str(e), "test_type": test_type}
    
    def stop_services(self) -> bool:
        """Stop Docker services."""
        logger.info("🛑 Stopping Docker services...")
        
        try:
            result = subprocess.run(
                ["docker-compose", "down"],
                capture_output=True,
                text=True,
                timeout=120
            )
            
            if result.returncode == 0:
                logger.info("✅ Docker services stopped successfully")
                return True
            else:
                logger.warning(f"⚠️  Docker services stop completed with warnings: {result.stderr}")
                return True  # Often returns warnings but still succeeds
                
        except subprocess.TimeoutExpired:
            logger.error("❌ Docker service shutdown timed out")
            return False
        except Exception as e:
            logger.error(f"❌ Error stopping Docker services: {e}")
            return False
    
    def cleanup_resources(self) -> bool:
        """Clean up Docker resources."""
        logger.info("🧹 Cleaning up Docker resources...")
        
        try:
            # Remove stopped containers
            subprocess.run(
                ["docker", "container", "prune", "-f"],
                capture_output=True,
                timeout=60
            )
            
            # Remove unused networks
            subprocess.run(
                ["docker", "network", "prune", "-f"],
                capture_output=True,
                timeout=60
            )
            
            logger.info("✅ Docker cleanup completed")
            return True
            
        except Exception as e:
            logger.warning(f"⚠️  Docker cleanup had issues: {e}")
            return False
    
    def generate_test_report(self) -> str:
        """Generate comprehensive test report."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = f"docker_api_test_report_{timestamp}.json"
        
        # Get final service status
        service_status = self.get_service_status()
        
        report_data = {
            "test_execution": {
                "timestamp": datetime.now().isoformat(),
                "test_runner": "DockerTestRunner",
                "compose_file": self.compose_file
            },
            "docker_services": {
                "started_services": self.started_services,
                "final_status": service_status
            },
            "test_results": self.test_results,
            "urls": {
                "backend_api": self.backend_url,
                "flask_ui": self.flask_ui_url
            }
        }
        
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"📊 Docker test report saved to: {report_file}")
        return report_file
    
    def print_summary(self):
        """Print test execution summary."""
        print("\n" + "="*80)
        print("🐳 DOCKER-BASED API TESTING SUMMARY")
        print("="*80)
        
        # Service status
        service_status = self.get_service_status()
        if service_status:
            print("\nDocker Services:")
            for service, status in service_status.items():
                state = status.get('state', 'unknown')
                health = status.get('health', 'unknown')
                print(f"  - {service}: {state} ({health})")
        
        # Test results
        if self.test_results:
            print(f"\nTest Results:")
            for test_name, result in self.test_results.items():
                success = result.get('success', False)
                status = "✅ PASSED" if success else "❌ FAILED"
                print(f"  - {test_name}: {status}")
        
        # Overall assessment
        overall_success = all(
            result.get('success', False) 
            for result in self.test_results.values()
        )
        
        if overall_success:
            print(f"\n🎉 OVERALL STATUS: ALL TESTS PASSED")
        else:
            print(f"\n⚠️  OVERALL STATUS: SOME TESTS FAILED")
        
        print("="*80)

    @contextmanager
    def service_lifecycle(self, cleanup_on_exit: bool = True):
        """Context manager for Docker service lifecycle."""
        try:
            yield self
        finally:
            if cleanup_on_exit:
                self.stop_services()
                self.cleanup_resources()


def signal_handler(signum, frame):
    """Handle interrupt signals gracefully."""
    logger.info("\n🛑 Received interrupt signal, cleaning up...")
    sys.exit(1)


def main():
    """Main function for Docker-based API testing."""
    # Set up signal handling
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    parser = argparse.ArgumentParser(description="Docker-based API Test Runner")
    parser.add_argument("--start-services", action="store_true", help="Start Docker services")
    parser.add_argument("--test-only", action="store_true", help="Run tests only (assume services running)")
    parser.add_argument("--full-pipeline", action="store_true", help="Run full pipeline (start services, generate data, run tests)")
    parser.add_argument("--test-type", choices=["basic", "enhanced", "comprehensive"], 
                       default="comprehensive", help="Type of tests to run")
    parser.add_argument("--cleanup", action="store_true", help="Clean up resources after testing")
    parser.add_argument("--no-data-generation", action="store_true", help="Skip test data generation")
    parser.add_argument("--collect-logs", action="store_true", help="Collect service logs")
    
    args = parser.parse_args()
    
    runner = DockerTestRunner()
    
    try:
        # Initialize Docker client
        if not runner.initialize_docker_client():
            return 1
        
        # Check compose file
        if not runner.check_docker_compose_file():
            return 1
        
        with runner.service_lifecycle(cleanup_on_exit=args.cleanup):
            # Start services if requested
            if args.start_services or args.full_pipeline:
                if not runner.start_docker_services():
                    return 1
                
                if not runner.wait_for_services_healthy():
                    return 1
            
            # Generate test data if requested
            if (args.full_pipeline or args.start_services) and not args.no_data_generation:
                if not runner.run_data_generation():
                    logger.warning("⚠️  Test data generation failed, but continuing with tests...")
            
            # Run tests
            if args.test_only or args.full_pipeline or args.start_services:
                test_results = runner.run_api_tests(args.test_type)
                runner.test_results[args.test_type] = test_results
            
            # Collect logs if requested
            if args.collect_logs:
                log_files = runner.collect_service_logs()
                logger.info(f"Collected {len(log_files)} service log files")
            
            # Generate report
            report_file = runner.generate_test_report()
            
            # Print summary
            runner.print_summary()
            
            # Determine exit code
            overall_success = all(
                result.get('success', False) 
                for result in runner.test_results.values()
            )
            
            if overall_success:
                logger.info(f"🎉 All tests completed successfully! Report: {report_file}")
                return 0
            else:
                logger.warning(f"⚠️  Some tests failed. Report: {report_file}")
                return 1
    
    except KeyboardInterrupt:
        logger.info("\n⏹️  Testing interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"❌ Fatal error during Docker testing: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())