# JPM Module Key Vault Harmonization Map
## KoreNet Financial Infrastructure

---

**Document Version:** 77777.7.7  
**Classification:** CONFIDENTIAL - INFRASTRUCTURE  
**Prepared by:** Kore Collective Pty Ltd (Reg: 2020/118214/07)  
**Date:** December 2024

---

## Overview

This document maps the relationship between environment variables, Azure Key Vault secrets, and Kubernetes secrets for the JPM Module deployment.

---

## Key Vault Configuration

### Primary Key Vaults

| Key Vault | Purpose | URL |
|-----------|---------|-----|
| koreconfigsa | Application secrets | https://koreconfigsa.vault.azure.net |
| korenet-kv | Certificate secrets | https://korenet-kv.vault.azure.net |

---

## Secret Mapping

### JPM Module Secrets (koreconfigsa)

| Environment Variable | Key Vault Secret | Kubernetes Secret | Description |
|---------------------|------------------|-------------------|-------------|
| JPM_ACCOUNT_NUMBER | JPM-ACCOUNT-NUMBER | korenet-secrets | JPM bank account number |
| JPM_ROUTING_NUMBER | JPM-ROUTING-NUMBER | korenet-secrets | JPM ABA routing number |
| JPM_SWIFT_CODE | JPM-SWIFT-CODE | korenet-secrets | JPM SWIFT BIC code |
| JPM_ACCOUNT_NAME | JPM-ACCOUNT-NAME | korenet-secrets | JPM account holder name |
| JWT_SECRET | jwt-secret | korenet-secrets | JWT signing key |
| LICK_HMAC_KEY | KORE_LICK_HMAC_KEY | korenet-secrets | LICK HMAC authentication key |
| LICK_API_URL | KORE_LICK_API_URL | korenet-secrets | LICK API endpoint URL |

### Certificate Secrets (korenet-kv)

| Certificate | Key Vault Secret | Kubernetes Secret | Description |
|-------------|------------------|-------------------|-------------|
| TLS Wildcard | wildcardcloudcert | korenetcloud | Wildcard TLS certificate |
| mTLS Client | mtls-client-cert | korenet-mtls | mTLS client certificate |
| Code Signing | code-signing-cert | korenet-signing | Code signing certificate |

---

## Environment Variable Reference

### Required Environment Variables

```yaml
# JPM Module Configuration
JPM_ACCOUNT_NUMBER: "${JPM-ACCOUNT-NUMBER}"
JPM_ROUTING_NUMBER: "${JPM-ROUTING-NUMBER}"
JPM_SWIFT_CODE: "${JPM-SWIFT-CODE}"
JPM_ACCOUNT_NAME: "${JPM-ACCOUNT-NAME}"

# Authentication
JWT_SECRET: "${jwt-secret}"
LICK_HMAC_KEY: "${KORE_LICK_HMAC_KEY}"
LICK_API_URL: "${KORE_LICK_API_URL}"

# Static Configuration
JPM_BIC: "CHASUS33"
JPM_CLEARING_SYSTEM: "CHIPS"
JPM_BANK_NAME: "JPMorgan Chase Bank N.A."
JPM_LEI: "8I5DZWZKVSZI1NUHU748"
COMPLIANCE_LEVEL: "FDIC_INSURED"
MULTI_SIG_THRESHOLD: "2"
```

### Optional Environment Variables

```yaml
# Feature Flags
ENABLE_SANDBOX: "true"
ENABLE_LEDGER_SIMULATION: "true"
ENABLE_NOSTRO_VOSTRO_MIRROR: "true"
ENABLE_STUCK_LEDGER_DIAGNOSTICS: "true"
ENABLE_FORCED_RELEASE: "true"
ENABLE_CALLBACK_SIMULATION: "true"
ENABLE_TRACE_LOGGING: "true"

# Integration Endpoints
FABRIC_DATA_HOST: "fabric-data.korenet.svc"
FABRIC_DATA_PORT: "50051"
KORENET_API_HOST: "api.korenet.svc"
KORENET_API_PORT: "8080"
KOREVAULT_HOST: "korevault.korenet.svc"
KOREVAULT_PORT: "8080"
KORELEDGER_HOST: "koreledger.korenet.svc"
KORELEDGER_PORT: "8080"
SENTINEL_HOST: "sentinel.korenet.svc"
SENTINEL_PORT: "8080"
OMNIVIEW_HOST: "omniview.korenet.svc"
OMNIVIEW_PORT: "8080"
```

---

## Kubernetes Secret Configuration

### Creating Secrets from Key Vault

```bash
# Login to Azure
az login

# Get secrets from Key Vault
JPM_ACCOUNT_NUMBER=$(az keyvault secret show --vault-name koreconfigsa --name JPM-ACCOUNT-NUMBER --query value -o tsv)
JPM_ROUTING_NUMBER=$(az keyvault secret show --vault-name koreconfigsa --name JPM-ROUTING-NUMBER --query value -o tsv)
JPM_SWIFT_CODE=$(az keyvault secret show --vault-name koreconfigsa --name JPM-SWIFT-CODE --query value -o tsv)
JPM_ACCOUNT_NAME=$(az keyvault secret show --vault-name koreconfigsa --name JPM-ACCOUNT-NAME --query value -o tsv)
JWT_SECRET=$(az keyvault secret show --vault-name koreconfigsa --name jwt-secret --query value -o tsv)
LICK_HMAC_KEY=$(az keyvault secret show --vault-name koreconfigsa --name KORE_LICK_HMAC_KEY --query value -o tsv)

# Create Kubernetes secret
kubectl create secret generic korenet-secrets \
  --namespace korenet \
  --from-literal=JPM-ACCOUNT-NUMBER="$JPM_ACCOUNT_NUMBER" \
  --from-literal=JPM-ROUTING-NUMBER="$JPM_ROUTING_NUMBER" \
  --from-literal=JPM-SWIFT-CODE="$JPM_SWIFT_CODE" \
  --from-literal=JPM-ACCOUNT-NAME="$JPM_ACCOUNT_NAME" \
  --from-literal=jwt-secret="$JWT_SECRET" \
  --from-literal=KORE_LICK_HMAC_KEY="$LICK_HMAC_KEY"
```

### TLS Certificate Secret

```bash
# Get certificate from Key Vault
az keyvault secret download \
  --vault-name korenet-kv \
  --name wildcardcloudcert \
  --file /tmp/wildcard.pfx

# Extract certificate and key
openssl pkcs12 -in /tmp/wildcard.pfx -out /tmp/tls.crt -clcerts -nokeys
openssl pkcs12 -in /tmp/wildcard.pfx -out /tmp/tls.key -nocerts -nodes

# Create TLS secret
kubectl create secret tls korenetcloud \
  --namespace korenet \
  --cert=/tmp/tls.crt \
  --key=/tmp/tls.key

# Clean up
rm /tmp/wildcard.pfx /tmp/tls.crt /tmp/tls.key
```

---

## Helm Values Configuration

### Secret References in values.yaml

```yaml
# Environment variables from secrets
envFromSecrets:
  - name: JPM_ACCOUNT_NUMBER
    secretName: korenet-secrets
    secretKey: JPM-ACCOUNT-NUMBER
  - name: JPM_ROUTING_NUMBER
    secretName: korenet-secrets
    secretKey: JPM-ROUTING-NUMBER
  - name: JPM_SWIFT_CODE
    secretName: korenet-secrets
    secretKey: JPM-SWIFT-CODE
  - name: JPM_ACCOUNT_NAME
    secretName: korenet-secrets
    secretKey: JPM-ACCOUNT-NAME
  - name: JWT_SECRET
    secretName: korenet-secrets
    secretKey: jwt-secret
  - name: LICK_HMAC_KEY
    secretName: korenet-secrets
    secretKey: KORE_LICK_HMAC_KEY

# TLS configuration
ingress:
  tls:
    - secretName: korenetcloud
      hosts:
        - jpm.korenet.cloud
        - jpm-grpc.korenet.cloud
```

---

## Azure Key Vault Access

### Managed Identity Configuration

```bicep
// Managed Identity for JPM module
resource jpmManagedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-jpm-module-prod'
  location: location
}

// Role assignment for Key Vault access
resource keyVaultSecretsUserRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, jpmManagedIdentity.id, 'Key Vault Secrets User')
  scope: keyVault
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6')
    principalId: jpmManagedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}
```

### Workload Identity Configuration

```yaml
# Service account with workload identity
apiVersion: v1
kind: ServiceAccount
metadata:
  name: jpm-service-account
  namespace: korenet
  annotations:
    azure.workload.identity/client-id: "${MANAGED_IDENTITY_CLIENT_ID}"
```

---

## Secret Rotation

### Rotation Schedule

| Secret | Rotation Frequency | Last Rotated | Next Rotation |
|--------|-------------------|--------------|---------------|
| JWT_SECRET | 90 days | - | - |
| LICK_HMAC_KEY | 90 days | - | - |
| TLS Certificate | 365 days | - | - |
| mTLS Certificate | 365 days | - | - |

### Rotation Procedure

1. **Generate New Secret**
   ```bash
   # Generate new JWT secret
   NEW_SECRET=$(openssl rand -base64 64)
   
   # Update Key Vault
   az keyvault secret set \
     --vault-name koreconfigsa \
     --name jwt-secret \
     --value "$NEW_SECRET"
   ```

2. **Update Kubernetes Secret**
   ```bash
   # Delete old secret
   kubectl delete secret korenet-secrets -n korenet
   
   # Recreate with new values
   # (Use script from "Creating Secrets from Key Vault" section)
   ```

3. **Restart Pods**
   ```bash
   kubectl rollout restart deployment/jpm -n korenet
   ```

4. **Verify**
   ```bash
   kubectl get pods -n korenet -l app.kubernetes.io/name=jpm
   ```

---

## Security Best Practices

### Secret Management

1. **Never commit secrets to Git**
2. **Use Key Vault references in CI/CD**
3. **Enable soft delete and purge protection**
4. **Use managed identities for access**
5. **Implement secret rotation**

### Access Control

1. **Principle of least privilege**
2. **Use RBAC for Key Vault access**
3. **Audit secret access**
4. **Separate secrets by environment**

### Monitoring

1. **Enable Key Vault logging**
2. **Alert on unauthorized access**
3. **Monitor secret expiration**
4. **Track secret usage**

---

## Troubleshooting

### Common Issues

| Issue | Cause | Resolution |
|-------|-------|------------|
| Secret not found | Key Vault name incorrect | Verify Key Vault name |
| Access denied | Missing RBAC role | Add Key Vault Secrets User role |
| Certificate expired | TLS cert not rotated | Rotate certificate |
| Pod crash | Missing secret | Create Kubernetes secret |

### Diagnostic Commands

```bash
# Check Key Vault access
az keyvault secret list --vault-name koreconfigsa

# Check Kubernetes secrets
kubectl get secrets -n korenet

# Describe secret
kubectl describe secret korenet-secrets -n korenet

# Check pod environment
kubectl exec -n korenet <pod-name> -- env | grep JPM
```

---

## Document Control

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 77777.7.7 | Dec 2024 | Kore Collective | Initial release |

---

*This document is the property of Kore Collective Pty Ltd (Reg: 2020/118214/07). Unauthorized distribution is prohibited.*
