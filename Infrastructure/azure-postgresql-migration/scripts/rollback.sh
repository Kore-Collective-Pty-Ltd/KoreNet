#!/usr/bin/env bash
# =============================================================================
# PostgreSQL Migration Rollback Script
# =============================================================================
# This script performs rollback from target back to source database after
# a failed or problematic cutover. Use only when necessary.
#
# IMPORTANT: Rollback is only safe if:
#   - Source database is still available
#   - No significant writes occurred on target after cutover
#   - Or you have a reconciliation plan for data written to target
#
# Prerequisites:
#   - Source database accessible and intact
#   - Azure CLI authenticated
#   - Backup of target database (for post-mortem)
#
# Usage:
#   ./rollback.sh [--config <config_file>] [--force] [--skip-backup]
#
# =============================================================================

set -euo pipefail

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${SCRIPT_DIR}/../config/cutover.env"
LOG_DIR="${SCRIPT_DIR}/../logs"
LOG_FILE="${LOG_DIR}/rollback_$(date +%Y%m%d_%H%M%S).log"
BACKUP_DIR="${SCRIPT_DIR}/../backups"

# Rollback stack for layered rollback mechanism
declare -a ROLLBACK_STACK=()

# Source database configuration (rollback target)
SRC_HOST="${SRC_HOST:-}"
SRC_PORT="${SRC_PORT:-5432}"
SRC_DB="${SRC_DB:-}"
SRC_USER="${SRC_USER:-}"
SRC_PW="${SRC_PW:-}"

# Target database configuration (current primary to rollback from)
TGT_HOST="${TGT_HOST:-}"
TGT_PORT="${TGT_PORT:-5432}"
TGT_DB="${TGT_DB:-}"
TGT_USER="${TGT_USER:-}"
TGT_PW="${TGT_PW:-}"

# Azure configuration
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
KEY_VAULT_NAME="${KEY_VAULT_NAME:-korenet-kv}"
APP_CONFIG_SECRET_NAME="${APP_CONFIG_SECRET_NAME:-pg-connection-string}"

# Rollback options
FORCE_ROLLBACK=false
SKIP_BACKUP=false
SKIP_VALIDATION=false

# Notification configuration
TEAMS_WEBHOOK_URL="${TEAMS_WEBHOOK_URL:-}"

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
    
    if [[ -n "$TEAMS_WEBHOOK_URL" ]]; then
        local color="good"
        case "$severity" in
            error) color="danger" ;;
            warning) color="warning" ;;
        esac
        
        curl -s -X POST "$TEAMS_WEBHOOK_URL" \
            -H 'Content-type: application/json' \
            -d "{\"type\":\"message\",\"attachments\":[{\"contentType\":\"application/vnd.microsoft.card.adaptive\",\"content\":{\"type\":\"AdaptiveCard\",\"version\":\"1.4\",\"body\":[{\"type\":\"TextBlock\",\"text\":\"PostgreSQL Migration ROLLBACK\",\"weight\":\"bolder\",\"size\":\"medium\"},{\"type\":\"TextBlock\",\"text\":\"$message\",\"wrap\":true}]}}]}" \
            &> /dev/null || true
    fi
}

# -----------------------------------------------------------------------------
# Rollback Stack Functions
# -----------------------------------------------------------------------------
push_rollback() {
    local rollback_action="$1"
    ROLLBACK_STACK+=("$rollback_action")
    log_info "Rollback action registered: $rollback_action"
}

execute_rollback_stack() {
    log_error "Executing rollback stack due to error..."
    
    local i
    for ((i=${#ROLLBACK_STACK[@]}-1; i>=0; i--)); do
        local action="${ROLLBACK_STACK[$i]}"
        log_info "Executing: $action"
        
        set +e
        eval "$action"
        local result=$?
        set -e
        
        if [[ $result -ne 0 ]]; then
            log_warn "Rollback action failed: $action"
        fi
    done
}

# Trap for unexpected errors
trap 'log_error "Unexpected error at line $LINENO"; execute_rollback_stack; exit 1' ERR

# -----------------------------------------------------------------------------
# Helper Functions
# -----------------------------------------------------------------------------
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local missing_tools=()
    for tool in psql pg_dump az curl jq; do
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
            --force)
                FORCE_ROLLBACK=true
                shift
                ;;
            --skip-backup)
                SKIP_BACKUP=true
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
    --force               Skip confirmation prompts
    --skip-backup         Skip backup of target database
    --skip-validation     Skip pre-rollback validation
    --help                Show this help message

Environment Variables:
    SRC_HOST, SRC_PORT, SRC_DB, SRC_USER, SRC_PW    Source (rollback target)
    TGT_HOST, TGT_PORT, TGT_DB, TGT_USER, TGT_PW    Target (current primary)
    RESOURCE_GROUP        Azure resource group
    KEY_VAULT_NAME        Azure Key Vault name
    TEAMS_WEBHOOK_URL     Teams webhook for notifications

IMPORTANT:
    This script will revert the database connection to the SOURCE database.
    Only use this if the migration cutover has failed or caused issues.

EOF
}

# -----------------------------------------------------------------------------
# Pre-Rollback Functions
# -----------------------------------------------------------------------------
verify_source_availability() {
    log_info "Verifying source database availability..."
    
    export PGPASSWORD="$SRC_PW"
    
    if psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -c "SELECT 1;" &> /dev/null; then
        log_success "Source database is accessible."
    else
        log_error "Cannot connect to source database. Rollback not possible."
        exit 1
    fi
    
    # Check source database size
    local src_size
    src_size=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
        "SELECT pg_size_pretty(pg_database_size('$SRC_DB'));" 2>/dev/null | tr -d ' ')
    
    log_info "Source database size: $src_size"
    
    # Check for freeze marker (indicates cutover was in progress)
    local freeze_marker
    freeze_marker=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
        "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = '_migration_freeze_marker');" 2>/dev/null | tr -d ' ')
    
    if [[ "$freeze_marker" == "t" ]]; then
        log_warn "Migration freeze marker found on source. Cutover was in progress."
    fi
}

check_data_divergence() {
    log_info "Checking for data divergence between source and target..."
    
    if [[ "$SKIP_VALIDATION" == "true" ]]; then
        log_warn "Skipping divergence check as requested."
        return 0
    fi
    
    # Compare row counts for key tables
    local tables_query="SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name LIMIT 10;"
    
    export PGPASSWORD="$SRC_PW"
    local src_tables
    src_tables=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c "$tables_query" 2>/dev/null)
    
    local divergence_detected=false
    local divergence_count=0
    
    while IFS= read -r table; do
        table=$(echo "$table" | tr -d ' ')
        [[ -z "$table" ]] && continue
        
        local src_count
        src_count=$(PGPASSWORD="$SRC_PW" psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
            "SELECT count(*) FROM \"$table\";" 2>/dev/null | tr -d ' ')
        
        local tgt_count
        tgt_count=$(PGPASSWORD="$TGT_PW" psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -t -c \
            "SELECT count(*) FROM \"$table\";" 2>/dev/null | tr -d ' ')
        
        if [[ "$src_count" != "$tgt_count" ]]; then
            log_warn "Divergence in $table: Source=$src_count, Target=$tgt_count"
            divergence_detected=true
            ((divergence_count++))
        fi
    done <<< "$src_tables"
    
    if [[ "$divergence_detected" == "true" ]]; then
        log_warn "Data divergence detected in $divergence_count tables."
        log_warn "Data written to target after cutover may be lost during rollback."
        
        if [[ "$FORCE_ROLLBACK" != "true" ]]; then
            read -p "Continue with rollback despite divergence? (yes/no): " confirm
            if [[ "$confirm" != "yes" ]]; then
                log_info "Rollback cancelled."
                exit 0
            fi
        fi
    else
        log_success "No significant data divergence detected."
    fi
}

backup_target_database() {
    log_info "Creating backup of target database for post-mortem analysis..."
    
    if [[ "$SKIP_BACKUP" == "true" ]]; then
        log_warn "Skipping target backup as requested."
        return 0
    fi
    
    mkdir -p "$BACKUP_DIR"
    
    local backup_file="${BACKUP_DIR}/target_backup_$(date +%Y%m%d_%H%M%S).dump"
    
    export PGPASSWORD="$TGT_PW"
    
    if pg_dump -Fc --no-owner --no-acl \
        -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" \
        -f "$backup_file" 2>> "$LOG_FILE"; then
        
        local backup_size
        backup_size=$(du -h "$backup_file" | cut -f1)
        log_success "Target backup created: $backup_file ($backup_size)"
    else
        log_warn "Failed to create target backup. Continuing with rollback."
    fi
}

confirm_rollback() {
    log_error "=============================================="
    log_error "ROLLBACK CONFIRMATION REQUIRED"
    log_error "=============================================="
    log_error "This will:"
    log_error "  1. Revert connection strings to SOURCE database"
    log_error "  2. Re-enable writes on source"
    log_error "  3. Any data written to TARGET after cutover may be LOST"
    log_error ""
    log_error "Rolling back TO:   $SRC_HOST:$SRC_PORT/$SRC_DB"
    log_error "Rolling back FROM: $TGT_HOST:$TGT_PORT/$TGT_DB"
    log_error "=============================================="
    
    if [[ "$FORCE_ROLLBACK" == "true" ]]; then
        log_warn "Force rollback enabled. Skipping confirmation."
        return 0
    fi
    
    read -p "Type 'ROLLBACK' to proceed: " confirm
    if [[ "$confirm" != "ROLLBACK" ]]; then
        log_info "Rollback cancelled by user."
        exit 0
    fi
    
    log_info "Rollback confirmed."
}

# -----------------------------------------------------------------------------
# Rollback Functions
# -----------------------------------------------------------------------------
revert_connection_secrets() {
    log_info "Reverting connection secrets in Key Vault..."
    
    # Build source connection string
    local src_conn_string="Host=${SRC_HOST};Database=${SRC_DB};Username=${SRC_USER};Password=${SRC_PW};SSLMode=Require"
    
    # Store current (target) connection string as backup
    local current_conn_string
    current_conn_string=$(az keyvault secret show \
        --vault-name "$KEY_VAULT_NAME" \
        --name "$APP_CONFIG_SECRET_NAME" \
        --query "value" -o tsv 2>/dev/null || echo "")
    
    if [[ -n "$current_conn_string" ]]; then
        az keyvault secret set \
            --vault-name "$KEY_VAULT_NAME" \
            --name "${APP_CONFIG_SECRET_NAME}-rollback-backup-$(date +%Y%m%d%H%M%S)" \
            --value "$current_conn_string" \
            &>> "$LOG_FILE" || true
    fi
    
    # Revert to source connection string
    if az keyvault secret set \
        --vault-name "$KEY_VAULT_NAME" \
        --name "$APP_CONFIG_SECRET_NAME" \
        --value "$src_conn_string" \
        &>> "$LOG_FILE"; then
        log_success "Connection string reverted to source database."
        push_rollback "restore_target_connection '$current_conn_string'"
    else
        log_error "Failed to revert connection string."
        return 1
    fi
}

restore_target_connection() {
    local conn_string="$1"
    
    log_info "Restoring target connection (rollback of rollback)..."
    
    az keyvault secret set \
        --vault-name "$KEY_VAULT_NAME" \
        --name "$APP_CONFIG_SECRET_NAME" \
        --value "$conn_string" \
        &>> "$LOG_FILE" || true
}

unfreeze_source_database() {
    log_info "Removing migration freeze marker from source..."
    
    export PGPASSWORD="$SRC_PW"
    
    # Remove freeze marker
    psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -c \
        "DROP TABLE IF EXISTS _migration_freeze_marker;" 2>> "$LOG_FILE" || true
    
    log_success "Source database freeze marker removed."
    log_warn "MANUAL ACTION REQUIRED: Re-enable application writes to source database."
}

verify_source_connectivity() {
    log_info "Verifying source database connectivity after rollback..."
    
    export PGPASSWORD="$SRC_PW"
    
    if psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -c "SELECT 1;" &> /dev/null; then
        log_success "Source database connectivity verified."
    else
        log_error "Cannot connect to source database after rollback."
        return 1
    fi
    
    # Run a simple query
    local table_count
    table_count=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
        "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';" 2>/dev/null | tr -d ' ')
    
    log_info "Source database has $table_count tables in public schema."
    
    return 0
}

notify_stakeholders() {
    log_info "Notifying stakeholders of rollback..."
    
    local message="ROLLBACK EXECUTED: Database connection reverted to $SRC_HOST. Manual verification required."
    
    send_notification "$message" "warning"
    
    log_warn "=============================================="
    log_warn "STAKEHOLDER NOTIFICATION"
    log_warn "=============================================="
    log_warn "The following parties should be notified:"
    log_warn "  - Application team"
    log_warn "  - Database administrators"
    log_warn "  - Operations team"
    log_warn "  - Management (if critical)"
    log_warn ""
    log_warn "Reason: Migration rollback executed"
    log_warn "New primary: $SRC_HOST:$SRC_PORT/$SRC_DB"
    log_warn "=============================================="
}

# -----------------------------------------------------------------------------
# Post-Rollback Functions
# -----------------------------------------------------------------------------
create_rollback_report() {
    log_info "Creating rollback report..."
    
    local report_file="${LOG_DIR}/rollback_report_$(date +%Y%m%d_%H%M%S).md"
    
    cat > "$report_file" << EOF
# PostgreSQL Migration Rollback Report

## Summary
- **Rollback Time**: $(date '+%Y-%m-%d %H:%M:%S %Z')
- **Rolled Back TO**: $SRC_HOST:$SRC_PORT/$SRC_DB
- **Rolled Back FROM**: $TGT_HOST:$TGT_PORT/$TGT_DB

## Actions Taken
1. Verified source database availability
2. Checked for data divergence
3. Created backup of target database (if not skipped)
4. Reverted connection secrets in Key Vault
5. Removed migration freeze marker from source
6. Verified source connectivity

## Current State
- **Active Database**: $SRC_HOST:$SRC_PORT/$SRC_DB
- **Connection String Secret**: $APP_CONFIG_SECRET_NAME (in $KEY_VAULT_NAME)

## Required Follow-up Actions
- [ ] Verify application functionality
- [ ] Check for any data loss on target
- [ ] Investigate root cause of migration failure
- [ ] Update incident tracking system
- [ ] Schedule post-mortem meeting
- [ ] Plan remediation for next migration attempt

## Logs
- Rollback log: $LOG_FILE
- Target backup: ${BACKUP_DIR}/target_backup_*.dump (if created)

## Notes
$(if [[ "$FORCE_ROLLBACK" == "true" ]]; then echo "- Force rollback was enabled"; fi)
$(if [[ "$SKIP_BACKUP" == "true" ]]; then echo "- Target backup was skipped"; fi)
$(if [[ "$SKIP_VALIDATION" == "true" ]]; then echo "- Validation was skipped"; fi)

---
Generated by rollback.sh
EOF
    
    log_success "Rollback report created: $report_file"
}

print_summary() {
    log_info "=============================================="
    log_info "ROLLBACK SUMMARY"
    log_info "=============================================="
    log_info "Rollback completed at: $(date '+%Y-%m-%d %H:%M:%S')"
    log_info ""
    log_info "Active Database (Source):"
    log_info "  Host:     $SRC_HOST"
    log_info "  Port:     $SRC_PORT"
    log_info "  Database: $SRC_DB"
    log_info "  User:     $SRC_USER"
    log_info ""
    log_info "Connection String:"
    log_info "  psql \"host=$SRC_HOST port=$SRC_PORT dbname=$SRC_DB user=$SRC_USER sslmode=require\""
    log_info ""
    log_info "IMPORTANT NEXT STEPS:"
    log_info "  1. Verify application is working correctly"
    log_info "  2. Check for any data written to target after cutover"
    log_info "  3. Investigate root cause of migration failure"
    log_info "  4. Document lessons learned"
    log_info "  5. Plan next migration attempt"
    log_info "=============================================="
}

# -----------------------------------------------------------------------------
# Main Execution
# -----------------------------------------------------------------------------
main() {
    # Create directories
    mkdir -p "$LOG_DIR"
    mkdir -p "$BACKUP_DIR"
    
    log_error "=============================================="
    log_error "INITIATING ROLLBACK SEQUENCE"
    log_error "=============================================="
    log_info "Log file: $LOG_FILE"
    
    parse_args "$@"
    load_config
    check_prerequisites
    
    send_notification "ROLLBACK INITIATED - Reverting to source database" "error"
    
    # Pre-rollback checks
    verify_source_availability
    check_data_divergence
    backup_target_database
    confirm_rollback
    
    # Execute rollback
    revert_connection_secrets
    unfreeze_source_database
    
    # Verify rollback
    verify_source_connectivity
    
    # Post-rollback
    notify_stakeholders
    create_rollback_report
    print_summary
    
    log_success "Rollback completed successfully!"
    send_notification "Rollback completed. Source database is now active." "warning"
}

main "$@"
