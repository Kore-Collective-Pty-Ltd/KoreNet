# JPM TOTALITY CODEX
## Key Vault Harmonization Map

**Version:** 7.7.77.7.7  
**Classification:** SOVEREIGN CONFIDENTIAL  
**Issuing Authority:** Kore Collective Pty Ltd (2020/118214/07)  
**Effective Date:** December 2025

---

## 1. Overview

This document provides a comprehensive mapping of all secrets, certificates, and keys required for the JPM Totality system, including their source Key Vaults, target services, and environment variable mappings.

---

## 2. Key Vault Inventory

### 2.1 Primary Key Vaults

| Key Vault Name | Purpose | SKU | Location |
|----------------|---------|-----|----------|
| korenet-kv | Certificates and service secrets | Premium | South Africa North |
| koreconfigsa | Application configuration secrets | Standard | South Africa North |

### 2.2 Key Vault Access

| Service | Key Vault | Access Method | Permissions |
|---------|-----------|---------------|-------------|
| AKS Cluster | korenet-kv | Managed Identity | Get, List (secrets, certs) |
| AKS Cluster | koreconfigsa | Managed Identity | Get, List (secrets) |
| GitHub Actions | korenet-kv | Service Principal | Get, List (secrets, certs) |
| GitHub Actions | koreconfigsa | Service Principal | Get, List (secrets) |

---

## 3. Secrets Mapping

### 3.1 JPM Integration Secrets

| Secret Name | Key Vault | Target Service | Environment Variable | Description |
|-------------|-----------|----------------|---------------------|-------------|
| jpm-api-key | korenet-kv | Gateway V2 | JPM_API_KEY | JPM API authentication key |
| jpm-api-secret | korenet-kv | Gateway V2 | JPM_API_SECRET | JPM API secret |
| jpm-client-id | korenet-kv | Gateway V2 | JPM_CLIENT_ID | JPM OAuth client ID |
| jpm-client-secret | korenet-kv | Gateway V2 | JPM_CLIENT_SECRET | JPM OAuth client secret |
| jpm-encryption-key | korenet-kv | Gateway V2 | JPM_ENCRYPTION_KEY | Payload encryption key |

### 3.2 Database Secrets

| Secret Name | Key Vault | Target Service | Environment Variable | Description |
|-------------|-----------|----------------|---------------------|-------------|
| FabricDb-ConnectionString | koreconfigsa | All Services | FABRICDB_CONNECTION_STRING | PostgreSQL connection string |
| postgresql-password | korenet-kv | Ledger Oracle | POSTGRESQL_PASSWORD | PostgreSQL password |
| postgresql-username | korenet-kv | Ledger Oracle | POSTGRESQL_USERNAME | PostgreSQL username |

### 3.3 Messaging Secrets

| Secret Name | Key Vault | Target Service | Environment Variable | Description |
|-------------|-----------|----------------|---------------------|-------------|
| RabbitMQ-ConnectionString | koreconfigsa | All Services | RABBITMQ_CONNECTION_STRING | RabbitMQ connection string |
| rabbitmq-password | korenet-kv | All Services | RABBITMQ_PASSWORD | RabbitMQ password |
| rabbitmq-username | korenet-kv | All Services | RABBITMQ_USERNAME | RabbitMQ username |
| servicebus-connection-string | korenet-kv | Callback Unifier | SERVICEBUS_CONNECTION_STRING | Azure Service Bus connection |

### 3.4 Cache Secrets

| Secret Name | Key Vault | Target Service | Environment Variable | Description |
|-------------|-----------|----------------|---------------------|-------------|
| Redis-ConnectionString | koreconfigsa | All Services | REDIS_CONNECTION_STRING | Redis connection string |
| redis-password | korenet-kv | All Services | REDIS_PASSWORD | Redis password |

### 3.5 Authentication Secrets

| Secret Name | Key Vault | Target Service | Environment Variable | Description |
|-------------|-----------|----------------|---------------------|-------------|
| jwt-signing-key | korenet-kv | All Services | JWT_SIGNING_KEY | JWT token signing key |
| jwt-issuer | korenet-kv | All Services | JWT_ISSUER | JWT issuer URL |
| jwt-audience | korenet-kv | All Services | JWT_AUDIENCE | JWT audience |

### 3.6 LICK (Liquidity Infrastructure Cryptographic Keystore) Secrets

| Secret Name | Key Vault | Target Service | Environment Variable | Description |
|-------------|-----------|----------------|---------------------|-------------|
| lick-master-key | korenet-kv | All Services | LICK_MASTER_KEY | LICK master encryption key |
| lick-sovereign-key-1 | korenet-kv | Visibility | LICK_SOVEREIGN_KEY_1 | Sovereign key 1 |
| lick-sovereign-key-2 | korenet-kv | Visibility | LICK_SOVEREIGN_KEY_2 | Sovereign key 2 |
| lick-sovereign-key-3 | korenet-kv | Visibility | LICK_SOVEREIGN_KEY_3 | Sovereign key 3 |
| lick-service-key | korenet-kv | All Services | LICK_SERVICE_KEY | Service-level LICK key |

### 3.7 Monitoring Secrets

| Secret Name | Key Vault | Target Service | Environment Variable | Description |
|-------------|-----------|----------------|---------------------|-------------|
| jpm-totality-appinsights-key | korenet-kv | All Services | APPINSIGHTS_INSTRUMENTATIONKEY | App Insights key |
| jpm-totality-appinsights-conn | korenet-kv | All Services | APPLICATIONINSIGHTS_CONNECTION_STRING | App Insights connection |
| slack-webhook-url | korenet-kv | All Services | SLACK_WEBHOOK_URL | Slack notifications |
| pagerduty-service-key | korenet-kv | All Services | PAGERDUTY_SERVICE_KEY | PagerDuty integration |

### 3.8 Storage Secrets

| Secret Name | Key Vault | Target Service | Environment Variable | Description |
|-------------|-----------|----------------|---------------------|-------------|
| Azure-Blob-ConnectionString | koreconfigsa | All Services | AZURE_BLOB_CONNECTION_STRING | Azure Blob storage |
| storage-account-key | korenet-kv | All Services | STORAGE_ACCOUNT_KEY | Storage account key |

### 3.9 External Integration Secrets

| Secret Name | Key Vault | Target Service | Environment Variable | Description |
|-------------|-----------|----------------|---------------------|-------------|
| STRIPE_SECRET_KEY | koreconfigsa | Gateway V2 | STRIPE_SECRET_KEY | Stripe API key |
| STRIPE_WEBHOOK_SECRET | koreconfigsa | Gateway V2 | STRIPE_WEBHOOK_SECRET | Stripe webhook secret |
| WISE_API_TOKEN | koreconfigsa | Gateway V2 | WISE_API_TOKEN | Wise API token |
| OVEX-JWT-TOKEN | koreconfigsa | Gateway V2 | OVEX_JWT_TOKEN | OVEX exchange token |
| VALR-API-KEY | koreconfigsa | Gateway V2 | VALR_API_KEY | VALR API key |
| VALR-API-SECRET | koreconfigsa | Gateway V2 | VALR_API_SECRET | VALR API secret |

---

## 4. Certificates Mapping

### 4.1 TLS Certificates

| Certificate Name | Key Vault | Target | Kubernetes Secret | Description |
|------------------|-----------|--------|-------------------|-------------|
| korenetcloud | korenet-kv | Ingress | korenetcloud | *.korenet.cloud wildcard |
| korenetvip | korenet-kv | Ingress | korenetvip | *.korenet.vip wildcard |
| wildcardcloudcert | korenet-kv | Ingress | wildcardcloudcert | Legacy *.korenet.cloud |
| wildcardvipcert | korenet-kv | Ingress | wildcardvipcert | Legacy *.korenet.vip |

### 4.2 Client Certificates

| Certificate Name | Key Vault | Target Service | Description |
|------------------|-----------|----------------|-------------|
| jpm-mtls-client | korenet-kv | Gateway V2 | JPM mTLS client certificate |
| swift-mtls-client | korenet-kv | Gateway V2 | SWIFT mTLS client certificate |
| fedwire-mtls-client | korenet-kv | Gateway V2 | Fedwire mTLS client certificate |

---

## 5. Keys Mapping

### 5.1 Encryption Keys

| Key Name | Key Vault | Target Service | Key Type | Description |
|----------|-----------|----------------|----------|-------------|
| sovereign-key-1 | korenet-kv | Visibility | RSA-HSM | Sovereign signing key 1 |
| sovereign-key-2 | korenet-kv | Visibility | RSA-HSM | Sovereign signing key 2 |
| sovereign-key-3 | korenet-kv | Visibility | RSA-HSM | Sovereign signing key 3 |
| data-encryption-key | korenet-kv | All Services | AES-256 | Data at rest encryption |
| token-signing-key | korenet-kv | All Services | EC-P384 | Token signing key |

---

## 6. Service-to-Secret Mapping

### 6.1 kore-jpm-gateway-v2

| Secret | Required | Description |
|--------|----------|-------------|
| jpm-api-key | Yes | JPM API authentication |
| jpm-api-secret | Yes | JPM API secret |
| jpm-client-id | Yes | OAuth client ID |
| jpm-client-secret | Yes | OAuth client secret |
| jwt-signing-key | Yes | JWT authentication |
| FabricDb-ConnectionString | Yes | Database connection |
| RabbitMQ-ConnectionString | Yes | Message queue |
| Redis-ConnectionString | Yes | Cache |
| lick-service-key | Yes | LICK authentication |

### 6.2 kore-jpm-ledger-oracle

| Secret | Required | Description |
|--------|----------|-------------|
| FabricDb-ConnectionString | Yes | Database connection |
| postgresql-password | Yes | Direct DB access |
| jwt-signing-key | Yes | JWT authentication |
| RabbitMQ-ConnectionString | Yes | Message queue |
| Redis-ConnectionString | Yes | Cache |
| lick-service-key | Yes | LICK authentication |

### 6.3 kore-jpm-visibility-godmode

| Secret | Required | Description |
|--------|----------|-------------|
| jwt-signing-key | Yes | JWT authentication |
| lick-master-key | Yes | LICK master access |
| lick-sovereign-key-1 | Yes | Sovereign override |
| lick-sovereign-key-2 | Yes | Sovereign override |
| lick-sovereign-key-3 | Yes | Sovereign override |
| FabricDb-ConnectionString | Yes | Database connection |
| Redis-ConnectionString | Yes | Cache |

### 6.4 kore-jpm-liquidity-turbine

| Secret | Required | Description |
|--------|----------|-------------|
| jwt-signing-key | Yes | JWT authentication |
| FabricDb-ConnectionString | Yes | Database connection |
| RabbitMQ-ConnectionString | Yes | Message queue |
| Redis-ConnectionString | Yes | Cache |
| lick-service-key | Yes | LICK authentication |

### 6.5 kore-jpm-simulator-multiverse

| Secret | Required | Description |
|--------|----------|-------------|
| jwt-signing-key | Yes | JWT authentication |
| FabricDb-ConnectionString | Yes | Database connection |
| Redis-ConnectionString | Yes | Cache |

### 6.6 kore-jpm-regulator-hologram

| Secret | Required | Description |
|--------|----------|-------------|
| jwt-signing-key | Yes | JWT authentication |
| FabricDb-ConnectionString | Yes | Database connection |
| RabbitMQ-ConnectionString | Yes | Message queue |
| Redis-ConnectionString | Yes | Cache |
| lick-service-key | Yes | LICK authentication |

### 6.7 kore-jpm-callback-unifier

| Secret | Required | Description |
|--------|----------|-------------|
| jwt-signing-key | Yes | JWT authentication |
| servicebus-connection-string | Yes | Azure Service Bus |
| RabbitMQ-ConnectionString | Yes | Message queue |
| Redis-ConnectionString | Yes | Cache |
| slack-webhook-url | No | Notifications |

---

## 7. Kubernetes Secret Configuration

### 7.1 Secret Provider Class

```yaml
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: jpm-totality-secrets
  namespace: korenet
spec:
  provider: azure
  parameters:
    usePodIdentity: "false"
    useVMManagedIdentity: "true"
    userAssignedIdentityID: "<managed-identity-client-id>"
    keyvaultName: "korenet-kv"
    tenantId: "<tenant-id>"
    objects: |
      array:
        - |
          objectName: jpm-api-key
          objectType: secret
        - |
          objectName: jpm-api-secret
          objectType: secret
        - |
          objectName: jwt-signing-key
          objectType: secret
        - |
          objectName: lick-master-key
          objectType: secret
        - |
          objectName: lick-service-key
          objectType: secret
  secretObjects:
    - secretName: jpm-totality-secrets
      type: Opaque
      data:
        - objectName: jpm-api-key
          key: JPM_API_KEY
        - objectName: jpm-api-secret
          key: JPM_API_SECRET
        - objectName: jwt-signing-key
          key: JWT_SIGNING_KEY
        - objectName: lick-master-key
          key: LICK_MASTER_KEY
        - objectName: lick-service-key
          key: LICK_SERVICE_KEY
```

### 7.2 TLS Secret Import

```bash
#!/bin/bash
# Import TLS certificates from Key Vault to Kubernetes

KEY_VAULT="korenet-kv"
NAMESPACE="korenet"

# Import korenetcloud certificate
az keyvault certificate download \
  --vault-name $KEY_VAULT \
  --name korenetcloud \
  --file korenetcloud.pfx \
  --encoding PFX

kubectl create secret tls korenetcloud \
  --cert=korenetcloud.crt \
  --key=korenetcloud.key \
  --namespace $NAMESPACE

# Import korenetvip certificate
az keyvault certificate download \
  --vault-name $KEY_VAULT \
  --name korenetvip \
  --file korenetvip.pfx \
  --encoding PFX

kubectl create secret tls korenetvip \
  --cert=korenetvip.crt \
  --key=korenetvip.key \
  --namespace $NAMESPACE
```

---

## 8. Secret Rotation

### 8.1 Rotation Schedule

| Secret Category | Rotation Frequency | Notification |
|-----------------|-------------------|--------------|
| API Keys | 90 days | 14 days before |
| Database Passwords | 90 days | 14 days before |
| JWT Signing Keys | 180 days | 30 days before |
| LICK Keys | 365 days | 60 days before |
| TLS Certificates | 365 days | 60 days before |

### 8.2 Rotation Procedure

1. Generate new secret in Key Vault
2. Update Kubernetes secrets
3. Rolling restart of affected services
4. Verify service health
5. Archive old secret
6. Delete old secret after 7 days

---

## 9. Compliance

### 9.1 Access Audit

All Key Vault access is logged to Azure Monitor and retained for 90 days.

### 9.2 Secret Access Policy

- Principle of least privilege
- Service-specific access only
- No direct human access to production secrets
- All access via managed identity or service principal

---

**Document Control**

| Field | Value |
|-------|-------|
| Document ID | JPM-TOT-KV-001 |
| Classification | SOVEREIGN CONFIDENTIAL |
| Author | Kore Collective |
| Approved By | Sovereign Authority |
| Review Date | June 2026 |

---

*This document is the property of Kore Collective Pty Ltd and contains confidential information. Unauthorized distribution is prohibited.*
