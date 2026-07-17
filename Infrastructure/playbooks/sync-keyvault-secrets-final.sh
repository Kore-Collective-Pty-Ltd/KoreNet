#!/bin/bash
set -euo pipefail

VAULT_NAME="${VAULT_NAME:-koreconfigsa}"
AKS_NAMESPACE="${AKS_NAMESPACE:-korenet-prod}"
REPO_CONFIG_DIR="/home/ubuntu/repos/KoreNet/Infrastructure/config"

echo "=========================================="
echo "KoreNet Secret Synchronization Playbook"
echo "=========================================="

# Fetch all secrets
echo "[INFO] Fetching all secrets from Azure Key Vault..."
SECRET_NAMES=$(az keyvault secret list --vault-name "$VAULT_NAME" --query "[].name" -o tsv)
TOTAL_SECRETS=$(echo "$SECRET_NAMES" | wc -l)
echo "[SUCCESS] Found $TOTAL_SECRETS secrets"
echo ""

# Create temporary YAML files instead of env files
TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

echo "[INFO] Generating Kubernetes secret manifests..."

# Create secrets using YAML to avoid env file parsing issues
cat > "$TMP_DIR/secrets-complete.yaml" << 'YAMLHEAD'
apiVersion: v1
kind: Secret
metadata:
  name: korenet-secrets-complete
type: Opaque
data:
YAMLHEAD

cat > "$TMP_DIR/secrets-config.yaml" << 'YAMLHEAD'
apiVersion: v1
kind: Secret
metadata:
  name: korenet-config
type: Opaque
data:
YAMLHEAD

# Fetch and encode secrets
while IFS= read -r secret_name; do
  if [ -z "$secret_name" ]; then
    continue
  fi
  
  value=$(az keyvault secret show --vault-name "$VAULT_NAME" --name "$secret_name" --query value -o tsv)
  k8s_key=$(echo "$secret_name" | tr '[:upper:]' '[:lower:]' | tr '_' '-')
  b64_value=$(echo -n "$value" | base64 -w 0)
  
  # Add to complete secrets
  echo "  $k8s_key: $b64_value" >> "$TMP_DIR/secrets-complete.yaml"
  
  # Add standard mappings to config
  case "$secret_name" in
    "RabbitMQ-ConnectionString")
      echo "  RabbitMQ__ConnectionString: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      ;;
    "Redis-ConnectionString")
      echo "  Redis__ConnectionString: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      ;;
    "FabricDb-ConnectionString")
      echo "  PostgreSQL__ConnectionString: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      ;;
    "JWT-SECRET-KEY")
      echo "  JWT__SecretKey: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      ;;
    "STRIPE-SECRET-KEY")
      echo "  Stripe__SecretKey: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      ;;
    "STRIPE-WEBHOOK-SECRET")
      echo "  Stripe__WebhookSecret: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      ;;
    "OVEX-JWT-TOKEN")
      echo "  Ovex__JwtToken: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      ;;
    "WISE-API-TOKEN")
      echo "  Wise__ApiToken: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      ;;
    "SERVICEBUS-CONNECTION-STRING"|"SERVICE-BUS-CONNECTION-STRING"|"ServiceBus-ConnectionString")
      echo "  SERVICEBUS_CONNECTION_STRING: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      echo "  SERVICE_BUS_CONNECTION_STRING: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      echo "  AZURE_SERVICEBUS_CONNECTION_STRING: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      echo "  AZURE_SERVICE_BUS_CONNECTION_STRING: $b64_value" >> "$TMP_DIR/secrets-config.yaml"
      ;;
  esac
done <<< "$SECRET_NAMES"

echo "[SUCCESS] Generated secret manifests"
echo ""

# Apply secrets to AKS
echo "[INFO] Creating Kubernetes secrets in namespace '$AKS_NAMESPACE'..."
kubectl create namespace "$AKS_NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - 2>/dev/null || true

kubectl apply -f "$TMP_DIR/secrets-complete.yaml" -n "$AKS_NAMESPACE"
echo "  ✓ korenet-secrets-complete ($TOTAL_SECRETS keys)"

kubectl apply -f "$TMP_DIR/secrets-config.yaml" -n "$AKS_NAMESPACE"
echo "  ✓ korenet-config (standard mappings)"

echo ""
echo "[SUCCESS] All secrets synced to AKS"
echo ""

# Create documentation
echo "[INFO] Creating repository documentation..."
mkdir -p "$REPO_CONFIG_DIR"

cat > "$REPO_CONFIG_DIR/README.md" << 'README'
# KoreNet Configuration & Secrets

This directory contains configuration documentation for KoreNet infrastructure.

## Secrets Management

All production secrets are stored in Azure Key Vault `koreconfigsa` and automatically synced to AKS.

### Available Secrets in AKS

**Namespace:** `korenet-prod`

- `korenet-secrets-complete` - All 41 secrets from Azure Key Vault
- `korenet-config` - Standard .NET configuration mappings

### Environment Variable Mappings

| Environment Variable | Azure Key Vault Secret |
|---------------------|------------------------|
| RabbitMQ__ConnectionString | RabbitMQ-ConnectionString |
| Redis__ConnectionString | Redis-ConnectionString |
| PostgreSQL__ConnectionString | FabricDb-ConnectionString |
| JWT__SecretKey | JWT-SECRET-KEY |
| Stripe__SecretKey | STRIPE-SECRET-KEY |
| Stripe__WebhookSecret | STRIPE-WEBHOOK-SECRET |
| Ovex__JwtToken | OVEX-JWT-TOKEN |
| Wise__ApiToken | WISE-API-TOKEN |
| SERVICEBUS_CONNECTION_STRING | SERVICEBUS-CONNECTION-STRING / SERVICE-BUS-CONNECTION-STRING |
| SERVICE_BUS_CONNECTION_STRING | SERVICEBUS-CONNECTION-STRING / SERVICE-BUS-CONNECTION-STRING |

### Usage in Deployments

Add environment variables from secrets in your Kubernetes deployments:

```yaml
apiVersion: apps/v1
kind: Deployment
spec:
  template:
    spec:
      containers:
      - name: app
        envFrom:
        - secretRef:
            name: korenet-config
        # OR use individual variables:
        env:
        - name: RabbitMQ__ConnectionString
          valueFrom:
            secretKeyRef:
              name: korenet-config
              key: RabbitMQ__ConnectionString
```

### Helm Values

Reference secrets in Helm values.yaml:

```yaml
env:
  - name: RabbitMQ__ConnectionString
    valueFrom:
      secretKeyRef:
        name: korenet-config
        key: RabbitMQ__ConnectionString
```

## Sync Secrets

Re-sync all secrets from Azure Key Vault:

```bash
./Infrastructure/playbooks/sync-keyvault-secrets-final.sh
```

## Verify Secrets

```bash
kubectl get secrets -n korenet-prod | grep korenet
kubectl describe secret korenet-config -n korenet-prod
```
README

echo "[SUCCESS] Created: $REPO_CONFIG_DIR/README.md"

cat > "$REPO_CONFIG_DIR/.gitignore" << 'GITIGNORE'
# Never commit actual secret values
*.env
*.secret
.env
.env.*
secrets.yaml
GITIGNORE

echo "[SUCCESS] Created: $REPO_CONFIG_DIR/.gitignore"

echo ""
echo "=========================================="
echo "✅ Synchronization Complete!"
echo "=========================================="
echo ""
echo "Summary:"
echo "  ✓ Synced $TOTAL_SECRETS secrets from Azure Key Vault 'koreconfigsa'"
echo "  ✓ Created korenet-secrets-complete in namespace 'korenet-prod'"
echo "  ✓ Created korenet-config with standard mappings"
echo "  ✓ Generated repository documentation"
echo ""
echo "Verification:"
echo "  kubectl get secret korenet-config -n korenet-prod -o yaml"
echo "  kubectl get secret korenet-secrets-complete -n korenet-prod"
echo ""
echo "=========================================="
