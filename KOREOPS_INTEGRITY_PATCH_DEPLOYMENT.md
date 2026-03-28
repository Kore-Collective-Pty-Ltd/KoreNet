# KoreOps Full Integrity Patch v1 - Deployment Guide

## Overview

The KoreOps Full Integrity Patch v1 is a unified patch system that adds SWIFT transparency to transaction displays and repairs the ETH credit-sync daemon with comprehensive rollback and verification layers.

**Patch Name:** `koreops_full_integrity_patch_v1`

**Version:** 77777.7.7

**Applied To:**
- korevault.api
- korenet.db
- koreops.daemon
- koreai.ml

**Last Updated:** 2025-10-14T09:22:00Z

**Maintainer:** KoreOps Integration Core / Livinci Systems

---

## Components

### 1. Python Orchestration Script

**File:** `koreops_full_integrity_patch_v1.py`

**Purpose:** Main orchestration script that executes the complete integrity patch workflow with verification and rollback capabilities.

**Key Features:**
- SWIFT transparency display layer updates
- Credit-sync daemon restart with safe mode
- Ledger transaction verification with retry logic
- Hash verification for all operations
- Auto-rollback on failure conditions
- Comprehensive audit trail with event hashing

**Location:** `/home/ubuntu/repos/KoreNet/koreops_full_integrity_patch_v1.py`

### 2. C# Transaction Display Models

**File:** `Common.Fabric/Models/TransactionDisplayModels.cs`

**Purpose:** Data models for transaction display with SWIFT transparency fields.

**Key Models:**
- `TransactionDisplay` - Main transaction display entity with SWIFT fields
- `SwiftCompatibleTransactionView` - SWIFT-compatible view model
- `TransactionDisplayUpdateRequest` - Update request model
- `TransactionDisplayResponse` - Response model

**SWIFT Transparency Fields:**
- `DisplayMode` - "SWIFT-Compatible View"
- `Origin` - "Internal Ledger Mirror (Non-SWIFT)"
- `SWIFT_Status` - "Simulated" / "Actual" / "N/A"
- `Ledger_Settlement` - "Verified" / "Pending" / "Failed"
- `AuditTrail` - "On-chain + Database Verified"
- `TransparencyFlag` - Boolean for compliance
- `ComplianceNote` - Explanation of transaction routing

### 3. Transaction Display Service

**File:** `Common.Fabric/Services/TransactionDisplayService.cs`

**Purpose:** Service for managing transaction displays with SWIFT transparency.

**Key Methods:**
- `UpdateDisplayAsync()` - Update transaction display fields
- `GetDisplayAsync()` - Retrieve transaction display
- `GetSwiftCompatibleViewAsync()` - Get SWIFT-compatible view
- `ApplySwiftTransparencyPatchAsync()` - Apply SWIFT transparency (core patch operation)
- `VerifyDisplayIntegrityAsync()` - Verify display integrity with hash

### 4. Credit Sync Verification Service

**File:** `KoreVault.CreditReconciliation/Services/CreditSyncVerificationService.cs`

**Purpose:** ETH credit-sync daemon repair and verification.

**Key Methods:**
- `VerifyLedgerAsync()` - Verify transaction in ledger with deep check
- `GetDaemonStatusAsync()` - Get credit sync daemon status
- `LockCreditLedgerAsync()` - Lock credit ledger table
- `UnlockCreditLedgerAsync()` - Unlock credit ledger table
- `RestartCreditSyncAsync()` - Restart daemon with safe mode
- `ResumeAIFeedAsync()` - Resume AI feed for credit sync

### 5. API Controllers

**Files:**
- `KoreNet.API/Controllers/TransactionDisplayController.cs`
- `KoreVault.CreditReconciliation/Controllers/CreditSyncController.cs`

**Purpose:** REST API endpoints for patch operations.

---

## API Endpoints

### Transaction Display Management

#### Get Transaction Display
```http
GET /api/transactiondisplay/{transactionId}
```

**Response:**
```json
{
  "transactionId": "TXN-001",
  "displayMode": "SWIFT-Compatible View",
  "origin": "Internal Ledger Mirror (Non-SWIFT)",
  "swift_Status": "Simulated",
  "ledger_Settlement": "Verified",
  "auditTrail": "On-chain + Database Verified",
  "transparencyFlag": true,
  "complianceNote": "This transaction is displayed in SWIFT-compatible format but was not transmitted through SWIFTNet...",
  "lastAuditUpdate": "2025-10-14T09:22:00Z"
}
```

#### Get SWIFT-Compatible View
```http
GET /api/transactiondisplay/{transactionId}/swift-view
```

#### Apply SWIFT Transparency Patch
```http
POST /api/transactiondisplay/{transactionId}/apply-swift-transparency
```

**Response:**
```json
{
  "success": true,
  "message": "SWIFT transparency patch applied successfully",
  "transactionDisplay": { ... },
  "timestamp": "2025-10-14T09:22:00Z"
}
```

#### Verify Display Integrity
```http
POST /api/transactiondisplay/{transactionId}/verify-integrity
```

#### Batch Apply SWIFT Transparency
```http
POST /api/transactiondisplay/batch-apply-swift-transparency
Content-Type: application/json

["TXN-001", "TXN-002", "TXN-003"]
```

### Credit Sync Operations

#### Verify Ledger Transaction
```http
GET /api/creditsync/verify/{transactionId}?deepCheck=true
```

**Response:**
```json
{
  "success": true,
  "message": "Transaction verified successfully",
  "transactionId": "ETH-CR-00342",
  "state": "confirmed",
  "confirmations": 15,
  "settlementStatus": "SETTLED",
  "ledgerHash": "a3f8bc9d...",
  "verifiedAt": "2025-10-14T09:22:00Z",
  "details": {
    "currency": "ETH",
    "amount": 1.5,
    "verification_hash": "d4e9ca2f..."
  }
}
```

#### Get Daemon Status
```http
GET /api/creditsync/status
```

**Response:**
```json
{
  "isRunning": true,
  "status": "RUNNING",
  "lastSync": "2025-10-14T09:15:00Z",
  "pendingTransactions": 3,
  "failedTransactions": 0,
  "safeMode": false,
  "tableLocked": false,
  "statusCheckedAt": "2025-10-14T09:22:00Z"
}
```

#### Lock Credit Ledger Table
```http
POST /api/creditsync/lock-table
```

#### Unlock Credit Ledger Table
```http
POST /api/creditsync/unlock-table
```

#### Restart Daemon
```http
POST /api/creditsync/restart?safeMode=true
```

#### Resume AI Feed
```http
POST /api/creditsync/resume-ai-feed
```

#### Execute Full Recovery Workflow
```http
POST /api/creditsync/recovery-workflow
Content-Type: application/json

{
  "transactionId": "ETH-CR-00342"
}
```

**Response:**
```json
{
  "message": "Credit sync recovery workflow completed successfully",
  "transaction_id": "ETH-CR-00342",
  "phases_completed": 6,
  "results": [
    { "phase": 1, "action": "lock-table", "success": true },
    { "phase": 2, "action": "restart-daemon", "success": true },
    { "phase": 3, "action": "verify-ledger", "success": true, "state": "confirmed", "settlement_status": "SETTLED" },
    { "phase": 4, "action": "resume-ai-feed", "success": true },
    { "phase": 5, "action": "unlock-table", "success": true },
    { "phase": 6, "action": "check-status", "success": true, "daemon_status": {...} }
  ],
  "final_status": { ... },
  "timestamp": "2025-10-14T09:22:00Z"
}
```

---

## Deployment Instructions

### Prerequisites

- .NET 9.0 SDK
- Python 3.10+
- PostgreSQL 16
- Azure Kubernetes Service (AKS) cluster: akskoreneet
- Azure Container Registry: korenetsacr.azurecr.io

### Step 1: Build and Deploy Python Orchestrator

```bash
# Make script executable
chmod +x koreops_full_integrity_patch_v1.py

# Create log directory
sudo mkdir -p /var/log/koreops
sudo chown -R $USER:$USER /var/log/koreops

# Run patch orchestrator
python3 koreops_full_integrity_patch_v1.py

# Check results
cat /tmp/koreops_integrity_patch_result.json
```

### Step 2: Build and Deploy .NET Services

```bash
cd /home/ubuntu/repos/KoreNet

# Build KoreNet.API with new TransactionDisplay controller
dotnet build KoreNet.API/KoreNet.API.csproj --configuration Release

# Build KoreVault.CreditReconciliation with new CreditSync controller
dotnet build KoreVault.CreditReconciliation/KoreVault.CreditReconciliation.csproj --configuration Release

# Build Common.Fabric with new models and services
dotnet build Common.Fabric/Common.Fabric.csproj --configuration Release
```

### Step 3: Build Docker Images

```bash
# Build KoreNet.API image
docker build -t korenetsacr.azurecr.io/korenet/korenet-api:77777.7.7 \
  -f KoreNet.API/Dockerfile .

# Build KoreVault.CreditReconciliation image
docker build -t korenetsacr.azurecr.io/korenet/korevault-credit-reconciliation:77777.7.7 \
  -f KoreVault.CreditReconciliation/Dockerfile .

# Push images
docker push korenetsacr.azurecr.io/korenet/korenet-api:77777.7.7
docker push korenetsacr.azurecr.io/korenet/korevault-credit-reconciliation:77777.7.7
```

### Step 4: Deploy to AKS

```bash
# Get AKS credentials
az aks get-credentials --resource-group korenetprod --name akskoreneet

# Deploy via Helm umbrella chart
cd Infrastructure/helm/korenet-umbrella

helm upgrade --install korenet . \
  --namespace korenet \
  --set global.version=77777.7.7 \
  --set korenet-api.image.tag=77777.7.7 \
  --set korevault-credit-reconciliation.image.tag=77777.7.7 \
  --set korevault-credit-reconciliation.enabled=true \
  --wait --timeout 10m

# Verify deployment
kubectl get pods -n korenet | grep -E "korenet-api|korevault-credit"
```

### Step 5: Verify Installation

```bash
# Test TransactionDisplay endpoint
curl -X POST https://api.korenet.cloud/api/transactiondisplay/TEST-TXN-001/apply-swift-transparency \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN"

# Test CreditSync status endpoint
curl https://api.korenet.cloud/api/creditsync/status \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN"

# Execute full recovery workflow
curl -X POST https://api.korenet.cloud/api/creditsync/recovery-workflow \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"transactionId": "ETH-CR-00342"}'
```

---

## Verification & Rollback

### Verification Mechanisms

1. **Hash Verification**
   - Algorithm: SHA256
   - Target Files: swift_display_patch_layer, credit_sync_daemon_log
   - Auto-generate hash: Enabled
   - Verify after execution: Enabled

2. **Ledger Verification**
   - Transaction ID: ETH-CR-00342
   - Expected State: Verified
   - Recheck Interval: 20 seconds
   - Max Retries: 3

### Rollback Configuration

**Auto-Rollback Enabled:** Yes

**Rollback Conditions:**
- HashVerificationFailed
- LedgerVerificationTimeout
- DaemonRestartError

**Rollback Actions:**
1. restore_previous_display_fields
2. koreops daemon rollback credit-sync
3. koreops db unlock-table credit_ledger
4. log 'Rollback executed due to verification failure'

### Manual Rollback

If auto-rollback fails or manual intervention is required:

```bash
# Unlock credit ledger
curl -X POST https://api.korenet.cloud/api/creditsync/unlock-table \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN"

# Restart daemon in safe mode
curl -X POST "https://api.korenet.cloud/api/creditsync/restart?safeMode=true" \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN"

# Check audit trail
cat /var/log/koreops/integrity_patch.log | grep "ROLLBACK"
```

---

## Audit Trail

**Enable Logging:** Yes

**Log Location:** `/var/log/koreops/integrity_patch.log`

**Include Command Output:** Yes

**Hash Each Event:** Yes

**Event Types Logged:**
- SWIFT_DISPLAY_LAYER_UPDATE
- CREDIT_SYNC_DAEMON_RESTART
- LEDGER_VERIFICATION
- HASH_VERIFICATION
- ROLLBACK_EXECUTED
- AI_FEED_RESUMED

**Audit Trail Format:**
```json
{
  "event_type": "SWIFT_DISPLAY_LAYER_UPDATE",
  "timestamp": "2025-10-14T09:22:00Z",
  "details": {
    "file": "/tmp/swift_display_patch_layer.json",
    "status": "completed"
  },
  "include_command_output": true,
  "event_hash": "a3f8bc9d7e4f1a2b5c8d9e0f..."
}
```

---

## Monitoring & Troubleshooting

### Health Checks

```bash
# Check KoreNet API health
kubectl get pods -n korenet -l app=korenet-api

# Check CreditReconciliation health
kubectl get pods -n korenet -l app=korevault-credit-reconciliation

# View logs
kubectl logs -n korenet deployment/korenet-api --tail=100
kubectl logs -n korenet deployment/korevault-credit-reconciliation --tail=100
```

### Common Issues

#### Issue 1: SWIFT Transparency Patch Not Applied

**Symptoms:** TransactionDisplay shows old values, no transparency fields

**Solution:**
```bash
# Verify service is running
kubectl get svc -n korenet korenet-api

# Check logs for errors
kubectl logs -n korenet deployment/korenet-api | grep "TransactionDisplay"

# Manually apply patch
curl -X POST https://api.korenet.cloud/api/transactiondisplay/{txId}/apply-swift-transparency
```

#### Issue 2: Credit Sync Daemon Not Restarting

**Symptoms:** Daemon status shows "ERROR" or "NOT_RUNNING"

**Solution:**
```bash
# Check daemon status
curl https://api.korenet.cloud/api/creditsync/status

# Execute recovery workflow
curl -X POST https://api.korenet.cloud/api/creditsync/recovery-workflow \
  -H "Content-Type: application/json" \
  -d '{"transactionId": "ETH-CR-00342"}'

# Check audit logs
kubectl logs -n korenet deployment/korevault-credit-reconciliation | grep "CREDIT_SYNC"
```

#### Issue 3: Hash Verification Failed

**Symptoms:** Patch execution fails at hash verification phase

**Solution:**
```bash
# Check integrity patch result
cat /tmp/koreops_integrity_patch_result.json

# Review audit trail
cat /var/log/koreops/integrity_patch.log | grep "HASH_VERIFICATION"

# Manually verify hashes
python3 -c "import hashlib; print(hashlib.sha256(open('/tmp/swift_display_patch_layer.json', 'rb').read()).hexdigest())"
```

---

## Support

For issues or questions:
- **Email:** ops@korenet.cloud
- **Documentation:** https://docs.korenet.cloud
- **Teams:** #koreops-support

## License

© 2024-2025 Kore Collective Pty Ltd. All rights reserved.

---

## Appendix: Complete Workflow

```mermaid
graph TD
    A[Start] --> B[Update SWIFT Display Layer]
    B --> C{Hash Verification}
    C -->|Failed| D[Auto-Rollback]
    C -->|Success| E[Restart Credit-Sync Daemon]
    E --> F{Daemon Status Check}
    F -->|Failed| D
    F -->|Success| G[Verify Ledger Transaction]
    G --> H{Ledger Verification}
    H -->|Failed| D
    H -->|Success| I[Resume AI Feed]
    I --> J[Unlock Tables]
    J --> K[Generate Audit Report]
    K --> L[Complete]
    D --> M[Log Rollback]
    M --> N[Manual Intervention Required]
```

**Integrity Hash:** `auto_generate`
