#!/bin/bash

# Comprehensive Health Check Script for Multi-tenant SaaS Platform
# This script performs health checks on all critical services

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"
TIMEOUT="${TIMEOUT:-30}"
VERBOSE="${VERBOSE:-false}"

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

# Health check results
declare -A health_results
total_checks=0
passed_checks=0
failed_checks=0

# Generic health check function
check_service() {
    local service_name="$1"
    local check_type="$2"
    local endpoint="$3"
    local expected_status="${4:-200}"
    local description="$5"
    
    total_checks=$((total_checks + 1))
    
    if [[ "$VERBOSE" == "true" ]]; then
        log_info "Checking $service_name: $description"
    fi
    
    case "$check_type" in
        "http")
            if response=$(curl -s -w "%{http_code}" -o /dev/null --max-time "$TIMEOUT" "$endpoint" 2>/dev/null); then
                if [[ "$response" == "$expected_status" ]]; then
                    health_results["$service_name"]="PASS"
                    passed_checks=$((passed_checks + 1))
                    if [[ "$VERBOSE" == "true" ]]; then
                        log_success "$service_name is healthy (HTTP $response)"
                    fi
                    return 0
                else
                    health_results["$service_name"]="FAIL"
                    failed_checks=$((failed_checks + 1))
                    log_error "$service_name health check failed (HTTP $response, expected $expected_status)"
                    return 1
                fi
            else
                health_results["$service_name"]="FAIL"
                failed_checks=$((failed_checks + 1))
                log_error "$service_name is not accessible"
                return 1
            fi
            ;;
        "tcp")
            local host=$(echo "$endpoint" | cut -d':' -f1)
            local port=$(echo "$endpoint" | cut -d':' -f2)
            
            if timeout "$TIMEOUT" bash -c "</dev/tcp/$host/$port" 2>/dev/null; then
                health_results["$service_name"]="PASS"
                passed_checks=$((passed_checks + 1))
                if [[ "$VERBOSE" == "true" ]]; then
                    log_success "$service_name is accessible"
                fi
                return 0
            else
                health_results["$service_name"]="FAIL"
                failed_checks=$((failed_checks + 1))
                log_error "$service_name is not accessible"
                return 1
            fi
            ;;
        "docker")
            if docker-compose -f "$COMPOSE_FILE" ps -q "$service_name" &>/dev/null; then
                local container_status
                container_status=$(docker-compose -f "$COMPOSE_FILE" ps "$service_name" | grep "$service_name" | awk '{print $4}' || echo "unknown")
                
                if [[ "$container_status" == "Up" ]] || [[ "$container_status" =~ "healthy" ]]; then
                    health_results["$service_name"]="PASS"
                    passed_checks=$((passed_checks + 1))
                    if [[ "$VERBOSE" == "true" ]]; then
                        log_success "$service_name container is running"
                    fi
                    return 0
                else
                    health_results["$service_name"]="FAIL"
                    failed_checks=$((failed_checks + 1))
                    log_error "$service_name container status: $container_status"
                    return 1
                fi
            else
                health_results["$service_name"]="FAIL"
                failed_checks=$((failed_checks + 1))
                log_error "$service_name container not found"
                return 1
            fi
            ;;
        *)
            log_error "Unknown check type: $check_type"
            return 1
            ;;
    esac
}

# Database specific health check
check_database() {
    local service_name="$1"
    local container_name="$2"
    
    total_checks=$((total_checks + 1))
    
    if [[ "$VERBOSE" == "true" ]]; then
        log_info "Checking $service_name database connectivity"
    fi
    
    if docker-compose -f "$COMPOSE_FILE" exec -T "$container_name" pg_isready -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-saas_platform}" &>/dev/null; then
        health_results["$service_name"]="PASS"
        passed_checks=$((passed_checks + 1))
        if [[ "$VERBOSE" == "true" ]]; then
            log_success "$service_name database is ready"
        fi
        return 0
    else
        health_results["$service_name"]="FAIL"
        failed_checks=$((failed_checks + 1))
        log_error "$service_name database is not ready"
        return 1
    fi
}

# Redis specific health check
check_redis() {
    local service_name="$1"
    local container_name="$2"
    
    total_checks=$((total_checks + 1))
    
    if [[ "$VERBOSE" == "true" ]]; then
        log_info "Checking $service_name connectivity"
    fi
    
    if docker-compose -f "$COMPOSE_FILE" exec -T "$container_name" redis-cli ping | grep -q "PONG" 2>/dev/null; then
        health_results["$service_name"]="PASS"
        passed_checks=$((passed_checks + 1))
        if [[ "$VERBOSE" == "true" ]]; then
            log_success "$service_name is responding"
        fi
        return 0
    else
        health_results["$service_name"]="FAIL"
        failed_checks=$((failed_checks + 1))
        log_error "$service_name is not responding"
        return 1
    fi
}

# API endpoint specific checks
check_api_endpoints() {
    local base_url="$1"
    
    # Health endpoint
    check_service "API-Health" "http" "$base_url/health" "200" "Health endpoint"
    
    # API docs (if enabled)
    if [[ "${DOCS_ENABLED:-true}" == "true" ]]; then
        check_service "API-Docs" "http" "$base_url/docs" "200" "API documentation"
    fi
    
    # Metrics endpoint (internal)
    check_service "API-Metrics" "http" "$base_url/metrics" "200" "Metrics endpoint"
    
    # FastUI root
    check_service "FastUI-Root" "http" "$base_url/" "200" "FastUI interface"
}

# Performance checks
check_performance() {
    local base_url="$1"
    
    if [[ "$VERBOSE" == "true" ]]; then
        log_info "Performing performance checks..."
    fi
    
    # Response time check
    local response_time
    response_time=$(curl -o /dev/null -s -w "%{time_total}" --max-time "$TIMEOUT" "$base_url/health" 2>/dev/null || echo "999")
    
    if (( $(echo "$response_time < 2.0" | bc -l) )); then
        log_success "API response time: ${response_time}s (good)"
    elif (( $(echo "$response_time < 5.0" | bc -l) )); then
        log_warning "API response time: ${response_time}s (acceptable)"
    else
        log_error "API response time: ${response_time}s (slow)"
    fi
}

# Resource usage checks
check_resources() {
    if [[ "$VERBOSE" == "true" ]]; then
        log_info "Checking resource usage..."
    fi
    
    # Get container stats
    local container_stats
    container_stats=$(docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}" 2>/dev/null || echo "Unable to get stats")
    
    if [[ "$container_stats" != "Unable to get stats" ]]; then
        echo
        log_info "Container Resource Usage:"
        echo "$container_stats"
        echo
    fi
}

# Main health check routine
main() {
    log_info "Starting comprehensive health check for Multi-tenant SaaS Platform"
    
    # Parse command line arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -v|--verbose)
                VERBOSE=true
                shift
                ;;
            -t|--timeout)
                TIMEOUT="$2"
                shift 2
                ;;
            -f|--compose-file)
                COMPOSE_FILE="$2"
                shift 2
                ;;
            --help)
                echo "Usage: $0 [OPTIONS]"
                echo "Options:"
                echo "  -v, --verbose         Enable verbose output"
                echo "  -t, --timeout SECS    Set timeout for checks (default: 30)"
                echo "  -f, --compose-file    Docker compose file to use"
                echo "  --help                Show this help message"
                exit 0
                ;;
            *)
                log_error "Unknown option: $1"
                exit 1
                ;;
        esac
    done
    
    # Determine base URL
    local base_url="http://localhost:8000"
    if [[ -f "$COMPOSE_FILE" ]] && grep -q "nginx" "$COMPOSE_FILE"; then
        base_url="http://localhost"
    fi
    
    echo "Health Check Configuration:"
    echo "  Base URL: $base_url"
    echo "  Timeout: ${TIMEOUT}s"
    echo "  Compose File: $COMPOSE_FILE"
    echo "  Verbose: $VERBOSE"
    echo
    
    # Container health checks
    log_info "Checking container status..."
    check_service "Backend" "docker" "backend" "" "Backend container"
    check_service "PostgreSQL" "docker" "postgres" "" "PostgreSQL container"
    check_service "Redis" "docker" "redis" "" "Redis container"
    
    if grep -q "nginx" "$COMPOSE_FILE" 2>/dev/null; then
        check_service "Nginx" "docker" "nginx" "" "Nginx container"
    fi
    
    if grep -q "prometheus" "$COMPOSE_FILE" 2>/dev/null; then
        check_service "Prometheus" "docker" "prometheus" "" "Prometheus container"
    fi
    
    if grep -q "grafana" "$COMPOSE_FILE" 2>/dev/null; then
        check_service "Grafana" "docker" "grafana" "" "Grafana container"
    fi
    
    # Database connectivity
    log_info "Checking database connectivity..."
    check_database "PostgreSQL-Connect" "postgres"
    
    # Redis connectivity
    log_info "Checking cache connectivity..."
    check_redis "Redis-Connect" "redis"
    
    # Network connectivity checks
    log_info "Checking network connectivity..."
    check_service "PostgreSQL-Network" "tcp" "localhost:5432" "" "PostgreSQL network access"
    check_service "Redis-Network" "tcp" "localhost:6379" "" "Redis network access"
    
    # HTTP service checks
    log_info "Checking HTTP services..."
    check_api_endpoints "$base_url"
    
    if grep -q "grafana" "$COMPOSE_FILE" 2>/dev/null; then
        check_service "Grafana-HTTP" "http" "http://localhost:3000/api/health" "200" "Grafana HTTP service"
    fi
    
    if grep -q "prometheus" "$COMPOSE_FILE" 2>/dev/null; then
        check_service "Prometheus-HTTP" "http" "http://localhost:9090/-/healthy" "200" "Prometheus HTTP service"
    fi
    
    # Performance checks
    check_performance "$base_url"
    
    # Resource usage
    check_resources
    
    # Summary
    echo
    log_info "Health Check Summary:"
    echo "  Total Checks: $total_checks"
    echo "  Passed: $passed_checks"
    echo "  Failed: $failed_checks"
    echo
    
    if [[ $failed_checks -eq 0 ]]; then
        log_success "🎉 All health checks passed!"
        echo
        echo "Service URLs:"
        echo "  Application: $base_url"
        echo "  API Docs: $base_url/docs"
        echo "  Grafana: http://localhost:3000"
        echo "  Prometheus: http://localhost:9090"
        exit 0
    else
        log_error "❌ $failed_checks health check(s) failed"
        echo
        echo "Failed Services:"
        for service in "${!health_results[@]}"; do
            if [[ "${health_results[$service]}" == "FAIL" ]]; then
                echo "  - $service"
            fi
        done
        echo
        echo "Troubleshooting:"
        echo "  1. Check service logs: docker-compose logs [service]"
        echo "  2. Restart failed services: docker-compose restart [service]"
        echo "  3. Check system resources: docker stats"
        echo "  4. Verify configuration files"
        exit 1
    fi
}

# Execute main function with all arguments
main "$@"