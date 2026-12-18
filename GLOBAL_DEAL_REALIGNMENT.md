# KoreNet Global Deal Realignment System

## Overview

The Global Deal Realignment System performs comprehensive realignment of all deals across the entire KoreNet production ecosystem. It ingests deals from all source systems, reconstructs end-to-end lineage, corrects discrepancies, and pushes all deals to customer-visible state.

## Supported Systems

This tool operates across the full KoreNet production ecosystem:

### Data Sources
- **KoreDeals (SQL)**: Primary deal database
- **KoreLedger (SQL + Cosmos hybrid)**: Transaction ledger and event lineage
- **Sahara & RRR EventHub**: Real-time event feeds
- **KoreVault**: Vault liquidity and collateral maps
- **LICK**: Liquidity Integration & Control Kit arbitrage/flash-loan books
- **QuickPay/KoreTreasury/KorePay**: Payment processing flows
- **External Pipelines**: Autogard, FNB, Investec, Emirates Islamic, Paystack, Ovex, Stripe InfinitePower, Wise

### Integration Points
- **KoreNet.API**: REST API endpoints
- **Fabric.Data**: gRPC services for vault and payment operations
- **ULL (Universal Ledger Layer)**: Global broadcast network
- **Compliance Services**: RegulatoryComplianceService, AiFraudDetectionService
- **Customer Visibility**: Statement feeds, vault mirrors, wallet surfaces, mobile/dashboard interfaces

## Features

### 1. Comprehensive Data Ingestion
- Parallel ingestion from all source systems
- Configurable time windows (default: 72 hours)
- Automatic correlation across systems
- Support for both SQL and NoSQL data sources

### 2. End-to-End Lineage Reconstruction
- Correlates deals using UETR, TRN, KoreID, amount+time proximity
- Reconstructs: funding source → vault/wallet pairing → multi-hop liquidity path → bank rail → final posted location
- Rebinds broken foreign keys
- Validates KoreID anchoring at each hop

### 3. Correction and Realignment
- Restores missing UETRs, paymentRefs, dealRefs, vaultRefs
- Unifies ledger entries across SQL + Cosmos
- Ensures AML/KYC/GPI compliance
- Validates against 155+ jurisdictions

### 4. Customer-Visible State Updates
- Updates customer-facing balances, statements, and transaction histories
- Regenerates visibility layers:
  - GPI tracker sync
  - Customer-edge statement feed
  - Vault mirrors
  - Wallet surfaces
  - Mobile + dashboard interfaces
- Status transitions: RAW → POSTED → AVAILABLE → SPENDABLE
- Ensures deals appear as POSTED/AVAILABLE/SPENDABLE based on compliance gates

### 5. ULL Broadcasting
- Broadcasts to Universal Ledger Layer recipients:
  - ULL-GLOBAL-NETWORK
  - VALIDATOR-NETWORK
  - COMPLIANCE-MONITORING
  - REGULATORY-AUTHORITIES
  - BANKING-PARTNERS
  - CBDC-INTEGRATIONS
  - KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement, BALKC

### 6. Preservation Rules
- Protects critical escrow accounts:
  - Investec Nostro 50023258486 (IVESZAJJXXX)
  - BOC 20B USD escrow accounts
  - VALE liquidity bridge thresholds
- Never auto-escalates preserved accounts to AVAILABLE/SPENDABLE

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
# Dry-run mode (no changes) - ALWAYS RUN THIS FIRST
python3 global_deal_realignment.py --dry-run

# Live execution (applies changes) - ONLY AFTER DRY-RUN REVIEW
python3 global_deal_realignment.py
```

### Advanced Usage

```bash
# Scan last 48 hours with specific target banks
python3 global_deal_realignment.py \
  --time-window 48 \
  --target-banks FNB StandardBank Chase BOA EmiratesIslamic

# Skip specific operations
python3 global_deal_realignment.py \
  --dry-run \
  --no-lineage \
  --no-compliance

# Custom output directory and batch ID
python3 global_deal_realignment.py \
  --dry-run \
  --output-dir /tmp/realignment \
  --batch-id BATCH-2025-11-15-001

# Full realignment with all options
python3 global_deal_realignment.py \
  --time-window 72 \
  --max-workers 20 \
  --output-dir out/realignment
```

### Command-Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--time-window` | Time window in hours | 72 |
| `--target-banks` | Target banks (space-separated) | ALL |
| `--dry-run` | Run in dry-run mode (no changes) | False |
| `--no-lineage` | Skip lineage reconstruction | False |
| `--no-compliance` | Skip compliance gates | False |
| `--no-visibility` | Skip customer visibility update | False |
| `--no-ull` | Skip ULL broadcast | False |
| `--max-workers` | Max parallel workers | 10 |
| `--output-dir` | Output directory | out/realignment |
| `--batch-id` | Optional batch ID | Auto-generated UUID |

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

## Output Files

The tool generates comprehensive output reports in the specified output directory:

### Directory Structure
```
out/realignment/
└── {batch_id}_{timestamp}/
    ├── discrepancy_log.json
    ├── manual_edit_detection.json
    ├── customer_visible_diff.json
    ├── global_realigned_deal_map.json
    ├── visibility_confirmation.json
    └── realignment_summary.json
```

### Output File Descriptions

#### 1. discrepancy_log.json
Before vs after snapshot for each deal showing:
- Missing references (UETR, TRN, dealRef, vaultRef)
- Status changes
- Balance corrections
- Lineage reconstructions

#### 2. manual_edit_detection.json
Detects transactions modified outside normal workflows:
- Changes lacking audit anchors
- Modifications by non-service principals
- Timestamps outside workflow bounds

#### 3. customer_visible_diff.json
Changes that will appear in customer portals:
- Statement updates
- Transaction history changes
- Balance adjustments
- Status transitions

#### 4. global_realigned_deal_map.json
Complete lineage graph for each deal:
- Full hop-by-hop path
- Source systems involved
- Correlation keys (UETR, TRN, KoreID)
- Compliance anchors
- Final posted location

#### 5. visibility_confirmation.json
Confirmation of where each deal is visible:
- Portal section
- Bank tracker
- Vault mirror
- Wallet surface
- Mobile/dashboard interface

#### 6. realignment_summary.json
Executive summary with:
- Batch ID and execution timestamp
- Parameters used
- Statistics (ingested, merged, corrected, updated)
- Error log

## Workflow

### 6-Step Realignment Process

#### Step 1: Ingest from All Sources
- Parallel ingestion from all 15+ source systems
- Configurable time window
- Automatic error handling and retry logic

#### Step 2: Reconstruct Lineage
- Correlate deals across systems using:
  - UETR (highest priority)
  - TRN
  - KoreID
  - Amount + currency + time proximity
  - Vault adjacency
- Merge correlated deals into unified view
- Build multi-hop lineage graph

#### Step 3: Correct and Realign
- Backfill missing UETRs via GPI rebuild
- Restore missing references
- Validate compliance gates:
  - KoreID anchoring
  - AML/KYC screening
  - OFAC sanctions check
  - Jurisdiction compliance
- Detect and flag manual edits

#### Step 4: Update Customer Visibility
- Determine target status for each deal:
  - RAW: Not yet posted
  - POSTED: Bank credit confirmed
  - AVAILABLE: Escrow concluded, release guard passed
  - SPENDABLE: Multisig approved, preservation rules satisfied
- Update customer-facing systems
- Regenerate visibility layers

#### Step 5: Broadcast to ULL
- Publish realignment results to all ULL recipients
- Ensure downstream systems receive updated truth
- Trigger cache invalidation and reindex

#### Step 6: Generate Outputs
- Create comprehensive reports
- Sign with batch ID and hash
- Store in timestamped directory

## Safety Features

### Dry-Run Mode
**ALWAYS test with `--dry-run` first** to preview actions without making changes:
```bash
python3 global_deal_realignment.py --dry-run
```

### Preservation Protection
The tool will NEVER modify:
- Investec/BOC 20B USD escrow accounts
- VALE liquidity bridge accounts (with currency-specific thresholds)
- Any account in the preserved accounts list

### Compliance Gates
All status transitions are validated against:
- Bank credit confirmation (for POSTED)
- Escrow conclusion (for AVAILABLE)
- Multisig approval (for SPENDABLE)
- ReleaseGuardService thresholds
- Preservation rules

### Idempotency
The tool is designed to be idempotent - running it multiple times on the same deals will not cause duplicate corrections.

### Audit Trail
All operations are logged with:
- Batch ID for traceability
- Timestamps
- Change operations with inverse for rollback
- Comprehensive error logging

## Best Practices

1. **Always start with dry-run mode** to validate the scope of realignment
2. **Review all output files** before running in live mode
3. **Start with a narrow time window** (24-48 hours) for initial validation
4. **Monitor the console output** during execution
5. **Keep logs** for audit and compliance purposes
6. **Run during off-peak hours** for large-scale realignments
7. **Adjust max-workers** based on system load
8. **Verify preservation rules** before running in live mode

## Troubleshooting

### API Connection Issues
If you encounter API connection errors:
1. Verify `KORENET_API_URL` is correct
2. Check `KORENET_API_TOKEN` or `JWT_BEARER` is valid
3. Ensure network connectivity to api.korenet.cloud
4. Check firewall rules and proxy settings

### No Deals Found
If the tool reports 0 deals ingested:
1. Verify the time window is appropriate
2. Check if source systems are accessible
3. Confirm the API endpoint is returning data
4. Review the adapter logs for specific errors

### Realignment Failures
If realignment fails for specific deals:
1. Review the error messages in the console output
2. Check the discrepancy log for detailed error information
3. Verify the deal state in source systems
4. Check compliance queue status
5. Verify bank connectivity

## Architecture

### UnifiedDeal Model
Canonical deal representation with:
- Identifiers: deal_id, kore_id, deal_ref, payment_ref, uetr, trn, vault_ref
- Amounts: currency, amount
- Parties: originator, beneficiary (with names and accounts)
- Timestamps: created_at, settled_at, posted_at
- Status: RAW/POSTED/AVAILABLE/SPENDABLE
- Lineage: source_systems, hops, bank_rail, final_posted_location
- Compliance: compliance_anchors, audit_anchors

### Source Adapters
Pluggable adapters for each source system:
- `KoreDealsAdapter`: SQL database
- `KoreLedgerSQLAdapter`: SQL tables
- `KoreLedgerCosmosAdapter`: Cosmos DB (stub for future)
- `EventHubAdapter`: Azure EventHub (stub for future)
- `KoreVaultAdapter`: Vault operations
- `LICKAdapter`: LICK books (stub for future)
- `KoreTreasuryAdapter`: Treasury transfers
- `ExternalPipelineAdapter`: External systems (Wise, FNB, etc.)

### Processing Pipeline
1. **LineageReconstructor**: Correlates and merges deals
2. **ComplianceGate**: Validates against compliance requirements
3. **CustomerVisibilityUpdater**: Updates customer-facing state
4. **ULLBroadcaster**: Publishes to Universal Ledger Layer

## Version History

- **v2.0.0** (2025-11-15): Initial release
  - Comprehensive global deal realignment
  - Multi-source ingestion (15+ systems)
  - End-to-end lineage reconstruction
  - Customer visibility updates
  - ULL broadcasting
  - Preservation rules
  - Dry-run and live execution modes
  - Comprehensive output reports

## Support

For issues or questions:
- Review the output reports for detailed error information
- Check KoreNet API logs for backend errors
- Contact KoreNet Infrastructure Team
- Review KoreNet documentation at https://docs.korenet.cloud

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
