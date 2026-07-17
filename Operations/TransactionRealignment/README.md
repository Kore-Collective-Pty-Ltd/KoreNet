# KoreNet Transaction Realignment System

## Overview

The KoreNet Transaction Realignment System is a comprehensive operational toolkit designed to identify, diagnose, and repair transactions that are stuck in intermediate states or require reconciliation. This system has been specifically adapted for the KoreNet architecture, database schema, and API endpoints.

## Architecture

### Database Schema

The realignment system works with the following KoreNet database tables:

- **settlement_transactions** - Primary settlement transaction records with GL posting tracking
- **StagedTransactions** - Two-phase commit transactions in prepared/committed/aborted states
- **card_transactions** - Card-based payment transactions with settlement status
- **Vaults** - Vault records for GL account mapping and balance reconciliation

### Components

1. **SQL Diagnostic Queries** (`sql/01_diagnostic_queries.sql`)
   - Read-only analysis of transaction states
   - Identifies candidates for realignment
   - Provides summary statistics and error analysis

2. **Backup Snapshot** (`sql/02_backup_snapshot.sql`)
   - Creates safety snapshots before any modifications
   - Backs up all affected transaction records
   - Maintains metadata for rollback capability

3. **GL Account Mapping Repair** (`sql/03_mapping_repair.sql`)
   - Repairs missing GL account mappings
   - Uses vault type, jurisdiction, and currency for mapping
   - Supports default mappings for all KoreNet vault types

4. **Mark Pending Realignment** (`sql/04_mark_pending_realignment.sql`)
   - Adds realignment tracking columns
   - Creates realignment queue table
   - Marks transactions for processing with priority levels

5. **API Trigger Script** (`scripts/trigger_realignment_api.py`)
   - Python client for KoreNet realignment API
   - Batch processing with rate limiting
   - Supports dry-run and production modes

6. **Orchestration Script** (`scripts/orchestrate_realignment.sh`)
   - Master workflow orchestration
   - Executes all steps in correct sequence
   - Comprehensive logging and error handling

## Prerequisites

### System Requirements

- PostgreSQL client (`psql`)
- Python 3.7+ with `requests` library
- `jq` for JSON processing
- `curl` for API connectivity testing

### Database Access

```bash
export DB_HOST="your-postgres-host"
export DB_USER="postgres"
export DB_NAME="fabricdb"
export DB_PASSWORD="your-db-password"
```

### KoreNet API Access

```bash
export KORENET_API_URL="https://api.korenet.cloud/api"
export KORENET_PROD_TOKEN="your-production-token"
```

The production token should include the following permissions:
- `korevault.write`
- `transfers.read`
- `transfers.write`
- `settlement.realign`

### Python Dependencies

```bash
pip install requests psycopg2-binary
```

## Usage

### Quick Start - Full Orchestration

The recommended approach is to use the master orchestration script:

```bash
# 1. Set environment variables
export KORENET_PROD_TOKEN="your-token"
export DB_PASSWORD="your-db-password"

# 2. Run in dry-run mode first
cd /path/to/KoreNet/Operations/TransactionRealignment
./scripts/orchestrate_realignment.sh dry-run

# 3. Review the logs and output

# 4. Run in production mode
./scripts/orchestrate_realignment.sh apply
```

### Step-by-Step Manual Execution

If you need to run individual steps:

#### Step 1: Diagnostics

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME \
  -f sql/01_diagnostic_queries.sql \
  > diagnostics_output.txt
```

Review the output to understand:
- Transaction status distribution
- Candidates for realignment
- Missing GL account mappings
- Error patterns

#### Step 2: Create Backup

```bash
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
psql -h $DB_HOST -U $DB_USER -d $DB_NAME \
  -v ts="$TIMESTAMP" \
  -f sql/02_backup_snapshot.sql
```

This creates backup tables:
- `settlement_transactions_backup_TIMESTAMP`
- `staged_transactions_backup_TIMESTAMP`
- `card_transactions_backup_TIMESTAMP`
- `vaults_backup_TIMESTAMP`

#### Step 3: Repair GL Account Mappings

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME \
  -f sql/03_mapping_repair.sql
```

This will:
- Create default GL mapping table
- Show proposed mappings (dry-run view)
- Apply mappings in a transaction
- Verify updated mappings

#### Step 4: Mark Transactions for Realignment

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME \
  -f sql/04_mark_pending_realignment.sql
```

This will:
- Add realignment tracking columns
- Create realignment queue table
- Mark settlement, staged, and card transactions
- Assign priority levels

#### Step 5: Trigger Realignment via API

```bash
# Dry-run mode
python3 scripts/trigger_realignment_api.py

# Production mode
python3 scripts/trigger_realignment_api.py apply
```

The script will:
- Query database for pending transactions
- Process in batches of 50
- Call KoreNet realignment API endpoints
- Provide summary of success/failure

#### Step 6: Validation

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME <<EOF
-- Check processed count
SELECT COUNT(*) 
FROM settlement_transactions 
WHERE realignment_status = 'completed' 
AND realignment_completed_at >= NOW() - INTERVAL '60 minutes';

-- Check remaining candidates
SELECT COUNT(*) 
FROM settlement_transactions
WHERE realignment_status = 'pending_realignment';

-- Check queue status
SELECT status, COUNT(*) 
FROM realignment_queue 
GROUP BY status;
EOF
```

## Transaction Types

### Settlement Transactions

**States requiring realignment:**
- Status NOT IN ('SETTLED', 'COMPLETED', 'POSTED', 'RECONCILED')
- Status = 'SETTLED' but `gl_posted = false`
- `last_error IS NOT NULL`

**Realignment actions:**
- Repair GL account mapping
- Retry settlement posting
- Clear transient errors
- Broadcast completion to ULL

### Staged Transactions

**States requiring realignment:**
- State = 0 (Prepared) for extended period
- Expired transactions (ExpiresAt < NOW)

**Realignment actions:**
- Abort expired transactions
- Commit ready transactions
- Clean up stale prepared states

### Card Transactions

**States requiring realignment:**
- settlement_status IN ('PENDING', 'FAILED', NULL)
- Missing compliance checks

**Realignment actions:**
- Retry settlement
- Re-run compliance checks (AML, KYC, sanctions)
- Update settlement status

## GL Account Mapping

The system uses a three-tier mapping strategy:

1. **Exact Match**: VaultType + Jurisdiction + Currency
2. **Fallback**: VaultType + Currency (jurisdiction-agnostic)
3. **Default**: Generic unmapped account (requires manual review)

### Supported Vault Types

- **Standard** - Basic vaults for individual/business use
- **Institutional** - Enterprise-grade vaults
- **Sovereign** - Government/central bank vaults
- **Infinity** - Unlimited feature vaults
- **Exchange** - Cryptocurrency exchange vaults
- **Mirror** - Mirrored/replicated vaults

### Supported Jurisdictions

- **SARB** - South African Reserve Bank
- **Barclays** - Barclays UK
- **Oman** - Oman Central Bank
- **Philippines** - Bangko Sentral ng Pilipinas
- **HongKong** - Hong Kong Monetary Authority

### GL Account Format

`GL-{series}-{currency}-{type}`

Examples:
- `GL-1000-ZAR-STD` - Standard Vault, South Africa, ZAR
- `GL-2001-USD-INST` - Institutional Vault, USD
- `GL-4010-BTC-INF` - Infinity Vault, Bitcoin

## API Endpoints

The realignment system integrates with the following KoreNet API endpoints:

### Settlement Realignment
```
POST /api/settlement/realign
```
Triggers realignment for settlement transactions.

**Request:**
```json
{
  "transactionIds": ["uuid1", "uuid2"],
  "dryRun": false,
  "productionMode": true,
  "requestedAt": "2025-11-16T02:00:00Z",
  "requestedBy": "realignment-script"
}
```

### Staged Transaction Realignment
```
POST /api/vault/staged-transactions/realign
```
Handles stuck staged transactions.

**Request:**
```json
{
  "transactionIds": ["uuid1", "uuid2"],
  "action": "abort_expired",
  "dryRun": false,
  "productionMode": true
}
```

### Card Transaction Realignment
```
POST /api/card/transactions/realign
```
Processes pending card settlements.

**Request:**
```json
{
  "transactionIds": ["id1", "id2"],
  "dryRun": false,
  "productionMode": true
}
```

### ULL Broadcast
```
POST /api/settlement/broadcast
```
Broadcasts completion to Universal Ledger Layer.

**Request:**
```json
{
  "transactionId": "uuid",
  "uetr": "uetr-value",
  "broadcastType": "REALIGNMENT_COMPLETION",
  "targets": ["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "BALKC"],
  "completionStatus": "REALIGNED",
  "productionMode": true
}
```

## Logging and Monitoring

### Log Files

All operations are logged to `/var/log/korenet/realignment/` (configurable via `LOGS_DIR`):

- `realignment_TIMESTAMP.log` - Main orchestration log
- `diagnostics_TIMESTAMP.txt` - Diagnostic query output
- `backup_TIMESTAMP.txt` - Backup operation log
- `mapping_repair_TIMESTAMP.txt` - GL mapping repair log
- `mark_pending_TIMESTAMP.txt` - Transaction marking log
- `trigger_TIMESTAMP.txt` - API trigger log
- `validation_TIMESTAMP.txt` - Validation results
- `realignment_report_TIMESTAMP.json` - Summary report

### Report Format

The JSON summary report includes:

```json
{
  "timestamp": "2025-11-16T02:00:00Z",
  "run_id": "20251116_020000",
  "database": {
    "host": "postgres-host",
    "name": "fabricdb"
  },
  "api": {
    "url": "https://api.korenet.cloud/api"
  },
  "steps_completed": ["diagnostics", "backup", "mapping_repair", ...],
  "log_files": { ... },
  "status": "completed"
}
```

## Rollback Procedures

If realignment causes issues, you can rollback using the backup tables:

```sql
BEGIN;

-- Example: Restore settlement transactions
DELETE FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_20251116_020000);

INSERT INTO settlement_transactions
SELECT * FROM settlement_transactions_backup_20251116_020000;

COMMIT;
```

**Important:** Always verify backup table contents before running DELETE/INSERT operations.

## Troubleshooting

### Issue: Cannot connect to database

**Solution:**
```bash
# Test connection
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "SELECT 1"

# Check environment variables
echo $DB_HOST
echo $DB_USER
echo $DB_NAME
```

### Issue: API authentication fails

**Solution:**
```bash
# Test API token
curl -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  https://api.korenet.cloud/api/health

# Verify token permissions
# Token should include: korevault.write, transfers.write, settlement.realign
```

### Issue: Transactions not being processed

**Solution:**
1. Check realignment queue status:
```sql
SELECT status, COUNT(*) FROM realignment_queue GROUP BY status;
```

2. Check for errors in settlement transactions:
```sql
SELECT id, last_error FROM settlement_transactions 
WHERE realignment_status = 'pending_realignment' 
LIMIT 10;
```

3. Review API trigger logs for failures

### Issue: GL account mapping not applied

**Solution:**
1. Verify default_gl_mapping table exists and is populated
2. Check vault records have correct VaultType and Jurisdiction
3. Review mapping_repair log for SQL errors

## Best Practices

1. **Always run diagnostics first** to understand the scope
2. **Always create backups** before making changes
3. **Use dry-run mode** to test before production execution
4. **Review logs** after each step
5. **Monitor validation metrics** to confirm success
6. **Keep backup tables** for at least 30 days
7. **Run during maintenance windows** for large-scale realignments
8. **Test in staging environment** before production

## Integration with KoreNet Orchestration

The realignment system integrates with KoreNet's core orchestration components:

- **Kore Orchestrator** - Workflow coordination
- **Escrow Smart Contracts** - Fund custody and release
- **Kore Router** - Payment routing decisions
- **ULL (Universal Ledger Layer)** - Cross-system broadcasting
- **KoreSettlement Module** - Multi-channel clearing

All realignment operations follow the standard KoreNet workflow patterns and use production-mode authentication with proper JWT tokens.

## Security Considerations

1. **Database Credentials** - Store in secure environment variables, never commit to git
2. **API Tokens** - Use production tokens with appropriate permissions only
3. **Backup Tables** - Contain sensitive financial data, ensure proper access controls
4. **Audit Logging** - All operations are logged for compliance and audit trails
5. **Transaction Safety** - All SQL modifications are wrapped in transactions

## Support and Maintenance

For issues or questions:
1. Review logs in `/var/log/korenet/realignment/`
2. Check KoreNet API status at https://status.korenet.cloud
3. Contact KoreNet Operations Team
4. Escalate to KoreNet Engineering for system-level issues

## Version History

- **v1.0.0** (2025-11-16) - Initial release adapted for KoreNet architecture
  - PostgreSQL FabricDb schema support
  - KoreNet API endpoint integration
  - Multi-transaction type support (settlement, staged, card)
  - Comprehensive orchestration and logging

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
