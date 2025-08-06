#!/bin/bash

# ===========================================
# Multi-Tenant SaaS Platform - Logs Script
# ===========================================
# 
# This script shows application logs
# Usage: ./logs.sh [service] [options]

set -euo pipefail

COMPOSE_FILE="infrastructure/docker/docker-compose.yml"
SERVICE=${1:-""}
FOLLOW=${2:-"--follow"}

# Colors for output
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}╔══════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║              Multi-Tenant SaaS Platform Logs            ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════════════════╝${NC}"
echo

if [[ -n "$SERVICE" ]]; then
    echo "Showing logs for service: $SERVICE"
    docker-compose -f "$COMPOSE_FILE" logs $FOLLOW "$SERVICE"
else
    echo "Showing logs for all services..."
    echo "Available services: backend, ui, db, redis"
    echo "Usage: ./logs.sh [service] to view specific service logs"
    echo
    docker-compose -f "$COMPOSE_FILE" logs $FOLLOW
fi