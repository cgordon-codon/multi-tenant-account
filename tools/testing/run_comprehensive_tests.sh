#!/bin/bash

# Comprehensive Test Runner for Multi-Tenant SaaS Application
# This script runs various test suites with different configurations

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
TEST_ENV=${TEST_ENV:-"testing"}
PARALLEL_WORKERS=${PARALLEL_WORKERS:-"auto"}
COVERAGE_THRESHOLD=${COVERAGE_THRESHOLD:-80}
LOG_LEVEL=${LOG_LEVEL:-"INFO"}

# Directories
TEST_DIR="tests"
REPORT_DIR="test-reports"
LOG_DIR="test-logs"
COVERAGE_DIR="htmlcov"

# Ensure directories exist
mkdir -p "$REPORT_DIR" "$LOG_DIR" "$COVERAGE_DIR"

echo -e "${BLUE}🧪 Multi-Tenant SaaS Comprehensive Test Suite${NC}"
echo "=================================================="
echo "Environment: $TEST_ENV"
echo "Parallel Workers: $PARALLEL_WORKERS"
echo "Coverage Threshold: $COVERAGE_THRESHOLD%"
echo ""

# Function to print section headers
print_section() {
    echo ""
    echo -e "${YELLOW}$1${NC}"
    echo "$(printf '=%.0s' {1..50})"
}

# Function to run tests with error handling
run_test_suite() {
    local test_name="$1"
    local test_command="$2"
    local optional="${3:-false}"
    
    print_section "Running $test_name"
    
    if eval "$test_command"; then
        echo -e "${GREEN}✅ $test_name passed${NC}"
        return 0
    else
        if [ "$optional" = "true" ]; then
            echo -e "${YELLOW}⚠️  $test_name failed (optional)${NC}"
            return 0
        else
            echo -e "${RED}❌ $test_name failed${NC}"
            return 1
        fi
    fi
}

# Check if pytest is available
if ! command -v pytest &> /dev/null; then
    echo -e "${RED}❌ pytest not found. Please install test requirements:${NC}"
    echo "pip install -r test-requirements.txt"
    exit 1
fi

# Export test environment variables
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
export TESTING=true
export TEST_DATABASE_URL="postgresql://saasuser:saaspass123@localhost:5432/test_saas_db"
export REDIS_URL="redis://localhost:6379/1"

# 1. Fast Unit Tests
run_test_suite "Unit Tests (Fast)" \
    "pytest tests/unit/ -m 'unit and fast' -v --tb=short --durations=10 --junit-xml=$REPORT_DIR/unit-fast.xml"

# 2. All Unit Tests
run_test_suite "Unit Tests (Complete)" \
    "pytest tests/unit/ -m unit -v --tb=short --durations=20 --junit-xml=$REPORT_DIR/unit-complete.xml"

# 3. Integration Tests
run_test_suite "Integration Tests" \
    "pytest tests/integration/ -m integration -v --tb=short --durations=20 --junit-xml=$REPORT_DIR/integration.xml"

# 4. Security Tests
run_test_suite "Security Tests" \
    "pytest tests/security/ -m security -v --tb=short --durations=10 --junit-xml=$REPORT_DIR/security.xml"

# 5. API Tests
run_test_suite "API Tests" \
    "pytest tests/integration/test_api_integration.py tests/unit/test_fastui_components.py -m api -v --tb=short --junit-xml=$REPORT_DIR/api.xml"

# 6. Database Tests
run_test_suite "Database Tests" \
    "pytest tests/integration/test_database.py tests/security/test_tenant_isolation.py -m 'database or rls' -v --tb=short --junit-xml=$REPORT_DIR/database.xml"

# 7. Performance Tests (Optional)
run_test_suite "Performance Tests" \
    "pytest tests/performance/ -m performance -v --tb=short --durations=10 --junit-xml=$REPORT_DIR/performance.xml" \
    "true"

# 8. End-to-End Tests (Optional - requires browser)
if [ "${RUN_E2E_TESTS:-false}" = "true" ]; then
    run_test_suite "End-to-End Tests" \
        "pytest tests/e2e/ -m e2e --tb=short --durations=10 --junit-xml=$REPORT_DIR/e2e.xml" \
        "true"
else
    echo -e "${YELLOW}⏭️  Skipping E2E tests (set RUN_E2E_TESTS=true to run)${NC}"
fi

# 9. Coverage Report
print_section "Generating Coverage Report"
if pytest tests/ \
    --cov=app \
    --cov-report=html:$COVERAGE_DIR \
    --cov-report=xml:$REPORT_DIR/coverage.xml \
    --cov-report=term-missing \
    --cov-fail-under=$COVERAGE_THRESHOLD \
    --junit-xml=$REPORT_DIR/coverage-test.xml \
    -q; then
    echo -e "${GREEN}✅ Coverage report generated${NC}"
    echo "HTML report: $COVERAGE_DIR/index.html"
else
    echo -e "${RED}❌ Coverage below threshold ($COVERAGE_THRESHOLD%)${NC}"
fi

# 10. Parallel Test Run (All tests except E2E)
if [ "${RUN_PARALLEL_TESTS:-false}" = "true" ]; then
    print_section "Parallel Test Execution"
    pytest tests/ \
        -m "not e2e and not slow" \
        -n "$PARALLEL_WORKERS" \
        --tb=short \
        --durations=20 \
        --junit-xml=$REPORT_DIR/parallel.xml \
        --dist=worksteal
fi

# 11. Security Vulnerability Scan
if command -v safety &> /dev/null; then
    print_section "Security Vulnerability Scan"
    if safety check --json --output $REPORT_DIR/safety-report.json; then
        echo -e "${GREEN}✅ No known security vulnerabilities found${NC}"
    else
        echo -e "${YELLOW}⚠️  Security vulnerabilities detected - check report${NC}"
    fi
else
    echo -e "${YELLOW}⏭️  Skipping security scan (safety not installed)${NC}"
fi

# 12. Code Quality Checks
if [ "${RUN_QUALITY_CHECKS:-false}" = "true" ]; then
    print_section "Code Quality Checks"
    
    # Linting
    if command -v flake8 &> /dev/null; then
        echo "Running flake8..."
        flake8 app/ tests/ --output-file=$REPORT_DIR/flake8-report.txt --tee || true
    fi
    
    # Type checking
    if command -v mypy &> /dev/null; then
        echo "Running mypy..."
        mypy app/ --html-report $REPORT_DIR/mypy-report/ || true
    fi
    
    # Security linting
    if command -v bandit &> /dev/null; then
        echo "Running bandit..."
        bandit -r app/ -f json -o $REPORT_DIR/bandit-report.json || true
    fi
fi

# 13. Test Result Summary
print_section "Test Summary"

# Count test results
TOTAL_TESTS=$(find $REPORT_DIR -name "*.xml" -exec grep -o 'tests="[0-9]*"' {} \; | grep -o '[0-9]*' | awk '{sum += $1} END {print sum}' 2>/dev/null || echo "0")
FAILED_TESTS=$(find $REPORT_DIR -name "*.xml" -exec grep -o 'failures="[0-9]*"' {} \; | grep -o '[0-9]*' | awk '{sum += $1} END {print sum}' 2>/dev/null || echo "0")
ERROR_TESTS=$(find $REPORT_DIR -name "*.xml" -exec grep -o 'errors="[0-9]*"' {} \; | grep -o '[0-9]*' | awk '{sum += $1} END {print sum}' 2>/dev/null || echo "0")

echo "Total Tests: $TOTAL_TESTS"
echo "Failed Tests: $FAILED_TESTS"
echo "Error Tests: $ERROR_TESTS"
echo "Success Rate: $(( (TOTAL_TESTS - FAILED_TESTS - ERROR_TESTS) * 100 / TOTAL_TESTS ))%" 2>/dev/null || echo "N/A"

# Reports location
echo ""
echo "📊 Test Reports Generated:"
echo "  - HTML Coverage: $COVERAGE_DIR/index.html"
echo "  - XML Reports: $REPORT_DIR/"
echo "  - Logs: $LOG_DIR/"

# Final status
if [ "$FAILED_TESTS" -eq 0 ] && [ "$ERROR_TESTS" -eq 0 ]; then
    echo -e "${GREEN}🎉 All tests passed successfully!${NC}"
    exit 0
else
    echo -e "${RED}💥 Some tests failed. Check reports for details.${NC}"
    exit 1
fi