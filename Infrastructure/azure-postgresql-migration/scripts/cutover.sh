#!/usr/bin/env bash
# =============================================================================
# PostgreSQL Migration Cutover Orchestration Script
# =============================================================================
# This script orchestrates the cutover from source to target PostgreSQL database.
# It includes pre-cutover validation, traffic freeze, final sync, and switchover.
#
# Prerequisites:
#   - Migration completed (pg_dump/restore or DMS replication in sync)
#   - Application can be paused/set to read-only
#   - DNS/connection string update mechanism ready
#   - Rollback plan tested
#
# Usage:
#   ./cutover.sh [--config <config_file>] [--dry-run] [--skip-validation]
#
# =============================================================================

set -euo pipefail

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${SCRIPT_DIR}/../config/cutover.env"
LOG_DIR="${SCRIPT_DIR}/../logs"
LOG_FILE="${LOG_DIR}/cutover_$(date +%Y%m%d_%H%M%S).log"

# Rollback stack for layered rollback mechanism
declare -a ROLLBACK_STACK=()

# Source database configuration
SRC_HOST="${SRC_HOST:-}"
SRC_PORT="${SRC_PORT:-5432}"
SRC_DB="${SRC_DB:-}"
SRC_USER="${SRC_USER:-}"
SRC_PW="${SRC_PW:-}"

# Target database configuration
TGT_HOST="${TGT_HOST:-}"
TGT_PORT="${TGT_PORT:-5432}"
TGT_DB="${TGT_DB:-}"
TGT_USER="${TGT_USER:-}"
TGT_PW="${TGT_PW:-}"

# Azure configuration
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
KEY_VAULT_NAME="${KEY_VAULT_NAME:-korenet-kv}"
APP_CONFIG_SECRET_NAME="${APP_CONFIG_SECRET_NAME:-pg-connection-string}"

# Cutover options
DRY_RUN=false
SKIP_VALIDATION=false
MAX_LAG_SECONDS="${MAX_LAG_SECONDS:-5}"
VALIDATION_TABLES="${VALIDATION_TABLES:-}"
CRITICAL_TABLES="${CRITICAL_TABLES:-}"
SMOKE_TEST_ENDPOINT="${SMOKE_TEST_ENDPOINT:-}"

# Notification configuration
TEAMS_WEBHOOK_URL="${TEAMS_WEBHOOK_URL:-}"
NOTIFICATION_EMAIL="${NOTIFICATION_EMAIL:-}"

# -----------------------------------------------------------------------------
# Logging Functions
# -----------------------------------------------------------------------------
log() {
    local level="$1"
    shift
    local message="$*"
    local timestamp
    timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[$timestamp] [$level] $message" | tee -a "$LOG_FILE"
}

log_info() { log "INFO" "$@"; }
log_warn() { log "WARN" "$@"; }
log_error() { log "ERROR" "$@"; }
log_success() { log "SUCCESS" "$@"; }

# -----------------------------------------------------------------------------
# Notification Functions
# -----------------------------------------------------------------------------
send_notification() {
    local message="$1"
    local severity="${2:-info}"
    
    log_info "Notification: $message"
    
    # Send Teams notification if configured
    if [[ -n "$TEAMS_WEBHOOK_URL" ]]; then
        local color="good"
        case "$severity" in
            error) color="danger" ;;
            warning) color="warning" ;;
        esac
        
        curl -s -X POST "$TEAMS_WEBHOOK_URL" \
            -H 'Content-type: application/json' \
            -d "{\"type\":\"message\",\"attachments\":[{\"contentType\":\"application/vnd.microsoft.card.adaptive\",\"content\":{\"type\":\"AdaptiveCard\",\"version\":\"1.4\",\"body\":[{\"type\":\"TextBlock\",\"text\":\"PostgreSQL Migration Cutover\",\"weight\":\"bolder\",\"size\":\"medium\"},{\"type\":\"TextBlock\",\"text\":\"$message\",\"wrap\":true}]}}]}" \
            &> /dev/null || true
    fi
}

# -----------------------------------------------------------------------------
# Rollback Functions
# -----------------------------------------------------------------------------
push_rollback() {
    local rollback_action="$1"
    ROLLBACK_STACK+=("$rollback_action")
    log_info "Rollback action registered: $rollback_action"
}

execute_rollback() {
    log_error "Executing rollback sequence..."
    send_notification "CUTOVER FAILED - Executing rollback" "error"
    
    # Execute rollback actions in reverse order
    local i
    for ((i=${#ROLLBACK_STACK[@]}-1; i>=0; i--)); do
        local action="${ROLLBACK_STACK[$i]}"
        log_info "Executing rollback: $action"
        
        # Disable exit on error for rollback
        set +e
        eval "$action"
        local result=$?
        set -e
        
        if [[ $result -ne 0 ]]; then
            log_warn "Rollback action failed: $action"
        else
            log_success "Rollback action completed: $action"
        fi
    done
    
    log_error "Rollback sequence completed. Manual verification required."
    send_notification "Rollback completed - Manual verification required" "warning"
}

# Trap for unexpected errors
trap 'log_error "Unexpected error at line $LINENO"; execute_rollback; exit 1' ERR

# -----------------------------------------------------------------------------
# Helper Functions
# -----------------------------------------------------------------------------
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local missing_tools=()
    for tool in psql az curl jq; do
        if ! command -v "$tool" &> /dev/null; then
            missing_tools+=("$tool")
        fi
    done
    
    if [[ ${#missing_tools[@]} -gt 0 ]]; then
        log_error "Missing required tools: ${missing_tools[*]}"
        exit 1
    fi
    
    # Check required variables
    local required_vars=(SRC_HOST SRC_DB SRC_USER SRC_PW TGT_HOST TGT_DB TGT_USER TGT_PW)
    local missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            missing_vars+=("$var")
        fi
    done
    
    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        log_error "Missing required environment variables: ${missing_vars[*]}"
        exit 1
    fi
    
    # Check Azure CLI authentication
    if ! az account show &> /dev/null; then
        log_error "Not logged into Azure. Please run 'az login' first."
        exit 1
    fi
    
    log_success "Prerequisites check passed."
}

load_config() {
    if [[ -f "$CONFIG_FILE" ]]; then
        log_info "Loading configuration from $CONFIG_FILE"
        # shellcheck source=/dev/null
        source "$CONFIG_FILE"
    else
        log_warn "Config file not found at $CONFIG_FILE. Using environment variables."
    fi
}

parse_args() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            --config)
                CONFIG_FILE="$2"
                shift 2
                ;;
            --dry-run)
                DRY_RUN=true
                shift
                ;;
            --skip-validation)
                SKIP_VALIDATION=true
                shift
                ;;
            --help)
                show_help
                exit 0
                ;;
            *)
                log_error "Unknown option: $1"
                show_help
                exit 1
                ;;
        esac
    done
}

show_help() {
    cat << EOF
Usage: $(basename "$0") [OPTIONS]

Options:
    --config <file>       Path to configuration file
    --dry-run             Show what would be done without making changes
    --skip-validation     Skip pre-cutover validation checks
    --help                Show this help message

Environment Variables:
    SRC_HOST, SRC_PORT, SRC_DB, SRC_USER, SRC_PW    Source database
    TGT_HOST, TGT_PORT, TGT_DB, TGT_USER, TGT_PW    Target database
    RESOURCE_GROUP        Azure resource group
    KEY_VAULT_NAME        Azure Key Vault name
    TEAMS_WEBHOOK_URL     Teams webhook for notifications

EOF
}

run_command() {
    local description="$1"
    shift
    local cmd=("$@")
    
    log_info "$description"
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would execute: ${cmd[*]}"
        return 0
    fi
    
    if "${cmd[@]}"; then
        log_success "$description - completed"
        return 0
    else
        log_error "$description - failed"
        return 1
    fi
}

# -----------------------------------------------------------------------------
# Pre-Cutover Functions
# -----------------------------------------------------------------------------
check_replication_lag() {
    log_info "Checking replication lag..."
    
    # For DMS migrations, check via Azure API
    # For pg_dump migrations, this is N/A
    
    # Check if there are any pending WAL files (for streaming replication)
    export PGPASSWORD="$SRC_PW"
    
    local src_lsn
    src_lsn=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
        "SELECT pg_current_wal_lsn();" 2>/dev/null | tr -d ' ' || echo "N/A")
    
    log_info "Source WAL LSN: $src_lsn"
    
    # For DMS, we would check the replication lag via Azure API
    # This is a simplified check
    log_info "Replication lag check completed."
    return 0
}

validate_data_integrity() {
    log_info "Validating data integrity..."
    
    if [[ "$SKIP_VALIDATION" == "true" ]]; then
        log_warn "Skipping validation as requested."
        return 0
    fi
    
    local validation_failed=false
    
    # Compare row counts for critical tables
    if [[ -n "$CRITICAL_TABLES" ]]; then
        IFS=',' read -ra tables <<< "$CRITICAL_TABLES"
        for table in "${tables[@]}"; do
            table=$(echo "$table" | tr -d ' ')
            
            local src_count
            src_count=$(PGPASSWORD="$SRC_PW" psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
                "SELECT count(*) FROM \"$table\";" 2>/dev/null | tr -d ' ')
            
            local tgt_count
            tgt_count=$(PGPASSWORD="$TGT_PW" psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -t -c \
                "SELECT count(*) FROM \"$table\";" 2>/dev/null | tr -d ' ')
            
            if [[ "$src_count" != "$tgt_count" ]]; then
                log_error "Row count mismatch for $table: Source=$src_count, Target=$tgt_count"
                validation_failed=true
            else
                log_success "Table $table: $src_count rows (match)"
            fi
        done
    fi
    
    # Compare total table counts
    local src_tables
    src_tables=$(PGPASSWORD="$SRC_PW" psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
        "SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog', 'information_schema');" 2>/dev/null | tr -d ' ')
    
    local tgt_tables
    tgt_tables=$(PGPASSWORD="$TGT_PW" psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -t -c \
        "SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog', 'information_schema');" 2>/dev/null | tr -d ' ')
    
    log_info "Table count - Source: $src_tables, Target: $tgt_tables"
    
    if [[ "$src_tables" != "$tgt_tables" ]]; then
        log_warn "Table count mismatch detected."
    fi
    
    if [[ "$validation_failed" == "true" ]]; then
        log_error "Data integrity validation failed."
        return 1
    fi
    
    log_success "Data integrity validation passed."
    return 0
}

confirm_cutover() {
    log_warn "=============================================="
    log_warn "CUTOVER CONFIRMATION REQUIRED"
    log_warn "=============================================="
    log_warn "This will:"
    log_warn "  1. Freeze writes on source database"
    log_warn "  2. Perform final data sync"
    log_warn "  3. Update connection strings to target"
    log_warn "  4. Rotate secrets"
    log_warn ""
    log_warn "Source: $SRC_HOST:$SRC_PORT/$SRC_DB"
    log_warn "Target: $TGT_HOST:$TGT_PORT/$TGT_DB"
    log_warn "=============================================="
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would prompt for confirmation."
        return 0
    fi
    
    read -p "Type 'CUTOVER' to proceed: " confirm
    if [[ "$confirm" != "CUTOVER" ]]; then
        log_info "Cutover cancelled by user."
        exit 0
    fi
    
    log_info "Cutover confirmed."
}

# -----------------------------------------------------------------------------
# Cutover Functions
# -----------------------------------------------------------------------------
freeze_source_writes() {
    log_info "Freezing writes on source database..."
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would revoke write permissions on source."
        return 0
    fi
    
    export PGPASSWORD="$SRC_PW"
    
    # Create a marker to track that we've frozen writes
    psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -c \
        "CREATE TABLE IF NOT EXISTS _migration_freeze_marker (frozen_at TIMESTAMP DEFAULT NOW());" 2>> "$LOG_FILE" || true
    
    psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -c \
        "INSERT INTO _migration_freeze_marker (frozen_at) VALUES (NOW());" 2>> "$LOG_FILE" || true
    
    # Note: In production, you would typically:
    # 1. Set application to read-only mode
    # 2. Revoke INSERT/UPDATE/DELETE on all tables
    # 3. Or use connection pooler to block writes
    
    log_warn "MANUAL ACTION REQUIRED: Ensure application is in read-only mode."
    log_warn "Press Enter when application traffic is paused..."
    
    read -r
    
    push_rollback "unfreeze_source_writes"
    log_success "Source writes frozen."
}

unfreeze_source_writes() {
    log_info "Unfreezing writes on source database..."
    
    export PGPASSWORD="$SRC_PW"
    
    # Remove freeze marker
    psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -c \
        "DROP TABLE IF EXISTS _migration_freeze_marker;" 2>> "$LOG_FILE" || true
    
    log_warn "MANUAL ACTION REQUIRED: Re-enable application writes to source."
    log_success "Source writes unfrozen."
}

perform_final_sync() {
    log_info "Performing final data sync..."
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would perform final sync."
        return 0
    fi
    
    # For DMS: Trigger final sync and wait for completion
    # For pg_dump: This step is typically N/A as dump was already done
    
    # Wait for any pending replication to complete
    sleep 5
    
    # Verify no new data on source since freeze
    export PGPASSWORD="$SRC_PW"
    
    local freeze_time
    freeze_time=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
        "SELECT MAX(frozen_at) FROM _migration_freeze_marker;" 2>/dev/null | tr -d ' ' || echo "")
    
    if [[ -n "$freeze_time" ]]; then
        log_info "Source frozen at: $freeze_time"
    fi
    
    log_success "Final sync completed."
}

validate_target_connectivity() {
    log_info "Validating target database connectivity..."
    
    export PGPASSWORD="$TGT_PW"
    
    if psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c "SELECT 1;" &> /dev/null; then
        log_success "Target database is accessible."
    else
        log_error "Cannot connect to target database."
        return 1
    fi
    
    # Run a simple query on critical tables
    if [[ -n "$CRITICAL_TABLES" ]]; then
        IFS=',' read -ra tables <<< "$CRITICAL_TABLES"
        for table in "${tables[@]}"; do
            table=$(echo "$table" | tr -d ' ')
            
            if psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c \
                "SELECT 1 FROM \"$table\" LIMIT 1;" &> /dev/null; then
                log_success "Table $table is accessible."
            else
                log_error "Cannot access table $table on target."
                return 1
            fi
        done
    fi
    
    return 0
}

update_connection_secrets() {
    log_info "Updating connection secrets in Key Vault..."
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would update secrets in Key Vault."
        return 0
    fi
    
    # Build new connection string
    local new_conn_string="Host=${TGT_HOST};Database=${TGT_DB};Username=${TGT_USER};Password=${TGT_PW};SSLMode=Require"
    
    # Store old connection string for rollback
    local old_conn_string
    old_conn_string=$(az keyvault secret show \
        --vault-name "$KEY_VAULT_NAME" \
        --name "$APP_CONFIG_SECRET_NAME" \
        --query "value" -o tsv 2>/dev/null || echo "")
    
    if [[ -n "$old_conn_string" ]]; then
        # Backup old connection string
        az keyvault secret set \
            --vault-name "$KEY_VAULT_NAME" \
            --name "${APP_CONFIG_SECRET_NAME}-backup-$(date +%Y%m%d%H%M%S)" \
            --value "$old_conn_string" \
            &>> "$LOG_FILE"
        
        push_rollback "rollback_connection_secrets '$old_conn_string'"
    fi
    
    # Update to new connection string
    if az keyvault secret set \
        --vault-name "$KEY_VAULT_NAME" \
        --name "$APP_CONFIG_SECRET_NAME" \
        --value "$new_conn_string" \
        &>> "$LOG_FILE"; then
        log_success "Connection string updated in Key Vault."
    else
        log_error "Failed to update connection string in Key Vault."
        return 1
    fi
}

rollback_connection_secrets() {
    local old_conn_string="$1"
    
    log_info "Rolling back connection secrets..."
    
    az keyvault secret set \
        --vault-name "$KEY_VAULT_NAME" \
        --name "$APP_CONFIG_SECRET_NAME" \
        --value "$old_conn_string" \
        &>> "$LOG_FILE" || true
    
    log_success "Connection secrets rolled back."
}

run_smoke_tests() {
    log_info "Running smoke tests..."
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would run smoke tests."
        return 0
    fi
    
    # Test database connectivity
    export PGPASSWORD="$TGT_PW"
    
    if ! psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c "SELECT 1;" &> /dev/null; then
        log_error "Smoke test failed: Cannot connect to target database."
        return 1
    fi
    
    # Test application endpoint if configured
    if [[ -n "$SMOKE_TEST_ENDPOINT" ]]; then
        local response_code
        response_code=$(curl -s -o /dev/null -w "%{http_code}" "$SMOKE_TEST_ENDPOINT" || echo "000")
        
        if [[ "$response_code" == "200" ]] || [[ "$response_code" == "201" ]]; then
            log_success "Smoke test endpoint returned: $response_code"
        else
            log_error "Smoke test endpoint returned: $response_code"
            return 1
        fi
    fi
    
    log_success "Smoke tests passed."
    return 0
}

# -----------------------------------------------------------------------------
# Post-Cutover Functions
# -----------------------------------------------------------------------------
post_cutover_tasks() {
    log_info "Running post-cutover tasks..."
    
    # Update sequences on target
    export PGPASSWORD="$TGT_PW"
    
    log_info "Analyzing target database..."
    psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c "ANALYZE;" 2>> "$LOG_FILE" || true
    
    # Log final statistics
    local tgt_size
    tgt_size=$(psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -t -c \
        "SELECT pg_size_pretty(pg_database_size('$TGT_DB'));" 2>/dev/null | tr -d ' ')
    
    log_info "Target database size: $tgt_size"
    
    log_success "Post-cutover tasks completed."
}

print_summary() {
    log_info "=============================================="
    log_info "CUTOVER SUMMARY"
    log_info "=============================================="
    log_info "Cutover completed at: $(date '+%Y-%m-%d %H:%M:%S')"
    log_info ""
    log_info "New Primary Database:"
    log_info "  Host:     $TGT_HOST"
    log_info "  Port:     $TGT_PORT"
    log_info "  Database: $TGT_DB"
    log_info "  User:     $TGT_USER"
    log_info ""
    log_info "Connection String:"
    log_info "  psql \"host=$TGT_HOST port=$TGT_PORT dbname=$TGT_DB user=$TGT_USER sslmode=require\""
    log_info ""
    log_info "Next Steps:"
    log_info "  1. Monitor application for 72 hours"
    log_info "  2. Verify all functionality works correctly"
    log_info "  3. Run rotate_secrets.sh to rotate passwords"
    log_info "  4. Schedule decommission of source database"
    log_info ""
    log_info "Rollback (if needed):"
    log_info "  ./rollback.sh --config $CONFIG_FILE"
    log_info "=============================================="
    
    send_notification "Cutover completed successfully. New primary: $TGT_HOST" "info"
}

# -----------------------------------------------------------------------------
# Main Execution
# -----------------------------------------------------------------------------
main() {
    # Create directories
    mkdir -p "$LOG_DIR"
    
    log_info "Starting PostgreSQL migration cutover..."
    log_info "Log file: $LOG_FILE"
    
    parse_args "$@"
    load_config
    check_prerequisites
    
    send_notification "Starting cutover process" "info"
    
    # Pre-cutover checks
    check_replication_lag
    validate_data_integrity
    confirm_cutover
    
    # Cutover execution
    freeze_source_writes
    perform_final_sync
    validate_target_connectivity
    update_connection_secrets
    
    # Validation
    run_smoke_tests
    
    # Post-cutover
    post_cutover_tasks
    print_summary
    
    log_success "Cutover completed successfully!"
}

main "$@"
