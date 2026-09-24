#!/bin/bash
set -euo pipefail

# Configuration
VAULT_NAME="${VAULT_NAME:-koreconfigsa}"
AKS_NAMESPACE="${AKS_NAMESPACE:-korenet-prod}"
REPO_CONFIG_DIR="/home/ubuntu/repos/KoreNet/Infrastructure/config"

echo "=========================================="
echo "KoreNet Secret Synchronization Playbook"
echo "=========================================="
echo "Vault: $VAULT_NAME"
echo "AKS Namespace: $AKS_NAMESPACE"
echo "=========================================="
echo ""

# Fetch all secrets
echo "[INFO] Fetching all secrets from Azure Key Vault..."
SECRET_NAMES=$(az keyvault secret list --vault-name "$VAULT_NAME" --query "[].name" -o tsv)
TOTAL_SECRETS=$(echo "$SECRET_NAMES" | wc -l)
echo "[SUCCESS] Found $TOTAL_SECRETS secrets in vault '$VAULT_NAME'"
echo ""

# Create temporary directory for secrets
TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

echo "[INFO] Fetching secret values and creating K8s manifests..."

while IFS= read -r secret_name; do
  if [ -z "$secret_name" ]; then
    continue
  fi
  
  value=$(az keyvault secret show --vault-name "$VAULT_NAME" --name "$secret_name" --query value -o tsv)
  k8s_key=$(echo "$secret_name" | tr '[:upper:]' '[:lower:]' | tr '_-' '--')
  
  # Write to category files
  case "$secret_name" in
    *Connection*|*Db*|*SQL*)
      echo "  $k8s_key=$value" >> "$TMP_DIR/db.env"
      ;;
    *JWT*|*Token*|*API-KEY*|*Bearer*|*Password*)
      echo "  $k8s_key=$value" >> "$TMP_DIR/auth.env"
      ;;
    *Stripe*|*Payment*|*Wise*)
      echo "  $k8s_key=$value" >> "$TMP_DIR/payment.env"
      ;;
    *)
      echo "  $k8s_key=$value" >> "$TMP_DIR/general.env"
      ;;
  esac
  
  # Also write to complete env file
  echo "$k8s_key=$value" >> "$TMP_DIR/complete.env"
  
  # Write standard mappings
  case "$secret_name" in
    "RabbitMQ-ConnectionString")
      echo "RabbitMQ__ConnectionString=$value" >> "$TMP_DIR/config.env"
      ;;
    "Redis-ConnectionString")
      echo "Redis__ConnectionString=$value" >> "$TMP_DIR/config.env"
      ;;
    "FabricDb-ConnectionString")
      echo "PostgreSQL__ConnectionString=$value" >> "$TMP_DIR/config.env"
      ;;
    "JWT-SECRET-KEY")
      echo "JWT__SecretKey=$value" >> "$TMP_DIR/config.env"
      ;;
    "STRIPE-SECRET-KEY")
      echo "Stripe__SecretKey=$value" >> "$TMP_DIR/config.env"
      ;;
    "STRIPE-WEBHOOK-SECRET")
      echo "Stripe__WebhookSecret=$value" >> "$TMP_DIR/config.env"
      ;;
    "OVEX-JWT-TOKEN")
      echo "Ovex__JwtToken=$value" >> "$TMP_DIR/config.env"
      ;;
    "SERVICEBUS-CONNECTION-STRING"|"SERVICE-BUS-CONNECTION-STRING"|"ServiceBus-ConnectionString")
      echo "SERVICEBUS_CONNECTION_STRING=$value" >> "$TMP_DIR/config.env"
      echo "SERVICE_BUS_CONNECTION_STRING=$value" >> "$TMP_DIR/config.env"
      echo "AZURE_SERVICEBUS_CONNECTION_STRING=$value" >> "$TMP_DIR/config.env"
      echo "AZURE_SERVICE_BUS_CONNECTION_STRING=$value" >> "$TMP_DIR/config.env"
      ;;
  esac
done <<< "$SECRET_NAMES"

echo "[SUCCESS] Created environment files"
echo ""

# Create Kubernetes secrets from env files
echo "[INFO] Creating Kubernetes secrets in namespace '$AKS_NAMESPACE'..."

kubectl create namespace "$AKS_NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - 2>/dev/null || true

for category in complete db auth payment general config; do
  if [ -f "$TMP_DIR/${category}.env" ]; then
    echo "  Creating korenet-secrets-${category}..."
    kubectl create secret generic "korenet-secrets-${category}" \
      --from-env-file="$TMP_DIR/${category}.env" \
      -n "$AKS_NAMESPACE" \
      --dry-run=client -o yaml | kubectl apply -f -
    echo "    ✓ korenet-secrets-${category} created"
  fi
done

# Also create korenet-config alias
if [ -f "$TMP_DIR/config.env" ]; then
  kubectl create secret generic "korenet-config" \
    --from-env-file="$TMP_DIR/config.env" \
    -n "$AKS_NAMESPACE" \
    --dry-run=client -o yaml | kubectl apply -f -
  echo "    ✓ korenet-config created"
fi

echo ""
echo "[SUCCESS] All secrets synced to AKS namespace '$AKS_NAMESPACE'"
echo ""

# Create repository documentation
echo "[INFO] Creating repository configuration documentation..."
mkdir -p "$REPO_CONFIG_DIR"

# Create inventory
cat > "$REPO_CONFIG_DIR/secrets-inventory.md" << 'DOCEOF'
# KoreNet Secrets Inventory

Generated: $(date -u +"%Y-%m-%d %H:%M:%S UTC")

## Azure Key Vault

**Vault Name:** koreconfigsa  
**Total Secrets:** 41

## AKS Kubernetes Secrets

The following secrets are created in the `korenet-prod` namespace:

- **korenet-secrets-complete** - All secrets from Key Vault
- **korenet-secrets-db** - Database connection strings
- **korenet-secrets-auth** - JWT tokens, API keys, bearer tokens
- **korenet-secrets-payment** - Stripe, Wise payment processor keys
- **korenet-secrets-general** - Other configuration secrets
- **korenet-config** - Standard .NET environment variable mappings

## Environment Variable Mappings

Standard .NET/C# configuration format used in `korenet-config`:

| Kubernetes Secret Key | Azure Key Vault Secret |
|----------------------|------------------------|
| RabbitMQ__ConnectionString | RabbitMQ-ConnectionString |
| Redis__ConnectionString | Redis-ConnectionString |
| PostgreSQL__ConnectionString | FabricDb-ConnectionString |
| JWT__SecretKey | JWT-SECRET-KEY |
| Stripe__SecretKey | STRIPE-SECRET-KEY |
| Stripe__WebhookSecret | STRIPE-WEBHOOK-SECRET |
| Ovex__JwtToken | OVEX-JWT-TOKEN |
| SERVICEBUS_CONNECTION_STRING | SERVICEBUS-CONNECTION-STRING / SERVICE-BUS-CONNECTION-STRING |
| SERVICE_BUS_CONNECTION_STRING | SERVICEBUS-CONNECTION-STRING / SERVICE-BUS-CONNECTION-STRING |

## Usage in Kubernetes Deployments

```yaml
env:
  - name: RabbitMQ__ConnectionString
    valueFrom:
      secretKeyRef:
        name: korenet-config
        key: RabbitMQ__ConnectionString
  - name: Redis__ConnectionString
    valueFrom:
      secretKeyRef:
        name: korenet-config
        key: Redis__ConnectionString
```

## Re-sync Secrets

To re-sync all secrets from Azure Key Vault to AKS:

```bash
./Infrastructure/playbooks/sync-keyvault-secrets-v2.sh
```

## Verification

Verify secrets are synced:

```bash
kubectl get secrets -n korenet-prod | grep korenet-secrets
kubectl get secret korenet-config -n korenet-prod -o yaml
```
DOCEOF

echo "[SUCCESS] Created: $REPO_CONFIG_DIR/secrets-inventory.md"

# Create verification script
cat > "$REPO_CONFIG_DIR/verify-secrets.sh" << 'VERIFYEOF'
#!/bin/bash
NAMESPACE="${1:-korenet-prod}"

echo "Verifying KoreNet secrets in namespace: $NAMESPACE"
echo ""

critical_secrets=(
  "korenet-secrets-complete"
  "korenet-secrets-db"
  "korenet-secrets-auth"
  "korenet-config"
)

all_exist=true
for secret in "${critical_secrets[@]}"; do
  if kubectl get secret "$secret" -n "$NAMESPACE" &>/dev/null; then
    count=$(kubectl get secret "$secret" -n "$NAMESPACE" -o json | jq -r '.data | length')
    echo "  ✓ $secret ($count keys)"
  else
    echo "  ✗ $secret MISSING"
    all_exist=false
  fi
done

echo ""
if [ "$all_exist" = true ]; then
  echo "✅ All critical secrets are synced"
else
  echo "❌ Some secrets are missing"
fi
VERIFYEOF

chmod +x "$REPO_CONFIG_DIR/verify-secrets.sh"
echo "[SUCCESS] Created: $REPO_CONFIG_DIR/verify-secrets.sh"

echo ""
echo "=========================================="
echo "✅ Secret Synchronization Complete!"
echo "=========================================="
echo ""
echo "Summary:"
echo "  ✓ Synced $TOTAL_SECRETS secrets from Azure Key Vault"
echo "  ✓ Created Kubernetes secrets in namespace '$AKS_NAMESPACE'"
echo "  ✓ Generated repository documentation"
echo ""
echo "Next Steps:"
echo "  1. Verify: $REPO_CONFIG_DIR/verify-secrets.sh"
echo "  2. Update deployments to reference korenet-config"
echo "  3. Rollout restart deployments to pick up new secrets"
echo ""
echo "=========================================="
