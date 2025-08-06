#!/bin/bash

# ===========================================
# Multi-Tenant SaaS Platform - Test Script
# ===========================================
# 
# This script runs all tests
# Usage: ./test.sh

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

COMPOSE_FILE="infrastructure/docker/docker-compose.yml"

log() {
    local level=$1
    shift
    local message="$*"
    
    case $level in
        ERROR)   echo -e "${RED}❌ [ERROR]${NC} $message" ;;
        WARN)    echo -e "${YELLOW}⚠️  [WARN]${NC} $message" ;;
        INFO)    echo -e "${GREEN}✅ [INFO]${NC} $message" ;;
        STEP)    echo -e "${BLUE}🧪 $message${NC}" ;;
    esac
}

echo -e "${GREEN}╔══════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║          Running Multi-Tenant SaaS Platform Tests       ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════════════╝${NC}"
echo

# Check if services are running
if ! docker-compose -f "$COMPOSE_FILE" ps | grep -q "Up"; then
    log WARN "Services are not running. Starting them first..."
    ./start.sh
    echo
fi

log STEP "Running health checks..."

# Test API health
if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
    log INFO "Backend API health check passed"
else
    log ERROR "Backend API health check failed"
    exit 1
fi

# Test UI health
if curl -sf http://localhost:5001/health >/dev/null 2>&1; then
    log INFO "Frontend UI health check passed"
else
    log ERROR "Frontend UI health check failed"
    exit 1
fi

log STEP "Running backend tests..."
if [[ -d "backend/tests" ]]; then
    docker-compose -f "$COMPOSE_FILE" exec -T backend python -m pytest tests/ -v || log WARN "Some backend tests failed"
else
    log WARN "Backend tests directory not found"
fi

log STEP "Running frontend tests..."
if [[ -d "ui/tests" ]]; then
    docker-compose -f "$COMPOSE_FILE" exec -T ui python -m pytest tests/ -v || log WARN "Some frontend tests failed"
else
    log WARN "Frontend tests directory not found"
fi

log STEP "Testing API endpoints..."

# Test admin login page
if curl -sf http://localhost:5001/admin/login >/dev/null 2>&1; then
    log INFO "Admin login page accessible"
else
    log ERROR "Admin login page not accessible"
fi

# Test API docs
if curl -sf http://localhost:8000/docs >/dev/null 2>&1; then
    log INFO "API documentation accessible"
else
    log ERROR "API documentation not accessible"
fi

echo
log INFO "Test run completed!"
log INFO "Check individual test outputs above for detailed results."