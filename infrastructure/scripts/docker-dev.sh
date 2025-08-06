#!/bin/bash

# Multi-Tenant SaaS Platform Docker Development Script
# This script provides convenient commands for development workflow

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if docker and docker-compose are installed
check_dependencies() {
    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed. Please install Docker first."
        exit 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        print_error "Docker Compose is not installed. Please install Docker Compose first."
        exit 1
    fi
}

# Build all services
build() {
    print_status "Building all services..."
    docker-compose build --parallel
    print_success "All services built successfully!"
}

# Start all services
up() {
    print_status "Starting all services..."
    docker-compose up -d
    print_success "All services started!"
    
    print_status "Waiting for services to be ready..."
    sleep 10
    
    print_status "Service URLs:"
    echo "  - Backend API: http://localhost:8000"
    echo "  - Backend Docs: http://localhost:8000/docs"
    echo "  - Frontend UI: http://localhost:5000"
    echo "  - PostgreSQL: localhost:5432"
    echo "  - Redis: localhost:6379"
}

# Stop all services
down() {
    print_status "Stopping all services..."
    docker-compose down
    print_success "All services stopped!"
}

# View logs
logs() {
    if [ -z "$1" ]; then
        print_status "Showing logs for all services..."
        docker-compose logs -f
    else
        print_status "Showing logs for service: $1"
        docker-compose logs -f "$1"
    fi
}

# Restart a service
restart() {
    if [ -z "$1" ]; then
        print_error "Please specify a service name (backend, ui, db, redis)"
        exit 1
    fi
    
    print_status "Restarting service: $1"
    docker-compose restart "$1"
    print_success "Service $1 restarted!"
}

# Check service status
status() {
    print_status "Service status:"
    docker-compose ps
    
    print_status "\nHealth checks:"
    echo "Backend API:"
    curl -s http://localhost:8000/health | jq . 2>/dev/null || echo "  Backend not responding"
    
    echo "Frontend UI:"
    curl -s http://localhost:5000/health | jq . 2>/dev/null || echo "  Frontend not responding"
}

# Clean up everything
clean() {
    print_warning "This will remove all containers, volumes, and images. Are you sure? (y/N)"
    read -r response
    if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
        print_status "Cleaning up..."
        docker-compose down -v --remove-orphans
        docker-compose rm -f
        docker system prune -f
        print_success "Cleanup completed!"
    else
        print_status "Cleanup cancelled."
    fi
}

# Run database migrations
migrate() {
    print_status "Running database migrations..."
    docker-compose exec backend alembic upgrade head
    print_success "Database migrations completed!"
}

# Create new migration
create_migration() {
    if [ -z "$1" ]; then
        print_error "Please provide a migration message"
        exit 1
    fi
    
    print_status "Creating new migration: $1"
    docker-compose exec backend alembic revision --autogenerate -m "$1"
    print_success "Migration created!"
}

# Access database
db_shell() {
    print_status "Accessing database shell..."
    docker-compose exec db psql -U saasuser -d saas_db
}

# Access backend shell
backend_shell() {
    print_status "Accessing backend shell..."
    docker-compose exec backend bash
}

# Access UI shell
ui_shell() {
    print_status "Accessing UI shell..."
    docker-compose exec ui bash
}

# Show help
show_help() {
    echo "Multi-Tenant SaaS Platform Docker Development Script"
    echo
    echo "Usage: $0 [command]"
    echo
    echo "Commands:"
    echo "  build                 Build all services"
    echo "  up                    Start all services"
    echo "  down                  Stop all services"
    echo "  restart [service]     Restart a specific service"
    echo "  logs [service]        Show logs (all services or specific)"
    echo "  status                Show service status and health"
    echo "  clean                 Clean up all containers and volumes"
    echo "  migrate               Run database migrations"
    echo "  create-migration MSG  Create new database migration"
    echo "  db-shell             Access database shell"
    echo "  backend-shell        Access backend container shell"
    echo "  ui-shell             Access UI container shell"
    echo "  help                 Show this help message"
    echo
    echo "Examples:"
    echo "  $0 up                 # Start all services"
    echo "  $0 logs backend       # Show backend logs"
    echo "  $0 restart ui         # Restart UI service"
}

# Main script logic
main() {
    check_dependencies
    
    case "${1:-help}" in
        build)
            build
            ;;
        up)
            up
            ;;
        down)
            down
            ;;
        restart)
            restart "$2"
            ;;
        logs)
            logs "$2"
            ;;
        status)
            status
            ;;
        clean)
            clean
            ;;
        migrate)
            migrate
            ;;
        create-migration)
            create_migration "$2"
            ;;
        db-shell)
            db_shell
            ;;
        backend-shell)
            backend_shell
            ;;
        ui-shell)
            ui_shell
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            print_error "Unknown command: $1"
            echo
            show_help
            exit 1
            ;;
    esac
}

# Run main function with all arguments
main "$@"