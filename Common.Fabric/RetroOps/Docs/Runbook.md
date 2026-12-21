# KoreNet Retro-Ops Runbook

## Overview

The KoreNet Retro-Ops system provides a comprehensive one-click workflow for reconciling and rebroadcasting transactions that may have failed to achieve full visibility across all downstream systems. This runbook covers safe operation procedures, artifact interpretation, and exception handling.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Safe Operation Procedures](#safe-operation-procedures)
3. [Command Reference](#command-reference)
4. [Artifact Interpretation](#artifact-interpretation)
5. [Exception Handling](#exception-handling)
6. [Sharing Receipts with Banks](#sharing-receipts-with-banks)
7. [Emergency Procedures](#emergency-procedures)

---

## Prerequisites

### Required Roles

| Operation | Required Role | Two-Person Rule |
|-----------|--------------|-----------------|
| Recent replay (< 7 days) | Operator | No |
| Historical replay (> 7 days) | OpsController | No |
| GENESIS replay | OpsController | Yes (if enabled) |

### Required Infrastructure

- **Redis** or **Azure SQL** for idempotency store
- **Azure Service Bus** or file system for DLQ
- **Azure Key Vault** for receipt signing (production)
- **Application Insights** for observability (recommended)

### Environment Variables

```bash
# Required
REDIS_CONNECTION_STRING=redis-master.korenet.svc.cluster.local:6379
KEYVAULT_URL=https://korenet-kv.vault.azure.net

# Optional
SERVICEBUS_CONNECTION_STRING=<service-bus-connection>
TEAMS_WEBHOOK_URL=<teams-webhook-for-alerts>
```

---

## Safe Operation Procedures

### Standard Run (Recent Transactions)

For transactions within the last 7 days:

```bash
# CLI
retro-ops-runall --env prod --from "2025-12-14" --to "2025-12-21"

# HTTP
POST /ops/retro-ops-runall
{
  "environment": "prod",
  "fromDate": "2025-12-14T00:00:00Z",
  "toDate": "2025-12-21T23:59:59Z"
}
```

### Historical Replay (> 7 Days)

Requires `--replay-override` flag and OpsController role:

```bash
retro-ops-runall --env prod --from "2025-01-01" --to "2025-12-21" --replay-override true
```

### GENESIS Replay (Full History)

Requires explicit override, OpsController role, and two-person approval (if enabled):

```bash
# Step 1: Arm the run (Operator 1)
retro-ops-runall --env prod --from GENESIS --to NOW --replay-override true --arm-only true
# Output: Armed run ID: abc123def456

# Step 2: Execute the armed run (Operator 2)
retro-ops-runall --env prod --execute-run-id abc123def456
```

### Two-Person Rule Workflow

When `OPS_TWO_PERSON_RULE_ENABLED=true`:

1. **Operator 1** arms the run with configuration
2. System generates a config hash and stores the pending run
3. **Operator 2** reviews the configuration
4. **Operator 2** executes the armed run with their credentials
5. System validates that Operator 1 ≠ Operator 2

---

## Command Reference

### CLI Flags

| Flag | Description | Default |
|------|-------------|---------|
| `--env` | Environment (prod, staging, dev) | Required |
| `--from` | Start date (ISO 8601 or "GENESIS") | Required |
| `--to` | End date (ISO 8601 or "NOW") | Required |
| `--replay-override` | Allow historical replay | false |
| `--two-person` | Enable two-person rule | false |
| `--arm-only` | Only arm, don't execute | false |
| `--execute-run-id` | Execute a previously armed run | - |
| `--fail-fast` | Stop on first exception | false |
| `--output-dir` | Custom output directory | /var/korenet/retro-ops/runs |

### HTTP Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/ops/retro-ops-runall` | POST | Execute a full run |
| `/ops/retro-ops-runall/arm` | POST | Arm a run for two-person approval |
| `/ops/retro-ops-runall/execute/{runId}` | POST | Execute an armed run |
| `/ops/retro-ops-runall/{runId}` | GET | Get run status and summary |

---

## Artifact Interpretation

### Run Folder Structure

```
run_20251221_120000_abc123/
├── config/
│   └── config.json              # Run configuration
├── receipts/
│   ├── per_transaction_receipts.jsonl  # One receipt per line
│   └── per_transaction_receipts.csv    # CSV format
├── summary/
│   └── global_summary.json      # Run summary with totals
├── hashes/
│   ├── per_tx_hashes.txt        # TX_ID:HASH per line
│   ├── master_hash.txt          # Master hash value
│   └── master_signature.txt     # Digital signature
├── pdf/
│   └── execution_receipt_pack.pdf  # Printable receipt pack
├── email/
│   ├── bank_notice.eml          # Bank notification email
│   ├── internal_ops_summary.txt # Internal summary
│   └── exceptions_escalation.txt # Exception details
├── logs/
│   └── run.log                  # Detailed run log
└── bundle/
    └── RUN_ALL_RETRO_OPS_GLOBAL.zip  # Complete archive
```

### Global Summary Fields

```json
{
  "runId": "abc123def456",
  "status": "completed",
  "scannedCount": 1000,
  "qualifiedCount": 800,
  "reconciledCount": 795,
  "skippedSettledCount": 3,
  "skippedAlreadyExecutedCount": 2,
  "exceptionCount": 0,
  "totalAmountProcessed": 15000000.00,
  "masterHash": "a1b2c3d4...",
  "masterSignature": "RSA256:...",
  "signingKeyId": "retro-ops-signing-key"
}
```

### Receipt Status Values

| Status | Description |
|--------|-------------|
| `reconciled` | Successfully processed and confirmed |
| `skipped_settled` | Already settled, no action needed |
| `skipped_already_executed` | Previously processed in another run |
| `skipped_concurrent` | Another process is handling this tx |
| `exception` | Failed, see DLQ for details |

---

## Exception Handling

### Exception Categories

| Reason Code | Description | Recommended Action |
|-------------|-------------|-------------------|
| `CONNECTOR_DEGRADED` | Circuit breaker open | Wait for recovery, check connector health |
| `TIMEOUT` | Operation timed out | Increase timeout or investigate downstream |
| `UNAUTHORIZED` | Auth failure | Verify credentials |
| `NOT_FOUND` | Transaction not found | Verify source data |
| `VALIDATION_ERROR` | Invalid data | Review and correct transaction data |
| `DUPLICATE_REQUEST` | Already processed | Verify idempotency records |
| `RATE_LIMITED` | Throttled | Reduce throughput or wait |

### Reviewing Exceptions

1. Open `email/exceptions_escalation.txt` for a summary
2. Check `receipts/per_transaction_receipts.jsonl` for detailed errors
3. Query the DLQ for full exception context:

```bash
# Azure Service Bus
az servicebus queue peek --queue-name ops-retro-dlq

# File-based DLQ
cat /var/korenet/retro-ops/exceptions/{runId}/exceptions.jsonl
```

### Reprocessing Failed Transactions

Failed transactions are automatically excluded from the same run. To reprocess:

1. Fix the underlying issue (connector, data, etc.)
2. Run a new retro-ops execution for the same date range
3. The idempotency system will skip already-completed transactions

---

## Sharing Receipts with Banks

### Preparing the Bank Notice

1. Locate `email/bank_notice.eml` in the run folder
2. Verify the following fields are correct:
   - Run ID
   - Transaction totals
   - Master hash
   - Signature reference

### Verification Instructions for Banks

Include these instructions when sharing:

```
To verify this execution:
1. Download the complete execution pack from the secure portal
2. Verify the master hash matches the per-transaction hashes
3. Verify the signature using the public key referenced
4. Cross-reference transaction IDs with your internal records
```

### Signature Verification

Banks can verify the signature using:

```bash
# Using OpenSSL
openssl dgst -sha256 -verify public_key.pem -signature master_signature.bin master_hash.txt

# Using Azure Key Vault
az keyvault key verify --vault-name korenet-kv --name retro-ops-signing-key \
  --algorithm RS256 --digest $(cat master_hash.txt) --signature $(cat master_signature.txt)
```

---

## Emergency Procedures

### Circuit Breaker Tripped

If a connector's circuit breaker opens:

1. Check the alert in Application Insights or Teams
2. Investigate the downstream connector health
3. Wait for automatic recovery (default: 60 seconds)
4. Or manually reset:

```bash
# HTTP endpoint
POST /ops/connectors/{connectorType}/reset-circuit-breaker
```

### High Exception Rate

If exception rate exceeds threshold (default: 10%):

1. Stop the current run if `--fail-fast` is not set
2. Review `exceptions_escalation.txt`
3. Identify common failure patterns
4. Fix underlying issues before rerunning

### Watchdog Alerts

The OpsVisibilityWatchdog runs every 10 minutes. If it reports failures:

1. Check `/ops/watchdog/status` for current status
2. Review transactions sent to DLQ
3. Investigate why transactions are stuck
4. Manual intervention may be required for persistent failures

### Rollback Procedures

Retro-ops does not modify source data. To "rollback":

1. Identify affected transactions from the run receipts
2. Contact downstream systems to reverse any changes
3. Clear idempotency records if needed (requires DBA access)

---

## Contact Information

- **Level 1 (Ops Team)**: acbops@korenet.cloud
- **Level 2 (Engineering)**: engineering@korenet.cloud
- **Level 3 (On-Call)**: oncall@korenet.cloud

---

*Document Version: 1.0.0*
*Last Updated: 2025-12-21*
