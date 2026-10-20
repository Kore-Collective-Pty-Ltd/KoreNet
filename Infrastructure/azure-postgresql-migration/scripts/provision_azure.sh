# RETIRED (PostgreSQL retirement): completed PG->Azure SQL cutover tooling. KoreNetProd is authoritative; provenance only - do not run.
#!/usr/bin/env bash
# =============================================================================
# Azure PostgreSQL Flexible Server Provisioning Script
# =============================================================================
# This script provisions Azure PostgreSQL Flexible Server using Azure CLI.
# For production use, consider using Terraform for repeatable infrastructure.
#
# Prerequisites:
#   - Azure CLI installed and authenticated (az login)
#   - Sufficient permissions to create resources
#   - Environment variables or config file with credentials
#
# Usage:
#   ./provision_azure.sh [--config <config_file>] [--dry-run]
#
# =============================================================================

set -euo pipefail

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${SCRIPT_DIR}/../config/provision.env"
LOG_FILE="${SCRIPT_DIR}/../logs/provision_$(date +%Y%m%d_%H%M%S).log"
DRY_RUN=false

# Default values (override via config file or environment variables)
RG_NAME="${RG_NAME:-korenet-pg-migration-rg}"
LOCATION="${LOCATION:-australiaeast}"
PG_NAME="${PG_NAME:-korenet-pg-flex}"
ADMIN_USER="${ADMIN_USER:-pgadmin}"
ADMIN_PW="${ADMIN_PW:-}"
SKU="${SKU:-GP_Standard_D4s_v3}"
STORAGE_GB="${STORAGE_GB:-128}"
BACKUP_RETENTION="${BACKUP_RETENTION:-14}"
HA_MODE="${HA_MODE:-Disabled}"
PG_VERSION="${PG_VERSION:-14}"
DATABASE_NAME="${DATABASE_NAME:-korenet}"
ENABLE_PRIVATE_ENDPOINT="${ENABLE_PRIVATE_ENDPOINT:-false}"
VNET_NAME="${VNET_NAME:-korenet-pg-vnet}"
SUBNET_NAME="${SUBNET_NAME:-korenet-pg-subnet}"
KEY_VAULT_NAME="${KEY_VAULT_NAME:-korenet-kv}"
TAGS="${TAGS:-Project=KoreNet Environment=Production ManagedBy=AzureCLI}"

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
        log_error "Azure CLI is not installed. Please install it first."
        exit 1
    fi
    
    if ! az account show &> /dev/null; then
        log_error "Not logged into Azure. Please run 'az login' first."
        exit 1
    fi
    
    if [[ -z "$ADMIN_PW" ]]; then
        log_error "ADMIN_PW environment variable is not set."
        log_info "Set it via: export ADMIN_PW='your-secure-password'"
        exit 1
    fi
    
    # Validate password complexity
    if [[ ${#ADMIN_PW} -lt 8 ]]; then
        log_error "Password must be at least 8 characters long."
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
        log_warn "Config file not found at $CONFIG_FILE. Using defaults/environment variables."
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
    --config <file>    Path to configuration file (default: ../config/provision.env)
    --dry-run          Show what would be done without making changes
    --help             Show this help message

Environment Variables:
    RG_NAME            Resource group name
    LOCATION           Azure region
    PG_NAME            PostgreSQL server name
    ADMIN_USER         Administrator username
    ADMIN_PW           Administrator password (required)
    SKU                Server SKU (e.g., GP_Standard_D4s_v3)
    STORAGE_GB         Storage size in GB
    BACKUP_RETENTION   Backup retention days
    HA_MODE            High availability mode (Disabled, SameZone, ZoneRedundant)
    PG_VERSION         PostgreSQL version
    DATABASE_NAME      Database name to create
    ENABLE_PRIVATE_ENDPOINT  Enable private endpoint (true/false)
    KEY_VAULT_NAME     Key Vault name for storing secrets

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
# Provisioning Functions
# -----------------------------------------------------------------------------
create_resource_group() {
    log_info "Creating resource group: $RG_NAME in $LOCATION"
    
    if az group show --name "$RG_NAME" &> /dev/null; then
        log_warn "Resource group $RG_NAME already exists. Skipping creation."
        return 0
    fi
    
    run_command "Creating resource group" \
        az group create \
            --name "$RG_NAME" \
            --location "$LOCATION" \
            --tags $TAGS
}

create_vnet_and_subnet() {
    if [[ "$ENABLE_PRIVATE_ENDPOINT" != "true" ]]; then
        log_info "Private endpoint not enabled. Skipping VNet creation."
        return 0
    fi
    
    log_info "Creating VNet and subnet for private access..."
    
    # Create VNet
    if ! az network vnet show --resource-group "$RG_NAME" --name "$VNET_NAME" &> /dev/null; then
        run_command "Creating VNet" \
            az network vnet create \
                --resource-group "$RG_NAME" \
                --name "$VNET_NAME" \
                --address-prefix "10.0.0.0/16" \
                --location "$LOCATION" \
                --tags $TAGS
    else
        log_warn "VNet $VNET_NAME already exists."
    fi
    
    # Create subnet with delegation
    if ! az network vnet subnet show --resource-group "$RG_NAME" --vnet-name "$VNET_NAME" --name "$SUBNET_NAME" &> /dev/null; then
        run_command "Creating subnet with PostgreSQL delegation" \
            az network vnet subnet create \
                --resource-group "$RG_NAME" \
                --vnet-name "$VNET_NAME" \
                --name "$SUBNET_NAME" \
                --address-prefixes "10.0.1.0/24" \
                --delegations "Microsoft.DBforPostgreSQL/flexibleServers"
    else
        log_warn "Subnet $SUBNET_NAME already exists."
    fi
    
    # Create private DNS zone
    local dns_zone_name="${PG_NAME}.private.postgres.database.azure.com"
    if ! az network private-dns zone show --resource-group "$RG_NAME" --name "$dns_zone_name" &> /dev/null; then
        run_command "Creating private DNS zone" \
            az network private-dns zone create \
                --resource-group "$RG_NAME" \
                --name "$dns_zone_name"
        
        run_command "Linking DNS zone to VNet" \
            az network private-dns link vnet create \
                --resource-group "$RG_NAME" \
                --zone-name "$dns_zone_name" \
                --name "${PG_NAME}-dns-link" \
                --virtual-network "$VNET_NAME" \
                --registration-enabled false
    else
        log_warn "Private DNS zone already exists."
    fi
}

create_postgresql_server() {
    log_info "Creating Azure PostgreSQL Flexible Server: $PG_NAME"
    
    if az postgres flexible-server show --resource-group "$RG_NAME" --name "$PG_NAME" &> /dev/null; then
        log_warn "PostgreSQL server $PG_NAME already exists. Skipping creation."
        return 0
    fi
    
    local create_cmd=(
        az postgres flexible-server create
        --resource-group "$RG_NAME"
        --name "$PG_NAME"
        --location "$LOCATION"
        --admin-user "$ADMIN_USER"
        --admin-password "$ADMIN_PW"
        --sku-name "$SKU"
        --storage-size "$STORAGE_GB"
        --version "$PG_VERSION"
        --backup-retention "$BACKUP_RETENTION"
        --high-availability "$HA_MODE"
        --tags $TAGS
    )
    
    # Add private networking options if enabled
    if [[ "$ENABLE_PRIVATE_ENDPOINT" == "true" ]]; then
        local subnet_id
        subnet_id=$(az network vnet subnet show \
            --resource-group "$RG_NAME" \
            --vnet-name "$VNET_NAME" \
            --name "$SUBNET_NAME" \
            --query id -o tsv)
        
        local dns_zone_id
        dns_zone_id=$(az network private-dns zone show \
            --resource-group "$RG_NAME" \
            --name "${PG_NAME}.private.postgres.database.azure.com" \
            --query id -o tsv)
        
        create_cmd+=(
            --subnet "$subnet_id"
            --private-dns-zone "$dns_zone_id"
        )
    else
        # Enable public access and allow Azure services
        create_cmd+=(--public-access "0.0.0.0")
    fi
    
    run_command "Creating PostgreSQL Flexible Server" "${create_cmd[@]}"
}

configure_server_parameters() {
    log_info "Configuring server parameters for replication support..."
    
    # Enable logical replication for DMS
    run_command "Setting wal_level to logical" \
        az postgres flexible-server parameter set \
            --resource-group "$RG_NAME" \
            --server-name "$PG_NAME" \
            --name "wal_level" \
            --value "logical"
    
    run_command "Setting max_replication_slots" \
        az postgres flexible-server parameter set \
            --resource-group "$RG_NAME" \
            --server-name "$PG_NAME" \
            --name "max_replication_slots" \
            --value "10"
    
    run_command "Setting max_wal_senders" \
        az postgres flexible-server parameter set \
            --resource-group "$RG_NAME" \
            --server-name "$PG_NAME" \
            --name "max_wal_senders" \
            --value "10"
    
    # Enable useful extensions
    run_command "Enabling shared_preload_libraries" \
        az postgres flexible-server parameter set \
            --resource-group "$RG_NAME" \
            --server-name "$PG_NAME" \
            --name "shared_preload_libraries" \
            --value "pg_stat_statements,pgaudit"
    
    # Enable logging
    run_command "Enabling log_checkpoints" \
        az postgres flexible-server parameter set \
            --resource-group "$RG_NAME" \
            --server-name "$PG_NAME" \
            --name "log_checkpoints" \
            --value "on"
    
    run_command "Enabling log_connections" \
        az postgres flexible-server parameter set \
            --resource-group "$RG_NAME" \
            --server-name "$PG_NAME" \
            --name "log_connections" \
            --value "on"
    
    run_command "Enabling log_disconnections" \
        az postgres flexible-server parameter set \
            --resource-group "$RG_NAME" \
            --server-name "$PG_NAME" \
            --name "log_disconnections" \
            --value "on"
}

create_database() {
    log_info "Creating database: $DATABASE_NAME"
    
    run_command "Creating database" \
        az postgres flexible-server db create \
            --resource-group "$RG_NAME" \
            --server-name "$PG_NAME" \
            --database-name "$DATABASE_NAME" \
            --charset "UTF8" \
            --collation "en_US.utf8"
}

configure_firewall_rules() {
    if [[ "$ENABLE_PRIVATE_ENDPOINT" == "true" ]]; then
        log_info "Private endpoint enabled. Skipping firewall rules."
        return 0
    fi
    
    log_info "Configuring firewall rules..."
    
    # Allow Azure services
    run_command "Allowing Azure services" \
        az postgres flexible-server firewall-rule create \
            --resource-group "$RG_NAME" \
            --name "$PG_NAME" \
            --rule-name "AllowAzureServices" \
            --start-ip-address "0.0.0.0" \
            --end-ip-address "0.0.0.0"
    
    # Get current public IP and allow it (for initial setup)
    local current_ip
    current_ip=$(curl -s https://api.ipify.org)
    if [[ -n "$current_ip" ]]; then
        run_command "Allowing current IP ($current_ip)" \
            az postgres flexible-server firewall-rule create \
                --resource-group "$RG_NAME" \
                --name "$PG_NAME" \
                --rule-name "AllowCurrentIP" \
                --start-ip-address "$current_ip" \
                --end-ip-address "$current_ip"
    fi
}

store_secrets_in_keyvault() {
    log_info "Storing secrets in Key Vault: $KEY_VAULT_NAME"
    
    # Check if Key Vault exists
    if ! az keyvault show --name "$KEY_VAULT_NAME" &> /dev/null; then
        log_warn "Key Vault $KEY_VAULT_NAME not found. Skipping secret storage."
        log_info "Create Key Vault manually or update KEY_VAULT_NAME variable."
        return 0
    fi
    
    # Get server FQDN
    local pg_fqdn
    pg_fqdn=$(az postgres flexible-server show \
        --resource-group "$RG_NAME" \
        --name "$PG_NAME" \
        --query "fullyQualifiedDomainName" -o tsv)
    
    # Store connection string
    local conn_string="Host=${pg_fqdn};Database=${DATABASE_NAME};Username=${ADMIN_USER};Password=${ADMIN_PW};SSLMode=Require"
    
    run_command "Storing connection string in Key Vault" \
        az keyvault secret set \
            --vault-name "$KEY_VAULT_NAME" \
            --name "pg-migration-connstring" \
            --value "$conn_string"
    
    run_command "Storing admin password in Key Vault" \
        az keyvault secret set \
            --vault-name "$KEY_VAULT_NAME" \
            --name "pg-migration-admin-password" \
            --value "$ADMIN_PW"
}

print_summary() {
    log_info "=============================================="
    log_info "Provisioning Summary"
    log_info "=============================================="
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] No resources were created."
        return 0
    fi
    
    # Get server details
    local server_info
    server_info=$(az postgres flexible-server show \
        --resource-group "$RG_NAME" \
        --name "$PG_NAME" \
        --query "{fqdn:fullyQualifiedDomainName,state:state,version:version,sku:sku.name}" \
        -o json 2>/dev/null || echo "{}")
    
    local pg_fqdn
    pg_fqdn=$(echo "$server_info" | jq -r '.fqdn // "N/A"')
    local pg_state
    pg_state=$(echo "$server_info" | jq -r '.state // "N/A"')
    local pg_version
    pg_version=$(echo "$server_info" | jq -r '.version // "N/A"')
    local pg_sku
    pg_sku=$(echo "$server_info" | jq -r '.sku // "N/A"')
    
    log_success "PostgreSQL Server provisioned successfully!"
    log_info ""
    log_info "Server Details:"
    log_info "  Name:     $PG_NAME"
    log_info "  FQDN:     $pg_fqdn"
    log_info "  State:    $pg_state"
    log_info "  Version:  $pg_version"
    log_info "  SKU:      $pg_sku"
    log_info "  Database: $DATABASE_NAME"
    log_info ""
    log_info "Connection String:"
    log_info "  psql \"host=$pg_fqdn port=5432 dbname=$DATABASE_NAME user=$ADMIN_USER sslmode=require\""
    log_info ""
    log_info "Next Steps:"
    log_info "  1. Run source discovery and pre-flight checks"
    log_info "  2. Choose migration option (pg_dump or DMS)"
    log_info "  3. Execute migration using migrate_pg_dump.sh or migrate_dms.sh"
    log_info "  4. Run validation_checks.sql on both source and target"
    log_info "  5. Execute cutover.sh when ready"
    log_info "=============================================="
}

# -----------------------------------------------------------------------------
# Main Execution
# -----------------------------------------------------------------------------
main() {
    # Create logs directory
    mkdir -p "$(dirname "$LOG_FILE")"
    
    log_info "Starting Azure PostgreSQL provisioning..."
    log_info "Log file: $LOG_FILE"
    
    parse_args "$@"
    load_config
    check_prerequisites
    
    create_resource_group
    create_vnet_and_subnet
    create_postgresql_server
    configure_server_parameters
    create_database
    configure_firewall_rules
    store_secrets_in_keyvault
    
    print_summary
    
    log_success "Provisioning completed successfully!"
}

main "$@"
