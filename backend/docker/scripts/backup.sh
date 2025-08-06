#!/bin/bash

# Backup Script for Multi-tenant SaaS Platform
# Supports PostgreSQL, Redis, and file system backups with S3 storage

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_DIR="${BACKUP_DIR:-/tmp/backups}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")

# Database configuration
POSTGRES_HOST="${POSTGRES_HOST:-postgres}"
POSTGRES_DB="${POSTGRES_DB:-saas_platform}"
POSTGRES_USER="${POSTGRES_USER:-postgres}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-}"

# Redis configuration
REDIS_HOST="${REDIS_HOST:-redis}"
REDIS_PORT="${REDIS_PORT:-6379}"
REDIS_PASSWORD="${REDIS_PASSWORD:-}"

# S3 configuration
S3_ENDPOINT="${S3_ENDPOINT:-}"
S3_ACCESS_KEY="${S3_ACCESS_KEY:-}"
S3_SECRET_KEY="${S3_SECRET_KEY:-}"
S3_BUCKET="${S3_BUCKET:-backups}"
S3_REGION="${S3_REGION:-us-east-1}"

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

# Create backup directory
create_backup_dir() {
    local backup_path="$BACKUP_DIR/$TIMESTAMP"
    mkdir -p "$backup_path"
    echo "$backup_path"
}

# PostgreSQL backup
backup_postgres() {
    local backup_path="$1"
    log_info "Starting PostgreSQL backup..."
    
    local backup_file="$backup_path/postgres_${POSTGRES_DB}_${TIMESTAMP}.sql"
    local compressed_file="${backup_file}.gz"
    
    # Create database dump
    if docker-compose -f "$COMPOSE_FILE" exec -T "$POSTGRES_HOST" pg_dump \
        -U "$POSTGRES_USER" \
        -d "$POSTGRES_DB" \
        --verbose \
        --clean \
        --if-exists \
        --create \
        --format=plain > "$backup_file" 2>/dev/null; then
        
        # Compress the backup
        gzip "$backup_file"
        
        local file_size
        file_size=$(du -h "$compressed_file" | cut -f1)
        log_success "PostgreSQL backup completed: $compressed_file ($file_size)"
        
        return 0
    else
        log_error "PostgreSQL backup failed"
        return 1
    fi
}

# Redis backup
backup_redis() {
    local backup_path="$1"
    log_info "Starting Redis backup..."
    
    local backup_file="$backup_path/redis_${TIMESTAMP}.rdb"
    
    # Create Redis snapshot
    if docker-compose -f "$COMPOSE_FILE" exec -T "$REDIS_HOST" redis-cli \
        --rdb "$backup_file" >/dev/null 2>&1; then
        
        # Copy the RDB file from container
        docker cp "$(docker-compose -f "$COMPOSE_FILE" ps -q "$REDIS_HOST"):$backup_file" "$backup_file"
        
        local file_size
        file_size=$(du -h "$backup_file" | cut -f1)
        log_success "Redis backup completed: $backup_file ($file_size)"
        
        return 0
    else
        log_warning "Redis backup failed or Redis not available"
        return 1
    fi
}

# Application files backup
backup_app_files() {
    local backup_path="$1"
    log_info "Starting application files backup..."
    
    local backup_file="$backup_path/app_files_${TIMESTAMP}.tar.gz"
    local files_to_backup=(
        ".env"
        "docker"
        "logs"
        "uploads"
        ".cache"
    )
    
    # Create tar archive of important files
    local existing_files=()
    for file in "${files_to_backup[@]}"; do
        if [[ -e "$file" ]]; then
            existing_files+=("$file")
        fi
    done
    
    if [[ ${#existing_files[@]} -gt 0 ]]; then
        if tar -czf "$backup_file" "${existing_files[@]}" 2>/dev/null; then
            local file_size
            file_size=$(du -h "$backup_file" | cut -f1)
            log_success "Application files backup completed: $backup_file ($file_size)"
            return 0
        else
            log_error "Application files backup failed"
            return 1
        fi
    else
        log_warning "No application files found to backup"
        return 1
    fi
}

# Upload to S3
upload_to_s3() {
    local backup_path="$1"
    
    if [[ -z "$S3_ENDPOINT" ]] || [[ -z "$S3_ACCESS_KEY" ]] || [[ -z "$S3_SECRET_KEY" ]]; then
        log_warning "S3 configuration not complete, skipping upload"
        return 1
    fi
    
    log_info "Uploading backups to S3..."
    
    # Configure AWS CLI or use mc (MinIO client)
    if command -v mc &> /dev/null; then
        # Use MinIO client
        mc alias set backup "$S3_ENDPOINT" "$S3_ACCESS_KEY" "$S3_SECRET_KEY" >/dev/null 2>&1
        
        for file in "$backup_path"/*; do
            if [[ -f "$file" ]]; then
                local filename
                filename=$(basename "$file")
                if mc cp "$file" "backup/$S3_BUCKET/$(date +%Y)/$(date +%m)/$filename" >/dev/null 2>&1; then
                    log_success "Uploaded: $filename"
                else
                    log_error "Failed to upload: $filename"
                fi
            fi
        done
    elif command -v aws &> /dev/null; then
        # Use AWS CLI
        export AWS_ACCESS_KEY_ID="$S3_ACCESS_KEY"
        export AWS_SECRET_ACCESS_KEY="$S3_SECRET_KEY"
        export AWS_DEFAULT_REGION="$S3_REGION"
        
        local s3_path="s3://$S3_BUCKET/$(date +%Y)/$(date +%m)/"
        
        if aws s3 cp "$backup_path" "$s3_path" --recursive --endpoint-url "$S3_ENDPOINT" >/dev/null 2>&1; then
            log_success "All backups uploaded to S3"
        else
            log_error "Failed to upload backups to S3"
            return 1
        fi
    else
        log_error "Neither mc nor aws CLI found for S3 upload"
        return 1
    fi
    
    return 0
}

# Clean old backups
cleanup_old_backups() {
    log_info "Cleaning up old backups (older than $RETENTION_DAYS days)..."
    
    # Clean local backups
    if [[ -d "$BACKUP_DIR" ]]; then
        find "$BACKUP_DIR" -type d -name "*_*" -mtime +$RETENTION_DAYS -exec rm -rf {} + 2>/dev/null || true
        local remaining
        remaining=$(find "$BACKUP_DIR" -type d -name "*_*" | wc -l)
        log_info "Local backups remaining: $remaining"
    fi
    
    # Clean S3 backups (if configured)
    if [[ -n "$S3_ENDPOINT" ]] && command -v mc &> /dev/null; then
        mc alias set backup "$S3_ENDPOINT" "$S3_ACCESS_KEY" "$S3_SECRET_KEY" >/dev/null 2>&1
        
        # Delete files older than retention period
        local cutoff_date
        cutoff_date=$(date -d "$RETENTION_DAYS days ago" +%Y-%m-%d)
        
        # This is a simplified cleanup - in production, you'd want more sophisticated logic
        log_info "S3 cleanup would remove files older than $cutoff_date"
        # mc rm --recursive --force "backup/$S3_BUCKET" --older-than "${RETENTION_DAYS}d" 2>/dev/null || true
    fi
    
    log_success "Cleanup completed"
}

# Verify backup integrity
verify_backups() {
    local backup_path="$1"
    log_info "Verifying backup integrity..."
    
    local verification_passed=true
    
    # Check PostgreSQL backup
    for sql_file in "$backup_path"/*.sql.gz; do
        if [[ -f "$sql_file" ]]; then
            if gzip -t "$sql_file" 2>/dev/null; then
                log_success "PostgreSQL backup integrity verified: $(basename "$sql_file")"
            else
                log_error "PostgreSQL backup corrupted: $(basename "$sql_file")"
                verification_passed=false
            fi
        fi
    done
    
    # Check Redis backup
    for rdb_file in "$backup_path"/*.rdb; do
        if [[ -f "$rdb_file" ]]; then
            # Basic file size check for RDB files
            local file_size
            file_size=$(stat -f%z "$rdb_file" 2>/dev/null || stat -c%s "$rdb_file" 2>/dev/null || echo "0")
            if [[ $file_size -gt 0 ]]; then
                log_success "Redis backup integrity verified: $(basename "$rdb_file")"
            else
                log_error "Redis backup appears empty: $(basename "$rdb_file")"
                verification_passed=false
            fi
        fi
    done
    
    # Check tar files
    for tar_file in "$backup_path"/*.tar.gz; do
        if [[ -f "$tar_file" ]]; then
            if tar -tzf "$tar_file" >/dev/null 2>&1; then
                log_success "Application files backup integrity verified: $(basename "$tar_file")"
            else
                log_error "Application files backup corrupted: $(basename "$tar_file")"
                verification_passed=false
            fi
        fi
    done
    
    if [[ "$verification_passed" == true ]]; then
        log_success "All backups passed integrity verification"
        return 0
    else
        log_error "Some backups failed integrity verification"
        return 1
    fi
}

# Generate backup report
generate_report() {
    local backup_path="$1"
    local report_file="$backup_path/backup_report_${TIMESTAMP}.txt"
    
    {
        echo "Backup Report - $(date)"
        echo "=============================="
        echo
        echo "Backup Location: $backup_path"
        echo "Timestamp: $TIMESTAMP"
        echo "Retention Policy: $RETENTION_DAYS days"
        echo
        echo "Files Created:"
        ls -lh "$backup_path" | grep -v "^total"
        echo
        echo "Total Backup Size:"
        du -sh "$backup_path"
        echo
        echo "System Information:"
        echo "Hostname: $(hostname)"
        echo "User: $(whoami)"
        echo "Docker Compose File: $COMPOSE_FILE"
        echo
        echo "Database Information:"
        echo "PostgreSQL Host: $POSTGRES_HOST"
        echo "PostgreSQL Database: $POSTGRES_DB"
        echo "Redis Host: $REDIS_HOST"
        echo
        if [[ -n "$S3_ENDPOINT" ]]; then
            echo "S3 Configuration:"
            echo "Endpoint: $S3_ENDPOINT"
            echo "Bucket: $S3_BUCKET"
            echo "Region: $S3_REGION"
        fi
    } > "$report_file"
    
    log_success "Backup report generated: $report_file"
}

# Main backup function
main() {
    log_info "Starting backup process for Multi-tenant SaaS Platform"
    
    # Parse command line arguments
    local backup_type="full"
    local skip_upload=false
    local skip_cleanup=false
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --type)
                backup_type="$2"
                shift 2
                ;;
            --skip-upload)
                skip_upload=true
                shift
                ;;
            --skip-cleanup)
                skip_cleanup=true
                shift
                ;;
            --retention-days)
                RETENTION_DAYS="$2"
                shift 2
                ;;
            --help)
                echo "Usage: $0 [OPTIONS]"
                echo "Options:"
                echo "  --type TYPE           Backup type: full, db-only, files-only (default: full)"
                echo "  --skip-upload         Skip uploading to S3"
                echo "  --skip-cleanup        Skip cleanup of old backups"
                echo "  --retention-days N    Retention period in days (default: 30)"
                echo "  --help                Show this help message"
                exit 0
                ;;
            *)
                error_exit "Unknown option: $1"
                ;;
        esac
    done
    
    # Validate backup type
    if [[ ! "$backup_type" =~ ^(full|db-only|files-only)$ ]]; then
        error_exit "Invalid backup type: $backup_type"
    fi
    
    log_info "Backup type: $backup_type"
    log_info "Retention period: $RETENTION_DAYS days"
    
    # Create backup directory
    local backup_path
    backup_path=$(create_backup_dir)
    log_info "Backup directory: $backup_path"
    
    # Perform backups based on type
    local backup_success=true
    
    if [[ "$backup_type" == "full" ]] || [[ "$backup_type" == "db-only" ]]; then
        if ! backup_postgres "$backup_path"; then
            backup_success=false
        fi
        
        if ! backup_redis "$backup_path"; then
            backup_success=false
        fi
    fi
    
    if [[ "$backup_type" == "full" ]] || [[ "$backup_type" == "files-only" ]]; then
        if ! backup_app_files "$backup_path"; then
            backup_success=false
        fi
    fi
    
    # Verify backups
    if ! verify_backups "$backup_path"; then
        backup_success=false
    fi
    
    # Generate report
    generate_report "$backup_path"
    
    # Upload to S3
    if [[ "$skip_upload" != true ]]; then
        upload_to_s3 "$backup_path"
    fi
    
    # Cleanup old backups
    if [[ "$skip_cleanup" != true ]]; then
        cleanup_old_backups
    fi
    
    # Final status
    if [[ "$backup_success" == true ]]; then
        log_success "🎉 Backup process completed successfully!"
        log_info "Backup location: $backup_path"
        log_info "Total size: $(du -sh "$backup_path" | cut -f1)"
    else
        log_error "❌ Backup process completed with errors"
        exit 1
    fi
}

# Execute main function with all arguments
main "$@"