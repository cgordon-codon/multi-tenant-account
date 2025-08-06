#!/bin/bash

# ===========================================
# Multi-Tenant SaaS Platform - Stop Script
# ===========================================
# 
# This script cleanly stops all services
# Usage: ./stop.sh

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
        STEP)    echo -e "${BLUE}🛑 $message${NC}" ;;
    esac
}

echo -e "${BLUE}╔══════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║          Stopping Multi-Tenant SaaS Platform            ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════════════════╝${NC}"
echo

log STEP "Stopping services..."

if [[ -f "$COMPOSE_FILE" ]]; then
    docker-compose -f "$COMPOSE_FILE" down
    log INFO "All services stopped successfully"
    
    # Show final status
    echo
    log INFO "Final container status:"
    docker-compose -f "$COMPOSE_FILE" ps
    
    echo
    log INFO "To start again, run: ./start.sh"
else
    log ERROR "Docker Compose file not found: $COMPOSE_FILE"
    exit 1
fi