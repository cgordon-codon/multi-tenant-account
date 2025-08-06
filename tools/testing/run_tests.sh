#!/bin/bash

# Integration Test Runner Script for Multi-Tenant SaaS Application
# 
# This script provides comprehensive test execution with proper setup and cleanup.
# It handles Docker services, test databases, and parallel test execution.
#
# Usage:
#   ./run_tests.sh [options] [test_type]
#
# Test Types:
#   all          - Run all integration tests (default)
#   api          - Run API integration tests only
#   docker       - Run Docker stack tests only
#   workflows    - Run end-to-end workflow tests only
#   security     - Run security validation tests only
#   quick        - Run quick test suite (basic functionality)
#
# Options:
#   --setup-only    - Only setup test environment, don't run tests
#   --cleanup-only  - Only cleanup test environment
#   --no-cleanup    - Don't cleanup after tests (for debugging)
#   --parallel      - Run tests in parallel where possible
#   --verbose       - Verbose output
#   --coverage      - Generate coverage report
#   --docker        - Use Docker for test database
#   --local         - Use local services (default)
#   --headless      - Run UI tests in headless mode
#   --help          - Show this help message

set -e  # Exit on any error

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
TEST_DATABASE_NAME="test_saas_db"
DOCKER_COMPOSE_FILE="$PROJECT_ROOT/docker-compose.yml"
TEST_COMPOSE_PROJECT="saas-integration-test"

# Default values
TEST_TYPE="all"
SETUP_ONLY=false
CLEANUP_ONLY=false
NO_CLEANUP=false
PARALLEL=false
VERBOSE=false
COVERAGE=false
USE_DOCKER=false
HEADLESS=true
PYTEST_ARGS=""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Help function
show_help() {
    grep '^#' "$0" | grep -v '#!/bin/bash' | sed 's/^# //' | sed 's/^#//'
}

# Parse command line arguments
parse_args() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            --setup-only)
                SETUP_ONLY=true
                shift
                ;;
            --cleanup-only)
                CLEANUP_ONLY=true
                shift
                ;;
            --no-cleanup)
                NO_CLEANUP=true
                shift
                ;;
            --parallel)
                PARALLEL=true
                shift
                ;;
            --verbose)
                VERBOSE=true
                PYTEST_ARGS="$PYTEST_ARGS -v"
                shift
                ;;
            --coverage)
                COVERAGE=true
                PYTEST_ARGS="$PYTEST_ARGS --cov=app --cov-report=html --cov-report=term"
                shift
                ;;
            --docker)
                USE_DOCKER=true
                shift
                ;;
            --local)
                USE_DOCKER=false
                shift
                ;;
            --headless)
                HEADLESS=true
                shift
                ;;
            --help)
                show_help
                exit 0
                ;;
            all|api|docker|workflows|security|quick)
                TEST_TYPE="$1"
                shift
                ;;
            *)
                log_error "Unknown option: $1"
                show_help
                exit 1
                ;;
        esac
    done
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check Python
    if ! command -v python3 &> /dev/null; then
        log_error "Python 3 is required but not installed"
        exit 1
    fi
    
    # Check pip
    if ! command -v pip3 &> /dev/null; then
        log_error "pip3 is required but not installed"
        exit 1
    fi
    
    # Check pytest
    if ! python3 -c "import pytest" &> /dev/null; then
        log_error "pytest is required. Install with: pip3 install pytest"
        exit 1
    fi
    
    # Check Docker if needed
    if [[ "$USE_DOCKER" == "true" ]] || [[ "$TEST_TYPE" == "docker" ]] || [[ "$TEST_TYPE" == "all" ]]; then
        if ! command -v docker &> /dev/null; then
            log_error "Docker is required for Docker tests"
            exit 1
        fi
        
        if ! command -v docker-compose &> /dev/null; then
            log_error "docker-compose is required for Docker tests"
            exit 1
        fi
    fi
    
    # Check PostgreSQL client if using local database
    if [[ "$USE_DOCKER" == "false" ]]; then
        if ! command -v psql &> /dev/null; then
            log_warning "PostgreSQL client (psql) not found. Some tests may fail."
        fi
    fi
    
    log_success "Prerequisites check passed"
}

# Install test dependencies
install_dependencies() {
    log_info "Installing test dependencies..."
    
    # Create requirements file if it doesn't exist
    if [[ ! -f "$SCRIPT_DIR/test-requirements.txt" ]]; then
        cat > "$SCRIPT_DIR/test-requirements.txt" << EOF
pytest>=7.0.0
requests>=2.28.0
psycopg2-binary>=2.9.0
docker>=6.0.0
selenium>=4.0.0
pytest-cov>=4.0.0
pytest-xdist>=3.0.0
pytest-html>=3.0.0
EOF
    fi
    
    # Install dependencies
    pip3 install -r "$SCRIPT_DIR/test-requirements.txt" > /dev/null 2>&1
    
    log_success "Dependencies installed"
}

# Setup test environment
setup_environment() {
    log_info "Setting up test environment..."
    
    # Set environment variables
    export TEST_DATABASE_NAME="$TEST_DATABASE_NAME"
    export POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
    export POSTGRES_PORT="${POSTGRES_PORT:-5432}"
    export POSTGRES_USER="${POSTGRES_USER:-saasuser}"
    export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-saaspass123}"
    export TEST_API_URL="${TEST_API_URL:-http://localhost:8000}"
    export TEST_UI_URL="${TEST_UI_URL:-http://localhost:5000}"
    export TEST_BACKEND_URL="${TEST_BACKEND_URL:-http://localhost:8000}"
    
    # Create test logs directory
    mkdir -p "$SCRIPT_DIR/test-logs"
    
    log_success "Test environment setup complete"
}

# Setup Docker services for testing
setup_docker_services() {
    if [[ "$USE_DOCKER" == "true" ]] || [[ "$TEST_TYPE" == "docker" ]] || [[ "$TEST_TYPE" == "all" ]]; then
        log_info "Setting up Docker services..."
        
        # Stop any existing test containers
        docker-compose -f "$DOCKER_COMPOSE_FILE" -p "$TEST_COMPOSE_PROJECT" down -v --remove-orphans > /dev/null 2>&1 || true
        
        # Start services
        docker-compose -f "$DOCKER_COMPOSE_FILE" -p "$TEST_COMPOSE_PROJECT" up -d --build
        
        # Wait for services to be ready
        log_info "Waiting for services to be ready..."
        local max_wait=120
        local wait_time=0
        
        while [[ $wait_time -lt $max_wait ]]; do
            if curl -f http://localhost:8000/health > /dev/null 2>&1 && \
               curl -f http://localhost:5000/health > /dev/null 2>&1; then
                log_success "Docker services are ready"
                return 0
            fi
            
            sleep 5
            wait_time=$((wait_time + 5))
            
            if [[ $((wait_time % 20)) -eq 0 ]]; then
                log_info "Still waiting for services... ($wait_time/${max_wait}s)"
            fi
        done
        
        log_error "Services failed to start within $max_wait seconds"
        # Show logs for debugging
        docker-compose -f "$DOCKER_COMPOSE_FILE" -p "$TEST_COMPOSE_PROJECT" logs
        return 1
    fi
}

# Setup local test database
setup_test_database() {
    if [[ "$USE_DOCKER" == "false" ]]; then
        log_info "Setting up local test database..."
        
        # Check if PostgreSQL is running
        if ! pg_isready -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" > /dev/null 2>&1; then
            log_error "PostgreSQL is not running or not accessible"
            log_info "Please start PostgreSQL or use --docker option"
            return 1
        fi
        
        # Create test database (will be handled by test suite)
        log_success "Local test database setup complete"
    fi
}

# Run specific test suite
run_api_tests() {
    log_info "Running API integration tests..."
    python3 -m pytest "$SCRIPT_DIR/integration_tests.py" $PYTEST_ARGS \
        --html="$SCRIPT_DIR/test-logs/api-tests-report.html" \
        --self-contained-html
}

run_docker_tests() {
    log_info "Running Docker stack tests..."
    python3 -m pytest "$SCRIPT_DIR/test_docker_stack.py" $PYTEST_ARGS \
        --html="$SCRIPT_DIR/test-logs/docker-tests-report.html" \
        --self-contained-html
}

run_workflow_tests() {
    log_info "Running end-to-end workflow tests..."
    if [[ "$HEADLESS" == "true" ]]; then
        export HEADLESS_BROWSER=true
    fi
    python3 -m pytest "$SCRIPT_DIR/test_workflows.py" $PYTEST_ARGS \
        --html="$SCRIPT_DIR/test-logs/workflow-tests-report.html" \
        --self-contained-html
}

run_security_tests() {
    log_info "Running security validation tests..."
    python3 -m pytest "$SCRIPT_DIR/test_security.py" $PYTEST_ARGS \
        --html="$SCRIPT_DIR/test-logs/security-tests-report.html" \
        --self-contained-html
}

run_quick_tests() {
    log_info "Running quick test suite..."
    python3 -m pytest "$SCRIPT_DIR/integration_tests.py::TestAPIIntegration::test_health_check" \
        "$SCRIPT_DIR/integration_tests.py::TestAPIIntegration::test_create_organization_success" \
        "$SCRIPT_DIR/integration_tests.py::TestAPIIntegration::test_user_creation_success" \
        $PYTEST_ARGS \
        --html="$SCRIPT_DIR/test-logs/quick-tests-report.html" \
        --self-contained-html
}

# Run all tests
run_all_tests() {
    log_info "Running all integration tests..."
    
    local test_files=(
        "$SCRIPT_DIR/integration_tests.py"
        "$SCRIPT_DIR/test_docker_stack.py"
        "$SCRIPT_DIR/test_workflows.py"
        "$SCRIPT_DIR/test_security.py"
    )
    
    if [[ "$PARALLEL" == "true" ]]; then
        # Run tests in parallel
        python3 -m pytest "${test_files[@]}" $PYTEST_ARGS \
            -n auto \
            --html="$SCRIPT_DIR/test-logs/all-tests-report.html" \
            --self-contained-html
    else
        # Run tests sequentially
        python3 -m pytest "${test_files[@]}" $PYTEST_ARGS \
            --html="$SCRIPT_DIR/test-logs/all-tests-report.html" \
            --self-contained-html
    fi
}

# Cleanup function
cleanup() {
    if [[ "$NO_CLEANUP" == "true" ]]; then
        log_info "Skipping cleanup (--no-cleanup specified)"
        return 0
    fi
    
    log_info "Cleaning up test environment..."
    
    # Stop Docker services
    if [[ "$USE_DOCKER" == "true" ]] || [[ "$TEST_TYPE" == "docker" ]] || [[ "$TEST_TYPE" == "all" ]]; then
        docker-compose -f "$DOCKER_COMPOSE_FILE" -p "$TEST_COMPOSE_PROJECT" down -v --remove-orphans > /dev/null 2>&1 || true
        
        # Clean up any dangling containers
        docker container prune -f > /dev/null 2>&1 || true
    fi
    
    # Clean up test database (handled by individual tests)
    
    log_success "Cleanup complete"
}

# Signal handlers
trap cleanup EXIT
trap 'log_error "Test execution interrupted"; exit 1' INT TERM

# Main execution
main() {
    parse_args "$@"
    
    log_info "Multi-Tenant SaaS Integration Test Runner"
    log_info "Test type: $TEST_TYPE"
    log_info "Use Docker: $USE_DOCKER"
    
    # Handle cleanup-only mode
    if [[ "$CLEANUP_ONLY" == "true" ]]; then
        cleanup
        exit 0
    fi
    
    # Check prerequisites
    check_prerequisites
    
    # Install dependencies
    install_dependencies
    
    # Setup environment
    setup_environment
    
    # Setup services
    setup_docker_services
    setup_test_database
    
    # Handle setup-only mode
    if [[ "$SETUP_ONLY" == "true" ]]; then
        log_success "Setup complete. Services are ready for testing."
        exit 0
    fi
    
    # Run tests
    local start_time=$(date +%s)
    local test_result=0
    
    case "$TEST_TYPE" in
        "api")
            run_api_tests || test_result=$?
            ;;
        "docker")
            run_docker_tests || test_result=$?
            ;;
        "workflows")
            run_workflow_tests || test_result=$?
            ;;
        "security")
            run_security_tests || test_result=$?
            ;;
        "quick")
            run_quick_tests || test_result=$?
            ;;
        "all")
            run_all_tests || test_result=$?
            ;;
        *)
            log_error "Unknown test type: $TEST_TYPE"
            exit 1
            ;;
    esac
    
    local end_time=$(date +%s)
    local duration=$((end_time - start_time))
    
    # Display results
    echo
    log_info "Test execution completed in ${duration}s"
    
    if [[ $test_result -eq 0 ]]; then
        log_success "All tests passed!"
    else
        log_error "Some tests failed (exit code: $test_result)"
    fi
    
    # Show report locations
    echo
    log_info "Test reports available in: $SCRIPT_DIR/test-logs/"
    ls -la "$SCRIPT_DIR/test-logs/" 2>/dev/null || true
    
    # Coverage report
    if [[ "$COVERAGE" == "true" ]]; then
        echo
        log_info "Coverage report generated: htmlcov/index.html"
    fi
    
    exit $test_result
}

# Run main function
main "$@"