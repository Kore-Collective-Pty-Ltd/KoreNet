# KoreNet Infrastructure Playbooks

This directory contains automated playbooks for managing KoreNet infrastructure operations.

## Secret Synchronization Playbook

### Overview

The secret synchronization playbook automatically syncs all secrets from Azure Key Vault to AKS Kubernetes clusters and creates repository documentation.

### Usage

```bash
# Sync all secrets from Azure Key Vault to AKS
./Infrastructure/playbooks/sync-keyvault-secrets-final.sh

# Or specify custom vault/namespace
VAULT_NAME=mykeyvault AKS_NAMESPACE=mynamespace ./sync-keyvault-secrets-final.sh
```

### What It Does

1. **Fetches All Secrets** from Azure Key Vault `koreconfigsa` (41 secrets total)
2. **Creates Kubernetes Secrets** in `korenet-prod` namespace:
   - `korenet-secrets-complete` - All 41 secrets from Key Vault
   - `korenet-config` - Standard .NET configuration mappings
3. **Generates Documentation** in `/Infrastructure/config/`
   - README.md with usage instructions
   - .gitignore to prevent secret leaks

### Secrets Created

#### korenet-secrets-complete
Contains all 41 secrets from Azure Key Vault in their original format.

#### korenet-config
Contains standard .NET environment variable mappings:

- `RabbitMQ__ConnectionString` → RabbitMQ-ConnectionString
- `Redis__ConnectionString` → Redis-ConnectionString
- `PostgreSQL__ConnectionString` → FabricDb-ConnectionString
- `JWT__SecretKey` → JWT-SECRET-KEY
- `Stripe__SecretKey` → STRIPE-SECRET-KEY
- `Stripe__WebhookSecret` → STRIPE-WEBHOOK-SECRET
- `Ovex__JwtToken` → OVEX-JWT-TOKEN
- `Wise__ApiToken` → WISE-API-TOKEN

### Using Secrets in Deployments

#### Option 1: Environment Variables from Secret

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
```

#### Option 2: Individual Environment Variables

```yaml
apiVersion: apps/v1
kind: Deployment
spec:
  template:
    spec:
      containers:
      - name: app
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

#### Option 3: Helm Values

```yaml
# values.yaml
env:
  - name: RabbitMQ__ConnectionString
    valueFrom:
      secretKeyRef:
        name: korenet-config
        key: RabbitMQ__ConnectionString
```

### Verification

Check that secrets were created successfully:

```bash
# List secrets
kubectl get secrets -n korenet-prod | grep korenet

# Check korenet-config keys
kubectl get secret korenet-config -n korenet-prod -o jsonpath='{.data}' | jq 'keys'

# Check korenet-secrets-complete keys
kubectl get secret korenet-secrets-complete -n korenet-prod -o jsonpath='{.data}' | jq 'keys'

# Decode a specific secret value
kubectl get secret korenet-config -n korenet-prod -o jsonpath='{.data.RabbitMQ__ConnectionString}' | base64 -d
```

### Updating Deployments

After syncing secrets, update your deployments to use them:

```bash
# Update all deployments in korenet-prod to use new secrets
kubectl set env deployment --all -n korenet-prod \
  --from=secret/korenet-config \
  --overwrite

# Or restart deployments to pick up new secret values
kubectl rollout restart deployment -n korenet-prod --all
```

### Re-syncing Secrets

Run the playbook anytime to re-sync secrets from Azure Key Vault:

```bash
./Infrastructure/playbooks/sync-keyvault-secrets-final.sh
```

This will update existing secrets or create new ones if they don't exist.

### Security Notes

- All secret values are base64-encoded in Kubernetes secrets
- Actual secret values are never committed to the repository
- Only secret names and mappings are documented
- `.gitignore` prevents accidental secret commits

### Requirements

- Azure CLI (`az`) authenticated with access to Key Vault
- `kubectl` configured with access to AKS cluster
- `jq` for JSON processing
- Appropriate permissions to:
  - Read secrets from Azure Key Vault `koreconfigsa`
  - Create secrets in AKS namespace `korenet-prod`

### Troubleshooting

**Issue:** Cannot access Azure Key Vault
```bash
# Re-authenticate with Azure
az login
az account set --subscription <subscription-id>
```

**Issue:** Cannot access AKS cluster
```bash
# Get AKS credentials
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
```

**Issue:** Secrets not updating
```bash
# Delete existing secrets and re-run playbook
kubectl delete secret korenet-config korenet-secrets-complete -n korenet-prod
./Infrastructure/playbooks/sync-keyvault-secrets-final.sh
```

## Additional Playbooks

More infrastructure playbooks will be added here as needed for:
- Database migrations
- Certificate rotation
- Backup and restore
- Monitoring setup
- Disaster recovery

## Contributing

When adding new playbooks:
1. Follow the same structure and documentation style
2. Include comprehensive error handling
3. Add verification steps
4. Document all requirements and usage
5. Update this README with new playbook information
