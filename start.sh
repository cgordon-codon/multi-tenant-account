#!/bin/bash

# ===========================================
# Multi-Tenant SaaS Platform - Quick Start Script
# ===========================================
# 
# This script provides one-command startup for development
# Usage: ./start.sh
#
# What this script does:
# 1. Checks prerequisites (Docker)
# 2. Sets up environment configuration  
# 3. Starts all services with Docker Compose
# 4. Shows progress and provides access URLs

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
NC='\033[0m' # No Color

# Script configuration
PROJECT_NAME="Multi-Tenant SaaS Platform"
COMPOSE_FILE="infrastructure/docker/docker-compose.yml"
ENV_FILE=".env"
ENV_TEMPLATE="environments/development/.env"

# Logging function
log() {
    local level=$1
    shift
    local message="$*"
    
    case $level in
        ERROR)   echo -e "${RED}❌ [ERROR]${NC} $message" ;;
        WARN)    echo -e "${YELLOW}⚠️  [WARN]${NC} $message" ;;
        INFO)    echo -e "${GREEN}✅ [INFO]${NC} $message" ;;
        DEBUG)   echo -e "${BLUE}🔍 [DEBUG]${NC} $message" ;;
        STEP)    echo -e "${PURPLE}🚀 $message${NC}" ;;
    esac
}

# Print header
print_header() {
    echo
    echo -e "${BLUE}╔══════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║                                                          ║${NC}"
    echo -e "${BLUE}║               ${YELLOW}Multi-Tenant SaaS Platform${BLUE}               ║${NC}"
    echo -e "${BLUE}║                    ${GREEN}Quick Start Script${BLUE}                    ║${NC}"
    echo -e "${BLUE}║                                                          ║${NC}"
    echo -e "${BLUE}╚══════════════════════════════════════════════════════════╝${NC}"
    echo
}

# Check prerequisites
check_prerequisites() {
    log STEP "Checking prerequisites..."
    
    # Check if Docker is installed
    if ! command -v docker &>/dev/null; then
        log ERROR "Docker is not installed. Please install Docker and try again."
        log INFO "Install Docker from: https://docs.docker.com/get-docker/"
        exit 1
    fi
    
    # Check if Docker Compose is installed
    if ! command -v docker-compose &>/dev/null; then
        log ERROR "Docker Compose is not installed. Please install Docker Compose and try again."
        log INFO "Install Docker Compose from: https://docs.docker.com/compose/install/"
        exit 1
    fi
    
    # Check if Docker daemon is running
    if ! docker info &>/dev/null; then
        log ERROR "Docker daemon is not running. Please start Docker and try again."
        exit 1
    fi
    
    # Check if user has Docker permissions
    if ! docker ps &>/dev/null; then
        log ERROR "Permission denied accessing Docker. You may need to:"
        log INFO "1. Add your user to docker group: sudo usermod -aG docker \$USER"
        log INFO "2. Log out and back in, or run: newgrp docker"
        log INFO "3. Or run this script with sudo (not recommended)"
        exit 1
    fi
    
    log INFO "Prerequisites check passed"
}

# Setup environment configuration
setup_environment() {
    log STEP "Setting up environment configuration..."
    
    # Check if .env file exists
    if [[ ! -f "$ENV_FILE" ]]; then
        if [[ -f "$ENV_TEMPLATE" ]]; then
            log INFO "Creating .env file from template..."
            cp "$ENV_TEMPLATE" "$ENV_FILE"
            log INFO "Environment file created: $ENV_FILE"
        else
            log ERROR "Environment template not found: $ENV_TEMPLATE"
            log INFO "Please ensure the project structure is intact."
            exit 1
        fi
    else
        log INFO "Using existing environment file: $ENV_FILE"
    fi
    
    # Validate Docker Compose file exists
    if [[ ! -f "$COMPOSE_FILE" ]]; then
        log ERROR "Docker Compose file not found: $COMPOSE_FILE"
        log INFO "Please ensure you're running this script from the project root directory."
        exit 1
    fi
    
    log INFO "Environment configuration ready"
}

# Start services
start_services() {
    log STEP "Starting $PROJECT_NAME services..."
    
    # Pull latest images
    log INFO "Pulling latest images..."
    if ! docker-compose -f "$COMPOSE_FILE" pull; then
        log WARN "Failed to pull some images, continuing with local versions..."
    fi
    
    # Build and start services
    log INFO "Building and starting services..."
    docker-compose -f "$COMPOSE_FILE" up -d --build
    
    if [[ $? -eq 0 ]]; then
        log INFO "Services started successfully"
    else
        log ERROR "Failed to start services"
        log INFO "Check the logs with: docker-compose -f $COMPOSE_FILE logs"
        exit 1
    fi
}

# Wait for services to be ready
wait_for_services() {
    log STEP "Waiting for services to be ready..."
    
    local max_wait=120
    local wait_time=0
    local backend_ready=false
    local ui_ready=false
    
    while [[ $wait_time -lt $max_wait ]]; do
        # Check backend health
        if [[ "$backend_ready" == false ]] && curl -sf http://localhost:8000/health >/dev/null 2>&1; then
            log INFO "Backend API is ready ✓"
            backend_ready=true
        fi
        
        # Check UI health  
        if [[ "$ui_ready" == false ]] && curl -sf http://localhost:5001/health >/dev/null 2>&1; then
            log INFO "Frontend UI is ready ✓"
            ui_ready=true
        fi
        
        # Both services ready
        if [[ "$backend_ready" == true ]] && [[ "$ui_ready" == true ]]; then
            log INFO "All services are healthy and ready!"
            return 0
        fi
        
        # Show progress every 10 seconds
        if [[ $((wait_time % 10)) -eq 0 ]] && [[ $wait_time -gt 0 ]]; then
            log DEBUG "Still waiting... ($wait_time/${max_wait}s)"
        fi
        
        sleep 2
        wait_time=$((wait_time + 2))
    done
    
    # Timeout reached
    log WARN "Services took longer than expected to start"
    log INFO "You can check the status manually:"
    log INFO "  docker-compose -f $COMPOSE_FILE ps"
    log INFO "  docker-compose -f $COMPOSE_FILE logs"
}

# Show service status
show_status() {
    log STEP "Service Status:"
    echo
    
    # Show container status
    echo -e "${BLUE}Container Status:${NC}"
    docker-compose -f "$COMPOSE_FILE" ps
    echo
    
    # Test API endpoints
    echo -e "${BLUE}Health Checks:${NC}"
    
    # Backend API
    if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
        echo -e "  Backend API: ${GREEN}✓ Healthy${NC}"
    else
        echo -e "  Backend API: ${RED}✗ Not responding${NC}"
    fi
    
    # Frontend UI
    if curl -sf http://localhost:5001/health >/dev/null 2>&1; then
        echo -e "  Frontend UI: ${GREEN}✓ Healthy${NC}"
    else
        echo -e "  Frontend UI: ${RED}✗ Not responding${NC}"
    fi
    
    echo
}

# Show access information
show_access_info() {
    echo -e "${GREEN}╔══════════════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║                    🎉 SUCCESS! 🎉                        ║${NC}"
    echo -e "${GREEN}║              Your application is now running!            ║${NC}"
    echo -e "${GREEN}╚══════════════════════════════════════════════════════════╝${NC}"
    echo
    echo -e "${YELLOW}📱 ACCESS URLS:${NC}"
    echo -e "  🌐 Admin Interface:    ${BLUE}http://localhost:5001/admin/login${NC}"
    echo -e "  📊 Organization Portal: ${BLUE}http://localhost:5001/org/login${NC}"
    echo -e "  📚 API Documentation:   ${BLUE}http://localhost:8000/docs${NC}"
    echo -e "  ❤️  Health Check:       ${BLUE}http://localhost:8000/health${NC}"
    echo
    echo -e "${YELLOW}🔐 DEMO CREDENTIALS:${NC}"
    echo -e "  👤 Admin Username: ${GREEN}admin${NC}"
    echo -e "  🔑 Admin Password: ${GREEN}admin123${NC}"
    echo
    echo -e "${YELLOW}🛠️  USEFUL COMMANDS:${NC}"
    echo -e "  📜 View logs:          ${PURPLE}docker-compose -f $COMPOSE_FILE logs -f${NC}"
    echo -e "  📊 Check status:       ${PURPLE}docker-compose -f $COMPOSE_FILE ps${NC}"
    echo -e "  🛑 Stop services:      ${PURPLE}./stop.sh${NC} (or docker-compose -f $COMPOSE_FILE down)"
    echo -e "  🔄 Restart services:   ${PURPLE}docker-compose -f $COMPOSE_FILE restart${NC}"
    echo
    echo -e "${YELLOW}📖 DOCUMENTATION:${NC}"
    echo -e "  📝 Development Guide:   ${BLUE}docs/development/${NC}"
    echo -e "  🚀 Deployment Guide:    ${BLUE}docs/deployment/AWS_UBUNTU_EC2_INSTALLATION.md${NC}"
    echo -e "  🔐 Security Guide:      ${BLUE}docs/security/${NC}"
    echo
    echo -e "${GREEN}Happy coding! 🚀${NC}"
    echo
}

# Error handler
error_handler() {
    local line_no=$1
    log ERROR "An error occurred on line $line_no"
    log INFO "If you need help, check:"
    log INFO "  - Docker is running: docker info"
    log INFO "  - Container logs: docker-compose -f $COMPOSE_FILE logs"
    log INFO "  - Service status: docker-compose -f $COMPOSE_FILE ps"
    exit 1
}

trap 'error_handler $LINENO' ERR

# Main execution
main() {
    print_header
    check_prerequisites
    setup_environment
    start_services
    wait_for_services
    show_status
    show_access_info
}

# Run main function if script is executed directly
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi