# Azure SQL Kubernetes Configuration

This directory contains Kubernetes manifests for configuring Azure SQL connectivity for the consolidated KoreNetProd database for KoreNet Fabric.Data.

## Overview

These manifests configure:
- Connection strings and credentials for Azure SQL
- External Secrets integration with Azure Key Vault
- ConfigMaps for application settings
- Cluster-wide secret store configuration

## Files

| File | Description |
|------|-------------|
| `configmap.yaml` | Non-sensitive SQL Server configuration |
| `azure-sql-secret.yaml` | Secret template (for manual deployment) |
| `external-secret.yaml` | External Secrets Operator configuration |
| `cluster-secret-store.yaml` | Azure Key Vault integration |
| `kustomization.yaml` | Kustomize configuration |

## Prerequisites

1. **External Secrets Operator** installed in the cluster
2. **Azure Key Vault** (koreconfigsa) with the following secrets:
   - `azure-sql-admin-password`: SQL Server admin password
3. **Managed Identity** configured for AKS with access to Azure Key Vault

## Deployment

### Using Kustomize

```bash
# Preview the manifests
kubectl kustomize Infrastructure/kubernetes/azuresql/

# Apply to cluster
kubectl apply -k Infrastructure/kubernetes/azuresql/
```

### Manual Deployment

```bash
# Apply ConfigMap
kubectl apply -f Infrastructure/kubernetes/azuresql/configmap.yaml

# Apply ClusterSecretStore (requires cluster-admin)
kubectl apply -f Infrastructure/kubernetes/azuresql/cluster-secret-store.yaml

# Apply ExternalSecret
kubectl apply -f Infrastructure/kubernetes/azuresql/external-secret.yaml
```

### For Development/Testing (without External Secrets)

```bash
# Create secret manually with actual password
kubectl create secret generic azure-sql-credentials \
  --from-literal=connection-string="Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;User Id=korenet_admin;Password=YOUR_PASSWORD;Encrypt=True;TrustServerCertificate=False" \
  --from-literal=host="korenet-sql-san-prod.database.windows.net" \
  --from-literal=port="1433" \
  --from-literal=database="KoreNetProd" \
  --from-literal=username="korenet_admin" \
  --from-literal=password="YOUR_PASSWORD" \
  --namespace=korenet
```

## Usage in Deployments

### Environment Variables from ConfigMap

```yaml
envFrom:
  - configMapRef:
      name: azure-sql-config
```

### Connection String from Secret

```yaml
env:
  - name: ConnectionStrings__FabricDb
    valueFrom:
      secretKeyRef:
        name: azure-sql-credentials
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
          image: korenetsacr.azurecr.io/fabric-data:7.7.7
          envFrom:
            - configMapRef:
                name: azure-sql-config
          env:
            - name: ConnectionStrings__FabricDb
              valueFrom:
                secretKeyRef:
                  name: azure-sql-credentials
                  key: connection-string
```

## Verification

### Check Secret Creation

```bash
# Check if ExternalSecret synced successfully
kubectl get externalsecret azure-sql-external-secret -n korenet

# Check the created secret
kubectl get secret azure-sql-credentials -n korenet -o yaml
```

### Test Connectivity

```bash
# Run a test pod
kubectl run sql-test --rm -it --restart=Never \
  --image=mcr.microsoft.com/mssql-tools \
  --env="SQL_PASSWORD=$(kubectl get secret azure-sql-credentials -n korenet -o jsonpath='{.data.password}' | base64 -d)" \
  -- /opt/mssql-tools18/bin/sqlcmd -S korenet-sql-san-prod.database.windows.net,1433 -U korenet_admin -P "$SQL_PASSWORD" -d KoreNetProd -C -Q "SELECT 1;"
```

## Troubleshooting

### ExternalSecret Not Syncing

1. Check ClusterSecretStore status:
   ```bash
   kubectl get clustersecretstore azure-keyvault -o yaml
   ```

2. Check ExternalSecret events:
   ```bash
   kubectl describe externalsecret azure-sql-external-secret -n korenet
   ```

3. Verify Managed Identity has access to Key Vault:
   ```bash
   az keyvault secret show --vault-name koreconfigsa --name azure-sql-admin-password
   ```

### Connection Failures

1. Verify network connectivity to Azure SQL
2. Check firewall rules on Azure SQL Flexible Server
3. Verify SSL certificate trust settings
4. Check connection string format

## Security Notes

- Never commit actual passwords to version control
- Use External Secrets Operator for production deployments
- Rotate passwords regularly via Azure Key Vault
- Enable Azure AD authentication for enhanced security
- Use private endpoints for network isolation
