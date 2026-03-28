# Retro-Ops-Runall Operator Runbook

**Version:** 7777.7.7  
**Module:** KoreNet.Ops.Commands  
**Author:** Kore Collective Pty Ltd (Reg: 2020/118214/07)  
**Last Updated:** 2024-12-21

## Overview

The `retro-ops-runall` command executes a complete retroactive operations reconciliation workflow for KoreNet treasury operations. This command performs visibility rebroadcast for previously released/credited transactions where downstream visibility or settlement indexing was incomplete.

**Key Characteristics:**
- **Idempotent**: No duplicate credits or releases will be created
- **Replay-enabled**: Explicitly designed for historical transaction processing
- **Audit-ready**: Generates comprehensive receipts, hashes, and PDF documentation
- **Safe defaults**: Running with no arguments uses production-safe defaults

## Quick Start

### Minimum Command (Safe Defaults)

```bash
python -m ops_commands.cli
```

Or if installed:

```bash
retro-ops-runall
```

### Production Command

```bash
retro-ops-runall --env prod --from GENESIS --to NOW --send-email false
```

### Dry-Run (Recommended First Step)

```bash
retro-ops-runall --dry-run --env prod --from GENESIS --to NOW
```

## Command Reference

### Basic Syntax

```
retro-ops-runall [OPTIONS]
```

### Supported Flags

| Flag | Type | Default | Description |
|------|------|---------|-------------|
| `--tenant` | string | `korenet` | Tenant identifier |
| `--env` | string | `prod` | Environment (prod/staging) |
| `--from` | string | `GENESIS` | Scope start (GENESIS or ISO date) |
| `--to` | string | `NOW` | Scope end (NOW or ISO date) |
| `--statuses` | comma_list | `RELEASED,POSTED,CREDIT_CONFIRMED` | Transaction statuses to include |
| `--only-not-visible` | boolean | `false` | Only process transactions not yet visible |
| `--only-not-settled` | boolean | `false` | Only process transactions not yet settled |
| `--channels` | comma_list | `core_ledger,treasury_mirror,bank_facing_index` | Channels to rebroadcast |
| `--dry-run` | boolean | `false` | Simulate without making changes |
| `--send-email` | boolean | `false` | Send email notification |
| `--email-to` | comma_list | `[]` | Email recipients |
| `--pdf-branding` | string | `kore` | PDF branding (kore/generic) |
| `--output-dir` | path | `./retro_ops_output` | Output directory |
| `--max-items` | int | `None` | Maximum items to process |
| `--concurrency` | int | `8` | Parallel processing limit |
| `--fail-fast` | boolean | `false` | Stop on first failure |
| `--tag` | string | `""` | Optional run tag for identification |

## Safe Operation Procedures

### Pre-Flight Checklist

Before running the command in production:

1. **Verify Environment Variables**
   ```bash
   echo $KORENET_API_URL
   echo $KORENET_BEARER_TOKEN
   echo $LICK_SECRET  # Optional, for HMAC auth
   ```

2. **Run Dry-Run First**
   ```bash
   retro-ops-runall --dry-run --env prod --from GENESIS --to NOW --max-items 10
   ```

3. **Review Dry-Run Output**
   - Check `summary/global_summary.json` for transaction count
   - Review `receipts/per_transaction_receipts.jsonl` for affected transactions
   - Verify no unexpected transactions are included

4. **Confirm Scope**
   - Verify date range is correct
   - Verify status filters are appropriate
   - Verify channel selection is correct

### Production Execution

1. **Execute with Limited Scope First**
   ```bash
   retro-ops-runall --env prod --from 2024-01-01 --to 2024-01-31 --max-items 100
   ```

2. **Monitor Progress**
   - Watch `logs/run.log` for real-time progress
   - Check for exceptions in the log output

3. **Full Execution**
   ```bash
   retro-ops-runall --env prod --from GENESIS --to NOW --send-email false
   ```

### Post-Execution Verification

1. **Check Run Summary**
   ```bash
   cat {output_dir}/run_{timestamp}/summary/global_summary.json | jq .
   ```

2. **Verify Master Hash**
   ```bash
   cat {output_dir}/run_{timestamp}/hashes/master_hash.txt
   ```

3. **Review Exceptions**
   ```bash
   grep "EXCEPTION" {output_dir}/run_{timestamp}/logs/run.log
   ```

## Artifact Structure

After execution, the following artifacts are created:

```
{output_dir}/run_{timestamp}_{tag}/
├── receipts/
│   ├── per_transaction_receipts.jsonl    # Line-delimited JSON receipts
│   └── per_transaction_receipts.csv      # CSV format receipts
├── summary/
│   └── global_summary.json               # Overall run summary
├── pdf/
│   └── execution_receipt_pack.pdf        # PDF receipt pack
├── email/
│   ├── bank_notice.eml                   # Email in EML format
│   └── bank_notice.txt                   # Email in plain text
├── logs/
│   └── run.log                           # Detailed execution log
├── hashes/
│   └── master_hash.txt                   # Master execution hash
├── config.json                           # Resolved configuration
└── bundle/
    └── RUN_ALL_RETRO_OPS_GLOBAL.zip      # Complete artifact bundle
```

## Sharing Receipts with Banks

### Preparing the Bank Package

1. **Locate the ZIP Bundle**
   ```bash
   ls {output_dir}/run_{timestamp}/bundle/RUN_ALL_RETRO_OPS_GLOBAL.zip
   ```

2. **Verify Contents**
   ```bash
   unzip -l {output_dir}/run_{timestamp}/bundle/RUN_ALL_RETRO_OPS_GLOBAL.zip
   ```

3. **Extract PDF for Review**
   ```bash
   unzip -p {output_dir}/run_{timestamp}/bundle/RUN_ALL_RETRO_OPS_GLOBAL.zip pdf/execution_receipt_pack.pdf > review.pdf
   ```

### Sending to Bank

**Option A: Manual Email**

1. Open the email draft:
   ```bash
   cat {output_dir}/run_{timestamp}/email/bank_notice.txt
   ```

2. Copy the subject and body into your email client

3. Attach the ZIP bundle: `RUN_ALL_RETRO_OPS_GLOBAL.zip`

4. Send to the bank's treasury operations team

**Option B: Automated Email (if configured)**

```bash
retro-ops-runall --env prod --from GENESIS --to NOW \
    --send-email true \
    --email-to treasury@bank.com,ops@bank.com
```

### Bank Communication Template

The generated email follows this template:

```
Subject: Treasury Ops Reconciliation Completed – Receipts Attached

Dear Treasury Operations Team,

This notice confirms completion of a retroactive treasury operations 
reconciliation covering previously released and credited transactions 
where downstream visibility or settlement indexing was incomplete.

This action constituted an ops-level reconciliation and visibility 
rebroadcast only. No new payments were initiated and no duplicate 
credits were created. Idempotent controls and full audit validation 
were applied.

Attached are execution receipts for each affected transaction and a 
consolidated execution summary, including reconciliation hashes and 
timestamps.

Final state for all reconciled items is confirmed as visible, settled, 
and available. Any items listed as exceptions require bilateral ops 
review only.

Please acknowledge receipt.

Regards,
{signatory_name}
{signatory_title}
```

### Required Signatories

For official bank communications, the following signatories should be included:

- **BW Maiden Governor** - Primary authorization
- **Kore Society Sovereign DAO Cooperative** - Institutional endorsement
- **General Benjii** - Operations verification
- **Notary Public** - Legal attestation

## Troubleshooting

### Common Issues

**Issue: API Connection Failed**
```
⚠ Failed to connect to KoreNet API
```
**Solution:**
1. Verify `KORENET_API_URL` environment variable
2. Check network connectivity
3. Verify bearer token is valid
4. The command will fall back to offline mode if API is unavailable

**Issue: Authentication Failed**
```
401 Unauthorized
```
**Solution:**
1. Verify `KORENET_BEARER_TOKEN` is set and valid
2. For LICK auth, verify `LICK_SECRET` is set
3. Ensure token has admin/ops_controller role

**Issue: Idempotency Lock Failed**
```
Failed to acquire idempotency lock
```
**Solution:**
1. Another process may be running - wait for completion
2. Check for stale locks in distributed lock store
3. Use `--tag` to create a unique run identifier

**Issue: PDF Generation Failed**
```
ReportLab not available, using text fallback
```
**Solution:**
1. Install ReportLab: `pip install reportlab`
2. Text fallback is functional but less formatted

### Log Analysis

**View All Exceptions:**
```bash
grep -E "EXCEPTION|ERROR|FAILED" {output_dir}/run_{timestamp}/logs/run.log
```

**View Transaction Outcomes:**
```bash
grep "Reconciled:" {output_dir}/run_{timestamp}/logs/run.log
```

**View Configuration Used:**
```bash
cat {output_dir}/run_{timestamp}/config.json | jq .
```

## HTTP API Endpoint

If the HTTP wrapper is deployed, the command can also be invoked via REST API:

### Endpoint

```
POST /ops/retro-ops-runall
```

### Authentication

Requires one of:
- Bearer token with `admin`, `superadmin`, or `ops_controller` role
- LICK HMAC signature (`x-lick-sig`, `x-lick-ts` headers)

### Request Body

```json
{
  "tenant": "korenet",
  "environment": "prod",
  "scope_start": "GENESIS",
  "scope_end": "NOW",
  "statuses_in_scope": ["RELEASED", "POSTED", "CREDIT_CONFIRMED"],
  "dry_run": false,
  "send_email": false,
  "concurrency": 8
}
```

### Response

```json
{
  "run_id": "RETRO-OPS-20241221-120000-ABC123",
  "status": "completed",
  "total_transactions": 150,
  "successful": 148,
  "failed": 2,
  "exceptions": 0,
  "master_execution_hash": "abc123def456...",
  "artifact_paths": {
    "receipts_jsonl": "/path/to/receipts.jsonl",
    "receipts_csv": "/path/to/receipts.csv",
    "summary": "/path/to/global_summary.json",
    "pdf": "/path/to/execution_receipt_pack.pdf",
    "zip": "/path/to/RUN_ALL_RETRO_OPS_GLOBAL.zip"
  },
  "start_time": "2024-12-21T12:00:00Z",
  "end_time": "2024-12-21T12:05:00Z"
}
```

### Async Execution

For long-running operations:

```
POST /ops/retro-ops-runall/async
```

Returns immediately with `run_id`. Check status at:

```
GET /ops/retro-ops-runall/status/{run_id}
```

## Security Considerations

1. **Never print secrets** - The command masks all sensitive values in logs
2. **Admin-only access** - HTTP endpoint requires elevated privileges
3. **Idempotent by design** - Safe to re-run without duplicate effects
4. **Audit trail** - All operations are logged with hashes for verification

## Example Workflows

### Daily Reconciliation

```bash
# Morning reconciliation for previous day
retro-ops-runall --env prod \
    --from $(date -d "yesterday" +%Y-%m-%d) \
    --to $(date +%Y-%m-%d) \
    --tag "daily-$(date +%Y%m%d)"
```

### Monthly Bank Report

```bash
# Generate monthly report for bank
retro-ops-runall --env prod \
    --from 2024-12-01 \
    --to 2024-12-31 \
    --pdf-branding kore \
    --tag "monthly-dec-2024"
```

### Emergency Visibility Fix

```bash
# Fix visibility for specific status
retro-ops-runall --env prod \
    --from GENESIS \
    --to NOW \
    --statuses RELEASED \
    --only-not-visible \
    --tag "emergency-visibility-fix"
```

## Support

For issues or questions:
- **Documentation**: https://docs.korenet.cloud
- **Support**: ops@korechain.cloud
- **Emergency**: Contact Kore Collective Ops Controller

---

**Kore Collective Pty Ltd**  
Registration: 2020/118214/07  
Module Version: 7777.7.7
