#!/usr/bin/env bash
# =============================================================================
# PostgreSQL Secret Rotation Script
# =============================================================================
# This script rotates database credentials and updates all dependent systems.
# Should be run after successful migration cutover for security best practices.
#
# Prerequisites:
#   - Azure CLI authenticated with sufficient permissions
#   - Access to Key Vault for secret management
#   - Database admin credentials
#
# Usage:
#   ./rotate_secrets.sh [--config <config_file>] [--dry-run] [--admin-only]
#
# =============================================================================

set -euo pipefail

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${SCRIPT_DIR}/../config/secrets.env"
LOG_DIR="${SCRIPT_DIR}/../logs"
LOG_FILE="${LOG_DIR}/rotate_secrets_$(date +%Y%m%d_%H%M%S).log"

# Rollback stack for layered rollback mechanism
declare -a ROLLBACK_STACK=()

# Target database configuration
TGT_HOST="${TGT_HOST:-}"
TGT_PORT="${TGT_PORT:-5432}"
TGT_DB="${TGT_DB:-}"
TGT_USER="${TGT_USER:-}"
TGT_PW="${TGT_PW:-}"
PG_SERVER_NAME="${PG_SERVER_NAME:-}"

# Azure configuration
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
KEY_VAULT_NAME="${KEY_VAULT_NAME:-korenet-kv}"
CONFIG_KEY_VAULT="${CONFIG_KEY_VAULT:-koreconfigsa}"

# Secret names in Key Vault
ADMIN_PASSWORD_SECRET="${ADMIN_PASSWORD_SECRET:-pg-admin-password}"
CONNECTION_STRING_SECRET="${CONNECTION_STRING_SECRET:-pg-connection-string}"
APP_DB_USER_SECRET="${APP_DB_USER_SECRET:-pg-app-user}"
APP_DB_PASSWORD_SECRET="${APP_DB_PASSWORD_SECRET:-pg-app-password}"

# Rotation options
DRY_RUN=false
ADMIN_ONLY=false
ROTATE_APP_USER=true
PASSWORD_LENGTH="${PASSWORD_LENGTH:-32}"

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
            -d "{\"type\":\"message\",\"attachments\":[{\"contentType\":\"application/vnd.microsoft.card.adaptive\",\"content\":{\"type\":\"AdaptiveCard\",\"version\":\"1.4\",\"body\":[{\"type\":\"TextBlock\",\"text\":\"PostgreSQL Secret Rotation\",\"weight\":\"bolder\",\"size\":\"medium\"},{\"type\":\"TextBlock\",\"text\":\"$message\",\"wrap\":true}]}}]}" \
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
    send_notification "SECRET ROTATION FAILED - Executing rollback" "error"
    
    local i
    for ((i=${#ROLLBACK_STACK[@]}-1; i>=0; i--)); do
        local action="${ROLLBACK_STACK[$i]}"
        log_info "Executing rollback: $action"
        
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
}

# Trap for unexpected errors
trap 'log_error "Unexpected error at line $LINENO"; execute_rollback; exit 1' ERR

# -----------------------------------------------------------------------------
# Helper Functions
# -----------------------------------------------------------------------------
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local missing_tools=()
    for tool in az psql openssl; do
        if ! command -v "$tool" &> /dev/null; then
            missing_tools+=("$tool")
        fi
    done
    
    if [[ ${#missing_tools[@]} -gt 0 ]]; then
        log_error "Missing required tools: ${missing_tools[*]}"
        exit 1
    fi
    
    # Check required variables
    local required_vars=(TGT_HOST TGT_DB TGT_USER TGT_PW RESOURCE_GROUP KEY_VAULT_NAME)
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
            --admin-only)
                ADMIN_ONLY=true
                ROTATE_APP_USER=false
                shift
                ;;
            --password-length)
                PASSWORD_LENGTH="$2"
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
    --dry-run               Show what would be done without making changes
    --admin-only            Only rotate admin password (skip app user)
    --password-length <n>   Length of generated passwords (default: 32)
    --help                  Show this help message

Environment Variables:
    TGT_HOST, TGT_PORT, TGT_DB, TGT_USER, TGT_PW    Target database
    RESOURCE_GROUP          Azure resource group
    KEY_VAULT_NAME          Azure Key Vault for certificates
    CONFIG_KEY_VAULT        Azure Key Vault for app secrets
    PG_SERVER_NAME          PostgreSQL Flexible Server name

EOF
}

generate_password() {
    local length="${1:-$PASSWORD_LENGTH}"
    
    # Generate a strong password with mixed characters
    # Avoid characters that might cause issues in connection strings
    local password
    password=$(openssl rand -base64 48 | tr -dc 'a-zA-Z0-9!@#$%^&*()_+-=' | head -c "$length")
    
    # Ensure password meets complexity requirements
    # At least one uppercase, one lowercase, one digit, one special char
    if ! echo "$password" | grep -q '[A-Z]'; then
        password="A${password:1}"
    fi
    if ! echo "$password" | grep -q '[a-z]'; then
        password="${password:0:1}a${password:2}"
    fi
    if ! echo "$password" | grep -q '[0-9]'; then
        password="${password:0:2}1${password:3}"
    fi
    if ! echo "$password" | grep -q '[!@#$%^&*()_+-=]'; then
        password="${password:0:3}!${password:4}"
    fi
    
    echo "$password"
}

# -----------------------------------------------------------------------------
# Secret Rotation Functions
# -----------------------------------------------------------------------------
backup_current_secrets() {
    log_info "Backing up current secrets..."
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would backup current secrets."
        return 0
    fi
    
    local backup_suffix
    backup_suffix=$(date +%Y%m%d%H%M%S)
    
    # Backup admin password
    local current_admin_pw
    current_admin_pw=$(az keyvault secret show \
        --vault-name "$KEY_VAULT_NAME" \
        --name "$ADMIN_PASSWORD_SECRET" \
        --query "value" -o tsv 2>/dev/null || echo "")
    
    if [[ -n "$current_admin_pw" ]]; then
        az keyvault secret set \
            --vault-name "$KEY_VAULT_NAME" \
            --name "${ADMIN_PASSWORD_SECRET}-backup-${backup_suffix}" \
            --value "$current_admin_pw" \
            &>> "$LOG_FILE"
        log_success "Admin password backed up."
    fi
    
    # Backup connection string
    local current_conn_string
    current_conn_string=$(az keyvault secret show \
        --vault-name "$CONFIG_KEY_VAULT" \
        --name "$CONNECTION_STRING_SECRET" \
        --query "value" -o tsv 2>/dev/null || echo "")
    
    if [[ -n "$current_conn_string" ]]; then
        az keyvault secret set \
            --vault-name "$CONFIG_KEY_VAULT" \
            --name "${CONNECTION_STRING_SECRET}-backup-${backup_suffix}" \
            --value "$current_conn_string" \
            &>> "$LOG_FILE"
        log_success "Connection string backed up."
    fi
    
    # Backup app user password if rotating
    if [[ "$ROTATE_APP_USER" == "true" ]]; then
        local current_app_pw
        current_app_pw=$(az keyvault secret show \
            --vault-name "$CONFIG_KEY_VAULT" \
            --name "$APP_DB_PASSWORD_SECRET" \
            --query "value" -o tsv 2>/dev/null || echo "")
        
        if [[ -n "$current_app_pw" ]]; then
            az keyvault secret set \
                --vault-name "$CONFIG_KEY_VAULT" \
                --name "${APP_DB_PASSWORD_SECRET}-backup-${backup_suffix}" \
                --value "$current_app_pw" \
                &>> "$LOG_FILE"
            log_success "App user password backed up."
        fi
    fi
}

rotate_admin_password() {
    log_info "Rotating admin password..."
    
    local new_password
    new_password=$(generate_password)
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would rotate admin password."
        log_info "[DRY-RUN] New password length: ${#new_password}"
        return 0
    fi
    
    # Store old password for rollback
    local old_password="$TGT_PW"
    push_rollback "restore_admin_password '$old_password'"
    
    # Update password in Azure PostgreSQL Flexible Server
    if [[ -n "$PG_SERVER_NAME" ]]; then
        log_info "Updating password in Azure PostgreSQL Flexible Server..."
        
        if az postgres flexible-server update \
            --resource-group "$RESOURCE_GROUP" \
            --name "$PG_SERVER_NAME" \
            --admin-password "$new_password" \
            &>> "$LOG_FILE"; then
            log_success "Admin password updated in Azure PostgreSQL."
        else
            log_error "Failed to update admin password in Azure PostgreSQL."
            return 1
        fi
    else
        # Update password directly via SQL (for non-Azure managed databases)
        log_info "Updating password via SQL..."
        
        export PGPASSWORD="$TGT_PW"
        
        if psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c \
            "ALTER USER $TGT_USER WITH PASSWORD '$new_password';" &>> "$LOG_FILE"; then
            log_success "Admin password updated via SQL."
        else
            log_error "Failed to update admin password via SQL."
            return 1
        fi
    fi
    
    # Update password in Key Vault
    if az keyvault secret set \
        --vault-name "$KEY_VAULT_NAME" \
        --name "$ADMIN_PASSWORD_SECRET" \
        --value "$new_password" \
        &>> "$LOG_FILE"; then
        log_success "Admin password stored in Key Vault."
    else
        log_error "Failed to store admin password in Key Vault."
        return 1
    fi
    
    # Update connection string in config Key Vault
    local new_conn_string="Host=${TGT_HOST};Database=${TGT_DB};Username=${TGT_USER};Password=${new_password};SSLMode=Require"
    
    if az keyvault secret set \
        --vault-name "$CONFIG_KEY_VAULT" \
        --name "$CONNECTION_STRING_SECRET" \
        --value "$new_conn_string" \
        &>> "$LOG_FILE"; then
        log_success "Connection string updated in Key Vault."
    else
        log_error "Failed to update connection string in Key Vault."
        return 1
    fi
    
    # Update local variable for subsequent operations
    TGT_PW="$new_password"
    
    log_success "Admin password rotation completed."
}

restore_admin_password() {
    local old_password="$1"
    
    log_info "Restoring admin password..."
    
    if [[ -n "$PG_SERVER_NAME" ]]; then
        az postgres flexible-server update \
            --resource-group "$RESOURCE_GROUP" \
            --name "$PG_SERVER_NAME" \
            --admin-password "$old_password" \
            &>> "$LOG_FILE" || true
    fi
    
    az keyvault secret set \
        --vault-name "$KEY_VAULT_NAME" \
        --name "$ADMIN_PASSWORD_SECRET" \
        --value "$old_password" \
        &>> "$LOG_FILE" || true
}

rotate_app_user_password() {
    log_info "Rotating application user password..."
    
    if [[ "$ROTATE_APP_USER" != "true" ]]; then
        log_info "Skipping app user rotation (admin-only mode)."
        return 0
    fi
    
    # Get app user name from Key Vault
    local app_user
    app_user=$(az keyvault secret show \
        --vault-name "$CONFIG_KEY_VAULT" \
        --name "$APP_DB_USER_SECRET" \
        --query "value" -o tsv 2>/dev/null || echo "")
    
    if [[ -z "$app_user" ]]; then
        log_warn "App user not configured in Key Vault. Skipping app user rotation."
        return 0
    fi
    
    local new_password
    new_password=$(generate_password)
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would rotate app user password for: $app_user"
        return 0
    fi
    
    # Store old password for rollback
    local old_app_password
    old_app_password=$(az keyvault secret show \
        --vault-name "$CONFIG_KEY_VAULT" \
        --name "$APP_DB_PASSWORD_SECRET" \
        --query "value" -o tsv 2>/dev/null || echo "")
    
    if [[ -n "$old_app_password" ]]; then
        push_rollback "restore_app_user_password '$app_user' '$old_app_password'"
    fi
    
    # Update password in database
    export PGPASSWORD="$TGT_PW"
    
    if psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c \
        "ALTER USER \"$app_user\" WITH PASSWORD '$new_password';" &>> "$LOG_FILE"; then
        log_success "App user password updated in database."
    else
        log_error "Failed to update app user password in database."
        return 1
    fi
    
    # Update password in Key Vault
    if az keyvault secret set \
        --vault-name "$CONFIG_KEY_VAULT" \
        --name "$APP_DB_PASSWORD_SECRET" \
        --value "$new_password" \
        &>> "$LOG_FILE"; then
        log_success "App user password stored in Key Vault."
    else
        log_error "Failed to store app user password in Key Vault."
        return 1
    fi
    
    # Update app connection string
    local app_conn_string="Host=${TGT_HOST};Database=${TGT_DB};Username=${app_user};Password=${new_password};SSLMode=Require"
    
    if az keyvault secret set \
        --vault-name "$CONFIG_KEY_VAULT" \
        --name "pg-app-connection-string" \
        --value "$app_conn_string" \
        &>> "$LOG_FILE"; then
        log_success "App connection string updated in Key Vault."
    fi
    
    log_success "App user password rotation completed."
}

restore_app_user_password() {
    local app_user="$1"
    local old_password="$2"
    
    log_info "Restoring app user password..."
    
    export PGPASSWORD="$TGT_PW"
    
    psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c \
        "ALTER USER \"$app_user\" WITH PASSWORD '$old_password';" &>> "$LOG_FILE" || true
    
    az keyvault secret set \
        --vault-name "$CONFIG_KEY_VAULT" \
        --name "$APP_DB_PASSWORD_SECRET" \
        --value "$old_password" \
        &>> "$LOG_FILE" || true
}

# -----------------------------------------------------------------------------
# Verification Functions
# -----------------------------------------------------------------------------
verify_new_credentials() {
    log_info "Verifying new credentials..."
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would verify new credentials."
        return 0
    fi
    
    # Test admin connection with new password
    export PGPASSWORD="$TGT_PW"
    
    if psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$TGT_USER" -d "$TGT_DB" -c "SELECT 1;" &> /dev/null; then
        log_success "Admin credentials verified."
    else
        log_error "Admin credentials verification failed."
        return 1
    fi
    
    # Test app user connection if rotated
    if [[ "$ROTATE_APP_USER" == "true" ]]; then
        local app_user
        app_user=$(az keyvault secret show \
            --vault-name "$CONFIG_KEY_VAULT" \
            --name "$APP_DB_USER_SECRET" \
            --query "value" -o tsv 2>/dev/null || echo "")
        
        local app_password
        app_password=$(az keyvault secret show \
            --vault-name "$CONFIG_KEY_VAULT" \
            --name "$APP_DB_PASSWORD_SECRET" \
            --query "value" -o tsv 2>/dev/null || echo "")
        
        if [[ -n "$app_user" ]] && [[ -n "$app_password" ]]; then
            export PGPASSWORD="$app_password"
            
            if psql -h "$TGT_HOST" -p "$TGT_PORT" -U "$app_user" -d "$TGT_DB" -c "SELECT 1;" &> /dev/null; then
                log_success "App user credentials verified."
            else
                log_error "App user credentials verification failed."
                return 1
            fi
        fi
    fi
    
    return 0
}

# -----------------------------------------------------------------------------
# Summary Functions
# -----------------------------------------------------------------------------
print_summary() {
    log_info "=============================================="
    log_info "SECRET ROTATION SUMMARY"
    log_info "=============================================="
    log_info "Rotation completed at: $(date '+%Y-%m-%d %H:%M:%S')"
    log_info ""
    log_info "Rotated Secrets:"
    log_info "  - Admin password: $ADMIN_PASSWORD_SECRET"
    log_info "  - Connection string: $CONNECTION_STRING_SECRET"
    if [[ "$ROTATE_APP_USER" == "true" ]]; then
        log_info "  - App user password: $APP_DB_PASSWORD_SECRET"
    fi
    log_info ""
    log_info "Key Vaults Updated:"
    log_info "  - Certificates: $KEY_VAULT_NAME"
    log_info "  - App Secrets: $CONFIG_KEY_VAULT"
    log_info ""
    log_info "IMPORTANT:"
    log_info "  - Applications may need to be restarted to pick up new credentials"
    log_info "  - Verify all applications can connect with new credentials"
    log_info "  - Old credentials are backed up with timestamp suffix"
    log_info "=============================================="
    
    send_notification "Secret rotation completed successfully" "info"
}

# -----------------------------------------------------------------------------
# Main Execution
# -----------------------------------------------------------------------------
main() {
    # Create directories
    mkdir -p "$LOG_DIR"
    
    log_info "Starting PostgreSQL secret rotation..."
    log_info "Log file: $LOG_FILE"
    
    parse_args "$@"
    load_config
    check_prerequisites
    
    send_notification "Starting secret rotation" "info"
    
    # Backup current secrets
    backup_current_secrets
    
    # Rotate secrets
    rotate_admin_password
    rotate_app_user_password
    
    # Verify new credentials
    verify_new_credentials
    
    # Summary
    print_summary
    
    log_success "Secret rotation completed successfully!"
}

main "$@"
