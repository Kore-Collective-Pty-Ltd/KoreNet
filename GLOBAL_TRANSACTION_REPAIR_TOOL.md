# KoreNet Global Transaction Scan and Repair Tool

## Overview

The Global Transaction Scan and Repair Tool is a comprehensive system for identifying and repairing transactions that are settled internally in KoreNet but not visible to receiving banks. It applies rail-level, posting-level, ledger-level, and visibility-level corrections across the entire KoreNet production ecosystem.

## Supported Systems

This tool operates across the full KoreNet production ecosystem:
- **KoreLedger**: Transaction ledger and settlement tracking
- **KoreVault**: Vault and custody operations
- **KoreTreasury**: Treasury and liquidity management
- **KorePay**: Payment processing
- **RailBridge**: SWIFT/ISO 20022 message routing
- **BankBridge**: Bank integration and GL posting
- **MergeEngine**: Common vault merge operations
- **SWIFT/GPI Services**: UETR tracking and GPI sync
- **Local Rails**: Domestic payment rails
- **ComplianceOps**: AML/KYC/Sanctions screening
- **KoreChain**: Blockchain correlation services

## Features

### Parameterized Scope Control

The tool provides extensive parameters to control the scope of repair operations:

- **Time Window**: Configurable time window for scanning transactions (default: 72 hours)
- **Target Banks**: Specify specific banks or scan ALL banks (except excluded)
- **Transaction Types**: Include/exclude internal transfers, external transfers, merged flows, perpetual vaults
- **Repair Operations**: Enable/disable specific repair operations (UETR rebuild, GPI sync, compliance override, reconciliation)
- **Execution Mode**: Dry-run mode for testing or live execution for actual repairs
- **Batch Processing**: Automatic batch mode with configurable parallel workers

### Exclusion Rules

The tool implements comprehensive exclusion rules to prevent modification of specific transactions:

- **Bank Code Exclusions**: Exclude by SWIFT/BIC code (e.g., HSBCHKHH)
- **Country Exclusions**: Exclude by country code (e.g., HK for Hong Kong)
- **Bank Name Patterns**: Exclude by bank name patterns (e.g., "HSBC Hong Kong")
- **Transaction ID Exclusions**: Exclude specific transaction IDs

**Default Exclusions** (HSBC Hong Kong):
- Bank Code: `HSBCHKHH`
- Country: `HK`
- Bank Name Pattern: `HSBC Hong Kong`

## 10-Step Repair Workflow

### Step 1: Auto-Discovery
Scans KoreLedger for all transactions within the time window and filters to:
- Settled = True
- Posted = False OR BankVisible = False
- Excludes all transactions matching exclusion rules

### Step 2: Integrity Check (Ledger + Vault + Treasury)
For each included transaction:
- Validates settlement consistency across KoreLedger, KoreVault, KoreTreasury
- Confirms GL double-entry and vault release state
- Regenerates authoritative ledger state if discrepancies found

### Step 3: Rail Message Audit
Retrieves and validates message bundles:
- MT103 / PACS.008 (payment initiation)
- MT910 / PACS.002 (credit confirmation)
- CAMT.052/053/054 (account statements)
- ACK/NACK history
- Identifies missing or corrupt messages

### Step 4: Merge State Handling
For transactions originating or passing through common vaults:
- Verifies merge-state
- Finalizes merge if incomplete
- Recalculates final ledger endpoint

### Step 5: Bank Visibility + Posting Check
Queries BankBridge for:
- Posting status
- GL acceptance
- Customer-ledger commit
- AML, Fraud, Sanctions queues
- Reconciliation status
- Identifies where visibility fails for each transaction

### Step 6: UETR + GPI Repair
For included transactions:
- Checks UETR correlation
- Rebuilds GPI event trail if missing
- Re-broadcasts UETR to SWIFT GPI
- Syncs GPI visibility to receiving bank node

### Step 7: Posting + Visibility Enforcement
- Regenerates MT910/PACS.002 if missing
- Re-sends CAMT.053 for final posting
- Re-submits local-rail posting events if required
- Forces GL posting visibility to receiving bank via BankBridge

### Step 8: Compliance Queue Override
For transactions stuck in compliance queues:
- Extracts blocking metadata
- Validates legitimacy
- Issues "release-for-posting" if false-positive
- Never overrides compliance for excluded transactions

### Step 9: Global Reconciliation Sweep
- Compares KoreLedger, VaultEngine, RailBridge, and BankBridge
- Auto-fixes minor mismatches
- Summarizes structural issues requiring follow-up

### Step 10: Output Summary
Generates comprehensive structured report:
- Total transactions scanned
- Total corrected
- Excluded transactions (listed explicitly)
- Root cause per transaction
- Regenerated messages
- Updated posting statuses
- GPI/UETR sync results
- Compliance release results

## Installation

### Prerequisites

- Python 3.8 or higher
- `requests` library

### Install Dependencies

```bash
pip3 install requests
```

## Usage

### Basic Usage

```bash
# Dry-run mode (no changes)
python3 global_transaction_scan_and_repair.py --dry-run

# Live execution (applies repairs)
python3 global_transaction_scan_and_repair.py
```

### Advanced Usage

```bash
# Scan last 48 hours with specific target banks
python3 global_transaction_scan_and_repair.py \
  --time-window 48 \
  --target-banks FNB StandardBank Chase BOA EmiratesIslamic

# Exclude internal transfers and skip compliance override
python3 global_transaction_scan_and_repair.py \
  --no-internal \
  --no-compliance

# Exclude specific transaction IDs
python3 global_transaction_scan_and_repair.py \
  --exclude-txids TX123456 TX789012 TX345678

# Full repair with all options
python3 global_transaction_scan_and_repair.py \
  --time-window 72 \
  --target-banks FNB StandardBank \
  --max-workers 20
```

### Command-Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--time-window` | Time window in hours | 72 |
| `--target-banks` | Target banks (space-separated) | ALL (except excluded) |
| `--dry-run` | Run in dry-run mode (no changes) | False |
| `--no-internal` | Exclude internal transfers | False |
| `--no-external` | Exclude external transfers | False |
| `--no-merged` | Exclude merged flows | False |
| `--no-compliance` | Skip compliance override | False |
| `--no-uetr` | Skip UETR rebuild | False |
| `--no-gpi` | Skip GPI sync | False |
| `--no-reconciliation` | Skip reconciliation sweep | False |
| `--max-workers` | Max parallel workers | 10 |
| `--exclude-txids` | Additional transaction IDs to exclude | None |

## Environment Variables

The tool requires the following environment variables:

| Variable | Description | Required |
|----------|-------------|----------|
| `KORENET_API_URL` | KoreNet API base URL | No (default: https://api.korenet.cloud) |
| `KORENET_API_TOKEN` | KoreNet API authentication token | Yes |
| `JWT_BEARER` | Alternative JWT bearer token | Yes (if KORENET_API_TOKEN not set) |

### Setting Environment Variables

```bash
export KORENET_API_URL="https://api.korenet.cloud"
export KORENET_API_TOKEN="your-api-token-here"
```

Or use the JWT_BEARER token:

```bash
export JWT_BEARER="your-jwt-token-here"
```

## Output

### Console Output

The tool provides detailed console output for each step:

```
================================================================================
KoreNet Global Transaction Scan and Repair System
================================================================================
Mode: LIVE EXECUTION
Time Window: 72 hours
Target Banks: ALL (except excluded)
================================================================================

[STEP 1/10] Auto-Discovery - Scanning KoreLedger...
Fetched 150 transactions from KoreLedger
Discovery complete: 23 transactions require repair
Excluded: 4 transactions (HSBC HK and other exclusions)

[STEP 2/10] Integrity Check - Validating 23 transactions...
Integrity check complete: 23/23 validated

[STEP 3/10] Rail Message Audit - Checking message bundles...
Transaction TX123456 missing messages: MT910/PACS.002

...

================================================================================
REPAIR SUMMARY
================================================================================
Total Scanned: 150
Total Excluded (HSBC HK): 4
Total Requiring Repair: 23
Total Repaired: 21
Total Failed: 2

Summary saved to: transaction_repair_summary_20251113_235757.json
================================================================================
```

### JSON Report

The tool generates a comprehensive JSON report with the following structure:

```json
{
  "execution_timestamp": "2025-11-13T23:57:57.592173",
  "mode": "live",
  "parameters": {
    "time_window_hours": 72,
    "target_banks": null,
    "include_internal": true,
    "include_external": true,
    "include_merged_flows": true,
    "include_perpetual_vaults": true,
    "run_compliance_override": true,
    "run_uetr_rebuild": true,
    "run_gpi_sync": true,
    "run_reconciliation_sweep": true,
    "dry_run": false,
    "batch_mode": "auto",
    "max_workers": 10
  },
  "exclusion_rules": {
    "bank_codes": ["HSBCHKHH"],
    "bank_countries": ["HK"],
    "bank_name_patterns": ["HSBC Hong Kong"],
    "transaction_ids_count": 0
  },
  "statistics": {
    "total_scanned": 150,
    "total_excluded": 4,
    "total_requiring_repair": 23,
    "total_repaired": 21,
    "total_failed": 2
  },
  "results": [
    {
      "transaction_id": "TX123456",
      "payment_id": "PAY-20251113-0001",
      "status": "completed",
      "root_cause": "Missing MT910/PACS.002 message",
      "actions_taken": [
        "Regenerated MT910/PACS.002",
        "Forced GL posting visibility",
        "GPI synced successfully"
      ],
      "messages_regenerated": ["MT910", "CAMT053"],
      "posting_updated": true,
      "gpi_synced": true,
      "compliance_released": false,
      "errors": [],
      "timestamp": "2025-11-13T23:58:00.123456"
    }
  ]
}
```

## Safety Features

### Dry-Run Mode

Always test with `--dry-run` first to preview actions without making changes:

```bash
python3 global_transaction_scan_and_repair.py --dry-run
```

### Exclusion Protection

The tool will NEVER modify transactions matching exclusion rules:
- HSBC Hong Kong transactions are automatically excluded
- Additional exclusions can be specified via `--exclude-txids`

### Idempotency

The tool is designed to be idempotent - running it multiple times on the same transactions will not cause duplicate repairs.

### Audit Trail

All operations are logged with timestamps and can be traced through the JSON report.

## Best Practices

1. **Always start with dry-run mode** to validate the scope of repairs
2. **Review exclusion rules** before running in live mode
3. **Monitor the console output** during execution
4. **Review the JSON report** after completion
5. **Run during off-peak hours** for large-scale repairs
6. **Adjust max-workers** based on system load
7. **Keep logs** for audit and compliance purposes

## Troubleshooting

### API Connection Issues

If you encounter API connection errors:

1. Verify `KORENET_API_URL` is correct
2. Check `KORENET_API_TOKEN` or `JWT_BEARER` is valid
3. Ensure network connectivity to api.korenet.cloud
4. Check firewall rules and proxy settings

### No Transactions Found

If the tool reports 0 transactions requiring repair:

1. Verify the time window is appropriate
2. Check if all transactions are already posted and visible
3. Confirm the API endpoint is returning data
4. Review the exclusion rules

### Repair Failures

If repairs fail for specific transactions:

1. Review the error messages in the console output
2. Check the JSON report for detailed error information
3. Verify the transaction state in KoreLedger
4. Check compliance queue status
5. Verify bank connectivity via BankBridge

## Support

For issues or questions:
- Review the JSON report for detailed error information
- Check KoreNet API logs for backend errors
- Contact KoreNet Infrastructure Team
- Review KoreNet documentation at https://docs.korenet.cloud

## Version History

- **v1.0.0** (2025-11-13): Initial release
  - 10-step comprehensive repair workflow
  - HSBC Hong Kong exclusion support
  - Parameterized scope control
  - Dry-run and live execution modes
  - JSON report generation

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
