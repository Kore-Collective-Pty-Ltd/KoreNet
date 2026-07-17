#!/bin/bash
#
#
#

set -euo pipefail

VAULT_NAME="${VAULT_NAME:-koreconfigsa}"
AKS_NAMESPACE="${AKS_NAMESPACE:-korenet-prod}"
AKS_CLUSTER="${AKS_CLUSTER:-akskoreneet}"
REPO_CONFIG_DIR="${REPO_CONFIG_DIR:-/home/ubuntu/repos/KoreNet/Infrastructure/config}"
DRY_RUN="${DRY_RUN:-false}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
log_warning() { echo -e "${YELLOW}[WARNING]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

while [[ $# -gt 0 ]]; do
  case $1 in
    --vault-name)
      VAULT_NAME="$2"
      shift 2
      ;;
    --namespace)
      AKS_NAMESPACE="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN="true"
      shift
      ;;
    *)
      log_error "Unknown option: $1"
      exit 1
      ;;
  esac
done

echo "=========================================="
echo "KoreNet Secret Synchronization Playbook"
echo "=========================================="
echo "Vault: $VAULT_NAME"
echo "AKS Namespace: $AKS_NAMESPACE"
echo "AKS Cluster: $AKS_CLUSTER"
echo "Dry Run: $DRY_RUN"
echo "=========================================="
echo ""

log_info "Step 1: Fetching all secrets from Azure Key Vault..."

SECRET_NAMES=$(az keyvault secret list --vault-name "$VAULT_NAME" --query "[].name" -o tsv)
TOTAL_SECRETS=$(echo "$SECRET_NAMES" | wc -l)

log_success "Found $TOTAL_SECRETS secrets in vault '$VAULT_NAME'"
echo ""

log_info "Step 2: Creating secret mapping..."

declare -A SECRET_VALUES
declare -A SECRET_CATEGORIES

while IFS= read -r secret_name; do
  if [ -z "$secret_name" ]; then
    continue
  fi
  
  log_info "  Fetching: $secret_name"
  SECRET_VALUES[$secret_name]=$(az keyvault secret show --vault-name "$VAULT_NAME" --name "$secret_name" --query value -o tsv)
  
  case "$secret_name" in
    *Connection*)
      SECRET_CATEGORIES[$secret_name]="database"
      ;;
    *JWT*|*Token*|*API-KEY*)
      SECRET_CATEGORIES[$secret_name]="auth"
      ;;
    *Stripe*|*Payment*)
      SECRET_CATEGORIES[$secret_name]="payment"
      ;;
    *Blockchain*|*Web3*|*RPC*)
      SECRET_CATEGORIES[$secret_name]="blockchain"
      ;;
    *)
      SECRET_CATEGORIES[$secret_name]="general"
      ;;
  esac
done <<< "$SECRET_NAMES"

log_success "Fetched all $TOTAL_SECRETS secrets from Key Vault"
echo ""

log_info "Step 3: Syncing secrets to AKS namespace '$AKS_NAMESPACE'..."

if [ "$DRY_RUN" != "true" ]; then
  kubectl create namespace "$AKS_NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - 2>/dev/null || true
fi

log_info "  Creating korenet-secrets-complete secret..."

SECRET_ARGS=""
for secret_name in "${!SECRET_VALUES[@]}"; do
  k8s_key=$(echo "$secret_name" | tr '[:upper:]' '[:lower:]' | tr '_-' '--')
  SECRET_ARGS="$SECRET_ARGS --from-literal=${k8s_key}=${SECRET_VALUES[$secret_name]}"
done

if [ "$DRY_RUN" = "true" ]; then
  log_info "  [DRY RUN] Would create secret: korenet-secrets-complete with $TOTAL_SECRETS keys"
else
  kubectl create secret generic korenet-secrets-complete \
    $SECRET_ARGS \
    -n "$AKS_NAMESPACE" \
    --dry-run=client -o yaml | kubectl apply -f -
  log_success "  Created/updated korenet-secrets-complete"
fi

for category in database auth payment blockchain general; do
  log_info "  Creating korenet-secrets-${category} secret..."
  
  category_args=""
  count=0
  for secret_name in "${!SECRET_CATEGORIES[@]}"; do
    if [ "${SECRET_CATEGORIES[$secret_name]}" = "$category" ]; then
      k8s_key=$(echo "$secret_name" | tr '[:upper:]' '[:lower:]' | tr '_-' '--')
      category_args="$category_args --from-literal=${k8s_key}=${SECRET_VALUES[$secret_name]}"
      ((count++))
    fi
  done
  
  if [ $count -gt 0 ]; then
    if [ "$DRY_RUN" = "true" ]; then
      log_info "    [DRY RUN] Would create secret with $count keys"
    else
      kubectl create secret generic "korenet-secrets-${category}" \
        $category_args \
        -n "$AKS_NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -
      log_success "    Created/updated korenet-secrets-${category} with $count keys"
    fi
  fi
done

log_info "  Creating korenet-config secret with standard environment variable names..."

declare -A ENV_MAPPINGS=(
  ["RabbitMQ__ConnectionString"]="RabbitMQ-ConnectionString"
  ["Redis__ConnectionString"]="Redis-ConnectionString"
  ["PostgreSQL__ConnectionString"]="FabricDb-ConnectionString"
  ["SERVICEBUS_CONNECTION_STRING"]="SERVICEBUS-CONNECTION-STRING"
  ["SERVICE_BUS_CONNECTION_STRING"]="SERVICEBUS-CONNECTION-STRING"
  ["AZURE_SERVICEBUS_CONNECTION_STRING"]="SERVICEBUS-CONNECTION-STRING"
  ["AZURE_SERVICE_BUS_CONNECTION_STRING"]="SERVICEBUS-CONNECTION-STRING"
  ["JWT__SecretKey"]="JWT-SECRET-KEY"
  ["JWT__Issuer"]="JWT-ISSUER"
  ["JWT__Audience"]="JWT-AUDIENCE"
  ["Stripe__SecretKey"]="STRIPE-SECRET-KEY"
  ["Stripe__PublishableKey"]="STRIPE-PUBLISHABLE-KEY"
  ["Stripe__WebhookSecret"]="STRIPE-WEBHOOK-SECRET"
  ["Azure__StorageConnectionString"]="AZURE-STORAGE-CONNECTION-STRING"
  ["KoreVault__TransferToken"]="KORENET-VAULT-TRANSFER-TOKEN"
  ["Blockchain__RpcUrl"]="BLOCKCHAIN-RPC-URL"
  ["Ovex__JwtToken"]="OVEX-JWT-TOKEN"
)

config_args=""
for env_var in "${!ENV_MAPPINGS[@]}"; do
  secret_name="${ENV_MAPPINGS[$env_var]}"
  if [ -n "${SECRET_VALUES[$secret_name]:-}" ]; then
    config_args="$config_args --from-literal=${env_var}=${SECRET_VALUES[$secret_name]}"
  fi
done

if [ "$DRY_RUN" = "true" ]; then
  log_info "  [DRY RUN] Would create korenet-config with application-specific mappings"
else
  kubectl create secret generic korenet-config \
    $config_args \
    -n "$AKS_NAMESPACE" \
    --dry-run=client -o yaml | kubectl apply -f -
  log_success "  Created/updated korenet-config"
fi

log_success "All secrets synced to AKS namespace '$AKS_NAMESPACE'"
echo ""

log_info "Step 4: Creating repository configuration documentation..."

mkdir -p "$REPO_CONFIG_DIR"

INVENTORY_FILE="$REPO_CONFIG_DIR/secrets-inventory.yaml"

cat > "$INVENTORY_FILE" << INVENTORY_EOF
#

vault:
  name: $VAULT_NAME
  total_secrets: $TOTAL_SECRETS
  last_sync: $(date -u +"%Y-%m-%d %H:%M:%S UTC")

aks:
  cluster: $AKS_CLUSTER
  namespace: $AKS_NAMESPACE
  secrets:
    - korenet-secrets-complete
    - korenet-secrets-database
    - korenet-secrets-auth
    - korenet-secrets-payment
    - korenet-secrets-blockchain
    - korenet-secrets-general
    - korenet-config

categories:
INVENTORY_EOF

for category in database auth payment blockchain general; do
  echo "  ${category}:" >> "$INVENTORY_FILE"
  for secret_name in "${!SECRET_CATEGORIES[@]}"; do
    if [ "${SECRET_CATEGORIES[$secret_name]}" = "$category" ]; then
      echo "    - $secret_name" >> "$INVENTORY_FILE"
    fi
  done
done

cat >> "$INVENTORY_FILE" << MAPPINGS_EOF

environment_mappings:
  RabbitMQ__ConnectionString: RabbitMQ-ConnectionString
  Redis__ConnectionString: Redis-ConnectionString
  PostgreSQL__ConnectionString: FabricDb-ConnectionString
  SERVICEBUS_CONNECTION_STRING: SERVICEBUS-CONNECTION-STRING
  SERVICE_BUS_CONNECTION_STRING: SERVICEBUS-CONNECTION-STRING
  AZURE_SERVICEBUS_CONNECTION_STRING: SERVICEBUS-CONNECTION-STRING
  AZURE_SERVICE_BUS_CONNECTION_STRING: SERVICEBUS-CONNECTION-STRING
  JWT__SecretKey: JWT-SECRET-KEY
  JWT__Issuer: JWT-ISSUER
  JWT__Audience: JWT-AUDIENCE
  Stripe__SecretKey: STRIPE-SECRET-KEY
  Stripe__PublishableKey: STRIPE-PUBLISHABLE-KEY
  Stripe__WebhookSecret: STRIPE-WEBHOOK-SECRET
  Azure__StorageConnectionString: AZURE-STORAGE-CONNECTION-STRING
  KoreVault__TransferToken: KORENET-VAULT-TRANSFER-TOKEN
  Blockchain__RpcUrl: BLOCKCHAIN-RPC-URL
  Ovex__JwtToken: OVEX-JWT-TOKEN

usage:
  kubernetes_deployment: |
    env:
      - name: RabbitMQ__ConnectionString
        valueFrom:
          secretKeyRef:
            name: korenet-config
            key: RabbitMQ__ConnectionString
  
  helm_values: |
    env:
      RabbitMQ__ConnectionString:
        secretKeyRef:
          name: korenet-config
          key: RabbitMQ__ConnectionString

sync_command: |
  ./Infrastructure/playbooks/sync-keyvault-secrets.sh
MAPPINGS_EOF

log_success "Created secrets inventory: $INVENTORY_FILE"

ENV_TEMPLATE_FILE="$REPO_CONFIG_DIR/env-template.txt"

cat > "$ENV_TEMPLATE_FILE" << TEMPLATE_EOF
#

TEMPLATE_EOF

for secret_name in "${!SECRET_CATEGORIES[@]}"; do
  category="${SECRET_CATEGORIES[$secret_name]}"
  env_name=$(echo "$secret_name" | tr '[:lower:]' '[:upper:]' | tr '-' '_')
  echo "${env_name}=<from-azure-keyvault-${VAULT_NAME}>" >> "$ENV_TEMPLATE_FILE"
done

log_success "Created environment template: $ENV_TEMPLATE_FILE"

VERIFY_SCRIPT="$REPO_CONFIG_DIR/verify-secrets.sh"

cat > "$VERIFY_SCRIPT" << 'VERIFY_EOF'
#!/bin/bash

VAULT_NAME="${1:-koreconfigsa}"
NAMESPACE="${2:-korenet-prod}"

echo "Verifying secrets sync..."
echo "Vault: $VAULT_NAME"
echo "Namespace: $NAMESPACE"
echo ""

vault_count=$(az keyvault secret list --vault-name "$VAULT_NAME" --query "length(@)" -o tsv)
echo "Key Vault secrets: $vault_count"

aks_secrets=$(kubectl get secret -n "$NAMESPACE" -o name | grep korenet-secrets | wc -l)
echo "AKS korenet-secrets: $aks_secrets"

echo ""
echo "Checking critical secrets..."

critical_secrets=(
  "korenet-secrets-complete"
  "korenet-secrets-database"
  "korenet-secrets-auth"
  "korenet-config"
)

all_exist=true
for secret in "${critical_secrets[@]}"; do
  if kubectl get secret "$secret" -n "$NAMESPACE" &>/dev/null; then
    echo "  ✓ $secret exists"
  else
    echo "  ✗ $secret MISSING"
    all_exist=false
  fi
done

echo ""
if [ "$all_exist" = true ]; then
  echo "✅ All critical secrets are synced"
  exit 0
else
  echo "❌ Some secrets are missing - run sync-keyvault-secrets.sh"
  exit 1
fi
VERIFY_EOF

chmod +x "$VERIFY_SCRIPT"
log_success "Created verification script: $VERIFY_SCRIPT"

echo ""
log_success "Repository configuration documentation created in: $REPO_CONFIG_DIR"
echo ""

echo "=========================================="
echo "✅ Secret Synchronization Complete!"
echo "=========================================="
echo ""
echo "Summary:"
echo "  ✓ Fetched $TOTAL_SECRETS secrets from Azure Key Vault '$VAULT_NAME'"
echo "  ✓ Created/updated Kubernetes secrets in namespace '$AKS_NAMESPACE'"
echo "  ✓ Generated repository configuration documentation"
echo ""
echo "AKS Secrets Created:"
echo "  - korenet-secrets-complete (all $TOTAL_SECRETS secrets)"
echo "  - korenet-secrets-database (database connection strings)"
echo "  - korenet-secrets-auth (JWT tokens, API keys)"
echo "  - korenet-secrets-payment (Stripe, payment processor keys)"
echo "  - korenet-secrets-blockchain (RPC URLs, blockchain configs)"
echo "  - korenet-secrets-general (other secrets)"
echo "  - korenet-config (standard environment variable mappings)"
echo ""
echo "Repository Files Created:"
echo "  - $INVENTORY_FILE"
echo "  - $ENV_TEMPLATE_FILE"
echo "  - $VERIFY_SCRIPT"
echo ""
echo "Next Steps:"
echo "  1. Verify secrets: $VERIFY_SCRIPT"
echo "  2. Update deployments to use secrets from korenet-config"
echo "  3. Test applications with new secret configuration"
echo ""
echo "To re-sync secrets in the future, run:"
echo "  ./Infrastructure/playbooks/sync-keyvault-secrets.sh"
echo ""
echo "=========================================="
