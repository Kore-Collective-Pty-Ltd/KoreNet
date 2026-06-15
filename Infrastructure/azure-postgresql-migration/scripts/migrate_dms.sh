#!/usr/bin/env bash
# =============================================================================
# Azure Database Migration Service (DMS) Orchestration Script
# =============================================================================
# This script orchestrates PostgreSQL migration using Azure DMS for
# near-zero downtime migrations with continuous replication.
#
# Prerequisites:
#   - Azure CLI installed and authenticated
#   - DMS service and project created (via Terraform or Azure CLI)
#   - Source database configured for logical replication
#   - Network connectivity between DMS, source, and target
#
# Usage:
#   ./migrate_dms.sh [--config <config_file>] [--action <action>]
#
# Actions:
#   create    - Create DMS migration task
#   start     - Start migration task
#   status    - Check migration status
#   cutover   - Perform cutover (stop replication)
#   cancel    - Cancel migration task
#
# =============================================================================

set -euo pipefail

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${SCRIPT_DIR}/../config/dms.env"
LOG_FILE="${SCRIPT_DIR}/../logs/migrate_dms_$(date +%Y%m%d_%H%M%S).log"
TASK_PAYLOAD_FILE="${SCRIPT_DIR}/create_dms_task.json"

# DMS Configuration
DMS_RESOURCE_GROUP="${DMS_RESOURCE_GROUP:-}"
DMS_SERVICE="${DMS_SERVICE:-}"
DMS_PROJECT="${DMS_PROJECT:-}"
DMS_TASK_NAME="${DMS_TASK_NAME:-pg-migration-$(date +%Y%m%d%H%M%S)}"

# Source database configuration
SRC_HOST="${SRC_HOST:-}"
SRC_PORT="${SRC_PORT:-5432}"
SRC_DB="${SRC_DB:-}"
SRC_USER="${SRC_USER:-}"
SRC_PW="${SRC_PW:-}"
SRC_SSL_MODE="${SRC_SSL_MODE:-Disable}"

# Target database configuration
TGT_HOST="${TGT_HOST:-}"
TGT_PORT="${TGT_PORT:-5432}"
TGT_DB="${TGT_DB:-}"
TGT_USER="${TGT_USER:-}"
TGT_PW="${TGT_PW:-}"
TGT_SSL_MODE="${TGT_SSL_MODE:-Require}"

# Migration options
ENABLE_CONTINUOUS_REPLICATION="${ENABLE_CONTINUOUS_REPLICATION:-true}"
ENABLE_DATA_INTEGRITY_VALIDATION="${ENABLE_DATA_INTEGRITY_VALIDATION:-true}"
SCHEMAS_TO_MIGRATE="${SCHEMAS_TO_MIGRATE:-public}"

# Action to perform
ACTION="${ACTION:-status}"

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
# Helper Functions
# -----------------------------------------------------------------------------
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    if ! command -v az &> /dev/null; then
        log_error "Azure CLI is not installed."
        exit 1
    fi
    
    if ! az account show &> /dev/null; then
        log_error "Not logged into Azure. Please run 'az login' first."
        exit 1
    fi
    
    if ! command -v jq &> /dev/null; then
        log_error "jq is not installed. Please install it."
        exit 1
    fi
    
    # Check required variables for most actions
    local required_vars=(DMS_RESOURCE_GROUP DMS_SERVICE DMS_PROJECT)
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
            --action)
                ACTION="$2"
                shift 2
                ;;
            --task-name)
                DMS_TASK_NAME="$2"
                shift 2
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
    --action <action>     Action to perform (create, start, status, cutover, cancel)
    --task-name <name>    DMS task name
    --help                Show this help message

Actions:
    create    Create a new DMS migration task
    start     Start the migration task
    status    Check migration task status
    cutover   Perform cutover (complete migration)
    cancel    Cancel the migration task
    monitor   Continuously monitor migration progress

Environment Variables:
    DMS_RESOURCE_GROUP    Resource group containing DMS
    DMS_SERVICE           DMS service name
    DMS_PROJECT           DMS project name
    DMS_TASK_NAME         Migration task name
    SRC_HOST, SRC_PORT, SRC_DB, SRC_USER, SRC_PW    Source database
    TGT_HOST, TGT_PORT, TGT_DB, TGT_USER, TGT_PW    Target database

EOF
}

# -----------------------------------------------------------------------------
# DMS Task JSON Generation
# -----------------------------------------------------------------------------
generate_task_payload() {
    log_info "Generating DMS task payload..."
    
    # Build schema mappings
    local schema_mappings=""
    IFS=',' read -ra schemas <<< "$SCHEMAS_TO_MIGRATE"
    for schema in "${schemas[@]}"; do
        schema=$(echo "$schema" | tr -d ' ')
        if [[ -n "$schema_mappings" ]]; then
            schema_mappings+=","
        fi
        schema_mappings+="{\"source\":{\"schema\":\"$schema\",\"table\":\"%\"},\"target\":{\"schema\":\"$schema\",\"table\":\"%\"}}"
    done
    
    cat > "$TASK_PAYLOAD_FILE" << EOF
{
  "properties": {
    "taskType": "Migrate.PostgreSql.AzureDbForPostgreSql.SyncV2",
    "input": {
      "sourceConnectionInfo": {
        "serverName": "${SRC_HOST}",
        "port": ${SRC_PORT},
        "databaseName": "${SRC_DB}",
        "userName": "${SRC_USER}",
        "password": "${SRC_PW}",
        "encryptConnection": false,
        "trustServerCertificate": true,
        "type": "PostgreSqlConnectionInfo"
      },
      "targetConnectionInfo": {
        "serverName": "${TGT_HOST}",
        "port": ${TGT_PORT},
        "databaseName": "${TGT_DB}",
        "userName": "${TGT_USER}",
        "password": "${TGT_PW}",
        "encryptConnection": true,
        "trustServerCertificate": false,
        "type": "PostgreSqlConnectionInfo"
      },
      "selectedDatabases": [
        {
          "name": "${SRC_DB}",
          "targetDatabaseName": "${TGT_DB}",
          "makeSourceDbReadOnly": false,
          "tableMap": {
            "mappings": [${schema_mappings}]
          }
        }
      ],
      "migrationMode": "Online"
    }
  }
}
EOF
    
    log_success "Task payload generated: $TASK_PAYLOAD_FILE"
}

# -----------------------------------------------------------------------------
# Source Database Preparation
# -----------------------------------------------------------------------------
prepare_source_for_replication() {
    log_info "Preparing source database for logical replication..."
    
    export PGPASSWORD="$SRC_PW"
    
    # Check wal_level
    local wal_level
    wal_level=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c "SHOW wal_level;" 2>/dev/null | tr -d ' ')
    
    if [[ "$wal_level" != "logical" ]]; then
        log_error "Source database wal_level is '$wal_level'. Must be 'logical' for DMS."
        log_info "Set wal_level = logical in postgresql.conf and restart the server."
        exit 1
    fi
    
    log_success "wal_level is set to logical."
    
    # Check max_replication_slots
    local max_slots
    max_slots=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c "SHOW max_replication_slots;" 2>/dev/null | tr -d ' ')
    
    if [[ "$max_slots" -lt 5 ]]; then
        log_warn "max_replication_slots is $max_slots. Consider increasing to at least 10."
    fi
    
    # Check max_wal_senders
    local max_senders
    max_senders=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c "SHOW max_wal_senders;" 2>/dev/null | tr -d ' ')
    
    if [[ "$max_senders" -lt 5 ]]; then
        log_warn "max_wal_senders is $max_senders. Consider increasing to at least 10."
    fi
    
    # Grant replication privileges
    log_info "Ensuring replication privileges for user $SRC_USER..."
    
    # Check if user has replication privilege
    local has_replication
    has_replication=$(psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
        "SELECT rolreplication FROM pg_roles WHERE rolname = '$SRC_USER';" 2>/dev/null | tr -d ' ')
    
    if [[ "$has_replication" != "t" ]]; then
        log_warn "User $SRC_USER does not have REPLICATION privilege."
        log_info "Grant it with: ALTER USER $SRC_USER WITH REPLICATION;"
    fi
    
    log_success "Source database preparation check completed."
}

# -----------------------------------------------------------------------------
# DMS Operations
# -----------------------------------------------------------------------------
create_dms_task() {
    log_info "Creating DMS migration task: $DMS_TASK_NAME"
    
    # Check additional required variables
    local required_vars=(SRC_HOST SRC_DB SRC_USER SRC_PW TGT_HOST TGT_DB TGT_USER TGT_PW)
    local missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            missing_vars+=("$var")
        fi
    done
    
    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        log_error "Missing required variables for task creation: ${missing_vars[*]}"
        exit 1
    fi
    
    # Prepare source
    prepare_source_for_replication
    
    # Generate task payload
    generate_task_payload
    
    # Create the task using Azure REST API
    local subscription_id
    subscription_id=$(az account show --query id -o tsv)
    
    local api_version="2021-06-30"
    local resource_id="/subscriptions/${subscription_id}/resourceGroups/${DMS_RESOURCE_GROUP}/providers/Microsoft.DataMigration/services/${DMS_SERVICE}/projects/${DMS_PROJECT}/tasks/${DMS_TASK_NAME}"
    
    log_info "Creating DMS task via Azure REST API..."
    
    if az rest --method PUT \
        --uri "https://management.azure.com${resource_id}?api-version=${api_version}" \
        --body @"$TASK_PAYLOAD_FILE" \
        --output json > "${LOG_FILE}.task_create.json" 2>> "$LOG_FILE"; then
        log_success "DMS task created successfully."
        log_info "Task details saved to: ${LOG_FILE}.task_create.json"
    else
        log_error "Failed to create DMS task."
        log_info "Check Azure Portal for DMS service status and connectivity."
        exit 1
    fi
}

start_dms_task() {
    log_info "Starting DMS migration task: $DMS_TASK_NAME"
    
    local subscription_id
    subscription_id=$(az account show --query id -o tsv)
    
    local api_version="2021-06-30"
    local resource_id="/subscriptions/${subscription_id}/resourceGroups/${DMS_RESOURCE_GROUP}/providers/Microsoft.DataMigration/services/${DMS_SERVICE}/projects/${DMS_PROJECT}/tasks/${DMS_TASK_NAME}"
    
    # Start the task
    if az rest --method POST \
        --uri "https://management.azure.com${resource_id}/run?api-version=${api_version}" \
        --output json 2>> "$LOG_FILE"; then
        log_success "DMS task started."
    else
        log_warn "Task may already be running or in a state that cannot be started."
    fi
    
    # Get initial status
    get_dms_status
}

get_dms_status() {
    log_info "Getting DMS task status: $DMS_TASK_NAME"
    
    local subscription_id
    subscription_id=$(az account show --query id -o tsv)
    
    local api_version="2021-06-30"
    local resource_id="/subscriptions/${subscription_id}/resourceGroups/${DMS_RESOURCE_GROUP}/providers/Microsoft.DataMigration/services/${DMS_SERVICE}/projects/${DMS_PROJECT}/tasks/${DMS_TASK_NAME}"
    
    local status_output
    if status_output=$(az rest --method GET \
        --uri "https://management.azure.com${resource_id}?api-version=${api_version}" \
        --output json 2>> "$LOG_FILE"); then
        
        echo "$status_output" > "${LOG_FILE}.status.json"
        
        # Parse status
        local task_state
        task_state=$(echo "$status_output" | jq -r '.properties.state // "Unknown"')
        
        log_info "Task State: $task_state"
        
        # Get migration details if available
        local migration_status
        migration_status=$(echo "$status_output" | jq -r '.properties.output // []')
        
        if [[ "$migration_status" != "[]" ]]; then
            log_info "Migration Progress:"
            echo "$migration_status" | jq -r '.[] | "  Database: \(.databaseName // "N/A"), Status: \(.migrationState // "N/A"), Tables: \(.numberOfTablesCompleted // 0)/\(.numberOfTablesInProgress // 0)"' 2>/dev/null || true
        fi
        
        # Check for errors
        local errors
        errors=$(echo "$status_output" | jq -r '.properties.errors // []')
        
        if [[ "$errors" != "[]" ]]; then
            log_warn "Errors detected:"
            echo "$errors" | jq -r '.[] | "  \(.message // "Unknown error")"' 2>/dev/null || true
        fi
        
        echo "$task_state"
    else
        log_error "Failed to get task status."
        echo "Error"
    fi
}

monitor_dms_task() {
    log_info "Monitoring DMS task: $DMS_TASK_NAME"
    log_info "Press Ctrl+C to stop monitoring."
    
    local check_interval=30
    local last_state=""
    
    while true; do
        local current_state
        current_state=$(get_dms_status)
        
        if [[ "$current_state" != "$last_state" ]]; then
            log_info "State changed: $last_state -> $current_state"
            last_state="$current_state"
        fi
        
        case "$current_state" in
            "Succeeded"|"Completed")
                log_success "Migration completed successfully!"
                break
                ;;
            "Failed"|"Faulted"|"Canceled")
                log_error "Migration ended with state: $current_state"
                break
                ;;
            "Error")
                log_error "Error getting status. Retrying..."
                ;;
        esac
        
        sleep "$check_interval"
    done
}

perform_dms_cutover() {
    log_info "Performing DMS cutover for task: $DMS_TASK_NAME"
    
    # First, check current status
    local current_state
    current_state=$(get_dms_status)
    
    if [[ "$current_state" != "Running" ]] && [[ "$current_state" != "ReadyForCutover" ]]; then
        log_error "Task is not in a state ready for cutover. Current state: $current_state"
        exit 1
    fi
    
    log_warn "CUTOVER WARNING: This will stop replication and complete the migration."
    log_warn "Ensure all writes to source have stopped before proceeding."
    
    read -p "Are you sure you want to proceed with cutover? (yes/no): " confirm
    if [[ "$confirm" != "yes" ]]; then
        log_info "Cutover cancelled."
        exit 0
    fi
    
    local subscription_id
    subscription_id=$(az account show --query id -o tsv)
    
    local api_version="2021-06-30"
    local resource_id="/subscriptions/${subscription_id}/resourceGroups/${DMS_RESOURCE_GROUP}/providers/Microsoft.DataMigration/services/${DMS_SERVICE}/projects/${DMS_PROJECT}/tasks/${DMS_TASK_NAME}"
    
    # Perform cutover
    local cutover_payload='{"input":{"objectName":"*"}}'
    
    if az rest --method POST \
        --uri "https://management.azure.com${resource_id}/cutover?api-version=${api_version}" \
        --body "$cutover_payload" \
        --output json 2>> "$LOG_FILE"; then
        log_success "Cutover initiated."
        
        # Monitor until complete
        monitor_dms_task
    else
        log_error "Failed to initiate cutover."
        exit 1
    fi
}

cancel_dms_task() {
    log_info "Cancelling DMS task: $DMS_TASK_NAME"
    
    read -p "Are you sure you want to cancel the migration task? (yes/no): " confirm
    if [[ "$confirm" != "yes" ]]; then
        log_info "Cancel operation aborted."
        exit 0
    fi
    
    local subscription_id
    subscription_id=$(az account show --query id -o tsv)
    
    local api_version="2021-06-30"
    local resource_id="/subscriptions/${subscription_id}/resourceGroups/${DMS_RESOURCE_GROUP}/providers/Microsoft.DataMigration/services/${DMS_SERVICE}/projects/${DMS_PROJECT}/tasks/${DMS_TASK_NAME}"
    
    if az rest --method POST \
        --uri "https://management.azure.com${resource_id}/cancel?api-version=${api_version}" \
        --output json 2>> "$LOG_FILE"; then
        log_success "Task cancellation initiated."
    else
        log_error "Failed to cancel task."
        exit 1
    fi
}

list_dms_tasks() {
    log_info "Listing DMS tasks in project: $DMS_PROJECT"
    
    local subscription_id
    subscription_id=$(az account show --query id -o tsv)
    
    local api_version="2021-06-30"
    local resource_id="/subscriptions/${subscription_id}/resourceGroups/${DMS_RESOURCE_GROUP}/providers/Microsoft.DataMigration/services/${DMS_SERVICE}/projects/${DMS_PROJECT}/tasks"
    
    local tasks_output
    if tasks_output=$(az rest --method GET \
        --uri "https://management.azure.com${resource_id}?api-version=${api_version}" \
        --output json 2>> "$LOG_FILE"); then
        
        log_info "Tasks:"
        echo "$tasks_output" | jq -r '.value[] | "  Name: \(.name), State: \(.properties.state)"' 2>/dev/null || echo "  No tasks found."
    else
        log_error "Failed to list tasks."
    fi
}

# -----------------------------------------------------------------------------
# Main Execution
# -----------------------------------------------------------------------------
main() {
    # Create directories
    mkdir -p "$(dirname "$LOG_FILE")"
    
    log_info "Starting DMS migration orchestration..."
    log_info "Log file: $LOG_FILE"
    
    parse_args "$@"
    load_config
    check_prerequisites
    
    case "$ACTION" in
        create)
            create_dms_task
            ;;
        start)
            start_dms_task
            ;;
        status)
            get_dms_status
            ;;
        monitor)
            monitor_dms_task
            ;;
        cutover)
            perform_dms_cutover
            ;;
        cancel)
            cancel_dms_task
            ;;
        list)
            list_dms_tasks
            ;;
        *)
            log_error "Unknown action: $ACTION"
            show_help
            exit 1
            ;;
    esac
    
    log_success "DMS operation completed."
}

main "$@"
