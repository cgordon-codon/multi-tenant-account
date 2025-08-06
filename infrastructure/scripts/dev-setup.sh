#!/bin/bash

# Multi-tenant SaaS Platform Development Environment Setup
# This script sets up the complete development environment with all services

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_NAME="saas-platform"
COMPOSE_FILE="docker-compose.yml"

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

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check required commands
    local required_commands=("docker" "docker-compose" "curl" "git")
    for cmd in "${required_commands[@]}"; do
        if ! command -v "$cmd" &> /dev/null; then
            error_exit "$cmd is required but not installed"
        fi
    done
    
    # Check Docker daemon
    if ! docker info &> /dev/null; then
        error_exit "Docker daemon is not running"
    fi
    
    # Check Docker Compose version
    local compose_version
    compose_version=$(docker-compose --version | grep -oE '[0-9]+\.[0-9]+' | head -1)
    if [[ "$(printf '%s\n' "1.29" "$compose_version" | sort -V | head -n1)" != "1.29" ]]; then
        log_warning "Docker Compose version $compose_version detected. Version 1.29+ recommended."
    fi
    
    # Check available disk space (minimum 10GB)
    local available_space
    available_space=$(df . | tail -1 | awk '{print $4}')
    local min_space=10485760  # 10GB in KB
    
    if [[ $available_space -lt $min_space ]]; then
        log_warning "Less than 10GB disk space available. Development environment may need more space."
    fi
    
    # Check if in correct directory
    if [[ ! -f "$COMPOSE_FILE" ]]; then
        error_exit "$COMPOSE_FILE not found. Please run from project root directory"
    fi
    
    log_success "Prerequisites check passed"
}

# Setup environment file
setup_environment() {
    log_info "Setting up environment configuration..."
    
    if [[ ! -f ".env" ]]; then
        if [[ -f ".env.example" ]]; then
            cp ".env.example" ".env"
            log_success "Created .env from .env.example"
        else
            error_exit ".env.example not found"
        fi
    else
        log_info ".env file already exists"
    fi
    
    # Check if environment file has required variables
    local required_vars=("POSTGRES_PASSWORD" "JWT_SECRET_KEY" "REDIS_PASSWORD")
    local missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if ! grep -q "^${var}=" .env; then
            missing_vars+=("$var")
        fi
    done
    
    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        log_warning "Missing required environment variables: ${missing_vars[*]}"
        log_info "Please update .env file with appropriate values"
    fi
    
    log_success "Environment configuration ready"
}

# Create necessary directories
create_directories() {
    log_info "Creating necessary directories..."
    
    local directories=(
        "logs"
        ".cache"
        "uploads"
        "temp"
        "docker/config/nginx"
        "docker/config/postgres"
        "docker/config/redis"
        "docker/config/prometheus"
        "docker/config/grafana/dashboards"
        "docker/config/grafana/datasources"
        "docker/config/logstash/pipeline"
        "docker/config/logstash/config"
        "docker/scripts"
    )
    
    for dir in "${directories[@]}"; do
        mkdir -p "$dir"
        log_info "Created directory: $dir"
    done
    
    # Set proper permissions
    chmod 755 logs .cache uploads temp
    
    log_success "Directories created successfully"
}

# Generate SSL certificates for development
generate_ssl_certs() {
    log_info "Generating SSL certificates for development..."
    
    local ssl_dir="docker/config/nginx/ssl"
    mkdir -p "$ssl_dir"
    
    if [[ ! -f "$ssl_dir/cert.pem" ]] || [[ ! -f "$ssl_dir/key.pem" ]]; then
        # Generate self-signed certificate for development
        openssl req -x509 -newkey rsa:4096 -keyout "$ssl_dir/key.pem" -out "$ssl_dir/cert.pem" \
            -days 365 -nodes -subj "/C=US/ST=Dev/L=Dev/O=SaaS Platform/CN=localhost" 2>/dev/null || {
            log_warning "OpenSSL not available. SSL certificates not generated."
            return
        }
        
        chmod 600 "$ssl_dir/key.pem"
        chmod 644 "$ssl_dir/cert.pem"
        
        log_success "SSL certificates generated for development"
    else
        log_info "SSL certificates already exist"
    fi
}

# Setup database initialization
setup_database_init() {
    log_info "Setting up database initialization scripts..."
    
    local init_dir="docker/postgres/init"
    mkdir -p "$init_dir"
    
    # Create database initialization script
    cat > "$init_dir/01-init.sql" << 'EOF'
-- Multi-tenant SaaS Platform Database Initialization
-- Create additional databases and extensions

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";

-- Create application user with appropriate privileges
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'saas_app') THEN
        CREATE ROLE saas_app WITH LOGIN PASSWORD 'app_password';
    END IF;
END
$$;

-- Grant necessary permissions
GRANT CONNECT ON DATABASE saas_platform TO saas_app;
GRANT USAGE ON SCHEMA public TO saas_app;
GRANT CREATE ON SCHEMA public TO saas_app;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO saas_app;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO saas_app;

-- Set default privileges for future objects
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO saas_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO saas_app;
EOF
    
    log_success "Database initialization scripts created"
}

# Build images
build_images() {
    log_info "Building Docker images..."
    
    # Build development images
    docker-compose -f "$COMPOSE_FILE" build --pull
    
    log_success "Images built successfully"
}

# Start services
start_services() {
    log_info "Starting development services..."
    
    # Start infrastructure services first
    log_info "Starting infrastructure services..."
    docker-compose -f "$COMPOSE_FILE" up -d postgres redis
    
    # Wait for infrastructure to be ready
    log_info "Waiting for infrastructure services..."
    sleep 10
    
    # Check if postgres is ready
    local max_attempts=30
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        if docker-compose -f "$COMPOSE_FILE" exec -T postgres pg_isready -U postgres &>/dev/null; then
            break
        fi
        log_info "Waiting for PostgreSQL... ($attempt/$max_attempts)"
        sleep 5
        ((attempt++))
    done
    
    if [[ $attempt -gt $max_attempts ]]; then
        error_exit "PostgreSQL failed to start within timeout"
    fi
    
    # Start application services
    log_info "Starting application services..."
    docker-compose -f "$COMPOSE_FILE" up -d
    
    log_success "All services started"
}

# Run database migrations
run_migrations() {
    log_info "Running database migrations..."
    
    # Wait a bit more for backend to be ready
    sleep 15
    
    # Run migrations through the backend container
    if docker-compose -f "$COMPOSE_FILE" exec -T backend alembic upgrade head; then
        log_success "Database migrations completed"
    else
        log_warning "Migration failed or backend not ready. You may need to run migrations manually:"
        log_info "docker-compose exec backend alembic upgrade head"
    fi
}

# Create sample data
create_sample_data() {
    log_info "Creating sample data..."
    
    # Create admin user
    if docker-compose -f "$COMPOSE_FILE" exec -T backend python create_first_admin.py; then
        log_success "Sample admin user created"
    else
        log_warning "Sample data creation failed. You may need to create admin user manually:"
        log_info "docker-compose exec backend python create_first_admin.py"
    fi
}

# Health check
health_check() {
    log_info "Performing health checks..."
    
    local services=(
        "http://localhost:8000/health:Backend API"
        "http://localhost:5432:PostgreSQL:nc"
        "http://localhost:6379:Redis:nc"
        "http://localhost:3000:Grafana"
        "http://localhost:9090:Prometheus"
    )
    
    local failed_checks=()
    
    for service_info in "${services[@]}"; do
        IFS=':' read -r url name check_type <<< "$service_info"
        
        if [[ "${check_type:-curl}" == "nc" ]]; then
            # Extract host and port for netcat check
            local host=$(echo "$url" | sed 's|http://||' | cut -d':' -f1)
            local port=$(echo "$url" | sed 's|http://||' | cut -d':' -f2)
            
            if timeout 5 bash -c "</dev/tcp/$host/$port" 2>/dev/null; then
                log_success "$name is accessible"
            else
                failed_checks+=("$name")
                log_error "$name is not accessible"
            fi
        else
            if curl -f -s --max-time 10 "$url" &>/dev/null; then
                log_success "$name is healthy"
            else
                failed_checks+=("$name")
                log_error "$name health check failed"
            fi
        fi
    done
    
    if [[ ${#failed_checks[@]} -eq 0 ]]; then
        log_success "All health checks passed"
    else
        log_warning "Some services failed health checks: ${failed_checks[*]}"
        log_info "Services may still be starting up. Check logs with: docker-compose logs [service]"
    fi
}

# Show service URLs
show_urls() {
    echo
    log_success "🎉 Development environment is ready!"
    echo
    log_info "Service URLs:"
    echo "  📱 FastUI Application:    http://localhost:8000"
    echo "  🔧 API Documentation:     http://localhost:8000/docs"
    echo "  📊 Grafana Dashboard:     http://localhost:3000 (admin/admin)"
    echo "  📈 Prometheus Metrics:    http://localhost:9090"
    echo "  🔍 Kibana Logs:          http://localhost:5601"
    echo "  📋 PgAdmin:              http://localhost:5050"
    echo "  💾 Redis Commander:      http://localhost:8081"
    echo "  📦 MinIO Console:        http://localhost:9001"
    echo "  🔎 Jaeger Tracing:       http://localhost:16686"
    echo
    log_info "Database Connection:"
    echo "  Host: localhost"
    echo "  Port: 5432"
    echo "  Database: saas_platform"
    echo "  Username: postgres"
    echo "  Password: dev_password_change_in_prod"
    echo
    log_info "Useful Commands:"
    echo "  View logs:           docker-compose logs -f [service]"
    echo "  Restart service:     docker-compose restart [service]"
    echo "  Stop environment:    docker-compose down"
    echo "  Rebuild & restart:   docker-compose up -d --build"
    echo "  Run migrations:      docker-compose exec backend alembic upgrade head"
    echo "  Create admin user:   docker-compose exec backend python create_first_admin.py"
    echo "  Shell access:        docker-compose exec backend bash"
    echo
}

# GPU setup (optional)
setup_gpu() {
    if [[ "${ENABLE_GPU:-false}" == "true" ]]; then
        log_info "Setting up GPU support..."
        
        # Check if nvidia-docker is available
        if command -v nvidia-docker &> /dev/null; then
            log_success "nvidia-docker found"
        elif docker run --rm --gpus all nvidia/cuda:11.8-base-ubuntu20.04 nvidia-smi &>/dev/null; then
            log_success "Docker GPU support verified"
        else
            log_warning "GPU support requested but not available. Falling back to CPU-only mode."
            export ENABLE_GPU=false
        fi
        
        # Start GPU-enabled backend if available
        if [[ "${ENABLE_GPU:-false}" == "true" ]]; then
            log_info "Starting GPU-enabled backend..."
            docker-compose -f "$COMPOSE_FILE" --profile gpu up -d backend-gpu
        fi
    fi
}

# Cleanup function
cleanup_on_error() {
    log_error "Setup failed. Cleaning up..."
    docker-compose -f "$COMPOSE_FILE" down --remove-orphans 2>/dev/null || true
}

# Main setup workflow
main() {
    log_info "Setting up Multi-tenant SaaS Platform development environment"
    
    # Parse command line arguments
    local skip_build=false
    local skip_data=false
    local gpu_enabled=false
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --skip-build)
                skip_build=true
                shift
                ;;
            --skip-data)
                skip_data=true
                shift
                ;;
            --gpu)
                gpu_enabled=true
                export ENABLE_GPU=true
                shift
                ;;
            --help)
                echo "Usage: $0 [OPTIONS]"
                echo "Options:"
                echo "  --skip-build  Skip building Docker images"
                echo "  --skip-data   Skip creating sample data"
                echo "  --gpu         Enable GPU support"
                echo "  --help        Show this help message"
                exit 0
                ;;
            *)
                error_exit "Unknown option: $1"
                ;;
        esac
    done
    
    # Set error trap
    trap cleanup_on_error ERR
    
    # Execute setup steps
    check_prerequisites
    setup_environment
    create_directories
    generate_ssl_certs
    setup_database_init
    
    if [[ "$skip_build" != "true" ]]; then
        build_images
    fi
    
    start_services
    
    if [[ "$gpu_enabled" == "true" ]]; then
        setup_gpu
    fi
    
    # Wait for services to stabilize
    log_info "Waiting for services to stabilize..."
    sleep 20
    
    run_migrations
    
    if [[ "$skip_data" != "true" ]]; then
        create_sample_data
    fi
    
    health_check
    show_urls
    
    # Remove error trap
    trap - ERR
}

# Execute main function with all arguments
main "$@"