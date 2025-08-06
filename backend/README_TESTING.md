# Integration Testing Suite

Comprehensive integration testing suite for the Multi-Tenant SaaS Application.

## Overview

This testing suite provides complete coverage of:
- **API Integration Tests** - FastAPI backend endpoints and authentication
- **Database Integration Tests** - PostgreSQL with Alembic migrations  
- **Docker Stack Tests** - Service communication and orchestration
- **End-to-End Workflow Tests** - Complete user journeys
- **Security Validation Tests** - Authentication, authorization, and data isolation
- **Multi-tenant Data Isolation** - Tenant separation verification

## Quick Start

### Prerequisites

```bash
# Install Python dependencies
pip install -r test-requirements.txt

# Ensure PostgreSQL is running (or use Docker)
# Ensure Docker and docker-compose are installed for Docker tests
```

### Running Tests

```bash
# Run all tests
./run_tests.sh

# Run specific test types
./run_tests.sh api          # API integration tests only
./run_tests.sh docker       # Docker stack tests only
./run_tests.sh workflows    # End-to-end workflow tests only
./run_tests.sh security     # Security validation tests only
./run_tests.sh quick        # Quick smoke tests

# Run with options
./run_tests.sh --verbose --coverage all
./run_tests.sh --parallel --docker workflows
./run_tests.sh --headless workflows
```

### Using pytest directly

```bash
# Run all tests
pytest -v

# Run specific test files
pytest integration_tests.py -v
pytest test_docker_stack.py -v
pytest test_workflows.py -v
pytest test_security.py -v

# Run with coverage
pytest --cov=app --cov-report=html

# Run with markers
pytest -m api              # API tests only
pytest -m security         # Security tests only
pytest -m "not slow"       # Skip slow tests
```

## Test Suite Structure

### Core Test Files

- **`integration_tests.py`** - Comprehensive API and database integration tests
- **`test_docker_stack.py`** - Docker service orchestration and communication tests  
- **`test_workflows.py`** - End-to-end user journey and workflow tests
- **`test_security.py`** - Security validation and penetration tests

### Support Files

- **`conftest.py`** - Shared pytest fixtures and configuration
- **`pytest.ini`** - Pytest configuration and markers
- **`run_tests.sh`** - Test runner script with setup/cleanup
- **`test-requirements.txt`** - Test dependencies

## Test Categories

### API Integration Tests (`integration_tests.py`)

Tests FastAPI backend functionality:

```python
class TestAPIIntegration:
    def test_health_check()                    # Service health
    def test_create_organization_success()     # Organization creation
    def test_authentication_missing_headers()  # Auth validation
    def test_user_creation_success()           # User management
    def test_list_users_pagination()           # Data retrieval

class TestMultiTenantDataIsolation:
    def test_organization_data_isolation()     # Tenant separation
    def test_cross_tenant_access_prevention()  # Security boundaries

class TestDatabaseIntegration:
    def test_database_schema_creation()        # Alembic migrations
    def test_foreign_key_constraints()         # Data integrity
    def test_cascade_deletion()                # Relationship handling
```

### Docker Stack Tests (`test_docker_stack.py`)

Tests Docker service orchestration:

```python
class TestDockerServices:
    def test_all_services_running()            # Service startup
    def test_database_service()                # PostgreSQL health
    def test_backend_service()                 # FastAPI health
    def test_ui_service()                      # Flask UI health

class TestServiceCommunication:
    def test_ui_to_backend_communication()     # Inter-service calls
    def test_backend_to_database_communication() # DB connectivity
    def test_full_stack_workflow()             # End-to-end flow

class TestVolumeAndPersistence:
    def test_database_data_persistence()       # Data persistence
    def test_service_recovery()                # Fault tolerance
```

### Workflow Tests (`test_workflows.py`)

Tests complete user journeys:

```python
class TestOrganizationOnboardingWorkflow:
    def test_complete_organization_setup()     # Full org setup
    def test_organization_api_key_rotation()   # Credential management

class TestUserManagementWorkflow:
    def test_user_lifecycle_workflow()         # User CRUD operations
    def test_bulk_user_creation_workflow()     # Batch operations

class TestUIWorkflows:
    def test_admin_login_workflow()            # Admin interface
    def test_organization_creation_through_ui() # UI workflows
    def test_organization_login_workflow()     # Tenant login

class TestErrorRecoveryWorkflows:
    def test_api_error_recovery_workflow()     # Error handling
    def test_authentication_error_recovery()   # Auth recovery
```

### Security Tests (`test_security.py`)

Tests security and data protection:

```python
class TestAuthenticationSecurity:
    def test_missing_authentication_headers()  # Auth enforcement
    def test_invalid_authentication_credentials() # Credential validation
    def test_authentication_header_injection() # Injection protection

class TestDataIsolationSecurity:
    def test_organization_data_isolation()     # Multi-tenant security
    def test_user_id_enumeration_protection()  # Information disclosure

class TestInputValidationSecurity:
    def test_sql_injection_protection()        # SQL injection
    def test_xss_protection()                  # Cross-site scripting
    def test_command_injection_protection()    # Command injection
    def test_path_traversal_protection()       # Directory traversal
```

## Test Configuration

### Environment Variables

```bash
# Service URLs
TEST_API_URL=http://localhost:8000          # Backend API URL
TEST_UI_URL=http://localhost:5000           # Frontend UI URL  
TEST_BACKEND_URL=http://localhost:8000      # Backend URL

# Database Configuration
POSTGRES_HOST=localhost                     # PostgreSQL host
POSTGRES_PORT=5432                          # PostgreSQL port
POSTGRES_USER=saasuser                      # Database user
POSTGRES_PASSWORD=saaspass123               # Database password
TEST_DATABASE_NAME=test_saas_db             # Test database name

# Test Options
HEADLESS_BROWSER=true                       # Run browser tests headless
CI=true                                     # CI environment flag
```

### pytest Markers

Use markers to run specific test categories:

```bash
pytest -m api              # API integration tests
pytest -m docker           # Docker stack tests  
pytest -m workflow         # End-to-end workflow tests
pytest -m security         # Security validation tests
pytest -m slow             # Slow running tests
pytest -m browser          # Browser automation tests
pytest -m "not slow"       # Skip slow tests
pytest -m "api or security" # Multiple markers
```

### Test Data Management

Tests use automatic fixtures for data management:

- **Isolated test database** - Each test session gets clean database
- **Automatic cleanup** - Test data cleaned after each test
- **Factory fixtures** - Generate realistic test data
- **Shared fixtures** - Common setup across tests

## Running in CI/CD

### GitHub Actions Example

```yaml
name: Integration Tests
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_DB: saas_db
          POSTGRES_USER: saasuser
          POSTGRES_PASSWORD: saaspass123
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    
    steps:
    - uses: actions/checkout@v3
    - uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install -r test-requirements.txt
    
    - name: Run integration tests
      run: ./run_tests.sh --parallel --coverage all
      env:
        POSTGRES_HOST: localhost
        POSTGRES_PORT: 5432
        HEADLESS_BROWSER: true
        CI: true
    
    - name: Upload coverage
      uses: codecov/codecov-action@v3
```

### Docker-based CI

```bash
# Run tests in Docker environment
./run_tests.sh --docker all

# Run with Docker Compose
docker-compose -f docker-compose.test.yml up --abort-on-container-exit
```

## Test Data and Fixtures

### Organization Test Data

```python
{
    "name": "Test Organization",
    "description": "Test organization for integration tests"
}
```

### User Test Data

```python
{
    "email": "test@example.com", 
    "password": "testpassword123",
    "first_name": "Test",
    "last_name": "User"
}
```

### Using Factories

```python
def test_with_generated_data(organization_factory, user_factory):
    org_data = organization_factory(name="Custom Org")
    user_data = user_factory(email="custom@test.com")
```

## Performance Testing

### Load Testing with Locust

```python
# Install: pip install locust
# Run: locust -f locustfile.py --host=http://localhost:8000

from locust import HttpUser, task, between

class SaaSUser(HttpUser):
    wait_time = between(1, 3)
    
    @task
    def create_organization(self):
        self.client.post("/orgs/", json={
            "name": f"Load Test Org {self.user_id}"
        })
```

### Performance Assertions

```python
def test_api_response_time(performance_timer):
    performance_timer.start()
    response = client.get("/health")
    performance_timer.stop()
    
    performance_timer.assert_faster_than(0.5)  # 500ms max
    assert response.status_code == 200
```

## Debugging Tests

### Running Individual Tests

```bash
# Run single test with verbose output
pytest integration_tests.py::TestAPIIntegration::test_health_check -v -s

# Run with debugger
pytest --pdb integration_tests.py::TestAPIIntegration::test_health_check

# Run with logging
pytest --log-cli-level=DEBUG integration_tests.py
```

### Test Debugging Options

```bash
# Keep test environment after failure
./run_tests.sh --no-cleanup api

# Setup environment only (for manual testing)
./run_tests.sh --setup-only

# View detailed logs
tail -f test-logs/pytest.log
```

### Docker Debugging

```bash
# View service logs
docker-compose -p saas-integration-test logs backend
docker-compose -p saas-integration-test logs db

# Connect to running container
docker-compose -p saas-integration-test exec backend bash

# View container status
docker-compose -p saas-integration-test ps
```

## Test Reports

Tests generate comprehensive reports:

- **HTML Reports** - `test-logs/*.html`
- **Coverage Reports** - `htmlcov/index.html`
- **JSON Reports** - `test-logs/*.json`
- **JUnit XML** - For CI integration

### Coverage Reporting

```bash
# Generate coverage report
pytest --cov=app --cov-report=html --cov-report=term

# View coverage
open htmlcov/index.html

# Coverage thresholds
pytest --cov=app --cov-fail-under=80
```

## Best Practices

### Test Organization
- Group related tests in classes
- Use descriptive test names
- Include docstrings for complex tests
- Use markers for test categorization

### Test Data
- Use factories for dynamic test data
- Clean up data after each test
- Use isolated test databases
- Avoid hard-coded values

### Assertions
- Use specific assertions
- Include meaningful error messages
- Test both positive and negative cases
- Verify error conditions

### Performance
- Run tests in parallel when possible
- Use appropriate test markers
- Skip slow tests in quick runs
- Monitor test execution time

## Troubleshooting

### Common Issues

**Services not starting**
```bash
# Check service health
curl http://localhost:8000/health
curl http://localhost:5000/health

# Check Docker services
docker-compose ps
docker-compose logs
```

**Database connection errors**
```bash
# Check PostgreSQL
pg_isready -h localhost -p 5432

# Check credentials
psql -h localhost -p 5432 -U saasuser -d saas_db
```

**Test failures**
```bash
# Run with verbose output
pytest -v -s

# Check test logs
cat test-logs/pytest.log

# Run single failing test
pytest path/to/test.py::test_name -v
```

**Browser tests not working**
```bash
# Install ChromeDriver
pip install webdriver-manager

# Run headless
pytest -m browser --headless

# Check browser options
pytest -m browser -v -s
```

For more help, check the individual test files and their docstrings.