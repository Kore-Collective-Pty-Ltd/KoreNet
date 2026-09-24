# KoreNet Operations Scripts

This directory contains operational scripts for managing KoreNet production deployments, settlements, and financial operations.

## Overview

The KoreNet operations toolkit provides comprehensive automation for:

- **Multi-KoreID Settlement Processing**: Batch processing of financial settlements with dry-run validation
- **ACK Collection & Reconciliation**: Automated acknowledgment capture from SWIFT, RTGS, and blockchain networks
- **Vault Operations**: Emergency vault locking and fund management
- **Audit Trail Generation**: Comprehensive proof-of-settlement documentation
- **Production Safety**: Dry-run validation before live execution

## Scripts

### kore_push_all.sh

**Purpose**: One-shot dry-run → live push script for multiple KoreIDs with audit capture and reconciliation.

**Features**:
- Three-phase execution: Dry-run → Live Push → Reconciliation
- Parallel processing of multiple KoreIDs
- Automatic log capture from Kubernetes deployments
- ACK sniffing from router and connector logs
- Emergency vault lock capability
- Comprehensive proof-of-settlement generation

**Usage**:
```bash
./kore_push_all.sh /path/to/settlement.json [KORE-TXN-1] [KORE-TXN-2] ...

# Example with explicit KoreIDs
./kore_push_all.sh ./settlements.json KORE-TXN-001 KORE-TXN-002 KORE-TXN-003

# Example with auto-extraction (picks first 6 from file)
./kore_push_all.sh ./settlements.json
```

**Environment Variables**:
```bash
# Required
export KORECTL_BIN="/usr/local/bin/korectl"           # Path to korectl binary
export KUBE_NAMESPACE="korenet"                       # Kubernetes namespace
export KORENET_PROD_TOKEN="your-bearer-token"        # API authentication

# Optional
export KOREROUTER_DEPLOY="deployment/korerouter-prod"
export KORENET_API_DEPLOY="deployment/korenet-api-prod"
export CONNECTOR_DEPLOYS="deployment/korenet-connector-swift deployment/korenet-connector-rtgs"
export VAULT_ID="550e8400-e29b-41d4-a716-446655440000"
export DRYRUN_WAIT_SEC=10
export LIVE_WAIT_SEC=15
```

**Output Structure**:
```
kore_push_YYYYMMDD_HHMMSS/
├── logs/                          # Kubernetes logs
├── acks/                          # Collected acknowledgments
│   ├── KORE-TXN-001_ack.json
│   └── KORE-TXN-002_ack.json
├── proof_of_settlement/           # Settlement proofs
│   ├── KORE-TXN-001_proof.json
│   └── KORE-TXN-002_proof.json
├── dryrun_KORE-TXN-001/          # Dry-run artifacts
│   ├── resubmit_stdout.log
│   ├── resubmit_stderr.log
│   ├── korerouter.log
│   └── transformer_output.log
├── live_KORE-TXN-001/            # Live push artifacts
│   ├── resubmit_stdout.log
│   ├── korerouter.log
│   └── korerouter_ack_sniff.log
├── consolidated_bank_acks.json   # All ACKs consolidated
├── reconcile_stdout.log          # Reconciliation output
├── reconcile_stderr.log
└── SUMMARY.txt                   # Execution summary
```

**Phases**:

1. **Preflight Checks**
   - Validates kubectl connectivity
   - Verifies korectl binary availability
   - Checks deployment existence
   - Suggests snapshot/backup

2. **Dry-Run Phase** (mode: `prod-dryrun`)
   - Submits each KoreID in dry-run mode
   - Captures router and connector logs
   - Extracts transformer output (MT103, PACS.008)
   - Validates outbound message generation
   - Only proceeds with KoreIDs that pass validation

3. **Live Push Phase** (mode: `prod`)
   - Submits validated KoreIDs to production
   - Waits for ACK propagation
   - Captures real-time logs
   - Sniffs for ACKs (MT199, MT900, MT910, pacs.002)
   - Extracts bank message IDs
   - Creates proof-of-settlement skeletons

4. **Reconciliation Phase**
   - Consolidates all ACKs into single file
   - Runs korectl reconcile command
   - Merges ACKs into proof files
   - Attaches log references
   - Generates summary report

**Safety Features**:
- Non-interactive by default (one-shot execution)
- Dry-run validation before live push
- Emergency vault lock function (manual trigger)
- Comprehensive logging at every step
- Idempotency key generation
- Automatic error handling and continuation

**Emergency Procedures**:

If live push fails for critical KoreIDs:
```bash
# Option 1: Use vault_lock_emergency function in script
# Edit script and uncomment the vault lock call

# Option 2: Manual vault lock
korectl vault lock --vault-id <VAULT_ID> \
  --reason "Emergency rollback" \
  --koreids "KORE-TXN-001,KORE-TXN-002"
```

### korectl

**Purpose**: KoreNet Control CLI wrapper for settlement operations.

**Commands**:

```bash
# Resubmit transactions
korectl resubmit \
  --file settlements.json \
  --koreids KORE-TXN-001,KORE-TXN-002 \
  --mode prod-dryrun \
  --idempotency-key test-123

# Reconcile with external ACKs
korectl reconcile \
  --file settlements.json \
  --external-acks acks.json

# Lock vault
korectl vault lock \
  --vault-id vault-001 \
  --reason "Emergency rollback" \
  --koreids KORE-TXN-001,KORE-TXN-002

# Get transaction status
korectl status --koreid KORE-TXN-001
```

**Environment Variables**:
```bash
export KORENET_API_URL="https://api.korenet.cloud/api/v1"
export KORENET_PROD_TOKEN="your-bearer-token"
export KUBE_NAMESPACE="korenet"
```

**Note**: The current implementation is a placeholder wrapper. Production deployment requires:
- Actual API integration with KoreNet endpoints
- LICK HMAC-SHA256 authentication
- gRPC client for Fabric.Data service
- Error handling and retry logic
- Response parsing and validation

## Settlement JSON Format

See `example_settlement.json` for a complete reference. Key fields:

```json
{
  "settlement_id": "SETTLEMENT-YYYYMMDD-XXXXX",
  "version": "7.7.7",
  "settlement_type": "multi_koreid_batch",
  "transactions": [
    {
      "koreid": "KORE-TXN-YYYYMMDD-XXXX-XXXX-XXXX-XXXXXXXXXXXX",
      "transaction_type": "vault_to_vault|nostro_transfer|crypto_transfer|swift_mt103|bond_settlement",
      "amount": 5000000.00,
      "currency": "USD|EUR|GBP|ZAR",
      "status": "pending_submission",
      "settlement_rail": "SWIFT|SEPA|FEDWIRE|BLOCKCHAIN|RTP|ACH",
      "priority": "high|medium|low",
      "compliance_status": "approved",
      "signers": ["bryan-maiden", "general-benjii"],
      "metadata": {
        "purpose": "Description",
        "reference": "REF-XXX-YYYY",
        "pid_code": "PID-XXX-YYY"
      }
    }
  ],
  "compliance": {
    "basel_iii_validated": true,
    "fatf_travel_rule_compliant": true,
    "ofac_screening_passed": true,
    "aml_kyc_verified": true
  },
  "settlement_config": {
    "mode": "T+0",
    "finality_required": true,
    "multi_signature_threshold": 2,
    "auto_reconciliation": true
  }
}
```

## Prerequisites

### System Requirements

1. **Kubernetes Access**
   ```bash
   # Configure kubectl for KoreNet AKS cluster
   az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
   
   # Verify access
   kubectl get ns korenet
   kubectl get deployments -n korenet
   ```

2. **Required Tools**
   - `kubectl` (v1.28+)
   - `helm` (v3.12+)
   - `jq` (v1.6+)
   - `curl` (v7.68+)
   - `bash` (v5.0+)

3. **Authentication**
   ```bash
   # Generate superadmin JWT token
   cd /home/ubuntu/repos/KoreNet
   python3 scripts/generate_superadmin_jwt.py
   
   # Export token
   export KORENET_PROD_TOKEN="<generated-token>"
   ```

4. **Azure Key Vault Access**
   ```bash
   # Fetch LICK HMAC key
   az keyvault secret show \
     --vault-name koreconfigsa \
     --name KORE-LICK-HMAC-KEY \
     --query value -o tsv
   ```

### Deployment Verification

Before running settlement operations:

```bash
# Check KoreNet API health
kubectl get pods -n korenet | grep korenet-api

# Check router deployment
kubectl get pods -n korenet | grep korerouter

# Check connector deployments
kubectl get pods -n korenet | grep connector

# Verify ingress
kubectl get ingress -n korenet
```

## Best Practices

### Pre-Execution Checklist

- [ ] Verify all KoreIDs exist in settlement file
- [ ] Confirm compliance approvals are current
- [ ] Check vault balances are sufficient
- [ ] Ensure multi-signature approvals are in place
- [ ] Take snapshots of KoreVault and KoreGL databases
- [ ] Verify Kubernetes cluster health
- [ ] Confirm external bank systems are operational
- [ ] Set up monitoring/alerting for execution

### During Execution

- Monitor script output in real-time
- Watch Kubernetes pod logs in parallel terminal
- Check Teams notifications (if configured)
- Verify ACK collection in real-time
- Be prepared to trigger emergency vault lock

### Post-Execution

- Review SUMMARY.txt for overall status
- Verify all expected ACKs were received
- Check proof-of-settlement files are complete
- Reconcile with bank general ledgers
- Archive artifacts for audit trail
- Update settlement tracking systems
- Notify stakeholders of completion

## Troubleshooting

### Common Issues

**Issue**: `korectl: command not found`
```bash
# Solution: Set KORECTL_BIN environment variable
export KORECTL_BIN="/path/to/korectl"
# Or add korectl to PATH
export PATH="$PATH:/home/ubuntu/repos/KoreNet/scripts/operations"
```

**Issue**: Dry-run fails with "No outbound transform found"
```bash
# Check transformer logs
cat kore_push_*/dryrun_*/transformer_output.log

# Verify router configuration
kubectl describe deployment korerouter-prod -n korenet

# Check router logs
kubectl logs -n korenet deployment/korerouter-prod --tail=100
```

**Issue**: No ACKs received in live push
```bash
# Check connector logs
kubectl logs -n korenet deployment/korenet-connector-swift --tail=200

# Verify bank connectivity
kubectl exec -n korenet deployment/korenet-connector-swift -- curl -v <bank-endpoint>

# Manual ACK search
grep -r "ACK\|MT199\|MT900\|pacs.002" kore_push_*/live_*/
```

**Issue**: Reconciliation fails
```bash
# Check reconcile logs
cat kore_push_*/reconcile_stderr.log

# Verify ACK file format
jq . kore_push_*/consolidated_bank_acks.json

# Manual reconciliation
korectl reconcile --file settlements.json --external-acks acks.json --verbose
```

### Log Analysis

```bash
# Search for errors across all logs
find kore_push_* -name "*.log" -exec grep -l "ERROR\|FATAL\|FAILED" {} \;

# Extract all bank message IDs
find kore_push_* -name "*_ack.json" -exec jq -r '.bank_msg_id' {} \;

# Check transformer success rate
grep -r "OUTBOUND: MT\|OUTBOUND: pacs" kore_push_*/dryrun_*/transformer_output.log | wc -l

# Find missing ACKs
diff <(jq -r '.transactions[].koreid' settlements.json) \
     <(ls kore_push_*/acks/*.json | xargs -n1 basename | sed 's/_ack.json//')
```

## Integration with KoreNet Infrastructure

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    kore_push_all.sh                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  Dry-Run     │→ │  Live Push   │→ │ Reconcile    │     │
│  │  Validation  │  │  Execution   │  │ & Proof Gen  │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                       korectl CLI                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  resubmit    │  │  reconcile   │  │  vault lock  │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              KoreNet API (api.korenet.cloud)                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ Settlement   │  │  Vault       │  │  Compliance  │     │
│  │ Service      │  │  Service     │  │  Service     │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                    KoreRouter Module                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ Transformer  │→ │  Connector   │→ │  Bank/Chain  │     │
│  │ (MT/PACS)    │  │  (SWIFT/RTP) │  │  Networks    │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
```

### Data Flow

1. **Settlement Submission**
   - Script reads settlement JSON
   - Validates KoreID format and structure
   - Submits to KoreNet API via korectl

2. **Transformation**
   - KoreRouter receives settlement request
   - Transformer converts to MT103/PACS.008
   - Adds compliance headers and signatures

3. **Routing**
   - Router selects optimal rail (SWIFT/SEPA/Blockchain)
   - Connector establishes bank/chain connection
   - Message transmitted with idempotency key

4. **ACK Collection**
   - Connectors listen for MT199/MT900/pacs.002
   - ACKs captured in logs and forwarded to API
   - Script sniffs logs for ACK patterns

5. **Reconciliation**
   - Consolidates ACKs from all sources
   - Matches against original settlement
   - Generates proof-of-settlement documents

## Security Considerations

### Authentication

- **LICK HMAC-SHA256**: All inter-service communication uses LICK signatures
- **Bearer Tokens**: API access requires valid JWT tokens
- **Multi-Signature**: High-value transfers require 2+ approvals
- **Idempotency Keys**: Prevent duplicate submissions

### Audit Trail

Every execution generates:
- Timestamped logs for all operations
- Proof-of-settlement JSON files
- Bank ACK captures
- Reconciliation reports
- Summary documents

All artifacts should be:
- Archived to secure storage
- Retained per regulatory requirements (7+ years)
- Accessible for audit and compliance review
- Protected with encryption at rest

### Emergency Procedures

**Vault Lock**: Immediately prevents further transactions
```bash
korectl vault lock --vault-id <ID> --reason "Emergency" --koreids <IDs>
```

**Rollback**: Contact bank operations with:
- KoreID
- Bank message ID (UETR)
- Outbound message copy
- Timestamp of submission

## Version History

- **v7.7.7** (2025-10-21): Initial release
  - Multi-KoreID batch processing
  - Three-phase execution (dry-run → live → reconcile)
  - Automatic ACK collection
  - Proof-of-settlement generation
  - Emergency vault lock capability

## Support

For issues or questions:
- **Documentation**: `/home/ubuntu/repos/KoreNet/docs/`
- **Runbooks**: `/home/ubuntu/repos/KoreNet/docs/runbooks/`
- **GitHub Issues**: Create issue in KoreNet repository
- **Teams**: #korenet-operations channel

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
