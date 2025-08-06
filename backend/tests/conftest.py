"""
Pytest configuration and shared fixtures for integration tests.

This module provides:
- Shared test fixtures across all test modules
- Test configuration and setup
- Custom pytest plugins and hooks
- Test data factories and utilities
"""

import asyncio
import os
import pytest
import requests
import time
import uuid
from typing import Generator, Dict, Any
import psycopg2
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Test configuration constants
TEST_DATABASE_NAME = "test_saas_db_pytest"
BASE_API_URL = os.getenv("TEST_API_URL", "http://localhost:8000")
BASE_UI_URL = os.getenv("TEST_UI_URL", "http://localhost:5000")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_USER = os.getenv("POSTGRES_USER", "saasuser")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "saaspass123")


def pytest_configure(config):
    """Configure pytest with custom markers and options."""
    config.addinivalue_line(
        "markers", "api: mark test as API integration test"
    )
    config.addinivalue_line(
        "markers", "docker: mark test as Docker stack test"
    )
    config.addinivalue_line(
        "markers", "workflow: mark test as end-to-end workflow test"
    )
    config.addinivalue_line(
        "markers", "security: mark test as security validation test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
    config.addinivalue_line(
        "markers", "browser: mark test as requiring browser automation"
    )


def pytest_addoption(parser):
    """Add custom command line options."""
    parser.addoption(
        "--run-slow",
        action="store_true",
        default=False,
        help="Run slow tests"
    )
    parser.addoption(
        "--run-docker",
        action="store_true", 
        default=False,
        help="Run Docker integration tests"
    )
    parser.addoption(
        "--run-browser",
        action="store_true",
        default=False,
        help="Run browser-based tests"
    )
    parser.addoption(
        "--headless",
        action="store_true",
        default=True,
        help="Run browser tests in headless mode"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection based on command line options."""
    if not config.getoption("--run-slow"):
        skip_slow = pytest.mark.skip(reason="Need --run-slow option to run")
        for item in items:
            if "slow" in item.keywords:
                item.add_marker(skip_slow)
    
    if not config.getoption("--run-docker"):
        skip_docker = pytest.mark.skip(reason="Need --run-docker option to run")
        for item in items:
            if "docker" in item.keywords:
                item.add_marker(skip_docker)
    
    if not config.getoption("--run-browser"):
        skip_browser = pytest.mark.skip(reason="Need --run-browser option to run")
        for item in items:
            if "browser" in item.keywords:
                item.add_marker(skip_browser)


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def test_database_url():
    """Provide test database URL."""
    return f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{TEST_DATABASE_NAME}"


@pytest.fixture(scope="session")
def test_engine(test_database_url):
    """Create SQLAlchemy engine for test database."""
    # Create admin connection to create test database
    admin_url = f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/postgres"
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    
    # Create test database
    with admin_engine.connect() as conn:
        # Terminate existing connections
        conn.execute(text(f"""
            SELECT pg_terminate_backend(pid)
            FROM pg_stat_activity
            WHERE datname = '{TEST_DATABASE_NAME}' AND pid <> pg_backend_pid()
        """))
        
        # Drop and recreate database
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE_NAME}"))
        conn.execute(text(f"CREATE DATABASE {TEST_DATABASE_NAME}"))
    
    admin_engine.dispose()
    
    # Create test engine
    engine = create_engine(test_database_url)
    yield engine
    
    # Cleanup
    engine.dispose()
    
    # Drop test database
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f"""
            SELECT pg_terminate_backend(pid)
            FROM pg_stat_activity
            WHERE datname = '{TEST_DATABASE_NAME}' AND pid <> pg_backend_pid()
        """))
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE_NAME}"))
    admin_engine.dispose()


@pytest.fixture
def db_session(test_engine):
    """Provide database session with automatic cleanup."""
    Session = sessionmaker(bind=test_engine)
    session = Session()
    
    yield session
    
    # Cleanup
    session.rollback()
    session.close()


@pytest.fixture
def api_client():
    """Provide HTTP client for API testing."""
    session = requests.Session()
    session.timeout = 30
    yield session
    session.close()


@pytest.fixture
def clean_api_client(api_client):
    """Provide API client with cleared headers."""
    # Clear any existing auth headers
    api_client.headers.pop("X-API-Key", None)
    api_client.headers.pop("X-API-Secret", None)
    yield api_client


@pytest.fixture
def test_organization_data():
    """Provide test organization data."""
    return {
        "name": f"Test Org {uuid.uuid4().hex[:8]}",
        "description": "Test organization for integration tests"
    }


@pytest.fixture
def test_user_data():
    """Provide test user data."""
    return {
        "email": f"test.{uuid.uuid4().hex[:8]}@example.com",
        "password": "testpassword123",
        "first_name": "Test",
        "last_name": "User"
    }


@pytest.fixture
def created_organization(clean_api_client, test_organization_data):
    """Create and return a test organization."""
    response = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=test_organization_data)
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def authenticated_api_client(clean_api_client, created_organization):
    """Provide API client authenticated with organization credentials."""
    clean_api_client.headers.update({
        "X-API-Key": created_organization["api_key"],
        "X-API-Secret": created_organization["api_secret"]
    })
    yield clean_api_client


@pytest.fixture
def created_user(authenticated_api_client, created_organization, test_user_data):
    """Create and return a test user."""
    response = authenticated_api_client.post(
        f"{BASE_API_URL}/orgs/{created_organization['id']}/users/",
        json=test_user_data
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def service_health_check():
    """Ensure services are healthy before running tests."""
    def check_service(url, endpoint="/health", timeout=30):
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                response = requests.get(f"{url}{endpoint}", timeout=5)
                if response.status_code == 200:
                    return True
            except requests.RequestException:
                pass
            time.sleep(2)
        return False
    
    # Check backend
    if not check_service(BASE_API_URL):
        pytest.fail(f"Backend service at {BASE_API_URL} is not healthy")
    
    # Check UI (optional - only if running UI tests)
    try:
        requests.get(f"{BASE_UI_URL}/health", timeout=5)
    except requests.RequestException:
        # UI might not be running for API-only tests
        pass
    
    return True


@pytest.fixture(autouse=True)
def ensure_services_ready(service_health_check):
    """Automatically ensure services are ready for all tests."""
    pass  # The service_health_check fixture does the work


# Browser testing fixtures
@pytest.fixture
def browser_options(request):
    """Provide browser options for Selenium tests."""
    from selenium.webdriver.chrome.options import Options
    
    options = Options()
    
    # Always run headless in CI/automated environments
    if request.config.getoption("--headless") or os.getenv("CI"):
        options.add_argument("--headless")
    
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-web-security")
    options.add_argument("--allow-running-insecure-content")
    
    return options


@pytest.fixture
def chrome_driver(browser_options):
    """Provide Chrome WebDriver for browser tests."""
    from selenium import webdriver
    from selenium.common.exceptions import WebDriverException
    
    try:
        driver = webdriver.Chrome(options=browser_options)
        driver.implicitly_wait(10)
        yield driver
        driver.quit()
    except WebDriverException as e:
        pytest.skip(f"Chrome WebDriver not available: {e}")


# Test data factories using Faker
@pytest.fixture
def fake():
    """Provide Faker instance for generating test data."""
    from faker import Faker
    return Faker()


@pytest.fixture
def organization_factory(fake):
    """Factory for creating organization test data."""
    def _create_org_data(**overrides):
        data = {
            "name": fake.company(),
            "description": fake.catch_phrase()
        }
        data.update(overrides)
        return data
    return _create_org_data


@pytest.fixture
def user_factory(fake):
    """Factory for creating user test data."""
    def _create_user_data(**overrides):
        data = {
            "email": fake.email(),
            "password": fake.password(length=12),
            "first_name": fake.first_name(),
            "last_name": fake.last_name()
        }
        data.update(overrides)
        return data
    return _create_user_data


# Performance testing fixtures
@pytest.fixture
def performance_timer():
    """Provide performance timing utilities."""
    class Timer:
        def __init__(self):
            self.start_time = None
            self.end_time = None
        
        def start(self):
            self.start_time = time.time()
        
        def stop(self):
            self.end_time = time.time()
        
        @property
        def elapsed(self):
            if self.start_time and self.end_time:
                return self.end_time - self.start_time
            return None
        
        def assert_faster_than(self, seconds):
            assert self.elapsed is not None, "Timer not started/stopped"
            assert self.elapsed < seconds, f"Operation took {self.elapsed}s, expected < {seconds}s"
    
    return Timer()


# Cleanup fixtures
@pytest.fixture(autouse=True)
def cleanup_test_data(db_session):
    """Automatically clean up test data after each test."""
    yield
    
    try:
        # Clean up in reverse dependency order
        db_session.execute(text("DELETE FROM users"))
        db_session.execute(text("DELETE FROM organizations"))
        db_session.commit()
    except Exception:
        db_session.rollback()


# Logging and debugging fixtures
@pytest.fixture
def test_logger():
    """Provide logger for test debugging."""
    import logging
    
    logger = logging.getLogger("test")
    logger.setLevel(logging.DEBUG)
    
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    
    return logger