#!/usr/bin/env bash
set -euo pipefail


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SQL_DIR="${SCRIPT_DIR}/../sql"
PYTHON_DIR="${SCRIPT_DIR}/../python"
LOG_DIR="${SCRIPT_DIR}/../logs"
TIMESTAMP=$(date +%Y%m%d%H%M%S)
LOG_FILE="${LOG_DIR}/realignment_${TIMESTAMP}.log"

DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
DB_USER="${DB_USER:-postgres}"
DB_NAME="${DB_NAME:-FabricDb}"
DB_PASSWORD="${DB_PASSWORD:-}"

REALIGN_API="${REALIGN_API:-https://api.korenet.cloud/api/v1}"
REALIGN_API_KEY="${REALIGN_API_KEY:-${KORENET_PROD_TOKEN:-}}"

declare -a ROLLBACK_STACK=()
BACKUP_TIMESTAMP=""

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
    echo "[${timestamp}] [${level}] ${message}" | tee -a "${LOG_FILE}"
}

log_info() {
    echo -e "${BLUE}[INFO]${NC} $*" | tee -a "${LOG_FILE}"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $*" | tee -a "${LOG_FILE}"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $*" | tee -a "${LOG_FILE}"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $*" | tee -a "${LOG_FILE}"
}


add_rollback_step() {
    local step="$1"
    ROLLBACK_STACK+=("$step")
    log_info "Added rollback step: ${step}"
}

execute_rollback() {
    log_error "Executing rollback sequence..."
    
    for ((i=${#ROLLBACK_STACK[@]}-1; i>=0; i--)); do
        local step="${ROLLBACK_STACK[$i]}"
        log_warning "Rolling back: ${step}"
        
        case "$step" in
            "backup_created")
                rollback_backup
                ;;
            "mappings_applied")
                rollback_mappings
                ;;
            "realignment_marked")
                rollback_realignment_marking
                ;;
            "realignment_executed")
                rollback_realignment_execution
                ;;
            *)
                log_warning "Unknown rollback step: ${step}"
                ;;
        esac
    done
    
    log_error "Rollback sequence completed"
}

rollback_backup() {
    log_warning "Backup rollback: Keeping backup tables for safety"
}

rollback_mappings() {
    log_warning "Rolling back GL mappings..."
    if [[ -n "$BACKUP_TIMESTAMP" ]]; then
        execute_sql_file "${SQL_DIR}/rollback.sql" "$BACKUP_TIMESTAMP"
    fi
}

rollback_realignment_marking() {
    log_warning "Rolling back realignment marking..."
    if [[ -n "$BACKUP_TIMESTAMP" ]]; then
        execute_sql_file "${SQL_DIR}/rollback.sql" "$BACKUP_TIMESTAMP"
    fi
}

rollback_realignment_execution() {
    log_warning "Rolling back realignment execution..."
    if [[ -n "$BACKUP_TIMESTAMP" ]]; then
        execute_sql_file "${SQL_DIR}/rollback.sql" "$BACKUP_TIMESTAMP"
    fi
}


get_psql_command() {
    local extra_args="$*"
    
    if [[ -n "$DB_PASSWORD" ]]; then
        echo "PGPASSWORD='${DB_PASSWORD}' psql -h ${DB_HOST} -p ${DB_PORT} -U ${DB_USER} -d ${DB_NAME} ${extra_args}"
    else
        echo "psql -h ${DB_HOST} -p ${DB_PORT} -U ${DB_USER} -d ${DB_NAME} ${extra_args}"
    fi
}

execute_sql_file() {
    local sql_file="$1"
    local timestamp="${2:-$TIMESTAMP}"
    
    if [[ ! -f "$sql_file" ]]; then
        log_error "SQL file not found: ${sql_file}"
        return 1
    fi
    
    log_info "Executing SQL file: ${sql_file}"
    
    local temp_sql="/tmp/realignment_${TIMESTAMP}_$(basename ${sql_file})"
    sed "s/{{TS}}/${timestamp}/g" "$sql_file" > "$temp_sql"
    
    local psql_cmd=$(get_psql_command "-f ${temp_sql}")
    if eval "$psql_cmd" 2>&1 | tee -a "${LOG_FILE}"; then
        log_success "SQL execution completed: ${sql_file}"
        rm -f "$temp_sql"
        return 0
    else
        log_error "SQL execution failed: ${sql_file}"
        rm -f "$temp_sql"
        return 1
    fi
}

execute_sql_query() {
    local query="$1"
    
    log_info "Executing SQL query"
    
    local psql_cmd=$(get_psql_command "-c \"${query}\"")
    if eval "$psql_cmd" 2>&1 | tee -a "${LOG_FILE}"; then
        return 0
    else
        log_error "SQL query execution failed"
        return 1
    fi
}


validate_prerequisites() {
    log_info "Validating prerequisites..."
    
    local required_commands=("psql" "python3" "sed" "date")
    for cmd in "${required_commands[@]}"; do
        if ! command -v "$cmd" &> /dev/null; then
            log_error "Required command not found: ${cmd}"
            return 1
        fi
    done
    
    local required_sql_files=(
        "diag_01_find_candidate_txns.sql"
        "backup_pending_txns.sql"
        "find_unmapped_accounts.sql"
        "apply_mapping.sql"
        "mark_pending_realignment.sql"
        "validation.sql"
        "rollback.sql"
        "post_run_report.sql"
    )
    
    for sql_file in "${required_sql_files[@]}"; do
        if [[ ! -f "${SQL_DIR}/${sql_file}" ]]; then
            log_error "Required SQL file not found: ${sql_file}"
            return 1
        fi
    done
    
    if [[ ! -f "${PYTHON_DIR}/trigger_realignment_api.py" ]]; then
        log_error "Python trigger script not found"
        return 1
    fi
    
    log_info "Testing database connection..."
    if ! execute_sql_query "SELECT 1;" > /dev/null 2>&1; then
        log_error "Database connection failed"
        log_error "Check DB_HOST, DB_PORT, DB_USER, DB_NAME, DB_PASSWORD"
        return 1
    fi
    
    log_success "Prerequisites validated"
    return 0
}


step_01_diagnostics() {
    log_info "=========================================="
    log_info "STEP 1: Running Diagnostics"
    log_info "=========================================="
    
    if execute_sql_file "${SQL_DIR}/diag_01_find_candidate_txns.sql"; then
        log_success "Diagnostics completed"
        return 0
    else
        log_error "Diagnostics failed"
        return 1
    fi
}

step_02_backup() {
    log_info "=========================================="
    log_info "STEP 2: Creating Backup Snapshot"
    log_info "=========================================="
    
    BACKUP_TIMESTAMP="backup_${TIMESTAMP}"
    
    if execute_sql_file "${SQL_DIR}/backup_pending_txns.sql" "$BACKUP_TIMESTAMP"; then
        add_rollback_step "backup_created"
        log_success "Backup created: ${BACKUP_TIMESTAMP}"
        return 0
    else
        log_error "Backup creation failed"
        return 1
    fi
}

step_03_find_unmapped() {
    log_info "=========================================="
    log_info "STEP 3: Finding Unmapped Accounts"
    log_info "=========================================="
    
    if execute_sql_file "${SQL_DIR}/find_unmapped_accounts.sql"; then
        log_success "Unmapped accounts identified"
        return 0
    else
        log_error "Failed to identify unmapped accounts"
        return 1
    fi
}

step_04_apply_mappings() {
    log_info "=========================================="
    log_info "STEP 4: Applying GL Mappings"
    log_info "=========================================="
    
    log_warning "Review the mapping preview before proceeding"
    read -p "Continue with mapping application? (yes/no): " confirm
    
    if [[ "$confirm" != "yes" ]]; then
        log_warning "Mapping application skipped by user"
        return 0
    fi
    
    if execute_sql_file "${SQL_DIR}/apply_mapping.sql"; then
        add_rollback_step "mappings_applied"
        log_success "GL mappings applied"
        return 0
    else
        log_error "Failed to apply GL mappings"
        return 1
    fi
}

step_05_mark_realignment() {
    log_info "=========================================="
    log_info "STEP 5: Marking Pending Realignment"
    log_info "=========================================="
    
    if execute_sql_file "${SQL_DIR}/mark_pending_realignment.sql"; then
        add_rollback_step "realignment_marked"
        log_success "Transactions marked for realignment"
        return 0
    else
        log_error "Failed to mark transactions for realignment"
        return 1
    fi
}

step_06_trigger_realignment_dryrun() {
    log_info "=========================================="
    log_info "STEP 6: Triggering Realignment (DRY-RUN)"
    log_info "=========================================="
    
    if [[ -z "$REALIGN_API_KEY" ]]; then
        log_warning "REALIGN_API_KEY not set, skipping API trigger"
        log_warning "Set REALIGN_API_KEY or KORENET_PROD_TOKEN to enable"
        return 0
    fi
    
    export REALIGN_API
    export REALIGN_API_KEY
    
    if python3 "${PYTHON_DIR}/trigger_realignment_api.py" 2>&1 | tee -a "${LOG_FILE}"; then
        log_success "Dry-run completed successfully"
        return 0
    else
        log_error "Dry-run failed"
        return 1
    fi
}

step_07_trigger_realignment_apply() {
    log_info "=========================================="
    log_info "STEP 7: Triggering Realignment (APPLY)"
    log_info "=========================================="
    
    if [[ -z "$REALIGN_API_KEY" ]]; then
        log_warning "REALIGN_API_KEY not set, skipping API trigger"
        return 0
    fi
    
    log_warning "This will execute the realignment job in APPLY mode"
    read -p "Continue with realignment execution? (yes/no): " confirm
    
    if [[ "$confirm" != "yes" ]]; then
        log_warning "Realignment execution skipped by user"
        return 0
    fi
    
    export REALIGN_API
    export REALIGN_API_KEY
    
    if python3 "${PYTHON_DIR}/trigger_realignment_api.py" apply 2>&1 | tee -a "${LOG_FILE}"; then
        add_rollback_step "realignment_executed"
        log_success "Realignment executed successfully"
        return 0
    else
        log_error "Realignment execution failed"
        return 1
    fi
}

step_08_validation() {
    log_info "=========================================="
    log_info "STEP 8: Validating Results"
    log_info "=========================================="
    
    log_info "Waiting 30 seconds for processing to complete..."
    sleep 30
    
    if execute_sql_file "${SQL_DIR}/validation.sql"; then
        log_success "Validation completed"
        return 0
    else
        log_error "Validation failed"
        return 1
    fi
}

step_09_post_run_report() {
    log_info "=========================================="
    log_info "STEP 9: Generating Post-Run Report"
    log_info "=========================================="
    
    if execute_sql_file "${SQL_DIR}/post_run_report.sql" "$BACKUP_TIMESTAMP"; then
        log_success "Post-run report generated"
        return 0
    else
        log_error "Failed to generate post-run report"
        return 1
    fi
}


main() {
    mkdir -p "${LOG_DIR}"
    
    log_info "=========================================="
    log_info "KoreNet Transaction Realignment"
    log_info "=========================================="
    log_info "Timestamp: ${TIMESTAMP}"
    log_info "Log File: ${LOG_FILE}"
    log_info "=========================================="
    
    set +e
    
    if ! validate_prerequisites; then
        log_error "Prerequisites validation failed"
        exit 1
    fi
    
    local failed=0
    
    step_01_diagnostics || failed=1
    [[ $failed -eq 1 ]] && { execute_rollback; exit 1; }
    
    step_02_backup || failed=1
    [[ $failed -eq 1 ]] && { execute_rollback; exit 1; }
    
    step_03_find_unmapped || failed=1
    [[ $failed -eq 1 ]] && { execute_rollback; exit 1; }
    
    step_04_apply_mappings || failed=1
    [[ $failed -eq 1 ]] && { execute_rollback; exit 1; }
    
    step_05_mark_realignment || failed=1
    [[ $failed -eq 1 ]] && { execute_rollback; exit 1; }
    
    step_06_trigger_realignment_dryrun || failed=1
    [[ $failed -eq 1 ]] && { execute_rollback; exit 1; }
    
    step_07_trigger_realignment_apply || failed=1
    [[ $failed -eq 1 ]] && { execute_rollback; exit 1; }
    
    step_08_validation || failed=1
    [[ $failed -eq 1 ]] && { execute_rollback; exit 1; }
    
    step_09_post_run_report || failed=1
    [[ $failed -eq 1 ]] && { execute_rollback; exit 1; }
    
    log_info "=========================================="
    log_success "Transaction Realignment Completed Successfully"
    log_info "=========================================="
    log_info "Backup Reference: ${BACKUP_TIMESTAMP}"
    log_info "Log File: ${LOG_FILE}"
    log_info "=========================================="
    
    exit 0
}

trap 'execute_rollback; exit 1' ERR

main "$@"
