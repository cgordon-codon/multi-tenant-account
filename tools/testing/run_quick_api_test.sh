#!/bin/bash

# Quick API Testing Script
# Runs a fast validation of the API endpoints to ensure everything is working

set -e  # Exit on any error

echo "🧪 Quick API Testing Suite"
echo "========================="
echo

# Configuration
BACKEND_URL="http://localhost:8000"
FLASK_UI_URL="http://localhost:5001"
DB_URL="postgresql://postgres:dev_password_change_in_prod@localhost:5432/saas_platform"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    local status=$1
    local message=$2
    
    case $status in
        "SUCCESS")
            echo -e "${GREEN}✅ $message${NC}"
            ;;
        "ERROR")
            echo -e "${RED}❌ $message${NC}"
            ;;
        "WARNING")
            echo -e "${YELLOW}⚠️  $message${NC}"
            ;;
        "INFO")
            echo -e "${BLUE}ℹ️  $message${NC}"
            ;;
    esac
}

# Function to check if a service is responding
check_service() {
    local service_name=$1
    local url=$2
    local expected_status=${3:-200}
    
    echo "Checking $service_name..."
    
    if response=$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 5 --max-time 10 "$url" 2>/dev/null); then
        if [ "$response" = "$expected_status" ]; then
            print_status "SUCCESS" "$service_name is responding (HTTP $response)"
            return 0
        else
            print_status "ERROR" "$service_name returned HTTP $response (expected $expected_status)"
            return 1
        fi
    else
        print_status "ERROR" "$service_name is not responding or unreachable"
        return 1
    fi
}

# Function to check database connectivity
check_database() {
    echo "Checking database connectivity..."
    
    if command -v psql >/dev/null 2>&1; then
        if psql "$DB_URL" -c "SELECT 1;" >/dev/null 2>&1; then
            print_status "SUCCESS" "Database is accessible"
            
            # Check for test data
            org_count=$(psql "$DB_URL" -t -c "SELECT COUNT(*) FROM organizations;" 2>/dev/null | xargs)
            user_count=$(psql "$DB_URL" -t -c "SELECT COUNT(*) FROM users;" 2>/dev/null | xargs)
            admin_count=$(psql "$DB_URL" -t -c "SELECT COUNT(*) FROM admin_users;" 2>/dev/null | xargs)
            
            print_status "INFO" "Data counts - Organizations: $org_count, Users: $user_count, Admins: $admin_count"
            
            if [ "$org_count" -gt 0 ] && [ "$user_count" -gt 0 ]; then
                print_status "SUCCESS" "Test data is available"
                return 0
            else
                print_status "WARNING" "No test data found - run data generation first"
                return 1
            fi
        else
            print_status "ERROR" "Cannot connect to database"
            return 1
        fi
    else
        print_status "WARNING" "psql not available - skipping database check"
        return 1
    fi
}

# Function to test basic API endpoints
test_api_endpoints() {
    echo "Testing basic API endpoints..."
    
    # Test health endpoint
    if check_service "Backend Health" "$BACKEND_URL/health"; then
        api_healthy=true
    else
        api_healthy=false
    fi
    
    # Test detailed health endpoint
    if curl -s "$BACKEND_URL/health/detailed" | grep -q "healthy"; then
        print_status "SUCCESS" "Detailed health check passed"
    else
        print_status "WARNING" "Detailed health check may have issues"
    fi
    
    # Test RLS status (if available)
    if curl -s "$BACKEND_URL/rls/status" >/dev/null 2>&1; then
        print_status "SUCCESS" "RLS status endpoint accessible"
    else
        print_status "INFO" "RLS status endpoint not available (may be disabled)"
    fi
    
    return $([[ "$api_healthy" == "true" ]] && echo 0 || echo 1)
}

# Function to test Flask UI
test_flask_ui() {
    echo "Testing Flask UI..."
    
    if check_service "Flask UI Health" "$FLASK_UI_URL/health"; then
        # Test UI-API integration
        if curl -s "$FLASK_UI_URL/api/status" | grep -q "healthy"; then
            print_status "SUCCESS" "Flask UI to Backend integration working"
            return 0
        else
            print_status "WARNING" "Flask UI to Backend integration may have issues"
            return 1
        fi
    else
        print_status "ERROR" "Flask UI is not responding"
        return 1
    fi
}

# Function to run quick authentication test
test_authentication() {
    echo "Testing API authentication..."
    
    # Test missing credentials (should return 401)
    if response=$(curl -s -o /dev/null -w "%{http_code}" "$BACKEND_URL/users/"); then
        if [ "$response" = "401" ]; then
            print_status "SUCCESS" "Authentication properly rejects missing credentials (HTTP 401)"
            return 0
        else
            print_status "WARNING" "Authentication test returned HTTP $response (expected 401)"
            return 1
        fi
    else
        print_status "ERROR" "Cannot test authentication endpoint"
        return 1
    fi
}

# Function to check Docker services
check_docker_services() {
    echo "Checking Docker services..."
    
    if command -v docker >/dev/null 2>&1 && command -v docker-compose >/dev/null 2>&1; then
        # Check if containers are running
        if docker-compose ps | grep -q "Up"; then
            running_services=$(docker-compose ps --services --filter status=running | wc -l | xargs)
            print_status "SUCCESS" "$running_services Docker services are running"
            
            # Show service status
            print_status "INFO" "Service status:"
            docker-compose ps --format "table {{.Service}}\t{{.State}}\t{{.Status}}" | while IFS= read -r line; do
                if [[ $line == *"Service"* ]]; then
                    continue  # Skip header
                fi
                echo "  $line"
            done
            return 0
        else
            print_status "ERROR" "No Docker services are running"
            print_status "INFO" "Run 'docker-compose up -d' to start services"
            return 1
        fi
    else
        print_status "WARNING" "Docker or docker-compose not available"
        return 1
    fi
}

# Function to run a quick Python API test
run_python_quick_test() {
    echo "Running Python API quick test..."
    
    if python3 -c "
import requests
import sys
import time

try:
    # Quick health check
    start_time = time.time()
    response = requests.get('$BACKEND_URL/health', timeout=10)
    duration = time.time() - start_time
    
    if response.status_code == 200:
        print(f'✅ Health check passed in {duration:.2f}s')
        
        # Try to get some basic API info
        response = requests.get('$BACKEND_URL/', timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f'✅ Root endpoint accessible - Environment: {data.get(\"environment\", \"unknown\")}')
            sys.exit(0)
        else:
            print(f'⚠️  Root endpoint returned {response.status_code}')
            sys.exit(1)
    else:
        print(f'❌ Health check failed: HTTP {response.status_code}')
        sys.exit(1)
        
except Exception as e:
    print(f'❌ Python API test failed: {e}')
    sys.exit(1)
"; then
        print_status "SUCCESS" "Python API quick test passed"
        return 0
    else
        print_status "ERROR" "Python API quick test failed"
        return 1
    fi
}

# Main execution
main() {
    local overall_success=true
    
    print_status "INFO" "Starting quick API validation..."
    echo
    
    # Check Docker services
    if ! check_docker_services; then
        overall_success=false
    fi
    echo
    
    # Check core services
    if ! test_api_endpoints; then
        overall_success=false
    fi
    echo
    
    # Check database
    if ! check_database; then
        overall_success=false
    fi
    echo
    
    # Check Flask UI (optional)
    test_flask_ui || print_status "WARNING" "Flask UI test failed (continuing...)"
    echo
    
    # Test authentication
    if ! test_authentication; then
        overall_success=false
    fi
    echo
    
    # Run Python quick test
    if ! run_python_quick_test; then
        overall_success=false
    fi
    echo
    
    # Summary
    echo "========================="
    if [ "$overall_success" = true ]; then
        print_status "SUCCESS" "All critical tests passed! 🎉"
        echo
        print_status "INFO" "Ready to run comprehensive tests:"
        echo "  python run_comprehensive_api_tests.py --quick"
        echo "  python api_testing_suite.py --mode all"
        echo
        exit 0
    else
        print_status "ERROR" "Some critical tests failed"
        echo
        print_status "INFO" "Troubleshooting steps:"
        echo "  1. Start Docker services: docker-compose up -d"
        echo "  2. Wait for services: sleep 30"
        echo "  3. Generate test data: python comprehensive_test_data_generator.py"
        echo "  4. Retry this test: ./run_quick_api_test.sh"
        echo
        exit 1
    fi
}

# Check if required commands are available
if ! command -v curl >/dev/null 2>&1; then
    print_status "ERROR" "curl is required but not installed"
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    print_status "ERROR" "python3 is required but not installed"
    exit 1
fi

# Run main function
main "$@"