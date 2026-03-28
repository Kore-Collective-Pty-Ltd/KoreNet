# Azure PostgreSQL Kubernetes Configuration

This directory contains Kubernetes manifests for configuring Azure PostgreSQL Flexible Server connectivity for KoreNet Fabric.Data.

## Overview

These manifests configure:
- Connection strings and credentials for Azure PostgreSQL
- External Secrets integration with Azure Key Vault
- ConfigMaps for application settings
- Cluster-wide secret store configuration

## Files

| File | Description |
|------|-------------|
| `configmap.yaml` | Non-sensitive PostgreSQL configuration |
| `azure-postgresql-secret.yaml` | Secret template (for manual deployment) |
| `external-secret.yaml` | External Secrets Operator configuration |
| `cluster-secret-store.yaml` | Azure Key Vault integration |
| `kustomization.yaml` | Kustomize configuration |

## Prerequisites

1. **External Secrets Operator** installed in the cluster
2. **Azure Key Vault** (koreconfigsa) with the following secrets:
   - `azure-postgresql-admin-password`: PostgreSQL admin password
3. **Managed Identity** configured for AKS with access to Azure Key Vault

## Deployment

### Using Kustomize

```bash
# Preview the manifests
kubectl kustomize Infrastructure/kubernetes/postgresql/

# Apply to cluster
kubectl apply -k Infrastructure/kubernetes/postgresql/
```

### Manual Deployment

```bash
# Apply ConfigMap
kubectl apply -f Infrastructure/kubernetes/postgresql/configmap.yaml

# Apply ClusterSecretStore (requires cluster-admin)
kubectl apply -f Infrastructure/kubernetes/postgresql/cluster-secret-store.yaml

# Apply ExternalSecret
kubectl apply -f Infrastructure/kubernetes/postgresql/external-secret.yaml
```

### For Development/Testing (without External Secrets)

```bash
# Create secret manually with actual password
kubectl create secret generic azure-postgresql-credentials \
  --from-literal=connection-string="Host=psql-korenet-fabric.postgres.database.azure.com;Database=korenet_fabric;Username=korenet_admin;Password=YOUR_PASSWORD;SSL Mode=Require" \
  --from-literal=host="psql-korenet-fabric.postgres.database.azure.com" \
  --from-literal=port="5432" \
  --from-literal=database="korenet_fabric" \
  --from-literal=username="korenet_admin" \
  --from-literal=password="YOUR_PASSWORD" \
  --namespace=korenet
```

## Usage in Deployments

### Environment Variables from ConfigMap

```yaml
envFrom:
  - configMapRef:
      name: azure-postgresql-config
```

### Connection String from Secret

```yaml
env:
  - name: ConnectionStrings__FabricDb
    valueFrom:
      secretKeyRef:
        name: azure-postgresql-credentials
        key: connection-string
```

### Full Example

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fabric-data
  namespace: korenet
spec:
  template:
    spec:
      containers:
        - name: fabric-data
          image: korenetsacr.azurecr.io/fabric-data:77777.7.7
          envFrom:
            - configMapRef:
                name: azure-postgresql-config
          env:
            - name: ConnectionStrings__FabricDb
              valueFrom:
                secretKeyRef:
                  name: azure-postgresql-credentials
                  key: connection-string
```

## Verification

### Check Secret Creation

```bash
# Check if ExternalSecret synced successfully
kubectl get externalsecret azure-postgresql-external-secret -n korenet

# Check the created secret
kubectl get secret azure-postgresql-credentials -n korenet -o yaml
```

### Test Connectivity

```bash
# Run a test pod
kubectl run pg-test --rm -it --restart=Never \
  --image=postgres:16 \
  --env="PGPASSWORD=$(kubectl get secret azure-postgresql-credentials -n korenet -o jsonpath='{.data.password}' | base64 -d)" \
  -- psql -h psql-korenet-fabric.postgres.database.azure.com -U korenet_admin -d korenet_fabric -c "SELECT 1;"
```

## Troubleshooting

### ExternalSecret Not Syncing

1. Check ClusterSecretStore status:
   ```bash
   kubectl get clustersecretstore azure-keyvault -o yaml
   ```

2. Check ExternalSecret events:
   ```bash
   kubectl describe externalsecret azure-postgresql-external-secret -n korenet
   ```

3. Verify Managed Identity has access to Key Vault:
   ```bash
   az keyvault secret show --vault-name koreconfigsa --name azure-postgresql-admin-password
   ```

### Connection Failures

1. Verify network connectivity to Azure PostgreSQL
2. Check firewall rules on Azure PostgreSQL Flexible Server
3. Verify SSL certificate trust settings
4. Check connection string format

## Security Notes

- Never commit actual passwords to version control
- Use External Secrets Operator for production deployments
- Rotate passwords regularly via Azure Key Vault
- Enable Azure AD authentication for enhanced security
- Use private endpoints for network isolation
