#!/bin/bash

# ===========================================
# Multi-Tenant SaaS Platform - Reset Script
# ===========================================
# 
# This script resets the database and starts fresh
# Usage: ./reset.sh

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
        STEP)    echo -e "${BLUE}🔄 $message${NC}" ;;
    esac
}

echo -e "${YELLOW}╔══════════════════════════════════════════════════════════╗${NC}"
echo -e "${YELLOW}║        Reset Multi-Tenant SaaS Platform Database        ║${NC}"
echo -e "${YELLOW}╚══════════════════════════════════════════════════════════╝${NC}"
echo

log WARN "This will delete ALL data in your database!"
read -p "Are you sure you want to continue? (y/N): " confirm

if [[ $confirm != [yY] && $confirm != [yY][eE][sS] ]]; then
    log INFO "Reset cancelled."
    exit 0
fi

log STEP "Stopping services..."
docker-compose -f "$COMPOSE_FILE" down

log STEP "Removing database volumes..."
docker-compose -f "$COMPOSE_FILE" down -v

log STEP "Cleaning up containers and images..."
docker system prune -f

log STEP "Starting fresh services..."
docker-compose -f "$COMPOSE_FILE" up -d --build

log INFO "Reset complete! Database is now fresh."
log INFO "Starting services and waiting for health checks..."

# Wait for services
sleep 10
./start.sh