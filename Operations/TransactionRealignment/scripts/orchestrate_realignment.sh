#!/usr/bin/env bash

set -euo pipefail


export DB_HOST="${DB_HOST:-localhost}"
export DB_USER="${DB_USER:-postgres}"
export DB_NAME="${DB_NAME:-fabricdb}"
export DB_PASSWORD="${DB_PASSWORD:-}"

export KORENET_API_URL="${KORENET_API_URL:-https://api.korenet.cloud/api}"
export KORENET_PROD_TOKEN="${KORENET_PROD_TOKEN:-}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SQL_DIR="$(dirname "$SCRIPT_DIR")/sql"
CONFIG_DIR="$(dirname "$SCRIPT_DIR")/config"
LOGS_DIR="${LOGS_DIR:-/var/log/korenet/realignment}"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_FILE="${LOGS_DIR}/realignment_${TIMESTAMP}.log"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color


log() {
    local level="$1"
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo -e "${timestamp} [${level}] ${message}" | tee -a "$LOG_FILE"
}

log_info() {
    log "INFO" "${BLUE}$*${NC}"
}

log_success() {
    log "SUCCESS" "${GREEN}$*${NC}"
}

log_warning() {
    log "WARNING" "${YELLOW}$*${NC}"
}

log_error() {
    log "ERROR" "${RED}$*${NC}"
}

check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local missing_deps=()
    
    for cmd in psql python3 jq curl; do
        if ! command -v "$cmd" &> /dev/null; then
            missing_deps+=("$cmd")
        fi
    done
    
    if [ ${#missing_deps[@]} -gt 0 ]; then
        log_error "Missing required dependencies: ${missing_deps[*]}"
        log_error "Install with: apt-get install postgresql-client python3 jq curl"
        return 1
    fi
    
    if ! PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" -c "SELECT 1" &> /dev/null; then
        log_error "Cannot connect to database at $DB_HOST"
        return 1
    fi
    
    if [ -z "$KORENET_PROD_TOKEN" ]; then
        log_error "KORENET_PROD_TOKEN environment variable not set"
        return 1
    fi
    
    if ! curl -s -f -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
         "${KORENET_API_URL}/health" &> /dev/null; then
        log_warning "Cannot reach KoreNet API at $KORENET_API_URL"
        log_warning "Continuing anyway, but API operations may fail"
    fi
    
    log_success "Prerequisites check passed"
    return 0
}

create_logs_dir() {
    if [ ! -d "$LOGS_DIR" ]; then
        mkdir -p "$LOGS_DIR"
        log_info "Created logs directory: $LOGS_DIR"
    fi
}


step_01_diagnostics() {
    log_info "========================================="
    log_info "Step 1: Running Diagnostic Queries"
    log_info "========================================="
    
    local output_file="${LOGS_DIR}/diagnostics_${TIMESTAMP}.txt"
    
    if PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" \
       -f "${SQL_DIR}/01_diagnostic_queries.sql" > "$output_file" 2>&1; then
        log_success "Diagnostics completed. Output: $output_file"
        
        log_info "Key metrics:"
        grep -A 5 "Summary Statistics" "$output_file" | tail -n 4 || true
        
        return 0
    else
        log_error "Diagnostics failed. Check $output_file for details"
        return 1
    fi
}

step_02_backup() {
    log_info "========================================="
    log_info "Step 2: Creating Backup Snapshot"
    log_info "========================================="
    
    local output_file="${LOGS_DIR}/backup_${TIMESTAMP}.txt"
    
    if PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" \
       -v ts="$TIMESTAMP" -f "${SQL_DIR}/02_backup_snapshot.sql" > "$output_file" 2>&1; then
        log_success "Backup snapshot created. Output: $output_file"
        
        grep "backup table" "$output_file" || true
        
        return 0
    else
        log_error "Backup failed. Check $output_file for details"
        return 1
    fi
}

step_03_mapping_repair() {
    log_info "========================================="
    log_info "Step 3: Repairing GL Account Mappings"
    log_info "========================================="
    
    local output_file="${LOGS_DIR}/mapping_repair_${TIMESTAMP}.txt"
    
    if PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" \
       -f "${SQL_DIR}/03_mapping_repair.sql" > "$output_file" 2>&1; then
        log_success "GL account mapping repair completed. Output: $output_file"
        
        grep "Updated.*transactions" "$output_file" || true
        
        return 0
    else
        log_error "Mapping repair failed. Check $output_file for details"
        return 1
    fi
}

step_04_mark_pending() {
    log_info "========================================="
    log_info "Step 4: Marking Transactions for Realignment"
    log_info "========================================="
    
    local output_file="${LOGS_DIR}/mark_pending_${TIMESTAMP}.txt"
    
    if PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" \
       -f "${SQL_DIR}/04_mark_pending_realignment.sql" > "$output_file" 2>&1; then
        log_success "Transactions marked for realignment. Output: $output_file"
        
        grep "Marked.*transactions" "$output_file" || true
        grep "Added.*transactions" "$output_file" || true
        
        return 0
    else
        log_error "Marking transactions failed. Check $output_file for details"
        return 1
    fi
}

step_05_trigger_realignment() {
    log_info "========================================="
    log_info "Step 5: Triggering Realignment via API"
    log_info "========================================="
    
    local mode="${1:-dry-run}"
    local output_file="${LOGS_DIR}/trigger_${mode}_${TIMESTAMP}.txt"
    
    local python_script="${SCRIPT_DIR}/trigger_realignment_api.py"
    
    if [ "$mode" = "apply" ]; then
        log_warning "Running in PRODUCTION mode - changes will be applied"
        sleep 2
        
        if python3 "$python_script" apply > "$output_file" 2>&1; then
            log_success "Realignment triggered successfully. Output: $output_file"
            return 0
        else
            log_error "Realignment trigger failed. Check $output_file for details"
            return 1
        fi
    else
        log_info "Running in DRY-RUN mode - no changes will be applied"
        
        if python3 "$python_script" > "$output_file" 2>&1; then
            log_success "Dry-run completed successfully. Output: $output_file"
            log_info "Review the output and run with 'apply' mode to execute"
            return 0
        else
            log_error "Dry-run failed. Check $output_file for details"
            return 1
        fi
    fi
}

step_06_validation() {
    log_info "========================================="
    log_info "Step 6: Validation and Verification"
    log_info "========================================="
    
    local output_file="${LOGS_DIR}/validation_${TIMESTAMP}.txt"
    
    PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" > "$output_file" 2>&1 <<EOF
-- Processed count (last 60 minutes)
SELECT 
    'Processed in last 60 min' AS metric,
    COUNT(*) AS count
FROM settlement_transactions 
WHERE realignment_status = 'completed' 
AND realignment_completed_at >= NOW() - INTERVAL '60 minutes';

-- Remaining candidates
SELECT 
    'Remaining candidates' AS metric,
    COUNT(*) AS count
FROM settlement_transactions
WHERE realignment_status = 'pending_realignment'
AND realignment_requested_at >= NOW() - INTERVAL '24 hours';

-- Recent errors
SELECT 
    'Recent errors' AS metric,
    COUNT(*) AS count
FROM settlement_transactions
WHERE last_error IS NOT NULL
AND created_at >= NOW() - INTERVAL '24 hours';

-- Queue status
SELECT 
    'Queue - ' || status AS metric,
    COUNT(*) AS count
FROM realignment_queue
GROUP BY status;
EOF
    
    log_success "Validation completed. Output: $output_file"
    
    cat "$output_file"
    
    return 0
}

step_07_generate_report() {
    log_info "========================================="
    log_info "Step 7: Generating Summary Report"
    log_info "========================================="
    
    local report_file="${LOGS_DIR}/realignment_report_${TIMESTAMP}.json"
    
    cat > "$report_file" <<EOF
{
  "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "run_id": "$TIMESTAMP",
  "database": {
    "host": "$DB_HOST",
    "name": "$DB_NAME"
  },
  "api": {
    "url": "$KORENET_API_URL"
  },
  "steps_completed": [
    "diagnostics",
    "backup",
    "mapping_repair",
    "mark_pending",
    "trigger_realignment",
    "validation"
  ],
  "log_files": {
    "main": "$LOG_FILE",
    "diagnostics": "${LOGS_DIR}/diagnostics_${TIMESTAMP}.txt",
    "backup": "${LOGS_DIR}/backup_${TIMESTAMP}.txt",
    "mapping_repair": "${LOGS_DIR}/mapping_repair_${TIMESTAMP}.txt",
    "mark_pending": "${LOGS_DIR}/mark_pending_${TIMESTAMP}.txt",
    "validation": "${LOGS_DIR}/validation_${TIMESTAMP}.txt"
  },
  "status": "completed"
}
EOF
    
    log_success "Report generated: $report_file"
    
    if command -v jq &> /dev/null; then
        jq '.' "$report_file"
    else
        cat "$report_file"
    fi
    
    return 0
}


main() {
    local mode="${1:-dry-run}"
    
    echo ""
    log_info "=============================================="
    log_info "KoreNet Transaction Realignment Orchestration"
    log_info "=============================================="
    log_info "Run ID: $TIMESTAMP"
    log_info "Mode: $mode"
    log_info "Log file: $LOG_FILE"
    log_info "=============================================="
    echo ""
    
    create_logs_dir
    
    if ! check_prerequisites; then
        log_error "Prerequisites check failed. Exiting."
        exit 1
    fi
    
    echo ""
    
    local failed_steps=()
    
    if ! step_01_diagnostics; then
        failed_steps+=("diagnostics")
    fi
    
    echo ""
    
    if ! step_02_backup; then
        failed_steps+=("backup")
        log_error "Backup failed - stopping execution for safety"
        exit 1
    fi
    
    echo ""
    
    if ! step_03_mapping_repair; then
        failed_steps+=("mapping_repair")
    fi
    
    echo ""
    
    if ! step_04_mark_pending; then
        failed_steps+=("mark_pending")
    fi
    
    echo ""
    
    if ! step_05_trigger_realignment "$mode"; then
        failed_steps+=("trigger_realignment")
    fi
    
    echo ""
    
    if [ "$mode" = "apply" ]; then
        log_info "Waiting 30 seconds for realignment processing..."
        sleep 30
    fi
    
    if ! step_06_validation; then
        failed_steps+=("validation")
    fi
    
    echo ""
    
    step_07_generate_report
    
    echo ""
    log_info "=============================================="
    
    if [ ${#failed_steps[@]} -eq 0 ]; then
        log_success "All steps completed successfully!"
        log_info "Review logs in: $LOGS_DIR"
        exit 0
    else
        log_error "Some steps failed: ${failed_steps[*]}"
        log_info "Review logs in: $LOGS_DIR"
        exit 1
    fi
}


if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
    cat <<EOF
KoreNet Transaction Realignment Orchestration Script

Usage:
  $0 [mode]

Modes:
  dry-run    Run in dry-run mode (default) - no changes applied
  apply      Run in production mode - changes will be applied

Environment Variables:
  DB_HOST              Database host (default: localhost)
  DB_USER              Database user (default: postgres)
  DB_NAME              Database name (default: fabricdb)
  DB_PASSWORD          Database password
  KORENET_API_URL      KoreNet API URL (default: https://api.korenet.cloud/api)
  KORENET_PROD_TOKEN   KoreNet API authentication token (required)
  LOGS_DIR             Logs directory (default: /var/log/korenet/realignment)

Examples:
  export KORENET_PROD_TOKEN="your-token"
  $0 dry-run

  export KORENET_PROD_TOKEN="your-token"
  export DB_PASSWORD="your-db-password"
  $0 apply

EOF
    exit 0
fi

main "${1:-dry-run}"
