# Sentinel Bank Ledger Suppression Detection & Force Clear System

**Version:** 7777.7.7  
**Platform:** Azure Kubernetes Service (AKS)  
**Target:** .NET 9.0

## Overview

The Sentinel Force Clear system is a production-ready solution for detecting and clearing soft locks, restrictions, and blankets on bank accounts and ledgers. It implements a rule-based detection engine with evidence hash chains and merkle roots for tamper-evident audit trails.

### Key Features

- **5 Trigger Detection Rules** - Comprehensive rule engine for detecting suppression patterns
- **2 Terminal Outcomes** - CLEARED or REFUSAL (no intermediate states)
- **Evidence Hash Chain** - Append-only, tamper-evident evidence storage
- **Hourly Merkle Roots** - Cryptographic proof of evidence integrity
- **Bank Tuning Packs** - YAML-based per-bank configuration with hot-reload
- **gRPC Internal Service** - mTLS-secured internal communication
- **KoreNet.API Gateway** - HTTP endpoints for external access

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         External Clients                             │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     KoreNet.API (Gateway)                            │
│                   api.korenet.cloud:443                              │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  /sentinel/funds/event      POST → Service Bus              │    │
│  │  /sentinel/ledger/signal    POST → Service Bus              │    │
│  │  /sentinel/evaluate         POST → gRPC Sentinel.Service    │    │
│  │  /sentinel/decisions/{id}   GET  → Cosmos DB                │    │
│  │  /sentinel/evidence/package POST → gRPC Sentinel.Service    │    │
│  │  /sentinel/clearance/dispatch POST → gRPC Sentinel.Service  │    │
│  └─────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼ gRPC (mTLS)
┌─────────────────────────────────────────────────────────────────────┐
│                    Sentinel.Service (Internal)                       │
│           sentinel-service.sentinel.svc.cluster.local:8443          │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  Evaluate()         - Apply rules, produce Decision         │    │
│  │  AppendEvidence()   - Write evidence with hash chain        │    │
│  │  PackageEvidence()  - Generate regulator-ready pack         │    │
│  │  DispatchClearance() - Send commands to bank adapters       │    │
│  │  GetDecision()      - Retrieve decision from Cosmos         │    │
│  │  GetMerkleRoot()    - Retrieve merkle root for period       │    │
│  └─────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     Sentinel.Engine (Worker)                         │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  Subscribes to: bank.funds.events, bank.ledger.signals      │    │
│  │  Publishes to: sentinel.decisions, sentinel.clearance.commands│   │
│  │  Builds hourly merkle roots                                  │    │
│  └─────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Azure Infrastructure                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │ Service Bus  │  │  Cosmos DB   │  │ Blob Storage │              │
│  │   korenet    │  │korenetcosmos │  │korenetsastorage│            │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
└─────────────────────────────────────────────────────────────────────┘
```

## Trigger Detection Rules

| Rule ID | Name | Classification | Trigger Condition |
|---------|------|----------------|-------------------|
| RULE_001 | internal-receipt-no-posting | UNJUSTIFIED_POSTING_DELAY | Internal receipt exists but not posted beyond grace period |
| RULE_002 | visibility-suppression | LEDGER_SUPPRESSION | Posted but not visible to customer beyond threshold |
| RULE_003 | trust-account-impairment | UNLAWFUL_TRUST_IMPAIRMENT | Trust account restricted without legal basis |
| RULE_004 | blanket-restriction | BLANKET_ACCOUNT_FLAG | Restriction applied across unrelated accounts/custodians |
| RULE_005 | under-review-stall | REVIEW_STALL_NO_BASIS | Under review beyond threshold without documented legal basis |

## Classification Types

- `UNLAWFUL_TRUST_IMPAIRMENT` - Trust account improperly restricted
- `BLANKET_ACCOUNT_FLAG` - Blanket restriction across accounts
- `LEDGER_SUPPRESSION` - Visibility suppression on ledger
- `UNJUSTIFIED_POSTING_DELAY` - Posting delayed without justification
- `REVIEW_STALL_NO_BASIS` - Review stall without legal basis

## Clearance Actions

- `REMOVE_POSTING_BLOCK` - Remove block preventing posting
- `REMOVE_VISIBILITY_SUPPRESSION` - Remove visibility suppression
- `REMOVE_SPENDABILITY_FLAG` - Remove flag preventing spending
- `POST_TO_CUSTOMER_LEDGER` - Post funds to customer ledger
- `SYNC_OUTWARD_BALANCE_FEEDS` - Sync balance to external feeds

## Deployment

### Prerequisites

- Azure CLI installed and authenticated
- kubectl configured for akskoreneet cluster
- Helm 3.x installed
- Access to korenetsacr.azurecr.io container registry

### Deploy Azure Infrastructure

```bash
# Deploy Service Bus topics, Cosmos DB containers, Blob storage
az deployment group create \
  --resource-group korenet-rg \
  --template-file Infrastructure/bicep/sentinel-forceclear/main.bicep \
  --parameters environment=prod
```

### Deploy to AKS

```bash
# Get AKS credentials
az aks get-credentials --resource-group korenet-rg --name akskoreneet --overwrite-existing

# Create namespace
kubectl create namespace sentinel --dry-run=client -o yaml | kubectl apply -f -

# Deploy using Helm
helm upgrade --install sentinel-forceclear \
  Infrastructure/helm/korenet-umbrella/charts/sentinel-forceclear \
  --namespace sentinel \
  --set global.imageTag=7777.7.7 \
  --set service.enabled=true \
  --set engine.enabled=true \
  --wait \
  --timeout 10m

# Verify deployment
kubectl rollout status deployment/sentinel-forceclear-service -n sentinel --timeout=5m
kubectl rollout status deployment/sentinel-forceclear-engine -n sentinel --timeout=5m
```

### Build Container Images

```bash
# Login to ACR
az acr login --name korenetsacr

# Build and push Sentinel Service
docker build -t korenetsacr.azurecr.io/korenet/sentinel-forceclear-service:7777.7.7 \
  -f Sentinel.ForceClear.Service/Dockerfile .
docker push korenetsacr.azurecr.io/korenet/sentinel-forceclear-service:7777.7.7

# Build and push Sentinel Engine
docker build -t korenetsacr.azurecr.io/korenet/sentinel-forceclear-engine:7777.7.7 \
  -f Sentinel.ForceClear.Engine/Dockerfile .
docker push korenetsacr.azurecr.io/korenet/sentinel-forceclear-engine:7777.7.7
```

## Running Tests

### Unit Tests

```bash
dotnet test Sentinel.ForceClear.Tests/Sentinel.ForceClear.Tests.csproj -c Release --verbosity normal
```

### Smoke Tests

```bash
# Build smoke test CLI
dotnet build Sentinel.ForceClear.Smoke/Sentinel.ForceClear.Smoke.csproj -c Release

# Run all smoke tests
dotnet run --project Sentinel.ForceClear.Smoke -- all

# Run individual test cases
dotnet run --project Sentinel.ForceClear.Smoke -- case1  # Internal recognition, no posting
dotnet run --project Sentinel.ForceClear.Smoke -- case2  # Trust account impairment
dotnet run --project Sentinel.ForceClear.Smoke -- case3  # Under-review stall

# Health check
dotnet run --project Sentinel.ForceClear.Smoke -- health
```

## Adding a New Bank Tuning Pack

1. Create a new YAML file in `Sentinel.ForceClear/TuningPacks/`:

```yaml
# Example: standard-bank.yaml
bankName: standard-bank
packId: standard-bank-v1
version: "1.0.0"
description: Tuning pack for Standard Bank
postRunGraceMinutes: 60
visibilityMismatchMinutes: 30
trustImpairmentMaxMinutes: 15
complianceHoldMaxMinutes: 1440
autoClearEnabled: false
requireLickSignature: true
requireUserApproval: true
adapterConfig:
  endpoint: "https://api.korenet.cloud/adapters/standard-bank"
  bankCode: "SBSA"
  swiftCode: "SBZAZAJJ"
  timeout: "30000"
  retryCount: "3"
lastUpdated: "2026-01-12T00:00:00Z"
```

2. Add the bank adapter subscription filter in Bicep:

```bicep
resource standardBankAdapterSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelClearanceCommandsTopic
  name: 'standard-bank-adapter'
  properties: {
    lockDuration: 'PT1M'
    maxDeliveryCount: 10
  }
}

resource standardBankAdapterFilter 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2022-10-01-preview' = {
  parent: standardBankAdapterSubscription
  name: 'standard-bank-filter'
  properties: {
    filterType: 'SqlFilter'
    sqlFilter: {
      sqlExpression: 'bankName = \'standard-bank\''
    }
  }
}
```

3. Update the Helm ConfigMap in `templates/configmap.yaml` to include the new tuning pack.

4. Deploy the updated configuration:

```bash
helm upgrade sentinel-forceclear \
  Infrastructure/helm/korenet-umbrella/charts/sentinel-forceclear \
  --namespace sentinel \
  --reuse-values
```

## API Endpoints

### POST /sentinel/funds/event
Publish a fund event for evaluation.

```json
{
  "eventId": "evt-123",
  "bankName": "fnb",
  "accountNumber": "62792142095",
  "accountType": "CURRENT",
  "koreId": "KORE-20260112",
  "uetr": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "amount": 1000000.00,
  "currency": "ZAR",
  "internalLedgerRecognition": true,
  "customerVisible": false,
  "posted": false,
  "spendable": false
}
```

### POST /sentinel/evaluate
Direct evaluation (bypasses Service Bus).

### GET /sentinel/decisions/{decisionId}
Retrieve a decision by ID.

### POST /sentinel/evidence/package
Package evidence for regulator submission.

### POST /sentinel/clearance/dispatch
Dispatch clearance commands (requires LICK signature and user approval).

## Service Bus Topics

| Topic | Purpose |
|-------|---------|
| bank.funds.events | Incoming fund events from banks |
| bank.ledger.signals | Incoming ledger signals |
| sentinel.decisions | Published decisions |
| sentinel.clearance.commands | Commands to bank adapters |
| sentinel.evidence.events | Evidence publication events |

## Cosmos DB Containers

| Container | Partition Key | Purpose |
|-----------|---------------|---------|
| Decisions | /bankName | Store evaluation decisions |
| Evidence | /decisionId | Store evidence records |
| EvidenceMerkleRoots | /partitionKey | Store hourly merkle roots |

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| Sentinel__TuningPackPath | Path to tuning pack YAML files | TuningPacks |
| ServiceBus__ConnectionString | Azure Service Bus connection string | - |
| Cosmos__ConnectionString | Azure Cosmos DB connection string | - |
| Cosmos__DatabaseName | Cosmos DB database name | korenetcosmos |
| BlobStorage__ConnectionString | Azure Blob Storage connection string | - |
| KeyVault__VaultUri | Azure Key Vault URI | https://koreconfigsa.vault.azure.net/ |

### Key Vault Secrets

Store the following secrets in Azure Key Vault (koreconfigsa):

- `CosmosConnectionString` - Cosmos DB connection string
- `ServiceBusConnectionString` - Service Bus connection string
- `BlobStorageConnectionString` - Blob Storage connection string

## Monitoring

### Health Checks

- Sentinel.Service: `http://sentinel-service.sentinel.svc.cluster.local:8080/health`
- KoreNet.API: `https://api.korenet.cloud/api/v1/sentinel/health`

### Metrics

Prometheus metrics are exposed on port 8080 at `/metrics`.

## Important Constraints

1. **Absence of evidence ≠ absence of receipt** - If internal recognition exists, funds are deemed received
2. **Two terminal outcomes only** - CLEARED or REFUSAL (no intermediate states)
3. **LICK signature required** - All clearance actions require LICK signature
4. **User approval required** - All clearance actions require user approval
5. **Evidence is append-only** - Evidence chain cannot be modified after creation
6. **Merkle roots are hourly** - Built every hour for tamper-evidence

## Deployment Checklist

- [ ] Deploy Azure infrastructure (Bicep)
- [ ] Build and push container images to ACR
- [ ] Create sentinel namespace in AKS
- [ ] Deploy Helm chart
- [ ] Verify service health endpoints
- [ ] Run smoke tests
- [ ] Configure monitoring alerts

## Support

For issues or questions, contact the KoreNet DevOps team at devops@korenet.cloud.
