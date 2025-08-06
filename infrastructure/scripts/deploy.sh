#!/bin/bash

# Multi-tenant SaaS Platform Production Deployment Script
# This script handles production deployment with security checks and rollback capability

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_NAME="saas-platform"
DOCKER_REGISTRY="${DOCKER_REGISTRY:-}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
ENVIRONMENT="${ENVIRONMENT:-production}"
COMPOSE_FILE="docker-compose.prod.yml"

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

# Error handling
error_exit() {
    log_error "$1"
    exit "${2:-1}"
}

# Cleanup function
cleanup() {
    log_info "Cleaning up temporary files..."
    # Add cleanup logic here if needed
}

# Set trap for cleanup
trap cleanup EXIT

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check if running as root
    if [[ $EUID -eq 0 ]]; then
        error_exit "This script should not be run as root for security reasons"
    fi
    
    # Check required commands
    local required_commands=("docker" "docker-compose" "curl" "jq")
    for cmd in "${required_commands[@]}"; do
        if ! command -v "$cmd" &> /dev/null; then
            error_exit "$cmd is required but not installed"
        fi
    done
    
    # Check Docker daemon
    if ! docker info &> /dev/null; then
        error_exit "Docker daemon is not running"
    fi
    
    # Check if in correct directory
    if [[ ! -f "$COMPOSE_FILE" ]]; then
        error_exit "$COMPOSE_FILE not found. Please run from project root directory"
    fi
    
    # Check environment file
    if [[ ! -f ".env" ]]; then
        log_warning ".env file not found. Using .env.production.example as template"
        if [[ -f ".env.production.example" ]]; then
            cp ".env.production.example" ".env"
            log_warning "Please update .env with production values before continuing"
            read -p "Press Enter to continue once .env is configured..."
        else
            error_exit "No environment configuration found"
        fi
    fi
    
    log_success "Prerequisites check passed"
}

# Security validation
validate_security() {
    log_info "Validating security configuration..."
    
    # Check for default passwords
    local security_issues=0
    
    if grep -q "CHANGE_ME" .env 2>/dev/null; then
        log_error "Default passwords found in .env file. Please update all CHANGE_ME values"
        ((security_issues++))
    fi
    
    if grep -q "dev_password" .env 2>/dev/null; then
        log_error "Development passwords found in production environment"
        ((security_issues++))
    fi
    
    # Check SSL configuration
    if [[ "${SSL_ENABLED:-false}" == "true" ]]; then
        if [[ -z "${SSL_CERT_PATH:-}" ]] || [[ -z "${SSL_KEY_PATH:-}" ]]; then
            log_error "SSL enabled but certificate paths not configured"
            ((security_issues++))
        fi
    fi
    
    # Check secrets are properly set
    local required_secrets=("JWT_SECRET_KEY" "POSTGRES_PASSWORD" "REDIS_PASSWORD")
    for secret in "${required_secrets[@]}"; do
        if [[ -z "${!secret:-}" ]]; then
            log_error "Required secret $secret is not set"
            ((security_issues++))
        fi
    done
    
    if [[ $security_issues -gt 0 ]]; then
        error_exit "Security validation failed with $security_issues issues"
    fi
    
    log_success "Security validation passed"
}

# Build and push images
build_images() {
    log_info "Building Docker images..."
    
    # Build backend image
    log_info "Building backend image..."
    docker build -t "${PROJECT_NAME}/backend:${IMAGE_TAG}" \
        --target production \
        --build-arg BUILD_DATE="$(date -u +'%Y-%m-%dT%H:%M:%SZ')" \
        --build-arg VCS_REF="$(git rev-parse --short HEAD 2>/dev/null || echo 'unknown')" \
        .
    
    # Build GPU image if needed
    if [[ "${ENABLE_GPU:-false}" == "true" ]]; then
        log_info "Building GPU-enabled backend image..."
        docker build -f Dockerfile.gpu -t "${PROJECT_NAME}/backend-gpu:${IMAGE_TAG}" \
            --target production \
            --build-arg BUILD_DATE="$(date -u +'%Y-%m-%dT%H:%M:%SZ')" \
            --build-arg VCS_REF="$(git rev-parse --short HEAD 2>/dev/null || echo 'unknown')" \
            .
    fi
    
    # Push to registry if configured
    if [[ -n "$DOCKER_REGISTRY" ]]; then
        log_info "Pushing images to registry..."
        docker tag "${PROJECT_NAME}/backend:${IMAGE_TAG}" "${DOCKER_REGISTRY}/backend:${IMAGE_TAG}"
        docker push "${DOCKER_REGISTRY}/backend:${IMAGE_TAG}"
        
        if [[ "${ENABLE_GPU:-false}" == "true" ]]; then
            docker tag "${PROJECT_NAME}/backend-gpu:${IMAGE_TAG}" "${DOCKER_REGISTRY}/backend-gpu:${IMAGE_TAG}"
            docker push "${DOCKER_REGISTRY}/backend-gpu:${IMAGE_TAG}"
        fi
    fi
    
    log_success "Images built successfully"
}

# Initialize secrets
initialize_secrets() {
    log_info "Initializing Docker secrets..."
    
    # Create Docker secrets for production
    echo "$POSTGRES_PASSWORD" | docker secret create postgres_password - 2>/dev/null || true
    echo "$JWT_SECRET_KEY" | docker secret create jwt_secret_key - 2>/dev/null || true
    echo "${GRAFANA_PASSWORD:-admin}" | docker secret create grafana_password - 2>/dev/null || true
    echo "${ELASTIC_PASSWORD:-elastic}" | docker secret create elastic_password - 2>/dev/null || true
    
    log_success "Secrets initialized"
}

# Database migration
run_migrations() {
    log_info "Running database migrations..."
    
    # Start database services first
    docker-compose -f "$COMPOSE_FILE" up -d postgres-master
    
    # Wait for database to be ready
    log_info "Waiting for database to be ready..."
    local max_attempts=30
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        if docker-compose -f "$COMPOSE_FILE" exec -T postgres-master pg_isready -U "$POSTGRES_USER" &>/dev/null; then
            break
        fi
        log_info "Waiting for database... ($attempt/$max_attempts)"
        sleep 5
        ((attempt++))
    done
    
    if [[ $attempt -gt $max_attempts ]]; then
        error_exit "Database failed to start within timeout"
    fi
    
    # Run migrations
    log_info "Executing Alembic migrations..."
    docker run --rm \
        --network="${PROJECT_NAME}_saas-backend" \
        -e DATABASE_URL="$DATABASE_URL" \
        "${PROJECT_NAME}/backend:${IMAGE_TAG}" \
        alembic upgrade head
    
    log_success "Database migrations completed"
}

# Health check function
health_check() {
    local service_url="$1"
    local service_name="$2"
    local max_attempts=30
    local attempt=1
    
    log_info "Checking health of $service_name..."
    
    while [[ $attempt -le $max_attempts ]]; do
        if curl -f -s "$service_url" &>/dev/null; then
            log_success "$service_name is healthy"
            return 0
        fi
        log_info "Waiting for $service_name to be healthy... ($attempt/$max_attempts)"
        sleep 10
        ((attempt++))
    done
    
    log_error "$service_name failed health check"
    return 1
}

# Deploy services
deploy_services() {
    log_info "Deploying services..."
    
    # Pull latest images if using registry
    if [[ -n "$DOCKER_REGISTRY" ]]; then
        docker-compose -f "$COMPOSE_FILE" pull
    fi
    
    # Deploy with rolling update
    docker-compose -f "$COMPOSE_FILE" up -d --remove-orphans
    
    # Wait for services to be healthy
    log_info "Waiting for services to be healthy..."
    sleep 30
    
    # Check critical services
    local backend_url="http://localhost/health"
    local grafana_url="http://localhost:3000/api/health"
    
    if ! health_check "$backend_url" "Backend API"; then
        error_exit "Backend API health check failed"
    fi
    
    log_success "Services deployed successfully"
}

# Verify deployment
verify_deployment() {
    log_info "Verifying deployment..."
    
    # Check running containers
    local expected_services=("postgres-master" "redis-master" "backend" "nginx" "prometheus" "grafana")
    local failed_services=()
    
    for service in "${expected_services[@]}"; do
        if ! docker-compose -f "$COMPOSE_FILE" ps -q "$service" &>/dev/null; then
            failed_services+=("$service")
        fi
    done
    
    if [[ ${#failed_services[@]} -gt 0 ]]; then
        log_error "Failed services: ${failed_services[*]}"
        error_exit "Deployment verification failed"
    fi
    
    # Check logs for errors
    log_info "Checking service logs for errors..."
    if docker-compose -f "$COMPOSE_FILE" logs --tail=100 backend | grep -i "error\|exception\|traceback" &>/dev/null; then
        log_warning "Errors found in backend logs. Please check manually."
    fi
    
    log_success "Deployment verification passed"
}

# Rollback function
rollback() {
    log_warning "Initiating rollback..."
    
    local previous_tag="${PREVIOUS_IMAGE_TAG:-}"
    if [[ -z "$previous_tag" ]]; then
        error_exit "No previous image tag specified for rollback"
    fi
    
    # Update image tags to previous version
    export IMAGE_TAG="$previous_tag"
    
    # Redeploy with previous images
    docker-compose -f "$COMPOSE_FILE" up -d --no-deps backend
    
    # Verify rollback
    if health_check "http://localhost/health" "Backend API"; then
        log_success "Rollback completed successfully"
    else
        error_exit "Rollback failed"
    fi
}

# Backup before deployment
backup_data() {
    log_info "Creating backup before deployment..."
    
    # Run backup script
    if [[ -f "docker/scripts/backup.sh" ]]; then
        bash docker/scripts/backup.sh
        log_success "Backup completed"
    else
        log_warning "Backup script not found, skipping backup"
    fi
}

# Main deployment workflow
main() {
    log_info "Starting production deployment of $PROJECT_NAME"
    log_info "Environment: $ENVIRONMENT"
    log_info "Image Tag: $IMAGE_TAG"
    log_info "Registry: ${DOCKER_REGISTRY:-'local'}"
    
    # Parse command line arguments
    local skip_build=false
    local force_deploy=false
    local dry_run=false
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --skip-build)
                skip_build=true
                shift
                ;;
            --force)
                force_deploy=true
                shift
                ;;
            --dry-run)
                dry_run=true
                shift
                ;;
            --rollback)
                rollback
                exit 0
                ;;
            --help)
                echo "Usage: $0 [OPTIONS]"
                echo "Options:"
                echo "  --skip-build    Skip building images"
                echo "  --force         Force deployment without confirmations"
                echo "  --dry-run       Show what would be done without executing"
                echo "  --rollback      Rollback to previous version"
                echo "  --help          Show this help message"
                exit 0
                ;;
            *)
                error_exit "Unknown option: $1"
                ;;
        esac
    done
    
    if [[ "$dry_run" == "true" ]]; then
        log_info "DRY RUN MODE - No changes will be made"
        log_info "Would execute: check_prerequisites, validate_security, build_images, etc."
        exit 0
    fi
    
    # Confirmation prompt
    if [[ "$force_deploy" != "true" ]]; then
        echo
        log_warning "This will deploy to PRODUCTION environment!"
        read -p "Are you sure you want to continue? (yes/no): " -r
        if [[ ! $REPLY =~ ^[Yy][Ee][Ss]$ ]]; then
            log_info "Deployment cancelled by user"
            exit 0
        fi
    fi
    
    # Execute deployment steps
    check_prerequisites
    validate_security
    backup_data
    
    if [[ "$skip_build" != "true" ]]; then
        build_images
    fi
    
    initialize_secrets
    run_migrations
    deploy_services
    verify_deployment
    
    log_success "🎉 Production deployment completed successfully!"
    log_info "Application is available at: https://${DOMAIN:-localhost}"
    log_info "Monitoring dashboard: https://${DOMAIN:-localhost}/grafana"
    log_info "API documentation: https://${DOMAIN:-localhost}/docs (if enabled)"
    
    # Show deployment summary
    echo
    log_info "Deployment Summary:"
    log_info "- Environment: $ENVIRONMENT"
    log_info "- Image Tag: $IMAGE_TAG"
    log_info "- Deployment Time: $(date)"
    log_info "- Git Commit: $(git rev-parse --short HEAD 2>/dev/null || echo 'unknown')"
}

# Execute main function with all arguments
main "$@"