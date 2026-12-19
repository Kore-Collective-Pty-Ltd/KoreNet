<<<<<<< origin/main
# KoreNet Transaction Realignment System

Comprehensive transaction realignment and reconciliation toolkit for fixing stuck, unmapped, or failed transactions in the KoreNet PostgreSQL database.

## Table of Contents

1. [Overview](#1-overview)
2. [Prerequisites](#2-prerequisites)
3. [Installation & Setup](#3-installation--setup)
4. [Read-Only Diagnostics](#4-read-only-diagnostics)
5. [Backup & Safety](#5-backup--safety)
6. [Mapping Repair & Tagging](#6-mapping-repair--tagging)
7. [Triggering Realignment](#7-triggering-realignment)
8. [Validation & Success Criteria](#8-validation--success-criteria)
9. [Rollback Procedures](#9-rollback-procedures)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Overview

This toolkit provides a comprehensive, production-ready solution for identifying and fixing transaction processing issues in KoreNet's financial infrastructure. It addresses common problems including:

- **Missing GL Account Mappings**: Transactions without proper general ledger account assignments
- **Stuck Transactions**: Payments that remain in `pending`, `staged`, or `failed` states
- **Reconciliation Errors**: Mismatches between transaction status and actual settlement state
- **Processing Failures**: Transactions with error codes that need retry or correction

### Architecture

The system consists of three main components:

1. **SQL Scripts** (`sql/`): Database queries for diagnostics, backup, mapping, validation, and rollback
2. **Python Scripts** (`python/`): API integration for triggering realignment jobs
3. **Bash Orchestration** (`bash/`): Master workflow script with layered rollback mechanisms

### Key Features

- **Idempotent Operations**: Safe to run multiple times without side effects
- **Layered Rollback**: Enterprise-grade rollback mechanisms track every operation
- **Dry-Run Mode**: Preview changes before applying them
- **Comprehensive Logging**: Timestamped logs for audit trails
- **Safety First**: Automatic backups before any modifications

---

## 2. Prerequisites

### Required Software

- **PostgreSQL Client** (`psql`) version 12 or higher
- **Python 3** version 3.8 or higher
- **Bash** version 4.0 or higher
- **Standard Unix Tools**: `sed`, `date`, `tee`

### Required Access

- **Database Access**: PostgreSQL credentials with read/write permissions on:
  - `settlement_transactions` table
  - `StagedTransactions` table
  - `Vaults` table
  - Ability to create temporary tables and backups

- **API Access** (optional but recommended):
  - KoreNet API endpoint (default: `https://api.korenet.cloud/api/v1`)
  - Valid API key or bearer token

### Environment Variables

```bash
# Database Configuration (Required)
export DB_HOST="your-postgres-host"
export DB_PORT="5432"
export DB_USER="your-db-user"
export DB_NAME="FabricDb"
export DB_PASSWORD="your-db-password"

# API Configuration (Optional - for automated realignment)
export REALIGN_API="https://api.korenet.cloud/api/v1"
export REALIGN_API_KEY="your-api-key"
# OR
export KORENET_PROD_TOKEN="your-bearer-token"
```

### Python Dependencies

```bash
pip3 install requests
```

---

## 3. Installation & Setup

### Step 1: Clone or Navigate to Repository

```bash
cd /path/to/KoreNet/Scripts/TransactionRealignment
```

### Step 2: Verify Directory Structure

```
TransactionRealignment/
├── README.md
├── sql/
│   ├── diag_01_find_candidate_txns.sql
│   ├── backup_pending_txns.sql
│   ├── find_unmapped_accounts.sql
│   ├── apply_mapping.sql
│   ├── mark_pending_realignment.sql
│   ├── validation.sql
│   ├── rollback.sql
│   └── post_run_report.sql
├── python/
│   └── trigger_realignment_api.py
├── bash/
│   └── full_realign_fix.sh
└── logs/
    └── (auto-generated log files)
```

### Step 3: Make Scripts Executable

```bash
chmod +x bash/full_realign_fix.sh
chmod +x python/trigger_realignment_api.py
```

### Step 4: Test Database Connection

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "SELECT 1;"
```

---

## 4. Read-Only Diagnostics

Run diagnostics first to understand the scope of issues without making any changes.

### Quick Diagnostic Run

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/diag_01_find_candidate_txns.sql
```

### What It Shows

1. **Transaction counts by status** (last 180 days)
2. **List of non-posted/non-completed transactions**
3. **Transactions with errors or missing GL mappings**
4. **Staged transactions in non-committed state**
5. **Summary statistics** across all transaction types
6. **Top 20 vaults with issues**
7. **Recent errors** (last 50)

### Interpretation

Look for these key indicators:

- **High counts** of `pending`, `failed`, or `staged` status
- **Missing GL accounts** (`gl_account IS NULL`)
- **Specific error patterns** in `last_error` column
- **Vaults with consistent failures**

### Example Output Analysis

```sql
-- If you see:
status       | cnt  | percentage
-------------+------+-----------
pending      | 1250 | 45.2%
failed       | 320  | 11.6%
posted       | 1200 | 43.2%

-- This indicates 56.8% of transactions need attention
```

---

## 5. Backup & Safety

**CRITICAL**: Always create backups before making any changes.

### Create Backup Snapshot

```bash
# Set timestamp for backup
export TS=$(date +%Y%m%d%H%M)

# Create backup
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
CREATE TABLE IF NOT EXISTS settlement_transactions_backup_$TS (LIKE settlement_transactions INCLUDING ALL);
INSERT INTO settlement_transactions_backup_$TS
SELECT * FROM settlement_transactions
WHERE (status NOT IN ('posted','completed','settled') OR gl_posted = false)
  AND created_at >= NOW() - INTERVAL '180 days';
"
```

### Using the Backup Script

```bash
# Replace {{TS}} with your timestamp
sed "s/{{TS}}/${TS}/g" sql/backup_pending_txns.sql > /tmp/backup_${TS}.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f /tmp/backup_${TS}.sql
```

### Verify Backup

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT
    'settlement_transactions_backup_${TS}' AS backup_table,
    COUNT(*) AS backed_up_records,
    MIN(created_at) AS earliest_record,
    MAX(created_at) AS latest_record
FROM settlement_transactions_backup_${TS};
"
```

### Backup Best Practices

1. **Always backup before changes**: Never skip this step
2. **Verify backup contents**: Check record counts match expectations
3. **Document backup timestamp**: Save `$TS` value for rollback reference
4. **Keep backups for 30 days**: Don't delete until changes are verified stable
5. **Test restore procedure**: Verify you can restore from backup before proceeding

---

## 6. Mapping Repair & Tagging

Fix missing GL account mappings that prevent transaction posting.

### Step 1: Identify Unmapped Accounts (Dry-Run)

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/find_unmapped_accounts.sql
```

This shows:
- Transactions with missing GL accounts
- Count by vault and currency
- Sample existing mappings for reference

### Step 2: Customize Mapping Rules

Edit `sql/apply_mapping.sql` to define your GL account mapping strategy:

```sql
-- Example mappings - CUSTOMIZE FOR YOUR ENVIRONMENT
INSERT INTO default_gl_map (vault_type, currency, jurisdiction, gl_account, priority) VALUES
-- High priority (specific combinations)
('INSTITUTIONAL', 'USD', 'SARB', 'GL-1000-USD-SARB', 10),
('INSTITUTIONAL', 'EUR', 'SARB', 'GL-1100-EUR-SARB', 10),
('SOVEREIGN', 'USD', 'SARB', 'GL-2000-USD-SARB', 10),

-- Medium priority (by currency)
('INSTITUTIONAL', 'USD', NULL, 'GL-1000-USD', 50),
('INSTITUTIONAL', 'EUR', NULL, 'GL-1100-EUR', 50),

-- Low priority (fallback)
('INSTITUTIONAL', NULL, NULL, 'GL-1000-DEFAULT', 90);
```

### Step 3: Preview Mapping Changes

The `apply_mapping.sql` script includes a preview section that shows proposed changes before applying them. Review this carefully.

### Step 4: Apply Mappings

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/apply_mapping.sql
```

The script:
1. Creates temporary mapping table
2. Shows preview of changes
3. Applies best-fit mappings in a transaction
4. Reports on updates
5. Verifies mappings were applied

### Mapping Strategy

The system uses **priority-based matching**:

1. **Priority 10**: Exact match (vault_type + currency + jurisdiction)
2. **Priority 50**: Partial match (vault_type + currency)
3. **Priority 90**: Fallback (vault_type only)

Lower priority numbers are preferred when multiple mappings match.

---

## 7. Triggering Realignment

Execute the realignment job to process marked transactions.

### Option A: API Trigger (Recommended)

#### Dry-Run Mode

```bash
export REALIGN_API="https://api.korenet.cloud/api/v1"
export REALIGN_API_KEY="your-api-key"

python3 python/trigger_realignment_api.py
```

#### Apply Mode

```bash
python3 python/trigger_realignment_api.py apply
```

#### Check Status

```bash
python3 python/trigger_realignment_api.py status
```

#### View Logs

```bash
python3 python/trigger_realignment_api.py logs
```

### Option B: Systemd Service (Linux Host)

```bash
# Restart realignment service
ssh deploy@your-host "sudo systemctl restart realignment-job.service"

# Monitor logs
ssh deploy@your-host "sudo journalctl -u realignment-job.service -f --since '1 minute ago'"
```

### Option C: Kubernetes CronJob

```bash
# Create manual job from cronjob
kubectl -n payments create job --from=cronjob/realignment-cron realignment-manual-$(date +%s)

# Monitor logs
kubectl -n payments logs -f job/realignment-manual-$(date +%s)
```

### Option D: Orchestrated Workflow (Recommended)

Use the comprehensive bash orchestration script:

```bash
bash/full_realign_fix.sh
```

This script:
1. Validates prerequisites
2. Runs diagnostics
3. Creates backups
4. Identifies unmapped accounts
5. Applies mappings (with confirmation)
6. Marks transactions for realignment
7. Triggers dry-run
8. Triggers apply mode (with confirmation)
9. Validates results
10. Generates post-run report

**With layered rollback** - automatically rolls back on any failure.

---

## 8. Validation & Success Criteria

Verify that realignment was successful.

### Run Validation Queries

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/validation.sql
```

### Success Criteria

✅ **Good indicators**:
- Most candidates moved to `realignment_status = 'completed'`
- `gl_posted = true` for processed transactions
- Low error count in last 24 hours
- High resolution rate percentage

❌ **Warning signs**:
- High count of remaining pending transactions
- New errors appearing in `transaction_errors` table
- GL posting failures
- Reconciliation locks still active

### Key Metrics to Check

1. **Processed Count**: Transactions completed in last 60 minutes
2. **Remaining Candidates**: Should be minimal
3. **Error Rate**: Should decrease significantly
4. **GL Posting Status**: Should show improvement
5. **Success Rate by Vault**: Should be >95% for most vaults

### Generate Post-Run Report

```bash
# Replace $TS with your backup timestamp
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
$(sed "s/{{TS}}/${TS}/g" sql/post_run_report.sql)
"
```

This comprehensive report includes:
- Before/after comparison
- Status distribution changes
- GL posting improvements
- Error resolution metrics
- Top resolved transactions
- Remaining issues
- Processing time analysis
- Currency and vault breakdowns

---

## 9. Rollback Procedures

If something goes wrong, restore from backup.

### Emergency Rollback

```bash
# Set the backup timestamp you want to restore from
export TS="backup_20251117153045"

# Execute rollback
sed "s/{{TS}}/${TS}/g" sql/rollback.sql > /tmp/rollback_${TS}.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f /tmp/rollback_${TS}.sql
```

### What Rollback Does

1. **Verifies backup exists**: Checks that backup tables are present
2. **Creates pre-rollback snapshot**: Safety measure before rollback
3. **Deletes current state**: Removes current records for backed-up transactions
4. **Restores from backup**: Inserts original records from backup
5. **Verifies restoration**: Confirms record counts match

### Rollback Verification

After rollback, manually verify:

```bash
# Check transaction counts
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT
    (SELECT COUNT(*) FROM settlement_transactions_backup_${TS}) AS backup_count,
    (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_${TS})) AS current_count;
"

# Check critical transactions
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT id, payment_id, status, amount, currency
FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_${TS} LIMIT 10);
"
```

### Automated Rollback

The orchestration script (`full_realign_fix.sh`) includes **automatic rollback** on failure:

- Tracks all operations in a rollback stack
- Executes rollback steps in reverse order on error
- Preserves backup tables for safety
- Logs all rollback operations

---

## 10. Troubleshooting

### Common Issues and Solutions

#### Issue: Job Ignores Transactions

**Symptoms**: Realignment job runs but doesn't process marked transactions

**Possible Causes**:
1. Job filter window doesn't include your transactions
2. Job cursor is past your transaction IDs
3. Transactions don't meet job's selection criteria

**Solutions**:

```bash
# Check job configuration
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT * FROM job_config WHERE job_name = 'realignment';
"

# Check job cursor
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT * FROM job_cursor WHERE job_name = 'realignment';
"

# Reset cursor (CAREFUL - only if you're sure)
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
UPDATE job_cursor
SET last_processed_id = 0, last_processed_timestamp = NOW() - INTERVAL '7 days'
WHERE job_name = 'realignment';
"
```

#### Issue: Mappings Don't Apply

**Symptoms**: `apply_mapping.sql` runs but GL accounts remain NULL

**Possible Causes**:
1. Mapping rules don't match your vault types
2. Custom mapping engine overrides database mappings
3. Vault records missing required fields

**Solutions**:

```bash
# Check vault configuration
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT \"Id\", \"VaultName\", \"VaultType\", \"Currency\", \"Jurisdiction\"
FROM \"Vaults\"
WHERE \"Id\" IN (
    SELECT DISTINCT vault_id FROM settlement_transactions
    WHERE gl_account IS NULL AND status NOT IN ('posted','completed','settled')
);
"

# Look for custom mapping config files
find /path/to/korenet -name "*mapping*.yaml" -o -name "*mapping*.json"

# Check if mapping service is running
kubectl get pods -n korenet | grep mapping
```

#### Issue: Reconciliation Lock Exists

**Symptoms**: Transactions stuck due to active reconciliation lock

**Solution**:

```bash
# Check for locks
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT * FROM system_locks
WHERE lock_name LIKE 'reconciliation%'
  AND expires_at > NOW();
"

# Clear lock (only if no active reconciliation is running)
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
DELETE FROM system_locks
WHERE lock_name = 'reconciliation'
  AND owner = 'your_host_identifier';
"
```

#### Issue: External System Dependency

**Symptoms**: Transactions stuck waiting for external system (SWIFT, CoreBank API)

**Solution**:

```bash
# Check inbound queue
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT * FROM inbound_queue
WHERE status = 'pending'
ORDER BY created_at DESC
LIMIT 50;
"

# Re-run adapter processor
# (Command depends on your adapter setup)
kubectl -n korenet exec -it deployment/swift-adapter -- /app/process-queue.sh
```

#### Issue: Database Connection Fails

**Symptoms**: `psql` commands fail with connection errors

**Solutions**:

```bash
# Test basic connectivity
ping $DB_HOST

# Test PostgreSQL port
nc -zv $DB_HOST $DB_PORT

# Check credentials
psql -h $DB_HOST -U $DB_USER -d postgres -c "SELECT 1;"

# Check SSL requirements
psql "postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/${DB_NAME}?sslmode=require"
```

#### Issue: Python Script Fails

**Symptoms**: `trigger_realignment_api.py` throws errors

**Solutions**:

```bash
# Check Python version
python3 --version  # Should be 3.8+

# Install dependencies
pip3 install requests

# Test API connectivity
curl -H "Authorization: Bearer ${REALIGN_API_KEY}" \
     ${REALIGN_API}/jobs/realignment/status

# Enable debug mode
python3 -v python/trigger_realignment_api.py
```

### Getting Help

If issues persist:

1. **Check logs**: Review `logs/realignment_*.log` files
2. **Review backup**: Ensure backup was created successfully
3. **Verify prerequisites**: Re-run prerequisite validation
4. **Consult documentation**: Review KoreNet architecture docs
5. **Contact support**: Provide log files and error messages

---

## Pre-Flight Checklist

Before running the full realignment:

- [ ] Run diagnostics and understand scope of issues
- [ ] Update placeholder values in scripts (DB credentials, API endpoints)
- [ ] Ensure database backups exist (separate from script backups)
- [ ] Commit configuration changes to version control
- [ ] Customize GL mapping rules for your environment
- [ ] Test in staging environment first
- [ ] Run dry-run API trigger and review logs
- [ ] Verify API credentials are valid
- [ ] Confirm no active reconciliation jobs are running
- [ ] Schedule maintenance window if needed
- [ ] Notify stakeholders of maintenance
- [ ] Have rollback plan ready

---

## Quick Reference Commands

```bash
# Full orchestrated workflow
bash/full_realign_fix.sh

# Individual steps
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/diag_01_find_candidate_txns.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/backup_pending_txns.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/apply_mapping.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/mark_pending_realignment.sql
python3 python/trigger_realignment_api.py apply
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/validation.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/post_run_report.sql

# Emergency rollback
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/rollback.sql
```

---

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.

## Support

For issues or questions, contact the KoreNet infrastructure team or file an issue in the repository.
=======
# KoreNet Transaction Realignment System

Comprehensive transaction realignment and reconciliation toolkit for fixing stuck, unmapped, or failed transactions in the KoreNet PostgreSQL database.

## Table of Contents

1. [Overview](#1-overview)
2. [Prerequisites](#2-prerequisites)
3. [Installation & Setup](#3-installation--setup)
4. [Read-Only Diagnostics](#4-read-only-diagnostics)
5. [Backup & Safety](#5-backup--safety)
6. [Mapping Repair & Tagging](#6-mapping-repair--tagging)
7. [Triggering Realignment](#7-triggering-realignment)
8. [Validation & Success Criteria](#8-validation--success-criteria)
9. [Rollback Procedures](#9-rollback-procedures)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Overview

This toolkit provides a comprehensive, production-ready solution for identifying and fixing transaction processing issues in KoreNet's financial infrastructure. It addresses common problems including:

- **Missing GL Account Mappings**: Transactions without proper general ledger account assignments
- **Stuck Transactions**: Payments that remain in `pending`, `staged`, or `failed` states
- **Reconciliation Errors**: Mismatches between transaction status and actual settlement state
- **Processing Failures**: Transactions with error codes that need retry or correction

### Architecture

The system consists of three main components:

1. **SQL Scripts** (`sql/`): Database queries for diagnostics, backup, mapping, validation, and rollback
2. **Python Scripts** (`python/`): API integration for triggering realignment jobs
3. **Bash Orchestration** (`bash/`): Master workflow script with layered rollback mechanisms

### Key Features

- **Idempotent Operations**: Safe to run multiple times without side effects
- **Layered Rollback**: Enterprise-grade rollback mechanisms track every operation
- **Dry-Run Mode**: Preview changes before applying them
- **Comprehensive Logging**: Timestamped logs for audit trails
- **Safety First**: Automatic backups before any modifications

---

## 2. Prerequisites

### Required Software

- **PostgreSQL Client** (`psql`) version 12 or higher
- **Python 3** version 3.8 or higher
- **Bash** version 4.0 or higher
- **Standard Unix Tools**: `sed`, `date`, `tee`

### Required Access

- **Database Access**: PostgreSQL credentials with read/write permissions on:
  - `settlement_transactions` table
  - `StagedTransactions` table
  - `Vaults` table
  - Ability to create temporary tables and backups

- **API Access** (optional but recommended):
  - KoreNet API endpoint (default: `https://api.korenet.cloud/api/v1`)
  - Valid API key or bearer token

### Environment Variables

```bash
# Database Configuration (Required)
export DB_HOST="your-postgres-host"
export DB_PORT="5432"
export DB_USER="your-db-user"
export DB_NAME="FabricDb"
export DB_PASSWORD="your-db-password"

# API Configuration (Optional - for automated realignment)
export REALIGN_API="https://api.korenet.cloud/api/v1"
export REALIGN_API_KEY="your-api-key"
# OR
export KORENET_PROD_TOKEN="your-bearer-token"
```

### Python Dependencies

```bash
pip3 install requests
```

---

## 3. Installation & Setup

### Step 1: Clone or Navigate to Repository

```bash
cd /path/to/KoreNet/Scripts/TransactionRealignment
```

### Step 2: Verify Directory Structure

```
TransactionRealignment/
├── README.md
├── sql/
│   ├── diag_01_find_candidate_txns.sql
│   ├── backup_pending_txns.sql
│   ├── find_unmapped_accounts.sql
│   ├── apply_mapping.sql
│   ├── mark_pending_realignment.sql
│   ├── validation.sql
│   ├── rollback.sql
│   └── post_run_report.sql
├── python/
│   └── trigger_realignment_api.py
├── bash/
│   └── full_realign_fix.sh
└── logs/
    └── (auto-generated log files)
```

### Step 3: Make Scripts Executable

```bash
chmod +x bash/full_realign_fix.sh
chmod +x python/trigger_realignment_api.py
```

### Step 4: Test Database Connection

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "SELECT 1;"
```

---

## 4. Read-Only Diagnostics

Run diagnostics first to understand the scope of issues without making any changes.

### Quick Diagnostic Run

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/diag_01_find_candidate_txns.sql
```

### What It Shows

1. **Transaction counts by status** (last 180 days)
2. **List of non-posted/non-completed transactions**
3. **Transactions with errors or missing GL mappings**
4. **Staged transactions in non-committed state**
5. **Summary statistics** across all transaction types
6. **Top 20 vaults with issues**
7. **Recent errors** (last 50)

### Interpretation

Look for these key indicators:

- **High counts** of `pending`, `failed`, or `staged` status
- **Missing GL accounts** (`gl_account IS NULL`)
- **Specific error patterns** in `last_error` column
- **Vaults with consistent failures**

### Example Output Analysis

```sql
-- If you see:
status       | cnt  | percentage
-------------+------+-----------
pending      | 1250 | 45.2%
failed       | 320  | 11.6%
posted       | 1200 | 43.2%

-- This indicates 56.8% of transactions need attention
```

---

## 5. Backup & Safety

**CRITICAL**: Always create backups before making any changes.

### Create Backup Snapshot

```bash
# Set timestamp for backup
export TS=$(date +%Y%m%d%H%M)

# Create backup
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
CREATE TABLE IF NOT EXISTS settlement_transactions_backup_$TS (LIKE settlement_transactions INCLUDING ALL);
INSERT INTO settlement_transactions_backup_$TS
SELECT * FROM settlement_transactions
WHERE (status NOT IN ('posted','completed','settled') OR gl_posted = false)
  AND created_at >= NOW() - INTERVAL '180 days';
"
```

### Using the Backup Script

```bash
# Replace {{TS}} with your timestamp
sed "s/{{TS}}/${TS}/g" sql/backup_pending_txns.sql > /tmp/backup_${TS}.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f /tmp/backup_${TS}.sql
```

### Verify Backup

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT
    'settlement_transactions_backup_${TS}' AS backup_table,
    COUNT(*) AS backed_up_records,
    MIN(created_at) AS earliest_record,
    MAX(created_at) AS latest_record
FROM settlement_transactions_backup_${TS};
"
```

### Backup Best Practices

1. **Always backup before changes**: Never skip this step
2. **Verify backup contents**: Check record counts match expectations
3. **Document backup timestamp**: Save `$TS` value for rollback reference
4. **Keep backups for 30 days**: Don't delete until changes are verified stable
5. **Test restore procedure**: Verify you can restore from backup before proceeding

---

## 6. Mapping Repair & Tagging

Fix missing GL account mappings that prevent transaction posting.

### Step 1: Identify Unmapped Accounts (Dry-Run)

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/find_unmapped_accounts.sql
```

This shows:
- Transactions with missing GL accounts
- Count by vault and currency
- Sample existing mappings for reference

### Step 2: Customize Mapping Rules

Edit `sql/apply_mapping.sql` to define your GL account mapping strategy:

```sql
-- Example mappings - CUSTOMIZE FOR YOUR ENVIRONMENT
INSERT INTO default_gl_map (vault_type, currency, jurisdiction, gl_account, priority) VALUES
-- High priority (specific combinations)
('INSTITUTIONAL', 'USD', 'SARB', 'GL-1000-USD-SARB', 10),
('INSTITUTIONAL', 'EUR', 'SARB', 'GL-1100-EUR-SARB', 10),
('SOVEREIGN', 'USD', 'SARB', 'GL-2000-USD-SARB', 10),

-- Medium priority (by currency)
('INSTITUTIONAL', 'USD', NULL, 'GL-1000-USD', 50),
('INSTITUTIONAL', 'EUR', NULL, 'GL-1100-EUR', 50),

-- Low priority (fallback)
('INSTITUTIONAL', NULL, NULL, 'GL-1000-DEFAULT', 90);
```

### Step 3: Preview Mapping Changes

The `apply_mapping.sql` script includes a preview section that shows proposed changes before applying them. Review this carefully.

### Step 4: Apply Mappings

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/apply_mapping.sql
```

The script:
1. Creates temporary mapping table
2. Shows preview of changes
3. Applies best-fit mappings in a transaction
4. Reports on updates
5. Verifies mappings were applied

### Mapping Strategy

The system uses **priority-based matching**:

1. **Priority 10**: Exact match (vault_type + currency + jurisdiction)
2. **Priority 50**: Partial match (vault_type + currency)
3. **Priority 90**: Fallback (vault_type only)

Lower priority numbers are preferred when multiple mappings match.

---

## 7. Triggering Realignment

Execute the realignment job to process marked transactions.

### Option A: API Trigger (Recommended)

#### Dry-Run Mode

```bash
export REALIGN_API="https://api.korenet.cloud/api/v1"
export REALIGN_API_KEY="your-api-key"

python3 python/trigger_realignment_api.py
```

#### Apply Mode

```bash
python3 python/trigger_realignment_api.py apply
```

#### Check Status

```bash
python3 python/trigger_realignment_api.py status
```

#### View Logs

```bash
python3 python/trigger_realignment_api.py logs
```

### Option B: Systemd Service (Linux Host)

```bash
# Restart realignment service
ssh deploy@your-host "sudo systemctl restart realignment-job.service"

# Monitor logs
ssh deploy@your-host "sudo journalctl -u realignment-job.service -f --since '1 minute ago'"
```

### Option C: Kubernetes CronJob

```bash
# Create manual job from cronjob
kubectl -n payments create job --from=cronjob/realignment-cron realignment-manual-$(date +%s)

# Monitor logs
kubectl -n payments logs -f job/realignment-manual-$(date +%s)
```

### Option D: Orchestrated Workflow (Recommended)

Use the comprehensive bash orchestration script:

```bash
bash/full_realign_fix.sh
```

This script:
1. Validates prerequisites
2. Runs diagnostics
3. Creates backups
4. Identifies unmapped accounts
5. Applies mappings (with confirmation)
6. Marks transactions for realignment
7. Triggers dry-run
8. Triggers apply mode (with confirmation)
9. Validates results
10. Generates post-run report

**With layered rollback** - automatically rolls back on any failure.

---

## 8. Validation & Success Criteria

Verify that realignment was successful.

### Run Validation Queries

```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/validation.sql
```

### Success Criteria

✅ **Good indicators**:
- Most candidates moved to `realignment_status = 'completed'`
- `gl_posted = true` for processed transactions
- Low error count in last 24 hours
- High resolution rate percentage

❌ **Warning signs**:
- High count of remaining pending transactions
- New errors appearing in `transaction_errors` table
- GL posting failures
- Reconciliation locks still active

### Key Metrics to Check

1. **Processed Count**: Transactions completed in last 60 minutes
2. **Remaining Candidates**: Should be minimal
3. **Error Rate**: Should decrease significantly
4. **GL Posting Status**: Should show improvement
5. **Success Rate by Vault**: Should be >95% for most vaults

### Generate Post-Run Report

```bash
# Replace $TS with your backup timestamp
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
$(sed "s/{{TS}}/${TS}/g" sql/post_run_report.sql)
"
```

This comprehensive report includes:
- Before/after comparison
- Status distribution changes
- GL posting improvements
- Error resolution metrics
- Top resolved transactions
- Remaining issues
- Processing time analysis
- Currency and vault breakdowns

---

## 9. Rollback Procedures

If something goes wrong, restore from backup.

### Emergency Rollback

```bash
# Set the backup timestamp you want to restore from
export TS="backup_20251117153045"

# Execute rollback
sed "s/{{TS}}/${TS}/g" sql/rollback.sql > /tmp/rollback_${TS}.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f /tmp/rollback_${TS}.sql
```

### What Rollback Does

1. **Verifies backup exists**: Checks that backup tables are present
2. **Creates pre-rollback snapshot**: Safety measure before rollback
3. **Deletes current state**: Removes current records for backed-up transactions
4. **Restores from backup**: Inserts original records from backup
5. **Verifies restoration**: Confirms record counts match

### Rollback Verification

After rollback, manually verify:

```bash
# Check transaction counts
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT
    (SELECT COUNT(*) FROM settlement_transactions_backup_${TS}) AS backup_count,
    (SELECT COUNT(*) FROM settlement_transactions WHERE id IN (SELECT id FROM settlement_transactions_backup_${TS})) AS current_count;
"

# Check critical transactions
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT id, payment_id, status, amount, currency
FROM settlement_transactions
WHERE id IN (SELECT id FROM settlement_transactions_backup_${TS} LIMIT 10);
"
```

### Automated Rollback

The orchestration script (`full_realign_fix.sh`) includes **automatic rollback** on failure:

- Tracks all operations in a rollback stack
- Executes rollback steps in reverse order on error
- Preserves backup tables for safety
- Logs all rollback operations

---

## 10. Troubleshooting

### Common Issues and Solutions

#### Issue: Job Ignores Transactions

**Symptoms**: Realignment job runs but doesn't process marked transactions

**Possible Causes**:
1. Job filter window doesn't include your transactions
2. Job cursor is past your transaction IDs
3. Transactions don't meet job's selection criteria

**Solutions**:

```bash
# Check job configuration
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT * FROM job_config WHERE job_name = 'realignment';
"

# Check job cursor
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT * FROM job_cursor WHERE job_name = 'realignment';
"

# Reset cursor (CAREFUL - only if you're sure)
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
UPDATE job_cursor
SET last_processed_id = 0, last_processed_timestamp = NOW() - INTERVAL '7 days'
WHERE job_name = 'realignment';
"
```

#### Issue: Mappings Don't Apply

**Symptoms**: `apply_mapping.sql` runs but GL accounts remain NULL

**Possible Causes**:
1. Mapping rules don't match your vault types
2. Custom mapping engine overrides database mappings
3. Vault records missing required fields

**Solutions**:

```bash
# Check vault configuration
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT \"Id\", \"VaultName\", \"VaultType\", \"Currency\", \"Jurisdiction\"
FROM \"Vaults\"
WHERE \"Id\" IN (
    SELECT DISTINCT vault_id FROM settlement_transactions
    WHERE gl_account IS NULL AND status NOT IN ('posted','completed','settled')
);
"

# Look for custom mapping config files
find /path/to/korenet -name "*mapping*.yaml" -o -name "*mapping*.json"

# Check if mapping service is running
kubectl get pods -n korenet | grep mapping
```

#### Issue: Reconciliation Lock Exists

**Symptoms**: Transactions stuck due to active reconciliation lock

**Solution**:

```bash
# Check for locks
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT * FROM system_locks
WHERE lock_name LIKE 'reconciliation%'
  AND expires_at > NOW();
"

# Clear lock (only if no active reconciliation is running)
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
DELETE FROM system_locks
WHERE lock_name = 'reconciliation'
  AND owner = 'your_host_identifier';
"
```

#### Issue: External System Dependency

**Symptoms**: Transactions stuck waiting for external system (SWIFT, CoreBank API)

**Solution**:

```bash
# Check inbound queue
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
SELECT * FROM inbound_queue
WHERE status = 'pending'
ORDER BY created_at DESC
LIMIT 50;
"

# Re-run adapter processor
# (Command depends on your adapter setup)
kubectl -n korenet exec -it deployment/swift-adapter -- /app/process-queue.sh
```

#### Issue: Database Connection Fails

**Symptoms**: `psql` commands fail with connection errors

**Solutions**:

```bash
# Test basic connectivity
ping $DB_HOST

# Test PostgreSQL port
nc -zv $DB_HOST $DB_PORT

# Check credentials
psql -h $DB_HOST -U $DB_USER -d postgres -c "SELECT 1;"

# Check SSL requirements
psql "postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/${DB_NAME}?sslmode=require"
```

#### Issue: Python Script Fails

**Symptoms**: `trigger_realignment_api.py` throws errors

**Solutions**:

```bash
# Check Python version
python3 --version  # Should be 3.8+

# Install dependencies
pip3 install requests

# Test API connectivity
curl -H "Authorization: Bearer ${REALIGN_API_KEY}" \
     ${REALIGN_API}/jobs/realignment/status

# Enable debug mode
python3 -v python/trigger_realignment_api.py
```

### Getting Help

If issues persist:

1. **Check logs**: Review `logs/realignment_*.log` files
2. **Review backup**: Ensure backup was created successfully
3. **Verify prerequisites**: Re-run prerequisite validation
4. **Consult documentation**: Review KoreNet architecture docs
5. **Contact support**: Provide log files and error messages

---

## Pre-Flight Checklist

Before running the full realignment:

- [ ] Run diagnostics and understand scope of issues
- [ ] Update placeholder values in scripts (DB credentials, API endpoints)
- [ ] Ensure database backups exist (separate from script backups)
- [ ] Commit configuration changes to version control
- [ ] Customize GL mapping rules for your environment
- [ ] Test in staging environment first
- [ ] Run dry-run API trigger and review logs
- [ ] Verify API credentials are valid
- [ ] Confirm no active reconciliation jobs are running
- [ ] Schedule maintenance window if needed
- [ ] Notify stakeholders of maintenance
- [ ] Have rollback plan ready

---

## Quick Reference Commands

```bash
# Full orchestrated workflow
bash/full_realign_fix.sh

# Individual steps
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/diag_01_find_candidate_txns.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/backup_pending_txns.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/apply_mapping.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/mark_pending_realignment.sql
python3 python/trigger_realignment_api.py apply
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/validation.sql
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/post_run_report.sql

# Emergency rollback
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f sql/rollback.sql
```

---

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.

## Support

For issues or questions, contact the KoreNet infrastructure team or file an issue in the repository.
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
