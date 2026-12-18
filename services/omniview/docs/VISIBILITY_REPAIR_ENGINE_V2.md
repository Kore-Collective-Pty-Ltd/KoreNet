# Universal Visibility Repair Engine v2

## Overview

The Universal Visibility Repair Engine v2 is a production-ready system for detecting and repairing "credited but invisible" transactions across all banks, vaults, rails, and ledgers in the KoreNet ecosystem. This engine ensures that all financial transactions are properly reflected in front-end and reporting layers.

## Architecture

The Visibility Repair Engine operates across multiple layers of the KoreNet infrastructure:

### Data Sources
- **SettlementTransactionEntity**: Tracks settled transactions with GL posting status
- **VaultForcedCreditEntity**: Tracks forced credits with visibility states
- **StagedTransactionEntity**: Tracks transactions in staging before commitment
- **Bank Events**: External bank credit notifications

### APO Visibility Pipeline
Transactions flow through the following visibility states:
1. **VISIBLE**: Transaction is visible in the system
2. **DEPENDABLE**: Transaction has been validated
3. **AVAILABLE**: Transaction is available for use
4. **SPENDABLE**: Transaction is fully spendable

### Hold States
The system handles various hold states that may affect visibility:
- `fraud_pending`: Transaction under fraud investigation
- `aml_hold`: AML compliance hold
- `internal_review`: Internal review pending
- `settlement_only`: Settlement-only mode
- `ledger_premerge`: Ledger pre-merge state
- `treasury_restriction`: Treasury restriction applied

## Components

### 1. AuditVisibilityRepairEntity
Database entity for tracking all visibility repair operations with immutable audit trail.

**Location**: `Fabric.Data/Entities/AuditVisibilityRepairEntity.cs`

**Key Fields**:
- `RepairJobId`: Unique identifier for the repair job
- `OperationType`: Type of repair operation performed
- `TargetEntityType`: Type of entity being repaired
- `KoreId`, `Uetr`, `VaultId`: Transaction identifiers
- `PreviousState`, `NewState`: State transition tracking
- `IdempotencyKey`: Ensures idempotent operations
- `KoreChainAnchorHash`: Blockchain anchor for audit trail

### 2. UniversalVisibilityRepairService
Main service implementing the repair logic.

**Location**: `OmniView.Module/Services/UniversalVisibilityRepairService.cs`

**Key Methods**:
- `ExecuteFullRepairAsync`: Main entry point for full repair
- `DetectInvisibleCreditsAsync`: Detects credited but invisible transactions
- `CorrelateCreditsAsync`: Correlates credits with KoreID, UETR, vault, beneficiary
- `ExecuteRepairsAsync`: Executes idempotent repair operations
- `AnchorRepairedStatesAsync`: Anchors repairs to KoreChain
- `GenerateBankOfficerReportsAsync`: Generates PDF reports per institution

### 3. UniversalVisibilityRepairController
REST API controller for the repair service.

**Location**: `OmniView.Module/Controllers/UniversalVisibilityRepairController.cs`

**Endpoints**:
- `POST /api/v1/omniview/visibility-repair/execute`: Execute full repair
- `POST /api/v1/omniview/visibility-repair/detect`: Detect invisible credits
- `POST /api/v1/omniview/visibility-repair/correlate`: Correlate credits
- `POST /api/v1/omniview/visibility-repair/repair`: Execute repairs
- `POST /api/v1/omniview/visibility-repair/anchor`: Anchor to KoreChain
- `POST /api/v1/omniview/visibility-repair/bank-officer-reports`: Generate reports
- `GET /api/v1/omniview/visibility-repair/bank-officer-reports/{bankCode}/pdf`: Download PDF
- `POST /api/v1/omniview/visibility-repair/krpt-trigger`: Register KRPT trigger
- `POST /api/v1/omniview/visibility-repair/krpt-execute/{triggerId}`: Execute from KRPT
- `GET /api/v1/omniview/visibility-repair/health`: Health check

## Usage

### Execute Full Repair

```bash
curl -X POST https://api.korenet.cloud/api/v1/omniview/visibility-repair/execute \
  -H "Content-Type: application/json" \
  -d '{
    "bankCode": "JPMC",
    "vaultId": "KV-MASTER-01",
    "fromDate": "2025-01-01T00:00:00Z",
    "toDate": "2025-12-06T23:59:59Z",
    "operatorId": "SYSTEM",
    "operatorName": "Universal Visibility Repair Engine v2",
    "generateBankOfficerReports": true,
    "registerKRPTTrigger": false
  }'
```

### Detect Invisible Credits Only

```bash
curl -X POST https://api.korenet.cloud/api/v1/omniview/visibility-repair/detect \
  -H "Content-Type: application/json" \
  -d '{
    "bankCode": "WISE",
    "fromDate": "2025-11-01T00:00:00Z",
    "toDate": "2025-12-06T23:59:59Z"
  }'
```

### Register KRPT Trigger for Scheduled Execution

```bash
curl -X POST https://api.korenet.cloud/api/v1/omniview/visibility-repair/krpt-trigger \
  -H "Content-Type: application/json" \
  -d '{
    "scheduleCron": "0 0 * * *",
    "generateBankOfficerReports": true
  }'
```

## Detection Logic

The engine detects invisible credits through four detection queries:

### 1. Settlement Invisible Credits
Transactions in `settlement_transactions` where:
- `status = 'settled'`
- `gl_posted = false`

### 2. Forced Credit Invisible
Transactions in `vault_forced_credits` where:
- `status = 'POSTED'`
- `visibility_status != 'VISIBLE'` OR `is_spendable = false`

### 3. Staged Invisible Credits
Transactions in `staged_transactions` where:
- `state = 'Committed'`
- No corresponding visible ledger entry

### 4. Unmatched Bank Credits
Bank credit events without matching visible ledger entries.

## Repair Actions

The engine supports multiple repair actions:

| Action | Description |
|--------|-------------|
| `POST_GL_AND_UPDATE_VISIBILITY` | Post to GL and update visibility status |
| `UPDATE_VISIBILITY_STATUS` | Update visibility status only |
| `CREATE_LEDGER_ENTRY_AND_POST_GL` | Create missing ledger entry and post |
| `SYNC_VAULT_BALANCE` | Synchronize vault balance |
| `REBUILD_INDEX` | Rebuild visibility index |
| `FIX_BENEFICIARY_JOIN` | Fix broken beneficiary joins |

## Idempotency

All repair operations are idempotent:
- Each repair generates a unique `IdempotencyKey` based on transaction details
- Before executing a repair, the system checks for existing repairs with the same key
- If already repaired, the operation is skipped and marked as `WasAlreadyRepaired`

## Audit Trail

All operations are logged to the `audit_visibility_repairs` table with:
- Timestamps for creation and completion
- Operator identification (ID, name, role)
- Previous and new states
- SQL executed and affected rows
- KoreChain anchor hash for blockchain verification
- ULL broadcast ID for system-wide notification

## Integration with Sentinel KRPT

The engine integrates with Sentinel KRPT triggers for:
- Scheduled daily/weekly/monthly repairs
- Event-driven repairs based on system alerts
- Manual operator-initiated repairs

### KRPT Trigger Configuration

```json
{
  "triggerId": "KRPT-UVR-20251206-abc123",
  "triggerType": "VisibilityRepair",
  "name": "Universal Visibility Repair - Scheduled",
  "cronExpression": "0 0 * * *",
  "parameters": {
    "BankCode": "",
    "VaultId": "",
    "GenerateBankOfficerReports": true
  },
  "targetSystems": ["FABRIC_DATA", "KORELEDGER", "OMNIVIEW", "ULL"]
}
```

## Bank Officer Reports

The engine generates bank-officer style PDF reports per institution containing:
- Summary of repairs performed
- Total amounts by currency
- Detailed repair records
- Compliance information
- Audit trail references

## Supported Banks and Institutions

- JPM Chase
- Wise
- VX Financial
- KoreVault
- ABSA
- FNB
- Emirates Islamic
- Standard Bank
- Capitec
- NCBA Uganda
- Wells Fargo

## Supported Currencies

- EUR, USD, ZAR (Fiat)
- USDT, USDC (Stablecoins)
- BTC, ETH, BNB, SOL (Cryptocurrency)

## Configuration

The service is configured via `appsettings.json`:

```json
{
  "OmniView": {
    "FabricDataEndpoint": "https://fabric-data.korenet.cloud",
    "KRPTEndpoint": "https://krpt.korenet.cloud"
  }
}
```

## Error Handling

The engine implements comprehensive error handling:
- All errors are logged with full context
- Failed repairs are marked with error messages
- Partial failures don't abort the entire job
- Retry logic for transient failures

## Performance Considerations

- Batch processing for large transaction sets
- Parallel correlation of credits
- Indexed queries on key fields (KoreId, Uetr, VaultId)
- Caching of bank connections and vault details

## Security

- All operations require authentication (AllowAnonymous for internal KRPT triggers)
- Audit trail provides non-repudiation
- KoreChain anchoring provides immutable proof
- Operator identification required for all repairs

## Deployment Runbook

### Step 1: Apply Database Migration

**Option A: Using EF Core (recommended)**
```bash
cd ~/repos/KoreNet
dotnet ef database update --project Fabric.Data/Fabric.Data.csproj --startup-project KoreNet.API/KoreNet.API.csproj
```

**Option B: Direct SQL (if dotnet-ef unavailable)**
```bash
# Connect to your PostgreSQL database and run:
psql -h <DB_HOST> -U <DB_USER> -d <DB_NAME> -f Fabric.Data/Migrations/CreateAuditVisibilityRepairsTable.sql
```

**Option C: Using psql directly**
```sql
-- Run the contents of Fabric.Data/Migrations/CreateAuditVisibilityRepairsTable.sql
-- This creates the audit_visibility_repairs table with all indexes
```

### Step 2: Verify Migration

```sql
-- Verify table exists
SELECT * FROM audit_visibility_repairs LIMIT 1;

-- Verify indexes
SELECT indexname FROM pg_indexes WHERE tablename = 'audit_visibility_repairs';
```

### Step 3: Execute Full Visibility Repair

```bash
curl -X POST https://<OMNIVIEW_BASE_URL>/api/v1/omniview/visibility-repair/execute \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <TOKEN>" \
  -d '{
    "operatorId": "SYSTEM",
    "operatorName": "Universal Visibility Repair Engine v2",
    "generateBankOfficerReports": true
  }'
```

### Step 4: Verify Repairs

```sql
-- Check repair audit trail
SELECT 
    repair_job_id,
    operation_type,
    target_entity_type,
    COUNT(*) as repair_count,
    SUM(CASE WHEN success THEN 1 ELSE 0 END) as successful,
    SUM(CASE WHEN NOT success THEN 1 ELSE 0 END) as failed
FROM audit_visibility_repairs
GROUP BY repair_job_id, operation_type, target_entity_type
ORDER BY MAX(created_at) DESC;
```

### Troubleshooting

**Migration fails with "relation already exists"**
The table already exists. This is safe to ignore if the schema matches.

**dotnet-ef not found**
Install with: `dotnet tool install --global dotnet-ef`

**Connection string issues**
Ensure `appsettings.json` or environment variables contain valid PostgreSQL connection string.

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 2.0.0 | 2025-12-06 | Initial release of Universal Visibility Repair Engine v2 |
| 1.0.0 | 2025-01-01 | Legacy visibility repair (deprecated) |
