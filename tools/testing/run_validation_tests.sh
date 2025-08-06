#!/bin/bash

# Comprehensive Validation Test Runner Script
# Runs the complete data validation and pipeline integrity testing framework

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Configuration
DEFAULT_TIMEOUT=7200  # 2 hours
TEST_DIR="tests/validation"
REPORTS_DIR="test-reports"
LOGS_DIR="test-logs"

# Create necessary directories
mkdir -p "$REPORTS_DIR"
mkdir -p "$LOGS_DIR"

# Function to print colored output
print_status() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $1"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_info() {
    echo -e "${CYAN}ℹ️  $1${NC}"
}

# Function to check prerequisites
check_prerequisites() {
    print_status "Checking prerequisites..."
    
    # Check Python version
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 is required but not installed"
        exit 1
    fi
    
    # Check pytest
    if ! python3 -c "import pytest" 2>/dev/null; then
        print_error "pytest is required but not installed"
        print_info "Install with: pip install pytest"
        exit 1
    fi
    
    # Check required packages
    local required_packages=("requests" "psutil" "selenium" "sqlalchemy")
    for package in "${required_packages[@]}"; do
        if ! python3 -c "import $package" 2>/dev/null; then
            print_warning "$package is not installed - some tests may be skipped"
        fi
    done
    
    # Check if services are running
    if ! curl -s http://localhost:8000/health > /dev/null; then
        print_warning "Backend API (localhost:8000) is not responding - API tests may fail"
    fi
    
    if ! curl -s http://localhost:5000/health > /dev/null 2>&1; then
        print_warning "UI service (localhost:5000) is not responding - UI tests will be skipped"
    fi
    
    # Check database connectivity
    if ! python3 -c "
import os
import psycopg2
try:
    conn = psycopg2.connect(
        host=os.getenv('POSTGRES_HOST', 'localhost'),
        port=os.getenv('POSTGRES_PORT', '5432'),
        user=os.getenv('POSTGRES_USER', 'saasuser'),
        password=os.getenv('POSTGRES_PASSWORD', 'saaspass123'),
        database=os.getenv('POSTGRES_DB', 'saas_db')
    )
    conn.close()
    print('Database connection successful')
except Exception as e:
    print(f'Database connection failed: {e}')
    exit(1)
" 2>/dev/null; then
        print_warning "Database connection failed - database tests may fail"
    fi
    
    print_success "Prerequisites check completed"
}

# Function to run specific test suite
run_test_suite() {
    local suite_name="$1"
    local markers="$2"
    local timeout="$3"
    local critical="$4"
    
    print_status "Running $suite_name test suite..."
    
    local timestamp=$(date '+%Y%m%d_%H%M%S')
    local log_file="$LOGS_DIR/${suite_name}_${timestamp}.log"
    local json_report="$REPORTS_DIR/${suite_name}_${timestamp}.json"
    local html_report="$REPORTS_DIR/${suite_name}_${timestamp}.html"
    local junit_xml="$REPORTS_DIR/${suite_name}_${timestamp}.xml"
    
    # Build pytest command
    local pytest_cmd="python3 -m pytest"
    pytest_cmd+=" $TEST_DIR/test_${suite_name}.py"
    pytest_cmd+=" -v --tb=short"
    pytest_cmd+=" --timeout=$timeout --timeout-method=thread"
    
    # Add markers if specified
    if [[ -n "$markers" ]]; then
        pytest_cmd+=" -m \"$markers\""
    fi
    
    # Add reporting options
    pytest_cmd+=" --html=$html_report --self-contained-html"
    pytest_cmd+=" --json-report --json-report-file=$json_report"
    pytest_cmd+=" --junit-xml=$junit_xml"
    
    # Add coverage for critical tests
    if [[ "$critical" == "true" ]]; then
        pytest_cmd+=" --cov=app --cov-report=html:$REPORTS_DIR/coverage_${suite_name}_${timestamp}"
        pytest_cmd+=" --cov-report=term"
    fi
    
    # Run the test suite
    local start_time=$(date +%s)
    if eval "$pytest_cmd" 2>&1 | tee "$log_file"; then
        local end_time=$(date +%s)
        local duration=$((end_time - start_time))
        print_success "$suite_name completed successfully in ${duration}s"
        return 0
    else
        local end_time=$(date +%s)
        local duration=$((end_time - start_time))
        print_error "$suite_name failed after ${duration}s"
        return 1
    fi
}

# Function to run comprehensive test suite
run_comprehensive_tests() {
    print_status "Starting comprehensive validation test run"
    echo
    
    local overall_start=$(date +%s)
    local failed_suites=()
    local critical_failed=false
    
    # Database Integrity Tests (Critical)
    if run_test_suite "database_integrity" "database and integration" 1800 "true"; then
        print_success "Database integrity tests passed"
    else
        print_error "Database integrity tests failed (CRITICAL)"
        failed_suites+=("database_integrity")
        critical_failed=true
    fi
    echo
    
    # API Validation Tests (Critical)  
    if run_test_suite "api_validation" "api and integration" 2400 "true"; then
        print_success "API validation tests passed"
    else
        print_error "API validation tests failed (CRITICAL)"
        failed_suites+=("api_validation")
        critical_failed=true
    fi
    echo
    
    # SDV Pipeline Tests (Non-Critical)
    if run_test_suite "sdv_pipeline" "sdv" 3600 "false"; then
        print_success "SDV pipeline tests passed"
    else
        print_warning "SDV pipeline tests failed (non-critical)"
        failed_suites+=("sdv_pipeline")
    fi
    echo
    
    # UI Integration Tests (Non-Critical)
    if run_test_suite "ui_integration" "ui or browser" 2400 "false"; then
        print_success "UI integration tests passed"
    else
        print_warning "UI integration tests failed (non-critical)"
        failed_suites+=("ui_integration")
    fi
    echo
    
    # Load Testing (Non-Critical)
    if run_test_suite "load_testing" "performance or load" 3600 "false"; then
        print_success "Load testing completed"
    else
        print_warning "Load testing failed (non-critical)"
        failed_suites+=("load_testing")
    fi
    echo
    
    # Generate final report
    local overall_end=$(date +%s)
    local total_duration=$((overall_end - overall_start))
    
    print_status "Generating comprehensive report..."
    
    if command -v python3 &> /dev/null && [[ -f "$TEST_DIR/test_framework_runner.py" ]]; then
        python3 "$TEST_DIR/test_framework_runner.py" --output-dir "$REPORTS_DIR" || true
    fi
    
    # Print final summary
    echo
    echo "================================================================================"
    echo -e "${PURPLE}🏁 COMPREHENSIVE VALIDATION TEST RUN COMPLETE${NC}"
    echo "================================================================================"
    
    if [[ "$critical_failed" == "true" ]]; then
        print_error "CRITICAL TESTS FAILED - Pipeline validation failed"
        echo -e "${RED}Critical failures detected in:${NC}"
        for suite in "${failed_suites[@]}"; do
            if [[ "$suite" == "database_integrity" || "$suite" == "api_validation" ]]; then
                echo -e "${RED}  - $suite${NC}"
            fi
        done
    else
        print_success "ALL CRITICAL TESTS PASSED - Pipeline validation successful"
    fi
    
    echo
    print_info "Test Summary:"
    echo "  Total duration: ${total_duration}s"
    echo "  Failed suites: ${#failed_suites[@]}"
    echo "  Critical failures: $([[ "$critical_failed" == "true" ]] && echo "YES" || echo "NO")"
    
    if [[ ${#failed_suites[@]} -gt 0 ]]; then
        echo "  Failed test suites:"
        for suite in "${failed_suites[@]}"; do
            echo "    - $suite"
        done
    fi
    
    echo
    print_info "Reports and logs saved to:"
    echo "  Reports: $REPORTS_DIR/"
    echo "  Logs: $LOGS_DIR/"
    
    # Return appropriate exit code
    if [[ "$critical_failed" == "true" ]]; then
        return 1
    else
        return 0
    fi
}

# Function to show usage
show_usage() {
    cat << EOF
Usage: $0 [OPTIONS] [TEST_SUITE]

Run comprehensive data validation and pipeline integrity tests.

OPTIONS:
    -h, --help              Show this help message
    -c, --check             Check prerequisites only
    -f, --fast              Run with reduced timeouts (for development)
    -v, --verbose           Enable verbose output
    --ci                    Run in CI mode (fail fast on critical errors)
    --timeout SECONDS       Set custom timeout (default: $DEFAULT_TIMEOUT)
    --reports-dir DIR       Set custom reports directory (default: $REPORTS_DIR)

TEST_SUITES:
    all                     Run all test suites (default)
    database_integrity      Database integrity and RLS validation
    api_validation         API endpoint testing with auth/performance
    sdv_pipeline           SDV pipeline validation with data quality
    ui_integration         UI integration testing with real-time features
    load_testing           Load testing and scalability validation

Examples:
    $0                      # Run all tests
    $0 database_integrity   # Run only database tests
    $0 --fast --ci          # Quick run for CI
    $0 --check              # Check prerequisites only

EOF
}

# Main script logic
main() {
    local test_suite="all"
    local check_only=false
    local ci_mode=false
    local fast_mode=false
    local verbose=false
    local custom_timeout=""
    local custom_reports_dir=""
    
    # Parse command line arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_usage
                exit 0
                ;;
            -c|--check)
                check_only=true
                shift
                ;;
            -f|--fast)
                fast_mode=true
                shift
                ;;
            -v|--verbose)
                verbose=true
                shift
                ;;
            --ci)
                ci_mode=true
                shift
                ;;
            --timeout)
                custom_timeout="$2"
                shift 2
                ;;
            --reports-dir)
                custom_reports_dir="$2"
                shift 2
                ;;
            database_integrity|api_validation|sdv_pipeline|ui_integration|load_testing)
                test_suite="$1"
                shift
                ;;
            all)
                test_suite="all"
                shift
                ;;
            *)
                print_error "Unknown option: $1"
                show_usage
                exit 1
                ;;
        esac
    done
    
    # Update configuration based on options
    if [[ -n "$custom_timeout" ]]; then
        DEFAULT_TIMEOUT="$custom_timeout"
    fi
    
    if [[ -n "$custom_reports_dir" ]]; then
        REPORTS_DIR="$custom_reports_dir"
    fi
    
    if [[ "$fast_mode" == "true" ]]; then
        DEFAULT_TIMEOUT=1800  # 30 minutes
    fi
    
    if [[ "$verbose" == "true" ]]; then
        set -x  # Enable verbose shell execution
    fi
    
    # Print header
    echo "================================================================================"
    echo -e "${PURPLE}🧪 Multi-Tenant SaaS Comprehensive Validation Framework${NC}"
    echo "================================================================================"
    echo
    
    # Check prerequisites
    check_prerequisites
    echo
    
    if [[ "$check_only" == "true" ]]; then
        print_success "Prerequisites check completed - ready to run tests"
        exit 0
    fi
    
    # Run tests
    local exit_code=0
    
    if [[ "$test_suite" == "all" ]]; then
        if ! run_comprehensive_tests; then
            exit_code=1
        fi
    else
        # Run individual test suite
        local timeout=3600  # Default 1 hour for individual suites
        local markers=""
        local critical="false"
        
        case "$test_suite" in
            database_integrity)
                markers="database and integration"
                timeout=1800
                critical="true"
                ;;
            api_validation)
                markers="api and integration"
                timeout=2400
                critical="true"
                ;;
            sdv_pipeline)
                markers="sdv"
                timeout=3600
                critical="false"
                ;;
            ui_integration)
                markers="ui or browser"
                timeout=2400
                critical="false"
                ;;
            load_testing)
                markers="performance or load"
                timeout=3600
                critical="false"
                ;;
        esac
        
        if ! run_test_suite "$test_suite" "$markers" "$timeout" "$critical"; then
            if [[ "$critical" == "true" ]]; then
                exit_code=1
            fi
        fi
    fi
    
    # Handle CI mode
    if [[ "$ci_mode" == "true" ]]; then
        if [[ $exit_code -eq 0 ]]; then
            print_success "CI mode: All tests passed"
        else
            print_error "CI mode: Critical tests failed"
        fi
        exit $exit_code
    fi
    
    exit $exit_code
}

# Run main function with all arguments
main "$@"