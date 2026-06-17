#!/usr/bin/env bash
# =============================================================================
# PostgreSQL Migration Script using pg_dump/pg_restore
# =============================================================================
# This script performs database migration using pg_dump and pg_restore.
# Suitable for maintenance window migrations where some downtime is acceptable.
#
# Prerequisites:
#   - PostgreSQL client tools (pg_dump, pg_restore, psql)
#   - Network access to both source and target databases
#   - Sufficient disk space for dump file
#
# Usage:
#   ./migrate_pg_dump.sh [--config <config_file>] [--schema-only] [--data-only]
#
# =============================================================================

set -euo pipefail

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${SCRIPT_DIR}/../config/migration.env"
LOG_FILE="${SCRIPT_DIR}/../logs/migrate_pg_dump_$(date +%Y%m%d_%H%M%S).log"
DUMP_DIR="${SCRIPT_DIR}/../dumps"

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

# Migration options
PARALLEL_JOBS="${PARALLEL_JOBS:-4}"
SCHEMA_ONLY=false
DATA_ONLY=false
EXCLUDE_TABLES="${EXCLUDE_TABLES:-}"
INCLUDE_TABLES="${INCLUDE_TABLES:-}"
COMPRESS_LEVEL="${COMPRESS_LEVEL:-6}"
VERBOSE=true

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
    
    local missing_tools=()
    
    for tool in pg_dump pg_restore psql; do
        if ! command -v "$tool" &> /dev/null; then
            missing_tools+=("$tool")
        fi
    done
    
    if [[ ${#missing_tools[@]} -gt 0 ]]; then
        log_error "Missing required tools: ${missing_tools[*]}"
        log_info "Install PostgreSQL client tools: apt-get install postgresql-client"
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
    
    # Check disk space (require at least 10GB free)
    local free_space
    free_space=$(df -BG "$DUMP_DIR" 2>/dev/null | awk 'NR==2 {print $4}' | tr -d 'G')
    if [[ -n "$free_space" ]] && [[ "$free_space" -lt 10 ]]; then
        log_warn "Low disk space: ${free_space}GB available. Consider increasing."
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
            --schema-only)
                SCHEMA_ONLY=true
                shift
                ;;
            --data-only)
                DATA_ONLY=true
                shift
                ;;
            --jobs)
                PARALLEL_JOBS="$2"
                shift 2
                ;;
            --exclude-tables)
                EXCLUDE_TABLES="$2"
                shift 2
                ;;
            --include-tables)
                INCLUDE_TABLES="$2"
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
    --config <file>         Path to configuration file
    --schema-only           Dump/restore schema only (no data)
    --data-only             Dump/restore data only (no schema)
    --jobs <n>              Number of parallel jobs for restore (default: 4)
    --exclude-tables <list> Comma-separated list of tables to exclude
    --include-tables <list> Comma-separated list of tables to include
    --help                  Show this help message

Environment Variables:
    SRC_HOST, SRC_PORT, SRC_DB, SRC_USER, SRC_PW    Source database
    TGT_HOST, TGT_PORT, TGT_DB, TGT_USER, TGT_PW    Target database
    PARALLEL_JOBS                                   Parallel restore jobs

EOF
}

test_connection() {
    local host="$1"
    local port="$2"
    local db="$3"
    local user="$4"
    local password="$5"
    local label="$6"
    
    log_info "Testing connection to $label ($host:$port/$db)..."
    
    if PGPASSWORD="$password" psql -h "$host" -p "$port" -U "$user" -d "$db" -c "SELECT 1" &> /dev/null; then
        log_success "Connection to $label successful."
        return 0
    else
        log_error "Failed to connect to $label."
        return 1
    fi
}

get_database_size() {
    local host="$1"
    local port="$2"
    local db="$3"
    local user="$4"
    local password="$5"
    
    PGPASSWORD="$password" psql -h "$host" -p "$port" -U "$user" -d "$db" -t -c \
        "SELECT pg_size_pretty(pg_database_size('$db'));" 2>/dev/null | tr -d ' '
}

get_table_count() {
    local host="$1"
    local port="$2"
    local db="$3"
    local user="$4"
    local password="$5"
    
    PGPASSWORD="$password" psql -h "$host" -p "$port" -U "$user" -d "$db" -t -c \
        "SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog', 'information_schema');" 2>/dev/null | tr -d ' '
}

# -----------------------------------------------------------------------------
# Pre-Migration Functions
# -----------------------------------------------------------------------------
pre_migration_checks() {
    log_info "Running pre-migration checks..."
    
    # Test connections
    test_connection "$SRC_HOST" "$SRC_PORT" "$SRC_DB" "$SRC_USER" "$SRC_PW" "source"
    test_connection "$TGT_HOST" "$TGT_PORT" "$TGT_DB" "$TGT_USER" "$TGT_PW" "target"
    
    # Get source database info
    local src_size
    src_size=$(get_database_size "$SRC_HOST" "$SRC_PORT" "$SRC_DB" "$SRC_USER" "$SRC_PW")
    local src_tables
    src_tables=$(get_table_count "$SRC_HOST" "$SRC_PORT" "$SRC_DB" "$SRC_USER" "$SRC_PW")
    
    log_info "Source database size: $src_size"
    log_info "Source table count: $src_tables"
    
    # Check for active connections on source
    local active_conns
    active_conns=$(PGPASSWORD="$SRC_PW" psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c \
        "SELECT count(*) FROM pg_stat_activity WHERE datname = '$SRC_DB' AND state = 'active';" 2>/dev/null | tr -d ' ')
    
    if [[ "$active_conns" -gt 1 ]]; then
        log_warn "Source database has $active_conns active connections."
        log_warn "Consider pausing application traffic before migration."
    fi
    
    # Check PostgreSQL versions
    local src_version
    src_version=$(PGPASSWORD="$SRC_PW" psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c "SHOW server_version;" 2>/dev/null | tr -d ' ')
    local tgt_version
    tgt_version=$(PGPASSWORD="$TGT_PW" psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -t -c "SHOW server_version;" 2>/dev/null | tr -d ' ')
    
    log_info "Source PostgreSQL version: $src_version"
    log_info "Target PostgreSQL version: $tgt_version"
    
    log_success "Pre-migration checks completed."
}

create_source_backup() {
    log_info "Creating backup of source database before migration..."
    
    local backup_file="${DUMP_DIR}/source_backup_$(date +%Y%m%d_%H%M%S).dump"
    
    export PGPASSWORD="$SRC_PW"
    
    if pg_dump -Fc --no-owner --no-acl \
        -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" \
        -f "$backup_file" 2>> "$LOG_FILE"; then
        log_success "Source backup created: $backup_file"
        echo "$backup_file"
    else
        log_error "Failed to create source backup."
        exit 1
    fi
}

# -----------------------------------------------------------------------------
# Migration Functions
# -----------------------------------------------------------------------------
perform_dump() {
    log_info "Starting pg_dump from source database..."
    
    local dump_file="${DUMP_DIR}/pg_migration_$(date +%Y%m%d_%H%M%S).dump"
    local dump_start
    dump_start=$(date +%s)
    
    export PGPASSWORD="$SRC_PW"
    
    # Build pg_dump command
    local dump_cmd=(
        pg_dump
        -Fc
        --no-owner
        --no-acl
        -Z "$COMPRESS_LEVEL"
        -h "$SRC_HOST"
        -p "$SRC_PORT"
        -U "$SRC_USER"
        -d "$SRC_DB"
        -f "$dump_file"
    )
    
    # Add schema-only or data-only flags
    if [[ "$SCHEMA_ONLY" == "true" ]]; then
        dump_cmd+=(--schema-only)
    elif [[ "$DATA_ONLY" == "true" ]]; then
        dump_cmd+=(--data-only)
    fi
    
    # Add table exclusions
    if [[ -n "$EXCLUDE_TABLES" ]]; then
        IFS=',' read -ra tables <<< "$EXCLUDE_TABLES"
        for table in "${tables[@]}"; do
            dump_cmd+=(--exclude-table="$table")
        done
    fi
    
    # Add table inclusions
    if [[ -n "$INCLUDE_TABLES" ]]; then
        IFS=',' read -ra tables <<< "$INCLUDE_TABLES"
        for table in "${tables[@]}"; do
            dump_cmd+=(--table="$table")
        done
    fi
    
    # Add verbose flag
    if [[ "$VERBOSE" == "true" ]]; then
        dump_cmd+=(--verbose)
    fi
    
    log_info "Executing: ${dump_cmd[*]}"
    
    if "${dump_cmd[@]}" 2>> "$LOG_FILE"; then
        local dump_end
        dump_end=$(date +%s)
        local dump_duration=$((dump_end - dump_start))
        local dump_size
        dump_size=$(du -h "$dump_file" | cut -f1)
        
        log_success "pg_dump completed in ${dump_duration}s"
        log_info "Dump file: $dump_file ($dump_size)"
        
        echo "$dump_file"
    else
        log_error "pg_dump failed. Check log file for details."
        exit 1
    fi
}

perform_restore() {
    local dump_file="$1"
    
    log_info "Starting pg_restore to target database..."
    
    local restore_start
    restore_start=$(date +%s)
    
    export PGPASSWORD="$TGT_PW"
    
    # Build pg_restore command
    local restore_cmd=(
        pg_restore
        --no-owner
        --no-acl
        --disable-triggers
        -h "$TGT_HOST"
        -p "$TGT_PORT"
        -U "$TGT_USER"
        -d "$TGT_DB"
        -j "$PARALLEL_JOBS"
    )
    
    # Add schema-only or data-only flags
    if [[ "$SCHEMA_ONLY" == "true" ]]; then
        restore_cmd+=(--schema-only)
    elif [[ "$DATA_ONLY" == "true" ]]; then
        restore_cmd+=(--data-only)
    fi
    
    # Add verbose flag
    if [[ "$VERBOSE" == "true" ]]; then
        restore_cmd+=(--verbose)
    fi
    
    restore_cmd+=("$dump_file")
    
    log_info "Executing: ${restore_cmd[*]}"
    
    # pg_restore may return non-zero for warnings, so we capture output
    local restore_output
    if restore_output=$("${restore_cmd[@]}" 2>&1); then
        log_success "pg_restore completed successfully."
    else
        # Check if it's just warnings or actual errors
        if echo "$restore_output" | grep -q "ERROR"; then
            log_error "pg_restore encountered errors:"
            echo "$restore_output" >> "$LOG_FILE"
            log_warn "Review log file for details. Some errors may be acceptable."
        else
            log_warn "pg_restore completed with warnings."
        fi
    fi
    
    local restore_end
    restore_end=$(date +%s)
    local restore_duration=$((restore_end - restore_start))
    
    log_info "pg_restore completed in ${restore_duration}s"
}

# -----------------------------------------------------------------------------
# Post-Migration Functions
# -----------------------------------------------------------------------------
post_migration_validation() {
    log_info "Running post-migration validation..."
    
    # Compare table counts
    log_info "Comparing table counts..."
    
    local src_tables
    src_tables=$(get_table_count "$SRC_HOST" "$SRC_PORT" "$SRC_DB" "$SRC_USER" "$SRC_PW")
    local tgt_tables
    tgt_tables=$(get_table_count "$TGT_HOST" "$TGT_PORT" "$TGT_DB" "$TGT_USER" "$TGT_PW")
    
    log_info "Source tables: $src_tables, Target tables: $tgt_tables"
    
    if [[ "$src_tables" != "$tgt_tables" ]]; then
        log_warn "Table count mismatch! Source: $src_tables, Target: $tgt_tables"
    else
        log_success "Table count matches."
    fi
    
    # Compare row counts for major tables
    log_info "Comparing row counts for tables..."
    
    local tables_query="SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name LIMIT 20;"
    
    local tables
    tables=$(PGPASSWORD="$SRC_PW" psql -h "$SRC_HOST" -p "$SRC_PORT" -U "$SRC_USER" -d "$SRC_DB" -t -c "$tables_query" 2>/dev/null)
    
    local mismatch_count=0
    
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
            log_warn "Row count mismatch for $table: Source=$src_count, Target=$tgt_count"
            ((mismatch_count++))
        else
            log_info "Table $table: $src_count rows (match)"
        fi
    done <<< "$tables"
    
    if [[ "$mismatch_count" -gt 0 ]]; then
        log_warn "Found $mismatch_count tables with row count mismatches."
    else
        log_success "All checked tables have matching row counts."
    fi
    
    # Check sequences
    log_info "Checking sequences..."
    
    local seq_query="SELECT sequence_name, last_value FROM information_schema.sequences WHERE sequence_schema = 'public';"
    
    PGPASSWORD="$TGT_PW" psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c "$seq_query" 2>/dev/null >> "$LOG_FILE"
    
    log_success "Post-migration validation completed."
}

update_sequences() {
    log_info "Updating sequences to current max values..."
    
    export PGPASSWORD="$TGT_PW"
    
    # Generate and execute sequence update commands
    local seq_update_query="
    SELECT 'SELECT setval(''' || c.relname || ''', COALESCE((SELECT MAX(' || a.attname || ') FROM ' || t.relname || '), 1));'
    FROM pg_class c
    JOIN pg_depend d ON d.objid = c.oid
    JOIN pg_class t ON d.refobjid = t.oid
    JOIN pg_attribute a ON (d.refobjid = a.attrelid AND d.refobjsubid = a.attnum)
    WHERE c.relkind = 'S' AND t.relkind = 'r';
    "
    
    local seq_commands
    seq_commands=$(psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -t -c "$seq_update_query" 2>/dev/null)
    
    while IFS= read -r cmd; do
        cmd=$(echo "$cmd" | tr -d ' ')
        [[ -z "$cmd" ]] && continue
        
        if psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c "$cmd" &> /dev/null; then
            log_info "Updated sequence: $cmd"
        fi
    done <<< "$seq_commands"
    
    log_success "Sequences updated."
}

analyze_target() {
    log_info "Running ANALYZE on target database..."
    
    export PGPASSWORD="$TGT_PW"
    
    if psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c "ANALYZE VERBOSE;" 2>> "$LOG_FILE"; then
        log_success "ANALYZE completed."
    else
        log_warn "ANALYZE completed with warnings."
    fi
}

print_summary() {
    log_info "=============================================="
    log_info "Migration Summary"
    log_info "=============================================="
    
    local src_size
    src_size=$(get_database_size "$SRC_HOST" "$SRC_PORT" "$SRC_DB" "$SRC_USER" "$SRC_PW")
    local tgt_size
    tgt_size=$(get_database_size "$TGT_HOST" "$TGT_PORT" "$TGT_DB" "$TGT_USER" "$TGT_PW")
    
    log_info "Source: $SRC_HOST:$SRC_PORT/$SRC_DB ($src_size)"
    log_info "Target: $TGT_HOST:$TGT_PORT/$TGT_DB ($tgt_size)"
    log_info ""
    log_info "Next Steps:"
    log_info "  1. Run validation_checks.sql on both databases"
    log_info "  2. Compare checksums for critical tables"
    log_info "  3. Test application connectivity to target"
    log_info "  4. Execute cutover.sh when ready"
    log_info "=============================================="
}

cleanup() {
    log_info "Cleaning up temporary files..."
    
    # Keep dump files for now (manual cleanup)
    log_info "Dump files retained in: $DUMP_DIR"
    log_info "Clean up manually after successful migration verification."
}

# -----------------------------------------------------------------------------
# Main Execution
# -----------------------------------------------------------------------------
main() {
    # Create directories
    mkdir -p "$DUMP_DIR"
    mkdir -p "$(dirname "$LOG_FILE")"
    
    log_info "Starting PostgreSQL migration (pg_dump/pg_restore)..."
    log_info "Log file: $LOG_FILE"
    
    parse_args "$@"
    load_config
    check_prerequisites
    
    # Pre-migration
    pre_migration_checks
    
    # Perform migration
    local dump_file
    dump_file=$(perform_dump)
    perform_restore "$dump_file"
    
    # Post-migration
    update_sequences
    analyze_target
    post_migration_validation
    
    # Summary
    print_summary
    cleanup
    
    log_success "Migration completed successfully!"
    log_info "Review validation results and run additional checks before cutover."
}

main "$@"
