#!/usr/bin/env bash
# keyvault-rotation-azcli.sh
# Rotates critical secrets in Azure Key Vault for KoreNet pre-handover.
# Run from a secure admin shell with 'az login' already performed.
#
# Usage:
#   ./keyvault-rotation-azcli.sh [--dry-run] [--category <category>]
#
# Categories: all, auth, database, messaging, swift, monitoring, external
#
# IMPORTANT: This script generates new random values for secrets.
# Ensure all dependent services are updated after rotation.

set -euo pipefail

# === CONFIG ===
KV_NAME="${KV_NAME:-koreconfigsa}"
RG_NAME="${RG_NAME:-korenetprod}"
LOCATION="${LOCATION:-southafricanorth}"
AZ_SUBSCRIPTION="${AZ_SUBSCRIPTION:-5ebb02ce-71f3-409b-91d3-e33bd7352b03}"

# Parse arguments
DRY_RUN=false
CATEGORY="all"
while [[ $# -gt 0 ]]; do
  case $1 in
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --category)
      CATEGORY="$2"
      shift 2
      ;;
    *)
      echo "Unknown option: $1"
      exit 1
      ;;
  esac
done

echo "=============================================="
echo "KoreNet Key Vault Secret Rotation Script"
echo "=============================================="
echo "Key Vault: $KV_NAME"
echo "Resource Group: $RG_NAME"
echo "Location: $LOCATION"
echo "Subscription: $AZ_SUBSCRIPTION"
echo "Category: $CATEGORY"
echo "Dry Run: $DRY_RUN"
echo "=============================================="

# Verify Azure CLI is logged in
if ! az account show >/dev/null 2>&1; then
  echo "ERROR: Azure CLI not logged in. Run: az login" >&2
  exit 1
fi

# Set subscription
az account set -s "${AZ_SUBSCRIPTION}"

# Generate secure random values
generate_secret() {
  openssl rand -base64 48 | tr -d '\n'
}

generate_api_key() {
  openssl rand -hex 32
}

generate_jwt_secret() {
  openssl rand -base64 64 | tr -d '\n'
}

# Rotate a secret by creating a new version
rotate_secret() {
  local secret_name="$1"
  local new_value="$2"
  local description="${3:-Rotated by keyvault-rotation-azcli.sh}"

  echo "Rotating secret: ${secret_name}"
  
  if [[ "$DRY_RUN" == "true" ]]; then
    echo "  [DRY-RUN] Would set secret: ${secret_name}"
    return 0
  fi

  if az keyvault secret set \
    --vault-name "$KV_NAME" \
    --name "$secret_name" \
    --value "$new_value" \
    --description "$description" \
    >/dev/null 2>&1; then
    echo "  SUCCESS: ${secret_name} rotated"
  else
    echo "  ERROR: Failed to rotate ${secret_name}" >&2
    return 1
  fi
}

# Track rotation results
ROTATED=()
FAILED=()

safe_rotate() {
  local secret_name="$1"
  local new_value="$2"
  local description="${3:-}"
  
  if rotate_secret "$secret_name" "$new_value" "$description"; then
    ROTATED+=("$secret_name")
  else
    FAILED+=("$secret_name")
  fi
}

# === AUTHENTICATION SECRETS ===
rotate_auth_secrets() {
  echo ""
  echo "=== Rotating Authentication Secrets ==="
  
  # JWT Secrets
  JWT_SECRET=$(generate_jwt_secret)
  safe_rotate "JWT-API-KEY" "$JWT_SECRET" "JWT API Key for KoreNet authentication"
  safe_rotate "JWT-SECRET-KEY" "$JWT_SECRET" "JWT Secret Key for KoreNet authentication"
  safe_rotate "jwt-secret" "$JWT_SECRET" "JWT secret for KoreNet authentication"
  
  # LICK HMAC Keys
  LICK_KEY=$(generate_secret)
  safe_rotate "KORE-LICK-HMAC-KEY" "$LICK_KEY" "LICK HMAC signing key"
  safe_rotate "LICK-HMAC-KEY" "$LICK_KEY" "LICK HMAC signing key (alternate)"
  
  # Sentinel Bearer Token
  SENTINEL_BEARER=$(generate_secret)
  safe_rotate "SENTINEL-BEARER" "$SENTINEL_BEARER" "Sentinel service bearer token"
  
  # Azure Service Principal (generate new client secret)
  SP_SECRET=$(generate_api_key)
  safe_rotate "azure-sp-credentials" "$SP_SECRET" "Azure Service Principal client secret"
}

# === DATABASE SECRETS ===
rotate_database_secrets() {
  echo ""
  echo "=== Rotating Database Secrets ==="
  
  # Note: Connection strings contain passwords that should be rotated
  # These require coordination with the actual database password rotation
  
  echo "  INFO: Database connection strings require coordinated rotation with actual databases"
  echo "  INFO: Secrets to update after database password rotation:"
  echo "    - FabricDb-ConnectionString"
  echo "    - NOSTRO-RECON-DB-PASSWORD"
  echo "    - NOSTRO-RECON-DB-URI"
  
  # Generate new database passwords (to be applied to databases first)
  DB_PASSWORD=$(generate_api_key)
  safe_rotate "postgresql-password" "$DB_PASSWORD" "PostgreSQL database password"
}

# === MESSAGING SECRETS ===
rotate_messaging_secrets() {
  echo ""
  echo "=== Rotating Messaging Secrets ==="
  
  # RabbitMQ
  RABBITMQ_PASS=$(generate_api_key)
  safe_rotate "rabbitmq-password" "$RABBITMQ_PASS" "RabbitMQ password"
  
  # Redis
  REDIS_PASS=$(generate_api_key)
  safe_rotate "redis-password" "$REDIS_PASS" "Redis password"
  
  # Kafka
  KAFKA_PASS=$(generate_api_key)
  safe_rotate "KAFKA-SASL-PASSWORD" "$KAFKA_PASS" "Kafka SASL password"
}

# === SWIFT/BANKING SECRETS ===
rotate_swift_secrets() {
  echo ""
  echo "=== Rotating SWIFT/Banking Secrets ==="
  
  # SWIFT API Keys
  safe_rotate "SWIFT-ABSA-API-KEY" "$(generate_api_key)" "SWIFT ABSA API key"
  safe_rotate "SWIFT-STANDARD-BANK-API-KEY" "$(generate_api_key)" "SWIFT Standard Bank API key"
  safe_rotate "SWIFT-DBS-SINGAPORE-API-KEY" "$(generate_api_key)" "SWIFT DBS Singapore API key"
  
  # Nostro Operations
  safe_rotate "NOSTRO-API-TOKEN" "$(generate_secret)" "Nostro API token"
  
  # AML Compliance
  safe_rotate "AML-COMPLIANCE-TOKEN" "$(generate_secret)" "AML compliance service token"
}

# === MONITORING SECRETS ===
rotate_monitoring_secrets() {
  echo ""
  echo "=== Rotating Monitoring Secrets ==="
  
  # ELK Stack
  safe_rotate "ELK-PASSWORD" "$(generate_api_key)" "ELK Stack password"
  
  # SMTP
  safe_rotate "SMTP-PASSWORD" "$(generate_api_key)" "SMTP password"
  
  # Teams Webhooks (these are URLs, not passwords - skip rotation)
  echo "  INFO: Teams webhook URLs should be regenerated in Teams admin console"
  echo "    - TEAMS-WEBHOOK-NOSTRO"
  
  # PagerDuty
  safe_rotate "PAGERDUTY-NOSTRO-KEY" "$(generate_api_key)" "PagerDuty integration key"
}

# === EXTERNAL INTEGRATION SECRETS ===
rotate_external_secrets() {
  echo ""
  echo "=== Rotating External Integration Secrets ==="
  
  # OVEX
  safe_rotate "OVEX-JWT-TOKEN" "$(generate_secret)" "OVEX JWT token"
  
  # ACR Password
  safe_rotate "korenetsacr-password" "$(generate_api_key)" "Azure Container Registry password"
  
  # SARB Integration
  safe_rotate "SARB-JWT-SECRET" "$(generate_jwt_secret)" "SARB JWT secret"
  safe_rotate "SARB-API-KEY" "$(generate_api_key)" "SARB API key"
  safe_rotate "SARB-COMPLIANCE-KEY" "$(generate_api_key)" "SARB compliance key"
}

# === MAIN EXECUTION ===
echo ""
echo "Starting secret rotation..."
echo "Timestamp: $(date -u +"%Y-%m-%dT%H:%M:%SZ")"

case "$CATEGORY" in
  all)
    rotate_auth_secrets
    rotate_database_secrets
    rotate_messaging_secrets
    rotate_swift_secrets
    rotate_monitoring_secrets
    rotate_external_secrets
    ;;
  auth)
    rotate_auth_secrets
    ;;
  database)
    rotate_database_secrets
    ;;
  messaging)
    rotate_messaging_secrets
    ;;
  swift)
    rotate_swift_secrets
    ;;
  monitoring)
    rotate_monitoring_secrets
    ;;
  external)
    rotate_external_secrets
    ;;
  *)
    echo "ERROR: Unknown category: $CATEGORY" >&2
    exit 1
    ;;
esac

# === SUMMARY ===
echo ""
echo "=============================================="
echo "Rotation Summary"
echo "=============================================="
echo "Rotated: ${#ROTATED[@]} secrets"
echo "Failed: ${#FAILED[@]} secrets"

if [[ ${#ROTATED[@]} -gt 0 ]]; then
  echo ""
  echo "Successfully rotated:"
  for secret in "${ROTATED[@]}"; do
    echo "  - $secret"
  done
fi

if [[ ${#FAILED[@]} -gt 0 ]]; then
  echo ""
  echo "Failed to rotate:"
  for secret in "${FAILED[@]}"; do
    echo "  - $secret"
  done
  echo ""
  echo "ERROR: Some secrets failed to rotate" >&2
  exit 1
fi

echo ""
echo "=============================================="
echo "POST-ROTATION STEPS"
echo "=============================================="
echo "1. Update Kubernetes secrets in AKS cluster:"
echo "   kubectl -n korenet delete secret korenet-secrets"
echo "   kubectl -n korenet create secret generic korenet-secrets \\"
echo "     --from-literal=JWT__SecretKey=\$(az keyvault secret show --vault-name $KV_NAME --name jwt-secret --query value -o tsv)"
echo ""
echo "2. Restart affected services:"
echo "   kubectl -n korenet rollout restart deployment"
echo ""
echo "3. Update GitHub Actions secrets if needed"
echo ""
echo "4. Verify service connectivity after rotation"
echo ""
echo "Rotation complete at $(date -u +"%Y-%m-%dT%H:%M:%SZ")"
