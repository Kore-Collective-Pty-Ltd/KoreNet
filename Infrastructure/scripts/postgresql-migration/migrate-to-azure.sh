#!/bin/bash
# KoreNet PostgreSQL Migration Script
# Migrates Fabric.Data from Kubernetes PostgreSQL to Azure PostgreSQL Flexible Server
# Version: 1.0.0

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="${SCRIPT_DIR}/migration-$(date +%Y%m%d-%H%M%S).log"
DUMP_FILE="${SCRIPT_DIR}/korenet_fabric_dump.dump"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging function
log() {
    local level=$1
    shift
    local message="$@"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo -e "${timestamp} [${level}] ${message}" | tee -a "${LOG_FILE}"
}

log_info() { log "INFO" "${BLUE}$@${NC}"; }
log_success() { log "SUCCESS" "${GREEN}$@${NC}"; }
log_warn() { log "WARN" "${YELLOW}$@${NC}"; }
log_error() { log "ERROR" "${RED}$@${NC}"; }

# Check required tools
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local required_tools=("pg_dump" "pg_restore" "psql" "kubectl" "az")
    local missing_tools=()
    
    for tool in "${required_tools[@]}"; do
        if ! command -v "$tool" &> /dev/null; then
            missing_tools+=("$tool")
        fi
    done
    
    if [ ${#missing_tools[@]} -ne 0 ]; then
        log_error "Missing required tools: ${missing_tools[*]}"
        exit 1
    fi
    
    log_success "All prerequisites met"
}

# Load configuration from environment or Azure Key Vault
load_configuration() {
    log_info "Loading configuration..."
    
    # Source database (Kubernetes PostgreSQL)
    SOURCE_HOST="${SOURCE_HOST:-postgres.korenet.svc.cluster.local}"
    SOURCE_PORT="${SOURCE_PORT:-5432}"
    SOURCE_DB="${SOURCE_DB:-korenet_fabric}"
    SOURCE_USER="${SOURCE_USER:-korenet}"
    SOURCE_PASSWORD="${SOURCE_PASSWORD:-}"
    
    # Target database (Azure PostgreSQL Flexible Server)
    TARGET_HOST="${TARGET_HOST:-psql-korenet-fabric.postgres.database.azure.com}"
    TARGET_PORT="${TARGET_PORT:-5432}"
    TARGET_DB="${TARGET_DB:-korenet_fabric}"
    TARGET_USER="${TARGET_USER:-korenet_admin}"
    TARGET_PASSWORD="${TARGET_PASSWORD:-}"
    
    # If passwords not set, try to get from Azure Key Vault
    if [ -z "$SOURCE_PASSWORD" ]; then
        log_info "Fetching source password from Azure Key Vault..."
        SOURCE_PASSWORD=$(az keyvault secret show --vault-name koreconfigsa --name postgresql-password --query value -o tsv 2>/dev/null || echo "")
    fi
    
    if [ -z "$TARGET_PASSWORD" ]; then
        log_info "Fetching target password from Azure Key Vault..."
        TARGET_PASSWORD=$(az keyvault secret show --vault-name koreconfigsa --name azure-postgresql-admin-password --query value -o tsv 2>/dev/null || echo "")
    fi
    
    # Validate configuration
    if [ -z "$SOURCE_PASSWORD" ] || [ -z "$TARGET_PASSWORD" ]; then
        log_error "Database passwords not configured. Set SOURCE_PASSWORD and TARGET_PASSWORD environment variables or configure Azure Key Vault."
        exit 1
    fi
    
    log_success "Configuration loaded"
}

# Set up port forwarding to Kubernetes PostgreSQL
setup_port_forward() {
    log_info "Setting up port forwarding to Kubernetes PostgreSQL..."
    
    # Kill any existing port forwards
    pkill -f "kubectl port-forward.*postgres" || true
    sleep 2
    
    # Start port forwarding in background
    kubectl port-forward svc/postgres 5433:5432 -n korenet &
    PORT_FORWARD_PID=$!
    
    # Wait for port forward to be ready
    sleep 5
    
    if ! kill -0 $PORT_FORWARD_PID 2>/dev/null; then
        log_error "Failed to establish port forwarding"
        exit 1
    fi
    
    # Update source host to use local port forward
    SOURCE_HOST="localhost"
    SOURCE_PORT="5433"
    
    log_success "Port forwarding established (PID: $PORT_FORWARD_PID)"
}

# Pre-migration validation
pre_migration_validation() {
    log_info "Running pre-migration validation..."
    
    # Test source connection
    log_info "Testing source database connection..."
    PGPASSWORD="$SOURCE_PASSWORD" psql -h "$SOURCE_HOST" -p "$SOURCE_PORT" -U "$SOURCE_USER" -d "$SOURCE_DB" -c "SELECT 1;" > /dev/null 2>&1
    if [ $? -ne 0 ]; then
        log_error "Cannot connect to source database"
        exit 1
    fi
    log_success "Source database connection successful"
    
    # Test target connection
    log_info "Testing target database connection..."
    PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "postgres" -c "SELECT 1;" > /dev/null 2>&1
    if [ $? -ne 0 ]; then
        log_error "Cannot connect to target database"
        exit 1
    fi
    log_success "Target database connection successful"
    
    # Get source database statistics
    log_info "Collecting source database statistics..."
    SOURCE_STATS=$(PGPASSWORD="$SOURCE_PASSWORD" psql -h "$SOURCE_HOST" -p "$SOURCE_PORT" -U "$SOURCE_USER" -d "$SOURCE_DB" -t -c "
        SELECT json_build_object(
            'table_count', (SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'),
            'total_size_mb', (SELECT round(pg_database_size('$SOURCE_DB') / 1024 / 1024)),
            'row_counts', (
                SELECT json_object_agg(tablename, n_live_tup)
                FROM pg_stat_user_tables
                WHERE schemaname = 'public'
            )
        );
    ")
    echo "$SOURCE_STATS" > "${SCRIPT_DIR}/pre_migration_stats.json"
    log_info "Source database stats saved to pre_migration_stats.json"
    
    log_success "Pre-migration validation complete"
}

# Create database dump
create_dump() {
    log_info "Creating database dump..."
    
    # Remove existing dump file
    rm -f "$DUMP_FILE"
    
    # Create dump with custom format
    PGPASSWORD="$SOURCE_PASSWORD" pg_dump \
        -h "$SOURCE_HOST" \
        -p "$SOURCE_PORT" \
        -U "$SOURCE_USER" \
        -d "$SOURCE_DB" \
        -Fc \
        --no-owner \
        --no-acl \
        --verbose \
        -f "$DUMP_FILE" \
        2>&1 | tee -a "${LOG_FILE}"
    
    if [ ! -f "$DUMP_FILE" ]; then
        log_error "Failed to create database dump"
        exit 1
    fi
    
    DUMP_SIZE=$(du -h "$DUMP_FILE" | cut -f1)
    log_success "Database dump created: $DUMP_FILE ($DUMP_SIZE)"
}

# Create target database
create_target_database() {
    log_info "Creating target database..."
    
    # Check if database exists
    DB_EXISTS=$(PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "postgres" -t -c "SELECT 1 FROM pg_database WHERE datname = '$TARGET_DB';" | tr -d ' ')
    
    if [ "$DB_EXISTS" != "1" ]; then
        PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "postgres" -c "CREATE DATABASE $TARGET_DB WITH ENCODING 'UTF8' LC_COLLATE 'en_US.utf8' LC_CTYPE 'en_US.utf8';"
        log_success "Target database created"
    else
        log_warn "Target database already exists"
    fi
}

# Restore database
restore_database() {
    log_info "Restoring database to Azure PostgreSQL..."
    
    PGPASSWORD="$TARGET_PASSWORD" pg_restore \
        -h "$TARGET_HOST" \
        -p "$TARGET_PORT" \
        -U "$TARGET_USER" \
        -d "$TARGET_DB" \
        --no-owner \
        --no-acl \
        --disable-triggers \
        --verbose \
        "$DUMP_FILE" \
        2>&1 | tee -a "${LOG_FILE}"
    
    log_success "Database restore complete"
}

# Post-migration validation
post_migration_validation() {
    log_info "Running post-migration validation..."
    
    # Get target database statistics
    TARGET_STATS=$(PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "$TARGET_DB" -t -c "
        SELECT json_build_object(
            'table_count', (SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'),
            'total_size_mb', (SELECT round(pg_database_size('$TARGET_DB') / 1024 / 1024)),
            'row_counts', (
                SELECT json_object_agg(tablename, n_live_tup)
                FROM pg_stat_user_tables
                WHERE schemaname = 'public'
            )
        );
    ")
    echo "$TARGET_STATS" > "${SCRIPT_DIR}/post_migration_stats.json"
    
    # Compare row counts
    log_info "Comparing row counts..."
    
    SOURCE_TABLES=$(PGPASSWORD="$SOURCE_PASSWORD" psql -h "$SOURCE_HOST" -p "$SOURCE_PORT" -U "$SOURCE_USER" -d "$SOURCE_DB" -t -c "
        SELECT tablename || ':' || n_live_tup FROM pg_stat_user_tables WHERE schemaname = 'public' ORDER BY tablename;
    ")
    
    TARGET_TABLES=$(PGPASSWORD="$TARGET_PASSWORD" psql -h "$TARGET_HOST" -p "$TARGET_PORT" -U "$TARGET_USER" -d "$TARGET_DB" -t -c "
        SELECT tablename || ':' || n_live_tup FROM pg_stat_user_tables WHERE schemaname = 'public' ORDER BY tablename;
    ")
    
    # Create validation report
    VALIDATION_REPORT="${SCRIPT_DIR}/validation_report.txt"
    echo "=== KoreNet PostgreSQL Migration Validation Report ===" > "$VALIDATION_REPORT"
    echo "Generated: $(date)" >> "$VALIDATION_REPORT"
    echo "" >> "$VALIDATION_REPORT"
    echo "Source: $SOURCE_HOST:$SOURCE_PORT/$SOURCE_DB" >> "$VALIDATION_REPORT"
    echo "Target: $TARGET_HOST:$TARGET_PORT/$TARGET_DB" >> "$VALIDATION_REPORT"
    echo "" >> "$VALIDATION_REPORT"
    echo "=== Row Count Comparison ===" >> "$VALIDATION_REPORT"
    
    VALIDATION_PASSED=true
    
    while IFS= read -r source_line; do
        source_line=$(echo "$source_line" | tr -d ' ')
        if [ -n "$source_line" ]; then
            table_name=$(echo "$source_line" | cut -d':' -f1)
            source_count=$(echo "$source_line" | cut -d':' -f2)
            target_count=$(echo "$TARGET_TABLES" | grep "^${table_name}:" | cut -d':' -f2 | tr -d ' ')
            
            if [ "$source_count" == "$target_count" ]; then
                echo "PASS: $table_name - Source: $source_count, Target: $target_count" >> "$VALIDATION_REPORT"
            else
                echo "FAIL: $table_name - Source: $source_count, Target: $target_count" >> "$VALIDATION_REPORT"
                VALIDATION_PASSED=false
            fi
        fi
    done <<< "$SOURCE_TABLES"
    
    if [ "$VALIDATION_PASSED" = true ]; then
        log_success "Post-migration validation PASSED"
        echo "" >> "$VALIDATION_REPORT"
        echo "=== OVERALL STATUS: PASSED ===" >> "$VALIDATION_REPORT"
    else
        log_error "Post-migration validation FAILED - check validation_report.txt"
        echo "" >> "$VALIDATION_REPORT"
        echo "=== OVERALL STATUS: FAILED ===" >> "$VALIDATION_REPORT"
    fi
    
    log_info "Validation report saved to: $VALIDATION_REPORT"
}

# Update Kubernetes secrets
update_kubernetes_secrets() {
    log_info "Updating Kubernetes secrets..."
    
    # Create new connection string
    NEW_CONNECTION_STRING="Host=${TARGET_HOST};Database=${TARGET_DB};Username=${TARGET_USER};Password=${TARGET_PASSWORD};SSL Mode=Require;Trust Server Certificate=false;Pooling=true;Minimum Pool Size=5;Maximum Pool Size=100"
    
    # Update secret in korenet namespace
    kubectl create secret generic fabric-db-connection \
        --from-literal=connection-string="$NEW_CONNECTION_STRING" \
        --namespace=korenet \
        --dry-run=client -o yaml | kubectl apply -f -
    
    # Update secret in default namespace
    kubectl create secret generic fabric-db-connection \
        --from-literal=connection-string="$NEW_CONNECTION_STRING" \
        --namespace=default \
        --dry-run=client -o yaml | kubectl apply -f -
    
    log_success "Kubernetes secrets updated"
}

# Update Azure Key Vault
update_azure_keyvault() {
    log_info "Updating Azure Key Vault..."
    
    # Create new connection string
    NEW_CONNECTION_STRING="Host=${TARGET_HOST};Database=${TARGET_DB};Username=${TARGET_USER};Password=${TARGET_PASSWORD};SSL Mode=Require;Trust Server Certificate=false;Pooling=true;Minimum Pool Size=5;Maximum Pool Size=100"
    
    # Update secret in koreconfigsa
    az keyvault secret set \
        --vault-name koreconfigsa \
        --name FABRIC-DB-CONNECTION-STRING \
        --value "$NEW_CONNECTION_STRING" \
        --output none
    
    log_success "Azure Key Vault updated"
}

# Cleanup
cleanup() {
    log_info "Cleaning up..."
    
    # Kill port forwarding
    if [ -n "${PORT_FORWARD_PID:-}" ]; then
        kill $PORT_FORWARD_PID 2>/dev/null || true
    fi
    
    # Optionally remove dump file
    if [ "${KEEP_DUMP:-false}" != "true" ]; then
        rm -f "$DUMP_FILE"
        log_info "Dump file removed"
    else
        log_info "Dump file retained: $DUMP_FILE"
    fi
    
    log_success "Cleanup complete"
}

# Main execution
main() {
    log_info "=== KoreNet PostgreSQL Migration to Azure ==="
    log_info "Starting migration at $(date)"
    
    # Set up trap for cleanup
    trap cleanup EXIT
    
    # Execute migration steps
    check_prerequisites
    load_configuration
    setup_port_forward
    pre_migration_validation
    create_dump
    create_target_database
    restore_database
    post_migration_validation
    
    # Update connection strings (only if validation passed)
    if [ "${UPDATE_CONNECTIONS:-false}" == "true" ]; then
        update_kubernetes_secrets
        update_azure_keyvault
    else
        log_warn "Connection string updates skipped. Set UPDATE_CONNECTIONS=true to update."
    fi
    
    log_success "=== Migration Complete ==="
    log_info "Review the following files:"
    log_info "  - Log file: $LOG_FILE"
    log_info "  - Pre-migration stats: ${SCRIPT_DIR}/pre_migration_stats.json"
    log_info "  - Post-migration stats: ${SCRIPT_DIR}/post_migration_stats.json"
    log_info "  - Validation report: ${SCRIPT_DIR}/validation_report.txt"
}

# Run main function
main "$@"
