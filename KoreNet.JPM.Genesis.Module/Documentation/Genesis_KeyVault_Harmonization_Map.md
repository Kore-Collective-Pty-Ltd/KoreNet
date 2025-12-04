# JPM SOVEREIGN GENESIS Codex
## Genesis Key Vault Harmonization Map
### Version 7.7.77.7.7 - Sovereign Genesis Edition

---

## Overview

This document provides the comprehensive Key Vault harmonization map for the JPM SOVEREIGN GENESIS Codex, detailing all secrets, certificates, and keys required for the 7 Genesis engines, 4 integrations, 5 regulator packs, and the 333-step Sovereign Genesis Flow.

---

## Key Vault Architecture

### Primary Key Vaults

| Key Vault Name | Purpose | Location |
|----------------|---------|----------|
| `korenet-kv` | Certificate secrets (TLS/SSL, mTLS, PFX files) | Azure |
| `koreconfigsa` | Application secrets (API keys, tokens, credentials) | Azure |
| `genesis-kv` | Genesis-specific secrets and signing keys | Azure |

---

## Certificate Secrets (korenet-kv)

### TLS Certificates

| Secret Name | Description | Domain | Expiry |
|-------------|-------------|--------|--------|
| `wildcardcloudcert` | Wildcard TLS certificate | *.korenet.cloud | Auto-renewed |
| `wildcardvipcert` | VIP wildcard TLS certificate | *.korenet.vip | Auto-renewed |
| `genesis-tls-cert` | Genesis service TLS certificate | genesis.korenet.cloud | Auto-renewed |
| `genesis-grpc-cert` | Genesis gRPC TLS certificate | genesis-grpc.korenet.cloud | Auto-renewed |

### mTLS Certificates

| Secret Name | Description | Purpose |
|-------------|-------------|---------|
| `genesis-mtls-client` | Genesis mTLS client certificate | Inter-service authentication |
| `genesis-mtls-server` | Genesis mTLS server certificate | Service endpoint authentication |
| `regulator-mtls-sarb` | SARB regulator mTLS certificate | SARB API authentication |
| `regulator-mtls-boa` | BoA regulator mTLS certificate | BoA API authentication |
| `regulator-mtls-bis` | BIS regulator mTLS certificate | BIS API authentication |

---

## Application Secrets (koreconfigsa)

### Genesis Core Secrets

| Secret Name | Description | Used By |
|-------------|-------------|---------|
| `genesis-api-key` | Genesis API authentication key | All Genesis services |
| `genesis-signing-key` | Genesis transaction signing key | Gateway, Settlement |
| `genesis-encryption-key` | Genesis data encryption key | All Genesis services |
| `genesis-jwt-secret` | JWT token signing secret | Authentication |
| `genesis-hmac-key` | HMAC signature key | LICK integration |

### Engine-Specific Secrets

#### kore-genesis-gateway
| Secret Name | Description |
|-------------|-------------|
| `gateway-auth-key` | Gateway authentication key |
| `gateway-routing-key` | Routing configuration key |
| `gateway-rate-limit-key` | Rate limiting configuration |

#### kore-liquid-field-engine
| Secret Name | Description |
|-------------|-------------|
| `liquid-field-api-key` | Liquid field API key |
| `pool-management-key` | Pool management credentials |
| `flow-dynamics-key` | Flow dynamics configuration |

#### kore-rail-symmetry-simulator
| Secret Name | Description |
|-------------|-------------|
| `rail-symmetry-key` | Rail symmetry configuration |
| `balance-controller-key` | Balance controller credentials |
| `settlement-rail-key` | Settlement rail authentication |

#### kore-genesis-ledger-oracle
| Secret Name | Description |
|-------------|-------------|
| `oracle-consensus-key` | Consensus mechanism key |
| `ledger-anchor-key` | Blockchain anchoring key |
| `oracle-data-key` | Oracle data source credentials |

#### kore-regulator-multiframe
| Secret Name | Description |
|-------------|-------------|
| `multiframe-sync-key` | Frame synchronization key |
| `compliance-engine-key` | Compliance engine credentials |
| `regulator-api-key` | Regulator API authentication |

#### kore-identity-extrusion-engine
| Secret Name | Description |
|-------------|-------------|
| `identity-extrusion-key` | Identity extrusion configuration |
| `morph-engine-key` | Morph engine credentials |
| `verification-api-key` | Verification service key |

#### kore-universal-visibility-core
| Secret Name | Description |
|-------------|-------------|
| `visibility-broadcast-key` | Broadcast channel key |
| `aggregation-api-key` | Data aggregation credentials |
| `dashboard-api-key` | Dashboard API authentication |

### Integration Secrets

#### OmniView Genesis
| Secret Name | Description |
|-------------|-------------|
| `omniview-api-key` | OmniView API authentication |
| `omniview-render-key` | Rendering engine key |
| `omniview-stream-key` | Event streaming key |

#### UV-LICK Genesis Authority
| Secret Name | Description |
|-------------|-------------|
| `uvlick-authority-key` | LICK authority signing key |
| `uvlick-hmac-secret` | HMAC-SHA256 secret (64 bytes) |
| `uvlick-rotation-key` | Key rotation credentials |

#### KRPT Genesis
| Secret Name | Description |
|-------------|-------------|
| `krpt-event-key` | Event creation key |
| `krpt-audit-key` | Audit trail credentials |
| `krpt-archive-key` | Archive storage key |

#### Sentinel Genesis Governance
| Secret Name | Description |
|-------------|-------------|
| `sentinel-governance-key` | Governance engine key |
| `sentinel-hook-key` | Hook registration credentials |
| `sentinel-enforcement-key` | Enforcement engine key |

### Regulator Pack Secrets

#### SARB Genesis
| Secret Name | Description |
|-------------|-------------|
| `sarb-api-key` | SARB API authentication |
| `sarb-filing-key` | Filing submission credentials |
| `sarb-exchange-control-key` | Exchange control validation key |
| `sarb-bop-key` | Balance of Payments reporting key |

#### BoA Reg Genesis
| Secret Name | Description |
|-------------|-------------|
| `boa-api-key` | BoA API authentication |
| `boa-dodd-frank-key` | Dodd-Frank compliance key |
| `boa-volcker-key` | Volcker Rule validation key |
| `boa-ccar-key` | CCAR reporting credentials |
| `boa-bsa-key` | BSA compliance key |

#### AFRA Genesis
| Secret Name | Description |
|-------------|-------------|
| `afra-api-key` | AFRA API authentication |
| `afra-pan-african-key` | Pan-African compliance key |
| `afra-afcfta-key` | AfCFTA compliance key |
| `afra-regional-key` | Regional reporting credentials |

#### ACB Genesis
| Secret Name | Description |
|-------------|-------------|
| `acb-api-key` | ACB API authentication |
| `acb-monetary-policy-key` | Monetary policy compliance key |
| `acb-reserve-key` | Reserve requirements key |
| `acb-central-bank-key` | Central bank reporting credentials |

#### BIS Basel V Genesis
| Secret Name | Description |
|-------------|-------------|
| `bis-api-key` | BIS API authentication |
| `bis-capital-key` | Capital requirements key |
| `bis-lcr-key` | LCR validation key |
| `bis-nsfr-key` | NSFR validation key |
| `bis-leverage-key` | Leverage ratio key |
| `bis-pillar3-key` | Pillar 3 disclosure credentials |

---

## Database Credentials

| Secret Name | Description | Database |
|-------------|-------------|----------|
| `genesis-postgres-connection` | PostgreSQL connection string | Genesis primary DB |
| `genesis-postgres-readonly` | Read-only connection string | Genesis replica DB |
| `genesis-redis-connection` | Redis connection string | Genesis cache |
| `genesis-rabbitmq-connection` | RabbitMQ connection string | Genesis messaging |

---

## External Service Credentials

| Secret Name | Description | Service |
|-------------|-------------|---------|
| `swift-api-key` | SWIFT network credentials | SWIFT messaging |
| `sepa-api-key` | SEPA gateway credentials | SEPA payments |
| `fednow-api-key` | FedNow credentials | US instant payments |
| `rtgs-api-key` | RTGS credentials | Real-time settlement |
| `blockchain-rpc-key` | Blockchain RPC credentials | Multi-chain anchoring |

---

## Signing Keys

### Multi-Signature Authority Keys

| Key Name | Description | Threshold |
|----------|-------------|-----------|
| `genesis-multisig-key-1` | Primary signing key | 2 of 3 |
| `genesis-multisig-key-2` | Secondary signing key | 2 of 3 |
| `genesis-multisig-key-3` | Tertiary signing key | 2 of 3 |

### Document Signing Keys

| Key Name | Description | Purpose |
|----------|-------------|---------|
| `genesis-pdf-signing-key` | PDF document signing | Volume PDFs |
| `genesis-certificate-key` | Certificate signing | Compliance certs |
| `genesis-notary-key` | Notarization key | Legal documents |

---

## Key Rotation Schedule

| Key Category | Rotation Period | Last Rotated | Next Rotation |
|--------------|-----------------|--------------|---------------|
| API Keys | 90 days | Auto | Auto |
| Signing Keys | 180 days | Manual | Manual |
| Encryption Keys | 365 days | Manual | Manual |
| TLS Certificates | Auto-renewed | Auto | Auto |
| mTLS Certificates | 365 days | Manual | Manual |

---

## Access Control Matrix

| Role | korenet-kv | koreconfigsa | genesis-kv |
|------|------------|--------------|------------|
| Genesis Service | Read | Read | Read/Write |
| DevOps | Read/Write | Read/Write | Read/Write |
| Compliance | Read | Read | Read |
| Auditor | Read | Read | Read |
| Developer | None | Read (dev) | None |

---

## Environment-Specific Configuration

### Production
- Key Vault: `korenet-kv`, `koreconfigsa`
- Managed Identity: `jpm-genesis-identity`
- Access: Azure RBAC + Key Vault policies

### Staging
- Key Vault: `korenet-kv-staging`, `koreconfigsa-staging`
- Managed Identity: `jpm-genesis-identity-staging`
- Access: Azure RBAC + Key Vault policies

### Development
- Key Vault: `korenet-kv-dev`, `koreconfigsa-dev`
- Managed Identity: Local development credentials
- Access: Developer Azure AD accounts

---

## Compliance Requirements

### Data Protection
- All secrets encrypted at rest using AES-256
- All secrets encrypted in transit using TLS 1.3
- Key Vault soft-delete enabled (90 days)
- Key Vault purge protection enabled

### Audit Requirements
- All secret access logged to Azure Monitor
- Secret version history maintained
- Access reviews conducted quarterly
- Rotation compliance monitored

### Regulatory Compliance
- SARB: Exchange control secrets segregated
- BoA: Dodd-Frank compliant key management
- BIS Basel V: Capital adequacy key protection
- GDPR: Personal data encryption keys isolated

---

## Emergency Procedures

### Key Compromise Response
1. Immediately rotate compromised key
2. Revoke all active sessions using compromised key
3. Audit all access logs for unauthorized use
4. Notify security team and compliance
5. Generate incident report

### Key Recovery
1. Access Key Vault recovery options
2. Restore from soft-delete if within 90 days
3. Use backup keys if available
4. Regenerate keys if recovery not possible
5. Update all dependent services

---

## Contact Information

| Role | Contact | Responsibility |
|------|---------|----------------|
| Security Team | security@korenet.cloud | Key compromise response |
| DevOps Team | devops@korenet.cloud | Key rotation, deployment |
| Compliance Team | compliance@korenet.cloud | Audit, regulatory |
| Genesis Support | genesis@korenet.cloud | Service-specific issues |

---

*Document Version: 7.7.77.7.7*
*Last Updated: December 2025*
*Classification: CONFIDENTIAL - INTERNAL USE ONLY*
