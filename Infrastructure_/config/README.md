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
