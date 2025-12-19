# Global GAPA Suite - Implementation Notes

## Version: 7.7.77.7.7

## Overview

The Global GAPA (Global Available Pending Outstanding) Suite is a comprehensive treasury operations automation and ledger integrity system for KoreNet. It provides visibility into fund states and enables automated release operations with full audit trails.

## Architecture

### Component Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Global GAPA Suite v7.7.77.7.7                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │  GapaPatchCore  │───▶│ SentinelRelease │───▶│   Directive     │         │
│  │    (Library)    │    │   (Trigger)     │    │  (Generator)    │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│           │                      │                      │                   │
│           ▼                      ▼                      ▼                   │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   Integrity     │    │   Logic App     │    │   Dashboard     │         │
│  │   Monitor       │    │   Workflow      │    │   API           │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### File Structure

```
Common.Fabric/GAPA/
├── GapaPatchCore.cs              # Core patch library (8 functions)
├── SentinelGlobalGapaRelease.cs  # Single-shot trigger wrapper
├── GlobalFinalReleaseDirective.cs # Directive template generator
├── PostReleaseIntegrityMonitor.cs # Watchdog for released transactions
├── GapaOperationsController.cs   # Dashboard API endpoints
├── gapa-openapi.yaml             # OpenAPI specification
├── IMPLEMENTATION_NOTES.md       # This file
└── RUNBOOK.md                    # Operational runbook

Infrastructure/azure-logic-apps/
├── gapa-release-workflow.json    # Azure Logic App workflow
└── DEPLOYMENT_NOTES.md           # Logic App deployment guide
```

## Core Components

### 1. GapaPatchCore (GapaPatchCore.cs)

The core library providing 8 patch functions plus a full sequence executor:

| Function | Purpose | Failure Code |
|----------|---------|--------------|
| DetectContext | Determines region, correspondent, idempotency key | CONTEXT_DETECTION_FAILED |
| PatchGovernance | Clears ComplianceHold, EDDFlag, LVTReview, CreditAuthorityPending | GOV_PATCH_FAILED |
| PatchAttribution | Reclassifies ledger bucket to CustomerAvailableBalance | ATTR_PATCH_FAILED |
| PatchPosting | Forces posting to realtime if deferred | POST_PATCH_FAILED |
| PatchCorrespondentAck | Binds GlobalOpId to correspondent internal ref | CORR_PATCH_FAILED |
| PatchUtilisation | Lifts temporary utilisation caps | UTIL_PATCH_FAILED |
| EnforceFinalState | Sets FundState to VISIBLE\|AVAILABLE\|SPENDABLE | FINAL_STATE_FAILED |
| BuildEvidencePack | Creates pre/post snapshots, deltas, hash, timestamps | EVIDENCE_BUILD_FAILED |
| ExecuteFullPatchSequence | Runs all patches sequentially | (returns first failure) |

**Key Features:**
- All functions emit structured logs via ILogger
- All functions capture before/after snapshots
- All functions return explicit failure codes
- Idempotency key computed as SHA256(GlobalOperationId|LedgerId|AccountId)

### 2. SentinelGlobalGapaRelease (SentinelGlobalGapaRelease.cs)

Single-shot trigger wrapper with idempotency protection:

**Flow:**
1. Compute idempotencyKey = SHA256(GLOBAL_OPERATION_ID|LEDGER_ID|ACCOUNT_ID)
2. Check if idempotencyKey already completed → return ALREADY_PROCESSED
3. Acquire processing lock (SemaphoreSlim) to prevent race conditions
4. Execute full GAPA patch sequence
5. If success → LOCK_TRIGGER, store completion record, return RELEASE_CONFIRMED + confirmation hash
6. If failure → return BLOCKING_FLAG + evidence pointers

**Thread Safety:**
- Uses ConcurrentDictionary for completion tracking
- Uses SemaphoreSlim for per-operation locking
- Prevents double-fire through idempotency checks

### 3. GlobalFinalReleaseDirective (GlobalFinalReleaseDirective.cs)

Template renderer for bank-ops-ready directives:

**Output Formats:**
- Text (plain text, suitable for email/ticket copy-paste)
- HTML (PDF-renderable with CSS styling)
- Email (formatted for email distribution)

**Content Sections:**
- Directive header with Kore Collective letterhead
- Operation details (GlobalOperationId, LedgerId, AccountId, Currency, Region, Correspondent)
- Status summary (Governance, Compliance, Ledger, Posting, Correspondent, Utilisation, FinalState)
- Evidence trail (EvidencePackId, EvidenceHash)
- Authorization section with required signatories:
  - BW Maiden Governor
  - Kore Society Sovereign DAO Cooperative
  - General Benjii
  - Notary Public

### 4. PostReleaseIntegrityMonitor (PostReleaseIntegrityMonitor.cs)

Watchdog for monitoring released transactions:

**Monitored Anomalies:**
| Anomaly Type | Description | Severity |
|--------------|-------------|----------|
| LEDGER_BUCKET_CHANGED | Ledger bucket reclassified after release | CRITICAL |
| COMPLIANCE_FLAG_REINTRODUCED | Compliance flag re-applied after clearing | HIGH |
| UTILISATION_CAP_APPLIED | Utilisation cap re-applied after lifting | MEDIUM |
| POSTING_REVERSED | Posting reversed after realtime confirmation | CRITICAL |
| CORRESPONDENT_REJECTED | Correspondent rejected after acknowledgment | HIGH |

**On Anomaly Detection:**
- freezeRegression = true (prevents further changes)
- alertSentinel = true (notifies Sentinel monitoring)
- produceDeltaReport = true (generates change report)
- requireHumanOverrideToRehold = true (requires manual intervention)

**Monitoring Modes:**
- Single check: `MonitorReleasedTransactionAsync()`
- Continuous monitoring: `StartContinuousMonitoringAsync()` with configurable interval

### 5. GapaOperationsController (GapaOperationsController.cs)

Dashboard API endpoints for the "Run & Report" tile:

| Endpoint | Method | Description |
|----------|--------|-------------|
| /api/ops/gapa/{globalOperationId} | GET | Get operation status and tile data |
| /api/ops/gapa/{globalOperationId}/run | POST | Execute GAPA release (calls Sentinel) |
| /api/ops/gapa/{globalOperationId}/evidence | GET | Get evidence pack |
| /api/ops/gapa/{globalOperationId}/directive | GET | Generate release directive |
| /api/ops/gapa/{globalOperationId}/integrity | GET | Get integrity monitoring status |
| /api/ops/gapa/{globalOperationId}/lock | POST | Lock trigger and confirm |
| /api/ops/gapa/patch/{patchType} | POST | Execute individual patch |
| /api/ops/gapa/enforce/final-state | POST | Enforce final state |

### 6. Azure Logic App Workflow (gapa-release-workflow.json)

HTTP-triggered workflow equivalent to Sentinel trigger:

**Flow:**
1. Validate inputs (schema validation)
2. Initialize TraceId and IdempotencyKey
3. Check idempotency via API call
4. If already processed → return 409 ALREADY_PROCESSED
5. Execute patches sequentially (Governance → Attribution → Posting → CorrespondentAck → Utilisation → FinalState)
6. Lock trigger and confirm
7. Return 200 RELEASE_CONFIRMED
8. Log to Application Insights

**Security:**
- Uses Managed Identity for authentication
- Secrets stored in Azure Key Vault
- All actions logged to Application Insights

## Fund States

The GAPA Suite manages the following fund states:

| State | Description |
|-------|-------------|
| PENDING | Transaction initiated, not yet processed |
| VISIBLE | Transaction visible in system, not yet available |
| DEPENDABLE | Transaction confirmed, can be depended upon |
| AVAILABLE | Funds available for use |
| SPENDABLE | Funds fully released and spendable |

## Governance Flags

The following governance flags are managed by the suite:

| Flag | Description |
|------|-------------|
| ComplianceHold | Transaction held for compliance review |
| EDDFlag | Enhanced Due Diligence required |
| LVTReview | Large Value Transaction review required |
| CreditAuthorityPending | Credit authority approval pending |

## Region Detection

Regions are automatically detected based on currency:

| Currency | Region |
|----------|--------|
| EUR | EMEA |
| GBP | EMEA |
| CHF | EMEA |
| USD | AMERICAS |
| CAD | AMERICAS |
| MXN | AMERICAS |
| ZAR | AFRICA |
| NGN | AFRICA |
| KES | AFRICA |
| JPY | APAC |
| CNY | APAC |
| HKD | APAC |
| SGD | APAC |
| AUD | APAC |

## Correspondent Mapping

Correspondents are automatically assigned based on region:

| Region | Default Correspondent |
|--------|----------------------|
| EMEA | HSBC |
| AMERICAS | JPMorgan |
| APAC | Standard Chartered |
| AFRICA | Standard Bank |

## Dependencies

### Required Services

- `ILogger<T>` - Structured logging
- `IAuditTrail` - Audit trail logging
- `IUniversalLickService` - LICK authentication (optional)

### NuGet Packages

- Microsoft.Extensions.Logging
- System.Security.Cryptography (for SHA256)

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| GAPA_API_BASE_URL | Base URL for GAPA API | https://api.korenet.cloud |
| GAPA_LOG_LEVEL | Logging level | Information |
| GAPA_MONITORING_INTERVAL | Continuous monitoring interval (ms) | 60000 |

### App Settings

```json
{
  "Gapa": {
    "ApiBaseUrl": "https://api.korenet.cloud",
    "LogLevel": "Information",
    "MonitoringInterval": 60000,
    "EnableContinuousMonitoring": true
  }
}
```

## Error Codes

| Code | Description | Resolution |
|------|-------------|------------|
| CONTEXT_DETECTION_FAILED | Failed to detect context | Check inputs |
| GOV_PATCH_FAILED | Governance patch failed | Review compliance flags |
| ATTR_PATCH_FAILED | Attribution patch failed | Check ledger bucket |
| POST_PATCH_FAILED | Posting patch failed | Verify posting status |
| CORR_PATCH_FAILED | Correspondent ack failed | Check correspondent system |
| UTIL_PATCH_FAILED | Utilisation patch failed | Review utilisation caps |
| FINAL_STATE_FAILED | Final state enforcement failed | Check fund state |
| EVIDENCE_BUILD_FAILED | Evidence pack build failed | Check audit trail |
| ALREADY_PROCESSED | Operation already processed | Use existing confirmation |
| BLOCKED | Operation blocked | Review blocking reasons |

## Testing

### Unit Tests

```csharp
[Fact]
public async Task ExecuteReleaseAsync_NewOperation_ReturnsReleaseConfirmed()
{
    // Arrange
    var inputs = new GapaInputs
    {
        GlobalOperationId = "GOP-TEST-001",
        LedgerId = "LEDGER-001",
        AccountId = "ACCOUNT-001",
        Currency = "EUR"
    };

    // Act
    var result = await _sentinelRelease.ExecuteReleaseAsync(inputs);

    // Assert
    Assert.Equal(SentinelGapaReleaseStatus.RELEASE_CONFIRMED, result.Status);
    Assert.NotEmpty(result.ConfirmationHash);
}

[Fact]
public async Task ExecuteReleaseAsync_DuplicateOperation_ReturnsAlreadyProcessed()
{
    // Arrange
    var inputs = new GapaInputs { ... };
    await _sentinelRelease.ExecuteReleaseAsync(inputs); // First call

    // Act
    var result = await _sentinelRelease.ExecuteReleaseAsync(inputs); // Second call

    // Assert
    Assert.Equal(SentinelGapaReleaseStatus.ALREADY_PROCESSED, result.Status);
}
```

### Integration Tests

```bash
# Test GAPA release endpoint
curl -X POST https://api.korenet.cloud/api/ops/gapa/GOP-TEST-001/run \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "ledgerId": "LEDGER-001",
    "accountId": "ACCOUNT-001",
    "currency": "EUR"
  }'

# Expected response (success):
# {
#   "status": "RELEASE_CONFIRMED",
#   "confirmationHash": "abc123...",
#   "evidencePackId": "EVD-GOP-TEST-001-..."
# }

# Expected response (duplicate):
# HTTP 409
# {
#   "status": "ALREADY_PROCESSED",
#   "message": "This GAPA release has already been processed"
# }
```

## Performance Considerations

- Idempotency checks use in-memory ConcurrentDictionary (consider Redis for distributed deployments)
- Processing locks use SemaphoreSlim with 1 permit per operation
- Evidence packs are generated synchronously (consider async background processing for large volumes)
- Continuous monitoring should use appropriate intervals to avoid overloading the system

## Security Considerations

- All operations require JWT authentication
- LICK signatures recommended for high-value operations
- Audit trail captures all state changes
- Evidence packs include cryptographic hashes for integrity verification
- Directive documents require 4 signatories for authorization

## Deployment

See `RUNBOOK.md` for deployment procedures and `Infrastructure/azure-logic-apps/DEPLOYMENT_NOTES.md` for Logic App deployment.

---

**Document Version**: 7.7.77.7.7
**Last Updated**: 2025-12-19
**Author**: KoreNet Treasury Operations Division
