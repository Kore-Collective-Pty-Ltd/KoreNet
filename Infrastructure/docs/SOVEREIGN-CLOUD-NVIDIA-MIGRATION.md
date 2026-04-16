# KoreNet Sovereign Cloud Migration: Sandbox to NVIDIA Sovereign Infrastructure

## Document Classification

| Field | Value |
|-------|-------|
| **Document ID** | KORE-INFRA-SOV-001 |
| **Version** | 1.0.0 |
| **Status** | DRAFT |
| **Author** | KoreNet Infrastructure Team |
| **Date** | 2026-04-16 |
| **Classification** | INTERNAL - RESTRICTED |

---

## 1. Executive Summary

KoreNet's current infrastructure operates as a **sandbox environment** on Azure public cloud. For production go-live, the platform must migrate to **NVIDIA sovereign cloud infrastructure** to meet regulatory requirements for data residency, sovereign compute, and institutional-grade security for high-value cross-border settlement operations.

This document defines the migration roadmap from the current Azure sandbox to a sovereign-grade NVIDIA-powered infrastructure, incorporating **Azure Managed HSM** for cryptographic key sovereignty, **NVIDIA DGX Cloud / Sovereign AI Factories** for AI-driven compliance and fraud detection (Hummingbird), and **data residency enforcement** aligned with SARB, POPIA, FATF, and Basel-IV requirements.

---

## 2. Current State Assessment (Sandbox)

### 2.1 Infrastructure Inventory

| Component | Current (Sandbox) | Provider | Region |
|-----------|-------------------|----------|--------|
| **Compute** | AKS Clusters (5 regions planned) | Azure Public | eastus, eastus2, westeurope, southafricanorth, westus |
| **Database** | PostgreSQL Flexible Server | Azure Public | `korenetprog.postgres.database.azure.com` |
| **Cache** | Redis Cache | Azure Public | `korenet-redis.redis.cache.windows.net` |
| **Messaging** | Service Bus | Azure Public | `korenet-servicebus.servicebus.windows.net` |
| **Key Management** | Azure Key Vault (Standard) | Azure Public | `koreconfigsa.vault.azure.net` |
| **HSM** | Azure Managed HSM (config reference) | Azure Public | To be provisioned |
| **Container Registry** | ACR | Azure Public | `korenetsacr.azurecr.io` |
| **DNS** | Azure DNS | Azure Public | `korenet.cloud`, `korenet.vip` |
| **Monitoring** | Application Insights + Prometheus + Grafana | Azure Public | Multi-region |
| **Blockchain Nodes** | Bitcoin Core (16TB), Ethereum | Azure Premium SSD | Per-region |

### 2.2 Sandbox Limitations

The current sandbox environment has the following production-blocking gaps:

1. **No HSM-backed key material** - LICK HMAC keys stored in standard Key Vault (`koreconfigsa`), not in Managed HSM with FIPS 140-2 Level 3 protection
2. **No sovereign compute isolation** - AKS clusters run on shared Azure infrastructure without confidential computing
3. **No enforced data residency** - Tenant data residency service (`tenant_data_residency.py`) exists at code level but no Azure Policy enforcement
4. **No GPU/AI infrastructure** - Hummingbird behavioral monitoring, fraud detection, and sniff-trace analysis lack dedicated GPU compute
5. **No sovereign cloud guarantees** - No protection against foreign jurisdiction data access (US CLOUD Act exposure)
6. **No dedicated HSM** - Cryptographic operations for LICK signing, SWIFT message signing, and vault encryption not hardware-isolated
7. **Multi-region not active** - 5-region deployment plan exists but only partially deployed

---

## 3. Target State: NVIDIA Sovereign Infrastructure

### 3.1 Architecture Overview

```
+------------------------------------------------------------------+
|                    SOVEREIGN CLOUD LAYER                          |
|  +------------------------------------------------------------+  |
|  |  NVIDIA DGX Cloud / Sovereign AI Factory (South Africa)    |  |
|  |  - Hummingbird AI Engine (Fraud Detection, Behavioral)     |  |
|  |  - KoreOracle ML Models (Price Feeds, Risk Scoring)        |  |
|  |  - Sentinel AI (Transaction Monitoring, AML)               |  |
|  |  - NVIDIA NIM Microservices                                |  |
|  +------------------------------------------------------------+  |
|                                                                   |
|  +------------------------------------------------------------+  |
|  |  Azure Sovereign (South Africa North - Primary)            |  |
|  |  +-------------------+  +----------------------------+     |  |
|  |  | Azure Managed HSM |  | AKS Confidential Computing |     |  |
|  |  | FIPS 140-2 L3     |  | SGX/SEV Enclaves           |     |  |
|  |  | - LICK Keys       |  | - KoreNet API              |     |  |
|  |  | - SWIFT Signing   |  | - Fabric.Data (gRPC)       |     |  |
|  |  | - Vault Encrypt   |  | - Sentinel                 |     |  |
|  |  | - JWT HMAC        |  | - KoreVault                |     |  |
|  |  +-------------------+  +----------------------------+     |  |
|  |                                                             |  |
|  |  +-------------------+  +----------------------------+     |  |
|  |  | PostgreSQL Flex   |  | Azure Service Bus          |     |  |
|  |  | Sovereign Region  |  | Premium (Sovereign)        |     |  |
|  |  | Geo-backup: ZA    |  +----------------------------+     |  |
|  |  +-------------------+                                     |  |
|  +------------------------------------------------------------+  |
|                                                                   |
|  +------------------------------------------------------------+  |
|  |  Edge Regions (Disaster Recovery / Low Latency)            |  |
|  |  - westeurope: EU corridor settlements                     |  |
|  |  - eastus: US corridor settlements                         |  |
|  |  - SADC: Regional African settlements                      |  |
|  +------------------------------------------------------------+  |
+------------------------------------------------------------------+
```

### 3.2 NVIDIA Sovereign AI Components

#### 3.2.1 Primary Option: Cassava Technologies NVIDIA Cloud Partner (South Africa)

[Cassava Technologies](https://www.cassavatechnologies.com/) is Africa's first NVIDIA Cloud Partner (NCP), deploying NVIDIA-powered AI Factories in South Africa with sovereign data guarantees.

| Capability | Detail |
|------------|--------|
| **GPU Infrastructure** | NVIDIA DGX systems (H100/Blackwell) |
| **Service Model** | GPU-as-a-Service (GPUaaS) |
| **Data Residency** | South African sovereign data centres |
| **Compliance** | POPIA-compliant, local jurisdiction |
| **Network** | Pan-African fibre backbone, ultra-low-latency |
| **AI Platform** | CAIMEx (Cassava AI Multi-Model Exchange) with NVIDIA NIM |
| **Partner** | Accenture strategic collaboration for sovereign AI delivery |

**Why Cassava for KoreNet:**
- Data never leaves South African borders - eliminates US CLOUD Act exposure
- NVIDIA-grade GPU compute for Hummingbird AI, Sentinel ML, KoreOracle inference
- Direct peering with South African banking networks (Investec, ABSA, FNB, Standard Bank)
- POPIA and SARB compliance by design

#### 3.2.2 Alternative Option: NVIDIA DGX Cloud on Azure (Sovereign Region)

If Cassava engagement is not feasible, NVIDIA DGX Cloud is available through the [Azure Marketplace](https://azuremarketplace.microsoft.com/en-us/marketplace/apps/nvidia.dgx-cloud) and can be deployed within Azure South Africa North region.

| Capability | Detail |
|------------|--------|
| **GPU VMs** | NC-series (A100), ND-series (H100), NV-series (Blackwell) |
| **Integration** | Native AKS GPU node pools with NVIDIA GPU Operator |
| **HSM** | Azure Managed HSM in same region |
| **AI Software** | NVIDIA AI Enterprise, NIM, Triton Inference Server |
| **Kubernetes** | NVIDIA GPU Operator on AKS with confidential node pools |

#### 3.2.3 On-Premises Option: NVIDIA DGX BasePOD / SuperPOD

For maximum sovereignty, a co-located NVIDIA DGX system in a South African data centre:

| Tier | System | GPUs | Use Case |
|------|--------|------|----------|
| **BasePOD** | DGX H200 x4 | 32 x H200 | Hummingbird inference, Sentinel ML |
| **SuperPOD** | DGX H200 x32+ | 256+ H200 | Full AI factory: training + inference |

---

## 4. Azure Managed HSM Architecture

### 4.1 Why Managed HSM (Not Standard Key Vault)

| Requirement | Standard Key Vault | Azure Managed HSM |
|-------------|--------------------|--------------------|
| **FIPS 140-2 Level** | Level 1 (software) | **Level 3 (hardware)** |
| **Dedicated Hardware** | Shared multi-tenant | **Single-tenant HSM pool** |
| **Key Sovereignty** | Microsoft-managed infra | **Customer-controlled security domain** |
| **BYOK** | Supported | **Full control with security domain transfer** |
| **Performance** | Rate-limited (shared) | **Dedicated throughput** |
| **Regulatory** | Basic compliance | **Banking-grade (SARB, PCI-DSS, SOC 2)** |
| **LICK Signing** | Software HMAC | **Hardware-backed HMAC-SHA256** |

### 4.2 HSM Key Hierarchy

```
Azure Managed HSM (korenet-mhsm)
├── Security Domain (Customer-Controlled)
│
├── LICK Signing Keys
│   ├── KORE-LICK-HMAC-KEY          (HMAC-SHA256, production LICK signing)
│   ├── KORE-LICK-HMAC-KEY-BACKUP   (Rotation standby)
│   └── KORE-LICK-HMAC-KEY-ARCHIVE  (Audit trail)
│
├── SWIFT/ISO 20022 Signing
│   ├── KORE-SWIFT-SIGNING-KEY      (RSA-4096, SWIFT message signing)
│   ├── KORE-PACS008-SIGNING-KEY    (ISO 20022 pacs.008 signing)
│   └── KORE-MT199-SIGNING-KEY      (SWIFT MT199 confirmation signing)
│
├── Vault Encryption Keys
│   ├── KORE-VAULT-MASTER-KEY       (AES-256, sovereign vault encryption)
│   ├── KORE-VAULT-ESCROW-KEY       (PayLockX escrow encryption)
│   └── KORE-VAULT-BRIDGE-KEY       (Cross-chain bridge encryption)
│
├── JWT/Authentication
│   ├── KORE-JWT-HMAC-KEY           (JWT token signing)
│   ├── KORE-JWT-RSA-KEY            (JWT RS256 signing)
│   └── KORE-SERVICE-AUTH-KEY       (Inter-service authentication)
│
├── Blockchain Keys
│   ├── KORE-ETH-SIGNING-KEY        (Ethereum transaction signing)
│   ├── KORE-BTC-SIGNING-KEY        (Bitcoin transaction signing)
│   └── KORE-CHAIN-VALIDATOR-KEY    (KoreChain validator signing)
│
└── Data Encryption Keys
    ├── KORE-DB-ENCRYPTION-KEY      (PostgreSQL TDE)
    ├── KORE-REDIS-ENCRYPTION-KEY   (Cache encryption)
    └── KORE-BACKUP-ENCRYPTION-KEY  (Backup encryption at rest)
```

### 4.3 HSM Provisioning

```bash
# Create Managed HSM in South Africa North
az keyvault create \
  --hsm-name korenet-mhsm \
  --resource-group korenet-sovereign \
  --location southafricanorth \
  --administrators "$(az ad signed-in-user show --query id -o tsv)" \
  --retention-days 90 \
  --sku Standard_B1

# Activate the security domain (requires 3-of-5 RSA key holders)
# Generate RSA key pairs for security domain custodians
for i in 1 2 3 4 5; do
  openssl req -newkey rsa:2048 -nodes \
    -keyout "sd-custodian-${i}.key" \
    -x509 -days 3650 \
    -out "sd-custodian-${i}.cer" \
    -subj "/CN=KoreNet SD Custodian ${i}"
done

# Download and activate security domain
az keyvault security-domain download \
  --hsm-name korenet-mhsm \
  --sd-wrapping-keys sd-custodian-1.cer sd-custodian-2.cer sd-custodian-3.cer sd-custodian-4.cer sd-custodian-5.cer \
  --sd-quorum 3 \
  --security-domain-file korenet-security-domain.json

# Create new HSM-backed LICK HMAC key in Managed HSM
# (use 'create' to generate a new key; use 'import' with --byok-file
#  only if migrating existing key material from standard Key Vault)
az keyvault key create \
  --hsm-name korenet-mhsm \
  --name KORE-LICK-HMAC-KEY \
  --protection hsm \
  --kty oct-HSM \
  --size 256
```

### 4.4 Application Integration Changes

Current key references use `azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY`. These must be migrated to Managed HSM:

```
# Current (Sandbox - Standard Key Vault)
azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY

# Target (Production - Managed HSM)
azure-managed-hsm://korenet-mhsm/KORE-LICK-HMAC-KEY
```

Affected modules requiring key reference updates (search for `azure-key-vault://koreconfigsa`):
- `KoreMesh.Module/Program.cs` — `hmacSecret` config
- `Sentinel.Persona.Module/Program.cs` — `hmacSecret` config
- `KoreValues.Module/Program.cs` — `hmacSecret` config
- `KoreRouter.Module/Program.cs` — `hmacSecret` config
- `Binance.Module/appsettings.json` — `HmacSecret` in LICK and JWT sections
- All Python execution scripts referencing `koreconfigsa.vault.azure.net`

---

## 5. Migration Roadmap

### Phase 1: Sovereign Foundation (Weeks 1-4)

**Objective:** Establish sovereign-grade infrastructure in Azure South Africa North.

| Task | Priority | Owner | Status |
|------|----------|-------|--------|
| Provision Azure Managed HSM (`korenet-mhsm`) in `southafricanorth` | P0 | Infra | PENDING |
| Activate HSM security domain with 3-of-5 custodian keys | P0 | Security | PENDING |
| Migrate all keys from `koreconfigsa` Key Vault to Managed HSM | P0 | Infra | PENDING |
| Deploy AKS cluster with Confidential Computing nodes in `southafricanorth` | P0 | Infra | PENDING |
| Enable Azure Policy: deny resource creation outside `southafricanorth` | P1 | Governance | PENDING |
| Confirm PostgreSQL Flexible Server region and disable cross-region geo-replication | P1 | Data | PENDING |
| Enable PostgreSQL CMK encryption with HSM-backed key | P1 | Data | PENDING |
| Configure Azure Service Bus Premium in `southafricanorth` with CMK | P1 | Messaging | PENDING |
| Configure Azure Redis in `southafricanorth` with CMK | P1 | Cache | PENDING |
| Update all module key references from Key Vault to Managed HSM | P0 | Dev | PENDING |

### Phase 2: NVIDIA Sovereign AI (Weeks 3-8)

**Objective:** Deploy NVIDIA GPU infrastructure for AI/ML workloads.

| Task | Priority | Owner | Status |
|------|----------|-------|--------|
| Engage Cassava Technologies for GPUaaS provisioning in SA | P0 | Partnerships | PENDING |
| OR: Provision NVIDIA GPU node pool in AKS (`Standard_NC*` / `Standard_ND*`) | P0 | Infra | PENDING |
| Deploy NVIDIA GPU Operator on AKS | P1 | Infra | PENDING |
| Deploy NVIDIA Triton Inference Server for Hummingbird models | P1 | AI/ML | PENDING |
| Migrate Hummingbird behavioral analysis to GPU-accelerated inference | P1 | AI/ML | PENDING |
| Deploy Sentinel ML fraud detection models on GPU nodes | P1 | AI/ML | PENDING |
| Deploy KoreOracle price feed ML models on GPU nodes | P2 | AI/ML | PENDING |
| Configure NVIDIA NIM microservices for model serving | P2 | AI/ML | PENDING |
| Validate AI inference latency meets <100ms SLA for real-time fraud detection | P0 | QA | PENDING |

### Phase 3: Data Sovereignty Enforcement (Weeks 5-10)

**Objective:** Lock down all data flows to sovereign boundaries.

| Task | Priority | Owner | Status |
|------|----------|-------|--------|
| Deploy Azure Policy: `Allowed Locations` restricted to `southafricanorth` for production RG | P0 | Governance | PENDING |
| Deploy Azure Policy: deny public IP creation on sovereign resources | P1 | Governance | PENDING |
| Enable Private Endpoints for PostgreSQL, Redis, Service Bus, ACR | P0 | Network | PENDING |
| Configure NSG rules: deny egress to non-sovereign regions | P1 | Network | PENDING |
| Enable Azure Private Link for Managed HSM | P0 | Security | PENDING |
| Upgrade `tenant_data_residency.py` with Azure Policy integration | P1 | Dev | PENDING |
| Deploy data residency audit logging to Log Analytics | P1 | Compliance | PENDING |
| Validate no cross-border data replication with network trace analysis | P0 | Security | PENDING |

### Phase 4: Production Hardening & Go-Live (Weeks 8-12)

**Objective:** Complete sovereign production environment and activate go-live.

| Task | Priority | Owner | Status |
|------|----------|-------|--------|
| Run KORS GoLive 19-section pipeline against sovereign infrastructure | P0 | GoLive | PENDING |
| Validate LICK signing with HSM-backed keys end-to-end | P0 | Security | PENDING |
| Execute GFO 16-operation migration (simulation to live) | P0 | Operations | PENDING |
| Activate Sentinel, GBCC, KORS to ACTIVE/ARMED state | P0 | GoLive | PENDING |
| Confirm GlobalAutonomyState = ACTIVE | P0 | GoLive | PENDING |
| Deploy Global Mesh Dashboard at `globalmesh.korenet.cloud` | P1 | Infra | PENDING |
| Complete SARB regulatory submission with sovereign infrastructure evidence | P0 | Compliance | PENDING |
| Complete POPIA compliance assessment with data residency proof | P0 | Compliance | PENDING |
| Obtain Azure SOC 2 Type II report scoped to SA region | P1 | Compliance | PENDING |
| Banking partner certification (Investec, ABSA, FNB, Standard Bank) | P0 | Partnerships | PENDING |
| Production traffic cutover from sandbox to sovereign | P0 | Operations | PENDING |

---

## 6. Deployment Priority Order

Per KoreNet deployment policy, sovereign infrastructure must be deployed in this order:

### Tier 1: Critical Path (Deploy First)
1. **Azure Managed HSM** (`korenet-mhsm`) - All cryptographic operations depend on this
2. **Fabric.Data** (gRPC persistence layer) - Database context and migrations
3. **KoreNet.API** - Core gateway and transfer orchestration
4. **Sentinel** - Monitoring, risk enforcement, audit
5. **KoreVault** - Institutional vault management
6. **PostgreSQL** (confirm sovereign region) - Data persistence
7. **Redis** (confirm sovereign region) - Cache layer
8. **Service Bus** (confirm sovereign region) - Messaging

### Tier 2: Parallel Deployment (After Tier 1)
Deploy these **in parallel** per deployment policy:
- Governance Module
- Compliance Module
- Treasury Module
- Escrow (PayLockX)
- Smart Contracts Module
- Bonds Module
- LICK Module

### Tier 3: NVIDIA AI/ML Stack
- NVIDIA GPU Operator
- Hummingbird AI Engine
- Sentinel ML Models
- KoreOracle Inference
- Triton Inference Server

### Tier 4: Edge & Mesh
- Edge region clusters (westeurope, eastus)
- Global Mesh Dashboard (`globalmesh.korenet.cloud`)
- Cross-region networking (Istio)
- Bitcoin Core / Ethereum nodes (16TB PVC per region)

### Post-Deployment
- **Reattach all PVCs** after deployment per policy
- Validate data persistence across all services
- Run BROADCAST_VERIFY:ULL=ALL across all 6 ULL broadcast hubs

---

## 7. Helm Values Changes for Sovereign Infrastructure

### 7.1 Sovereign Override Values (`values-sovereign.yaml`)

```yaml
global:
  environment: production
  sovereignMode: true

  # Azure Managed HSM (replaces standard Key Vault)
  hsm:
    enabled: true
    provider: azure-managed-hsm
    name: korenet-mhsm
    resourceGroup: korenet-sovereign
    location: southafricanorth
    securityDomain:
      quorum: 3
      custodians: 5
    keys:
      lickHmac: KORE-LICK-HMAC-KEY
      jwtHmac: KORE-JWT-HMAC-KEY
      swiftSigning: KORE-SWIFT-SIGNING-KEY
      vaultMaster: KORE-VAULT-MASTER-KEY
      dbEncryption: KORE-DB-ENCRYPTION-KEY

  # Sovereign data residency
  dataResidency:
    enabled: true
    primaryRegion: southafricanorth
    allowedRegions:
      - southafricanorth
    policyEnforcement: azure-policy
    crossBorderReplication: deny

  # NVIDIA GPU configuration
  nvidia:
    enabled: true
    gpuOperator:
      enabled: true
      version: "v24.9.0"
    nodePool:
      vmSize: Standard_NC24ads_A100_v4  # or Standard_ND96amsr_A100_v4
      nodeCount: 4
      osDiskSizeGb: 256
      accelerator: nvidia-a100
    triton:
      enabled: true
      replicas: 2
      modelRepository: "azureblob://korenet-models"
    # Note: hummingbird and sentinel are top-level chart sections
    # in values-sovereign.yaml, not nested under global.nvidia.
    # See the values file for the authoritative structure.

  # Confidential computing
  confidentialComputing:
    enabled: true
    enclaveType: SEV-SNP
    attestation: true

  # Network sovereignty
  network:
    privateEndpoints:
      enabled: true
      postgresql: true
      redis: true
      serviceBus: true
      acr: true
      hsm: true
    publicAccess: deny

  # Replace standard Key Vault references
  keyVault:
    enabled: false  # Disabled - migrated to Managed HSM

  # TLS: global.tls.enabled is NOT set here — the SecretProviderClass
  # and cert-manager templates require servicePrincipal and certificates
  # sub-fields provided by values-prod-tls.yaml or --set flags.
  tls:
    mtls: true
    certificateSource: korenet-mhsm  # HSM-backed certificates
    wildcardCert: wildcardcloudcert
    http2Enabled: true
    grpcEnabled: true

  database:
    # Flat keys — consumed by secrets.yaml and configmap.yaml templates
    host: korenetprog.postgres.database.azure.com
    port: 5432
    sslMode: verify-full  # Upgraded from 'Require' for sovereign production
    # Sovereign-specific extensions (aspirational — templates don't consume these yet)
    postgresql:
      enabled: true
      cmkEncryption: true
      cmkKeyName: KORE-DB-ENCRYPTION-KEY
      cmkKeyVault: korenet-mhsm

korevault:
  hsm:
    enabled: true
    provider: azure-managed-hsm
    name: korenet-mhsm
  multiSig:
    enabled: true
    threshold: 2
    signers: 4
    hsmBacked: true  # Signing keys in HSM

lick:
  quantum:
    enabled: true
    keyRotation: true
    rotationInterval: 24h
  hsm:
    enabled: true
    provider: azure-managed-hsm
    name: korenet-mhsm
    keyName: KORE-LICK-HMAC-KEY
```

---

## 8. Cost Estimation

### 8.1 Azure Sovereign Infrastructure (Base — excludes GPU)

| Component | SKU | Monthly Cost (est.) |
|-----------|-----|---------------------|
| Azure Managed HSM | Standard_B1 | ~$4,700 |
| AKS (19 nodes, D4a_v4) | Sovereign region | ~$8,500 |
| PostgreSQL Flexible (HA, 32 vCores) | Sovereign region | ~$3,200 |
| Redis Enterprise (E10) | Sovereign region | ~$1,500 |
| Service Bus Premium (4 MU) | Sovereign region | ~$2,800 |
| Private Endpoints (10+) | Per endpoint | ~$500 |
| Azure Policy & Monitor | Standard | ~$200 |
| **Azure Base Subtotal** | | **~$21,400/mo** |

### 8.2 GPU / AI Compute (choose one)

| Option | Component | Monthly Cost (est.) |
|--------|-----------|---------------------|
| **A: Azure GPU** | AKS GPU nodes (4x NC24ads_A100) | ~$28,000 |
| | NVIDIA AI Enterprise License (per GPU) | ~$4,500 |
| | **Option A Subtotal** | **~$32,500/mo** |
| **B: Cassava GPUaaS** | Cassava sovereign SA DC (4x A100) | ~$25,000-$40,000 |
| | NVIDIA AI Enterprise License (per GPU) | ~$4,500 |
| | **Option B Subtotal** | **~$29,500-$44,500/mo** |

### 8.3 Total Estimated Monthly Cost

| Scenario | Monthly | Annual |
|----------|---------|--------|
| Azure Base + Azure GPU (Option A) | ~$53,900 | ~$646,800 |
| Azure Base + Cassava GPUaaS (Option B) | ~$50,900-$65,900 | ~$610,800-$790,800 |

---

## 9. Compliance Matrix

| Requirement | Standard | Sandbox Status | Sovereign Target |
|-------------|----------|----------------|------------------|
| Key management | FIPS 140-2 Level 3 | Level 1 (Key Vault) | **Level 3 (Managed HSM)** |
| Data residency | POPIA Section 72 | No enforcement | **Azure Policy + Private Endpoints** |
| Transaction monitoring | SARB Directive 3/2017 | Sentinel (CPU) | **Sentinel + GPU ML** |
| AML screening | FATF Rec. 15-16 | Code-level | **Real-time GPU inference** |
| Capital adequacy | Basel IV | Config reference | **Automated reporting** |
| Sanctions screening | OFAC/UN | Config reference | **Real-time GPU inference** |
| Encryption at rest | PCI-DSS v4.0 | Standard encryption | **HSM-backed CMK** |
| Encryption in transit | PCI-DSS v4.0 | TLS 1.2 | **mTLS + HSM certs** |
| Audit trail | SOC 2 Type II | Log Analytics | **Immutable + chain-anchored** |
| Compute isolation | Banking regulation | Shared multi-tenant | **Confidential Computing / SGX** |
| AI model governance | SARB/FSCA guidance | None | **NVIDIA AI Enterprise + audit** |

---

## 10. Risk Register

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Cassava GPUaaS unavailable in timeframe | Medium | High | Fallback to Azure GPU VMs in SA North |
| Azure Managed HSM provisioning delays | Low | Critical | Begin provisioning in Phase 1, Day 1 |
| GPU quota insufficient in SA North | Medium | High | Pre-request quota, consider BasePOD colo |
| POPIA audit findings during migration | Low | High | Engage legal counsel during Phase 3 |
| Key migration data loss | Low | Critical | Full backup before migration, dual-write period |
| Latency increase from sovereign routing | Medium | Medium | Edge caching, CDN for static assets |
| Cost overrun on GPU infrastructure | Medium | Medium | Start with 2 GPUs, scale based on demand |

---

## 11. Decision Matrix

| Decision | Options | Recommendation | Rationale |
|----------|---------|----------------|-----------|
| HSM | Standard Key Vault vs Managed HSM | **Managed HSM** | FIPS 140-2 L3 required for banking |
| GPU Provider | Cassava vs Azure GPU vs On-Prem DGX | **Cassava (primary), Azure GPU (fallback)** | Sovereign data centre, NVIDIA NCP |
| Compute | Standard AKS vs Confidential Computing | **Confidential Computing** | Regulatory requirement for financial data |
| Data Residency | Code-level vs Policy-enforced | **Azure Policy + Private Endpoints** | Auditable, automated enforcement |
| Primary Region | Multi-region vs Single sovereign | **Single sovereign (SA North) + DR edges** | POPIA compliance, SARB alignment |

---

## 12. Appendices

### Appendix A: Azure Policy Definitions

```json
{
  "properties": {
    "displayName": "KoreNet Sovereign: Restrict Resources to South Africa North",
    "policyType": "Custom",
    "mode": "All",
    "parameters": {},
    "policyRule": {
      "if": {
        "not": {
          "field": "location",
          "in": ["southafricanorth", "global"]
        }
      },
      "then": {
        "effect": "deny"
      }
    }
  }
}
```

### Appendix B: Managed HSM RBAC Roles

| Role | Scope | Principals |
|------|-------|------------|
| Managed HSM Administrator | `/` | Infrastructure Team (break-glass only) |
| Managed HSM Crypto Officer | `/keys` | Key Management Team |
| Managed HSM Crypto User | `/keys/KORE-LICK-*` | KoreNet API, Sentinel, KoreVault services |
| Managed HSM Crypto User | `/keys/KORE-JWT-*` | All authenticated services |
| Managed HSM Crypto User | `/keys/KORE-SWIFT-*` | KoreSwiftNet Module |
| Managed HSM Backup | `/` | Backup Service Principal |

### Appendix C: Key Migration Checklist

- [ ] Export key inventory from `koreconfigsa` Key Vault
- [ ] Generate new HSM-backed keys in `korenet-mhsm`
- [ ] Dual-write period: both Key Vault and HSM active (2 weeks)
- [ ] Update all module configurations to HSM endpoints
- [ ] Validate LICK signing with HSM keys (end-to-end test)
- [ ] Validate JWT authentication with HSM keys
- [ ] Validate SWIFT message signing with HSM keys
- [ ] Decommission Key Vault read access (write already disabled)
- [ ] Archive Key Vault (soft-delete retention: 90 days)
- [ ] Document key rotation schedule in HSM

### Appendix D: NVIDIA GPU Operator Helm Values

```yaml
# nvidia-gpu-operator values for sovereign AKS
operator:
  defaultRuntime: containerd

driver:
  enabled: true
  version: "550.127.05"

toolkit:
  enabled: true

devicePlugin:
  enabled: true

dcgm:
  enabled: true

dcgmExporter:
  enabled: true
  serviceMonitor:
    enabled: true

gfd:
  enabled: true

migManager:
  enabled: true

nodeStatusExporter:
  enabled: true
```

---

## Document Approval

| Role | Name | Date | Signature |
|------|------|------|-----------|
| CTO | | | |
| CISO | | | |
| Head of Infrastructure | | | |
| Head of Compliance | | | |
| DPO (POPIA) | | | |
