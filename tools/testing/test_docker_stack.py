"""
Docker Stack Integration Tests for Multi-Tenant SaaS Application.

This test suite covers:
- Docker service startup and health checks
- Inter-service communication (UI -> Backend -> Database)
- Volume mounting and data persistence
- Environment variable propagation
- Network connectivity and DNS resolution
- Service recovery and restart behavior

Run with: python -m pytest test_docker_stack.py -v -s
"""

import json
import os
import socket
import subprocess
import time
import requests
import pytest
import docker
import psycopg2
from typing import Dict, List, Optional
from urllib.parse import urljoin

# Docker configuration
COMPOSE_FILE = "docker-compose.yml"
COMPOSE_PROJECT_NAME = "saas-integration-test"
SERVICES = ["db", "backend", "ui", "redis"]

# Service endpoints
BACKEND_URL = os.getenv("TEST_BACKEND_URL", "http://localhost:8000")
UI_URL = os.getenv("TEST_UI_URL", "http://localhost:5000")
DB_HOST = os.getenv("TEST_DB_HOST", "localhost")
DB_PORT = int(os.getenv("TEST_DB_PORT", "5432"))
REDIS_HOST = os.getenv("TEST_REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("TEST_REDIS_PORT", "6379"))

# Test timeouts
SERVICE_STARTUP_TIMEOUT = 120  # seconds
HEALTH_CHECK_TIMEOUT = 60      # seconds
SERVICE_READY_INTERVAL = 5     # seconds


class DockerStackManager:
    """Manages Docker stack lifecycle for testing."""
    
    def __init__(self, compose_file: str = COMPOSE_FILE, project_name: str = COMPOSE_PROJECT_NAME):
        self.compose_file = compose_file
        self.project_name = project_name
        self.docker_client = docker.from_env()
        
    def start_stack(self, services: List[str] = None) -> bool:
        """Start Docker stack and wait for services to be ready."""
        try:
            # Stop and remove existing containers
            self.stop_stack()
            
            # Build and start services
            cmd = [
                "docker-compose", 
                "-f", self.compose_file,
                "-p", self.project_name,
                "up", "-d", "--build"
            ]
            
            if services:
                cmd.extend(services)
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.returncode != 0:
                print(f"Failed to start stack: {result.stderr}")
                return False
            
            # Wait for services to be ready
            return self.wait_for_services(services or SERVICES)
            
        except Exception as e:
            print(f"Error starting Docker stack: {e}")
            return False
    
    def stop_stack(self):
        """Stop and clean up Docker stack."""
        try:
            # Stop services
            subprocess.run([
                "docker-compose", 
                "-f", self.compose_file,
                "-p", self.project_name,
                "down", "-v", "--remove-orphans"
            ], capture_output=True, timeout=60)
            
            # Clean up any remaining containers
            try:
                containers = self.docker_client.containers.list(
                    all=True,
                    filters={"label": f"com.docker.compose.project={self.project_name}"}
                )
                for container in containers:
                    container.remove(force=True)
            except Exception as e:
                print(f"Warning: Failed to clean up containers: {e}")
                
        except Exception as e:
            print(f"Error stopping Docker stack: {e}")
    
    def wait_for_services(self, services: List[str]) -> bool:
        """Wait for all services to be healthy."""
        start_time = time.time()
        
        while time.time() - start_time < SERVICE_STARTUP_TIMEOUT:
            all_ready = True
            
            for service in services:
                if not self.is_service_ready(service):
                    all_ready = False
                    break
            
            if all_ready:
                print("All services are ready!")
                return True
            
            print(f"Waiting for services... ({int(time.time() - start_time)}s)")
            time.sleep(SERVICE_READY_INTERVAL)
        
        print(f"Timeout waiting for services after {SERVICE_STARTUP_TIMEOUT}s")
        return False
    
    def is_service_ready(self, service_name: str) -> bool:
        """Check if a specific service is ready."""
        try:
            if service_name == "db":
                return self.is_postgres_ready()
            elif service_name == "backend":
                return self.is_backend_ready()
            elif service_name == "ui":
                return self.is_ui_ready()
            elif service_name == "redis":
                return self.is_redis_ready()
            else:
                return self.is_container_running(service_name)
        except Exception as e:
            print(f"Error checking {service_name}: {e}")
            return False
    
    def is_postgres_ready(self) -> bool:
        """Check if PostgreSQL is ready."""
        try:
            conn = psycopg2.connect(
                host=DB_HOST,
                port=DB_PORT,
                user="saasuser",
                password="saaspass123",
                database="saas_db",
                connect_timeout=5
            )
            conn.close()
            return True
        except Exception:
            return False
    
    def is_backend_ready(self) -> bool:
        """Check if FastAPI backend is ready."""
        try:
            response = requests.get(f"{BACKEND_URL}/health", timeout=5)
            return response.status_code == 200
        except Exception:
            return False
    
    def is_ui_ready(self) -> bool:
        """Check if Flask UI is ready."""
        try:
            response = requests.get(f"{UI_URL}/health", timeout=5)
            return response.status_code == 200
        except Exception:
            return False
    
    def is_redis_ready(self) -> bool:
        """Check if Redis is ready."""
        try:
            import redis
            client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, socket_timeout=5)
            client.ping()
            return True
        except Exception:
            return False
    
    def is_container_running(self, service_name: str) -> bool:
        """Check if container is running."""
        try:
            containers = self.docker_client.containers.list(
                filters={
                    "label": f"com.docker.compose.project={self.project_name}",
                    "label": f"com.docker.compose.service={service_name}"
                }
            )
            return len(containers) > 0 and containers[0].status == "running"
        except Exception:
            return False
    
    def get_service_logs(self, service_name: str, tail: int = 50) -> str:
        """Get logs from a service."""
        try:
            result = subprocess.run([
                "docker-compose",
                "-f", self.compose_file,
                "-p", self.project_name,
                "logs", "--tail", str(tail), service_name
            ], capture_output=True, text=True, timeout=30)
            return result.stdout
        except Exception as e:
            return f"Error getting logs: {e}"
    
    def restart_service(self, service_name: str) -> bool:
        """Restart a specific service."""
        try:
            # Stop service
            subprocess.run([
                "docker-compose",
                "-f", self.compose_file,
                "-p", self.project_name,
                "stop", service_name
            ], capture_output=True, timeout=30)
            
            # Start service
            result = subprocess.run([
                "docker-compose",
                "-f", self.compose_file,
                "-p", self.project_name,
                "start", service_name
            ], capture_output=True, timeout=60)
            
            if result.returncode != 0:
                return False
            
            # Wait for service to be ready
            start_time = time.time()
            while time.time() - start_time < 60:
                if self.is_service_ready(service_name):
                    return True
                time.sleep(2)
            
            return False
            
        except Exception as e:
            print(f"Error restarting service {service_name}: {e}")
            return False


# Test fixtures
@pytest.fixture(scope="session")
def docker_stack():
    """Docker stack fixture with session scope."""
    stack = DockerStackManager()
    
    # Start the stack
    if not stack.start_stack():
        pytest.fail("Failed to start Docker stack")
    
    yield stack
    
    # Cleanup
    stack.stop_stack()


@pytest.fixture
def api_client():
    """API client for testing."""
    return requests.Session()


class TestDockerServices:
    """Test Docker service functionality."""
    
    def test_all_services_running(self, docker_stack):
        """Test that all expected services are running."""
        for service in SERVICES:
            assert docker_stack.is_container_running(service), f"Service {service} is not running"
    
    def test_database_service(self, docker_stack):
        """Test PostgreSQL database service."""
        assert docker_stack.is_postgres_ready()
        
        # Test database connection and basic operations
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user="saasuser",
            password="saaspass123",
            database="saas_db"
        )
        
        cursor = conn.cursor()
        cursor.execute("SELECT version()")
        version = cursor.fetchone()
        assert version is not None
        assert "PostgreSQL" in version[0]
        
        # Test tables exist (from migrations)
        cursor.execute("""
            SELECT table_name FROM information_schema.tables 
            WHERE table_schema = 'public'
        """)
        tables = [row[0] for row in cursor.fetchall()]
        assert "organizations" in tables
        assert "users" in tables
        assert "alembic_version" in tables
        
        cursor.close()
        conn.close()
    
    def test_backend_service(self, docker_stack):
        """Test FastAPI backend service."""
        assert docker_stack.is_backend_ready()
        
        # Test health endpoint
        response = requests.get(f"{BACKEND_URL}/health")
        assert response.status_code == 200
        
        health_data = response.json()
        assert health_data["status"] == "healthy"
        assert health_data["database"] == "connected"
        
        # Test API documentation endpoints
        response = requests.get(f"{BACKEND_URL}/docs")
        assert response.status_code == 200
        
        response = requests.get(f"{BACKEND_URL}/openapi.json")
        assert response.status_code == 200
    
    def test_ui_service(self, docker_stack):
        """Test Flask UI service."""
        assert docker_stack.is_ui_ready()
        
        # Test health endpoint
        response = requests.get(f"{UI_URL}/health")
        assert response.status_code == 200
        
        health_data = response.json()
        assert health_data["status"] == "healthy"
        assert "backend_status" in health_data
        
        # Test main page
        response = requests.get(f"{UI_URL}/")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")
    
    def test_redis_service(self, docker_stack):
        """Test Redis service."""
        assert docker_stack.is_redis_ready()
        
        # Test Redis operations
        import redis
        client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT)
        
        # Test set/get
        test_key = "docker_test_key"
        test_value = "docker_test_value"
        
        assert client.set(test_key, test_value)
        assert client.get(test_key).decode() == test_value
        assert client.delete(test_key) == 1


class TestServiceCommunication:
    """Test inter-service communication."""
    
    def test_ui_to_backend_communication(self, docker_stack):
        """Test UI service can communicate with backend."""
        # Test UI's backend status endpoint
        response = requests.get(f"{UI_URL}/api/status")
        assert response.status_code == 200
        
        status_data = response.json()
        assert status_data["backend_api"] == "healthy"
        assert status_data["status_code"] == 200
        assert "backend_response" in status_data
    
    def test_backend_to_database_communication(self, docker_stack):
        """Test backend service can communicate with database."""
        # Create an organization through the API
        org_data = {
            "name": "Docker Test Org",
            "description": "Test organization for Docker integration"
        }
        
        response = requests.post(f"{BACKEND_URL}/orgs/", json=org_data)
        assert response.status_code == 201
        
        created_org = response.json()
        assert created_org["name"] == org_data["name"]
        assert "id" in created_org
        assert "api_key" in created_org
        
        # Verify in database directly
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user="saasuser",
            password="saaspass123",
            database="saas_db"
        )
        
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM organizations WHERE name = %s", (org_data["name"],))
        result = cursor.fetchone()
        assert result is not None
        assert result[0] == org_data["name"]
        
        cursor.close()
        conn.close()
    
    def test_full_stack_workflow(self, docker_stack):
        """Test complete workflow through all services."""
        # 1. Create organization via backend API
        org_data = {"name": "Full Stack Test Org"}
        response = requests.post(f"{BACKEND_URL}/orgs/", json=org_data)
        assert response.status_code == 201
        org = response.json()
        
        # 2. Use API credentials to create user
        headers = {
            "X-API-Key": org["api_key"],
            "X-API-Secret": org["api_secret"]
        }
        
        user_data = {
            "email": "test@fullstack.com",
            "password": "testpass123",
            "first_name": "Full",
            "last_name": "Stack"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/orgs/{org['id']}/users/",
            json=user_data,
            headers=headers
        )
        assert response.status_code == 201
        user = response.json()
        
        # 3. List users through API
        response = requests.get(f"{BACKEND_URL}/users/", headers=headers)
        assert response.status_code == 200
        users = response.json()
        assert len(users) == 1
        assert users[0]["email"] == user_data["email"]
        
        # 4. Verify UI can reach backend
        response = requests.get(f"{UI_URL}/api/status")
        assert response.status_code == 200
        assert response.json()["backend_api"] == "healthy"


class TestEnvironmentConfiguration:
    """Test environment variable propagation and configuration."""
    
    def test_backend_environment_variables(self, docker_stack):
        """Test backend service has correct environment variables."""
        # Test that backend is using correct database URL
        response = requests.get(f"{BACKEND_URL}/health")
        assert response.status_code == 200
        
        health_data = response.json()
        assert health_data["database"] == "connected"
        
        # The fact that database connection works confirms DATABASE_URL is correct
    
    def test_ui_environment_variables(self, docker_stack):
        """Test UI service has correct environment variables."""
        # Test that UI can reach backend (confirms BACKEND_API_URL is correct)
        response = requests.get(f"{UI_URL}/api/status")
        assert response.status_code == 200
        
        status_data = response.json()
        assert status_data["backend_api"] == "healthy"
    
    def test_cors_configuration(self, docker_stack):
        """Test CORS configuration allows UI to access backend."""
        # Make a preflight request from UI origin
        headers = {
            "Origin": UI_URL,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type"
        }
        
        response = requests.options(f"{BACKEND_URL}/orgs/", headers=headers)
        
        # Backend should allow CORS
        assert response.status_code in [200, 204]
        assert "Access-Control-Allow-Origin" in response.headers


class TestVolumeAndPersistence:
    """Test data persistence and volume mounting."""
    
    def test_database_data_persistence(self, docker_stack):
        """Test database data persists across container restarts."""
        # Create test data
        org_data = {"name": "Persistence Test Org"}
        response = requests.post(f"{BACKEND_URL}/orgs/", json=org_data)
        assert response.status_code == 201
        org_id = response.json()["id"]
        
        # Restart database service
        assert docker_stack.restart_service("db")
        
        # Wait for backend to reconnect
        time.sleep(10)
        assert docker_stack.is_backend_ready()
        
        # Verify data still exists
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user="saasuser",
            password="saaspass123",
            database="saas_db"
        )
        
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM organizations WHERE id = %s", (org_id,))
        result = cursor.fetchone()
        assert result is not None
        assert result[1] == org_data["name"]
        
        cursor.close()
        conn.close()
    
    def test_redis_data_persistence(self, docker_stack):
        """Test Redis data persistence (if configured)."""
        import redis
        client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT)
        
        # Set test data
        test_key = "persistence_test"
        test_value = "test_value_123"
        assert client.set(test_key, test_value)
        
        # Restart Redis service
        assert docker_stack.restart_service("redis")
        
        # Check if data persists (depends on Redis configuration)
        client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT)
        try:
            # Data might not persist depending on Redis config (AOF/RDB)
            persisted_value = client.get(test_key)
            if persisted_value:
                assert persisted_value.decode() == test_value
            else:
                # If not persisted, just verify Redis is working
                assert client.set("new_test", "value")
        except Exception as e:
            pytest.fail(f"Redis not accessible after restart: {e}")


class TestServiceRecovery:
    """Test service recovery and fault tolerance."""
    
    def test_backend_service_recovery(self, docker_stack):
        """Test backend service can recover from failure."""
        # Verify backend is working
        assert docker_stack.is_backend_ready()
        
        # Restart backend service
        assert docker_stack.restart_service("backend")
        
        # Verify it's working again
        assert docker_stack.is_backend_ready()
        
        # Test API functionality
        response = requests.get(f"{BACKEND_URL}/health")
        assert response.status_code == 200
    
    def test_ui_service_recovery(self, docker_stack):
        """Test UI service can recover from failure."""
        # Verify UI is working
        assert docker_stack.is_ui_ready()
        
        # Restart UI service
        assert docker_stack.restart_service("ui")
        
        # Verify it's working again
        assert docker_stack.is_ui_ready()
        
        # Test UI functionality
        response = requests.get(f"{UI_URL}/health")
        assert response.status_code == 200
    
    def test_database_connection_recovery(self, docker_stack):
        """Test backend recovers from database disconnection."""
        # Verify system is working
        assert docker_stack.is_backend_ready()
        
        # Restart database
        assert docker_stack.restart_service("db")
        
        # Wait for backend to detect and recover from database restart
        time.sleep(15)  # Give time for connection pool to recover
        
        # Test that backend can reconnect and function
        max_retries = 10
        for i in range(max_retries):
            try:
                response = requests.get(f"{BACKEND_URL}/health", timeout=5)
                if response.status_code == 200:
                    health_data = response.json()
                    if health_data.get("database") == "connected":
                        break
            except Exception:
                pass
            
            if i < max_retries - 1:
                time.sleep(3)
        else:
            pytest.fail("Backend failed to recover database connection")


class TestNetworking:
    """Test Docker networking and DNS resolution."""
    
    def test_service_dns_resolution(self, docker_stack):
        """Test services can resolve each other by name."""
        # Test that UI can resolve backend by hostname
        # This is tested implicitly through UI's backend API calls
        response = requests.get(f"{UI_URL}/api/status")
        assert response.status_code == 200
        
        # The successful communication confirms DNS resolution works
        status_data = response.json()
        assert status_data["backend_api"] == "healthy"
    
    def test_network_isolation(self, docker_stack):
        """Test that services are in the same Docker network."""
        # All services should be able to communicate with each other
        # This is tested through the inter-service communication tests
        
        # Verify backend can reach database
        response = requests.get(f"{BACKEND_URL}/health")
        assert response.status_code == 200
        assert response.json()["database"] == "connected"
        
        # Verify UI can reach backend
        response = requests.get(f"{UI_URL}/api/status")
        assert response.status_code == 200
        assert response.json()["backend_api"] == "healthy"


class TestServiceLogs:
    """Test service logging and diagnostics."""
    
    def test_service_logs_available(self, docker_stack):
        """Test that service logs are accessible."""
        for service in SERVICES:
            logs = docker_stack.get_service_logs(service, tail=10)
            assert logs is not None
            assert isinstance(logs, str)
            # Don't assert on log content as it varies, just that we can get logs
    
    def test_error_logging(self, docker_stack):
        """Test that errors are properly logged."""
        # Generate an error by making invalid API request
        response = requests.post(f"{BACKEND_URL}/orgs/", json={"invalid": "data"})
        assert response.status_code == 422  # Validation error
        
        # Check that backend logged the error (basic check)
        logs = docker_stack.get_service_logs("backend", tail=20)
        # Logs should contain some activity, even if we can't verify specific error message
        assert len(logs) > 0


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v", "-s", "--tb=short"])