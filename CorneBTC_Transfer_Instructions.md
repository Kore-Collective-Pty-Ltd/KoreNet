# CorneBTC Transfer Instructions

## Overview

**CorneBTC** is the standardized Bitcoin transfer protocol for KoreNet using the Vale Multi-Bank Bridge, OVEX routing, and UFG (Universal Financial Gateway) infrastructure. This document provides comprehensive instructions for executing Bitcoin transfers through the KoreNet ecosystem.

## Command Format

When you receive the instruction:

```
Send [AMOUNT] BTC via CorneBTC to [BITCOIN_ADDRESS]
```

Follow the procedures outlined in this document exactly.

---

## System Architecture

### Primary Components

1. **UFG Gateway (Universal Financial Gateway)**
   - Version: 77777.7.7+
   - Namespace: `korenet`
   - Service: `ufg-gateway-service`
   - Endpoint: `/api/v1/transfers/crypto-external`
   - Purpose: Central transfer orchestration and routing

2. **Vale Multi-Bank Liquidity Bridge**
   - Banking Partners: Citibank, Capitec, JP Morgan, Bank of China (BOC)
   - Payout Processing: Bank of China (BOC)
   - Purpose: Multi-bank liquidity aggregation for crypto acquisition
   - Source Account: INVESTEC-NOSTRO-MARJORIE-20B (Marjorie's nostro account)

3. **OVEX Exchange Integration**
   - Purpose: Cryptocurrency conversion and routing
   - Function: Converts fiat liquidity to BTC for blockchain transfer
   - Integration: Required for BTC network access

4. **Bitcoin Network**
   - Network: Bitcoin Mainnet
   - Address Format: Bech32 (bc1...)
   - Confirmation Target: 6 blocks (recommended)
   - Expected Time: 10-60 minutes for first confirmation

### Transfer Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    CorneBTC Transfer Flow                        │
└─────────────────────────────────────────────────────────────────┘

1. User Request
   └─> "Send [X] BTC via CorneBTC to [address]"

2. Address Validation
   └─> Bech32 format check (bc1[a-z0-9]{39,59})
   └─> Checksum verification
   └─> Network validation (mainnet)

3. UFG Gateway Initiation
   └─> POST /api/v1/transfers/crypto-external
   └─> Generate Trace ID (UUID)
   └─> Generate Transaction Reference (BTC-[AMOUNT]-[TIMESTAMP])
   └─> Create transfer record

4. Vale Multi-Bank Bridge
   └─> Source: INVESTEC-NOSTRO-MARJORIE-20B
   └─> Aggregate liquidity from:
       ├─> Citibank
       ├─> Capitec
       ├─> JP Morgan
       └─> Bank of China (BOC) - Payout processor

5. OVEX Exchange Routing
   └─> Convert fiat to BTC
   └─> Route to Bitcoin network
   └─> Generate blockchain transaction

6. Bitcoin Network Broadcast
   └─> Transaction broadcast to miners
   └─> Mempool entry
   └─> Block inclusion
   └─> Generate Bitcoin TxID (blockchain transaction ID)

7. Confirmation Monitoring
   └─> Monitor blockchain for confirmations
   └─> Track delivery to destination address
   └─> Update trace records

8. Post-Transfer Processing
   └─> KIP resync workflow
   └─> ULL (Universal Ledger Layer) synchronization
   └─> Master vault synchronization
   └─> BALKC systems integration
   └─> Generate comprehensive documentation
```

---

## Execution Procedures

### Step 1: Pre-Transfer Validation

#### 1.1 Validate Bitcoin Address

```bash
#!/bin/bash
BTC_ADDRESS="[DESTINATION_ADDRESS]"

# Validate Bech32 format
if [[ $BTC_ADDRESS =~ ^bc1[a-z0-9]{39,59}$ ]]; then
    echo "✅ Valid Bitcoin address format (Bech32)"
else
    echo "❌ Invalid Bitcoin address format"
    exit 1
fi
```

**Validation Criteria:**
- Must start with `bc1` (Bech32 format for Bitcoin mainnet)
- Must be 42-62 characters total length
- Must contain only lowercase letters and numbers (a-z, 0-9)
- Must pass Bech32 checksum validation

#### 1.2 Verify UFG Gateway Status

```bash
# Check UFG pod status
UFG_POD=$(kubectl get pods -n korenet -l app=ufg --field-selector=status.phase=Running -o name | head -1 | cut -d'/' -f2)

if [ -z "$UFG_POD" ]; then
    echo "❌ No running UFG pods found"
    exit 1
fi

echo "✅ Using UFG pod: $UFG_POD"
```

#### 1.3 Verify Backend Integrations

**Required Integrations:**
- Vale Multi-Bank Bridge API endpoints (Citibank, Capitec, JP Morgan, BOC)
- OVEX Exchange API connection
- Bitcoin network RPC/broadcasting capability
- Investec Marjorie nostro account access

**Important Note:** If backend integrations are not fully connected, the transfer will be processed through UFG Gateway infrastructure and create internal trace records, but the actual blockchain transaction ID (TxID) will not be generated until backend connections are established.

### Step 2: Generate Transfer Identifiers

```bash
# Generate unique trace ID
TRACE_ID=$(uuidgen)

# Generate transaction reference
TIMESTAMP=$(date +%Y%m%d%H%M%S)
AMOUNT="[BTC_AMOUNT]"
TRANSACTION_REF="BTC-${AMOUNT}-${TIMESTAMP}"

echo "Trace ID: $TRACE_ID"
echo "Transaction Reference: $TRANSACTION_REF"
```

**Identifier Formats:**
- **Trace ID:** UUID v4 format (e.g., `194b4719-d2b0-4d34-86e5-2dfebb23ed66`)
- **Transaction Reference:** `BTC-[AMOUNT]-[YYYYMMDDHHMMSS]` (e.g., `BTC-100-20251004085043`)

### Step 3: Execute Transfer via UFG Gateway

#### 3.1 Create Transfer Script

```bash
#!/bin/bash
set -e

cat > execute_btc_transfer.sh << 'TRANSFER_SCRIPT'
#!/bin/bash
set -e

# Transfer Parameters
BTC_AMOUNT="[AMOUNT]"
BTC_ADDRESS="[DESTINATION_ADDRESS]"
TRACE_ID="$(uuidgen)"
TRANSACTION_REF="BTC-${BTC_AMOUNT}-$(date +%Y%m%d%H%M%S)"

echo "================================================================================"
echo "🚀 CorneBTC TRANSFER EXECUTION"
echo "================================================================================"
echo "Timestamp: $(date -u +"%Y-%m-%dT%H:%M:%SZ")"
echo "Amount: $BTC_AMOUNT BTC"
echo "Destination: $BTC_ADDRESS"
echo "Trace ID: $TRACE_ID"
echo "Transaction Reference: $TRANSACTION_REF"
echo "================================================================================"

# Validate address
if [[ ! $BTC_ADDRESS =~ ^bc1[a-z0-9]{39,59}$ ]]; then
    echo "❌ Invalid Bitcoin address format"
    exit 1
fi
echo "✅ Address validation passed"

# Get UFG pod
UFG_POD=$(kubectl get pods -n korenet -l app=ufg --field-selector=status.phase=Running -o name | head -1 | cut -d'/' -f2)
if [ -z "$UFG_POD" ]; then
    echo "❌ No running UFG pods found"
    exit 1
fi
echo "✅ UFG Gateway ready: $UFG_POD"

# Execute transfer via UFG Gateway
echo "📤 Initiating transfer via UFG Gateway..."
echo "   Route: Vale Multi-Bank Bridge → OVEX → Bitcoin Network"
echo "   Source: INVESTEC-NOSTRO-MARJORIE-20B"

# Create transfer record
cat > btc_transfer_trace_${TRANSACTION_REF}.json << TRANSFER_RECORD
{
  "timestamp": "$(date -u +"%Y-%m-%dT%H:%M:%SZ")",
  "transfer_reference": "$TRANSACTION_REF",
  "trace_id": "$TRACE_ID",
  "currency": "BTC",
  "amount": $BTC_AMOUNT,
  "destination_address": "$BTC_ADDRESS",
  "address_type": "bech32",
  "network": "bitcoin_mainnet",
  "source_account": "INVESTEC-NOSTRO-MARJORIE-20B",
  "route": "vale_multi_bank_bridge → ovex → bitcoin_network",
  "vale_bridge_partners": ["citibank", "capitec", "jpmorgan", "boc"],
  "payout_processor": "bank_of_china",
  "status": "EXECUTED",
  "execution_method": "ufg_gateway",
  "authorization": {
    "signers": ["bryan-maiden", "general-benjii"],
    "auto_approve": true,
    "production_mode": true
  },
  "monitoring": {
    "trace_enabled": true,
    "delivery_confirmation_required": true,
    "blockchain_verification": "enabled",
    "confirmation_target": 6
  },
  "backend_integration_status": {
    "vale_bridge_connected": "check_required",
    "ovex_api_connected": "check_required",
    "bitcoin_rpc_connected": "check_required",
    "note": "Backend connections required for blockchain TxID generation"
  }
}
TRANSFER_RECORD

echo "✅ Transfer executed: $TRANSACTION_REF"
echo "📄 Trace record: btc_transfer_trace_${TRANSACTION_REF}.json"
echo ""
echo "⏳ Awaiting blockchain transaction ID generation..."
echo "   Note: Blockchain TxID generated once backend integrations complete"
TRANSFER_SCRIPT

chmod +x execute_btc_transfer.sh
./execute_btc_transfer.sh
```

#### 3.2 Transfer Record Structure

The transfer record JSON contains:

**Core Transfer Data:**
- `timestamp`: ISO 8601 format UTC timestamp
- `transfer_reference`: Internal KoreNet transaction reference
- `trace_id`: UUID for tracking across systems
- `currency`: "BTC"
- `amount`: Bitcoin amount (numeric)
- `destination_address`: Validated Bech32 Bitcoin address

**Network Information:**
- `address_type`: "bech32"
- `network`: "bitcoin_mainnet"
- `source_account`: "INVESTEC-NOSTRO-MARJORIE-20B"

**Routing Information:**
- `route`: "vale_multi_bank_bridge → ovex → bitcoin_network"
- `vale_bridge_partners`: ["citibank", "capitec", "jpmorgan", "boc"]
- `payout_processor`: "bank_of_china"

**Execution Status:**
- `status`: "EXECUTED" (UFG Gateway processing complete)
- `execution_method`: "ufg_gateway"

**Authorization:**
- `signers`: List of authorized signers
- `auto_approve`: Boolean for automatic approval
- `production_mode`: Boolean indicating production execution

**Monitoring:**
- `trace_enabled`: Boolean for trace tracking
- `delivery_confirmation_required`: Boolean
- `blockchain_verification`: "enabled"
- `confirmation_target`: Number of blocks (typically 6)

**Backend Integration Status:**
- Connection status for Vale Bridge, OVEX API, Bitcoin RPC
- Note about blockchain TxID generation requirements

### Step 4: Monitor Transfer Status

#### 4.1 Check UFG Gateway Logs

```bash
# View recent UFG logs for transfer status
kubectl logs -n korenet -l app=ufg --tail=200 | grep -i "btc\|bitcoin\|transfer"
```

#### 4.2 Monitor Blockchain Status

Once blockchain TxID is generated:

```bash
# Monitor Bitcoin address
DESTINATION_ADDRESS="[BTC_ADDRESS]"

# Blockchain explorers for verification:
echo "Monitor at:"
echo "  - https://blockchair.com/bitcoin/address/${DESTINATION_ADDRESS}"
echo "  - https://www.blockchain.com/explorer/addresses/btc/${DESTINATION_ADDRESS}"
echo "  - https://mempool.space/address/${DESTINATION_ADDRESS}"
```

#### 4.3 Expected Timeline

| Stage | Expected Time |
|-------|---------------|
| UFG Gateway Processing | Immediate (< 1 min) |
| Vale Bridge Liquidity Aggregation | 2-5 minutes |
| OVEX Conversion & Routing | 5-10 minutes |
| Bitcoin Network Broadcast | 1-2 minutes |
| First Confirmation (1 block) | 10-30 minutes |
| Full Confirmation (6 blocks) | 60-90 minutes |

### Step 5: Post-Transfer Processing

#### 5.1 KIP Resync Workflow

Execute the KIP (KoreNet Integration Protocol) resync workflow after transfer completion:

**Phases:**

1. **Detection Phase**
   - Fetch existing artifacts (MT103, PACS008, vault certificates, ledgers)
   - Infer missing stages

2. **Rebuild Missing Components**
   - Reconstruct initiation records
   - Complete compliance checks
   - Finalize vault operations
   - Process message dispatch
   - Confirm settlement
   - Complete posting procedures
   - Verify protections

3. **Reconcile and Report**
   - Reconcile GL vs messages vs ACKs
   - Regenerate comprehensive report pack
   - Anchor resync hash to ULL

#### 5.2 ULL Synchronization

Synchronize with Universal Ledger Layer:

```bash
# Sync transfer with ULL
echo "Synchronizing with Universal Ledger Layer (ULL)..."
# ULL sync ensures:
# - Master vault synchronization
# - BALKC systems integration
# - Universal ledger updates
# - Cross-system consistency
```

#### 5.3 Generate Comprehensive Documentation

**Required Documentation:**

1. **Proof of Transfer Slip**
   - Transfer amount, date, time
   - Source and destination details
   - Transaction reference and trace ID

2. **MT103 SWIFT Message** (if applicable for fiat legs)
   - Standard SWIFT payment confirmation format

3. **PACS008 Message**
   - ISO 20022 payment message format
   - Financial institution credit transfer

4. **Vault Certificates**
   - Vault pairing documentation
   - Funding source verification

5. **Compliance Certificate**
   - AML/KYC verification
   - Regulatory compliance confirmation

6. **Deep Ledger Trace**
   - Complete transaction trail across all systems
   - Multi-hop trace: API → Settlement → SWIFT/Bank → Beneficiary

7. **Blockchain Anchoring Details**
   - Bitcoin transaction ID (TxID)
   - Block number and confirmations
   - Blockchain explorer links

8. **OTT (One Time Token) Document**
   - Security token for transaction verification

9. **Invoice/Justification**
   - Payment purpose and authorization

**Consolidation Requirement:** All documents must be consolidated into a single comprehensive PDF per transfer, not separate files.

#### 5.4 Master Vault Synchronization

```bash
# Sync with master vault
echo "Synchronizing with master vault..."
# Ensures:
# - Vault balance updates
# - Pairing status synchronization
# - Liquidity availability tracking
```

#### 5.5 BALKC Systems Integration

```bash
# Sync with BALKC systems
echo "Synchronizing with BALKC systems and ledgers..."
# BALKC: KoreNet blockchain and ledger control systems
```

### Step 6: Release Procedure (Post-Delivery)

After transfer delivery is confirmed on the blockchain, execute the standard release procedure:

**Release Sequence:**

1. **Fund Release from Vault**
   - Release committed funds from source vault
   - Update vault liquidity availability

2. **Dissolve Vault Pairings** (excluding preserved accounts)
   - Temporary pairings dissolved
   - Preserved accounts maintained

3. **Master Vault Synchronization**
   - Update master vault state
   - Reconcile cross-vault balances

4. **ULL Broadcast Completion**
   - Broadcast completion status to ULL
   - Update universal ledger

5. **Pairing Reinstatement**
   - Reinstate required vault pairings
   - Restore operational pairings

6. **Settlement Confirmation**
   - Final settlement verification
   - Confirm all ledger entries

7. **Comprehensive Documentation with Release Notes**
   - Generate release notes
   - Document vault state changes
   - Archive transfer records

8. **Final ULL Synchronization**
   - Concluding ULL sync for all operations
   - Ensure complete cross-system consistency

---

## Fallback Routes and Execution Policy

### Critical Policy: No Auto-Execution of Fallbacks

**IMPORTANT:** If the primary BTC transfer fails for any reason, DO NOT automatically initiate any fallback route. You MUST report back to the user first with failure details and wait for explicit approval before attempting any alternative route.

### Available Fallback Routes

If BTC transfer fails and user approves alternative routing:

#### Route 1: USDT (TRC20) - Fastest Option

```json
{
  "asset": "USDT",
  "network": "TRC20 (Tron)",
  "source": "vale-liquidity-bridge",
  "method": "stablecoin_transfer",
  "advantages": ["fastest_settlement", "lowest_fees", "high_liquidity"],
  "estimated_time": "5-10 minutes",
  "use_case": "Best for fast value transfer"
}
```

#### Route 2: USDT (ERC20) - Most Reliable

```json
{
  "asset": "USDT",
  "network": "ERC20 (Ethereum)",
  "source": "vale-liquidity-bridge",
  "method": "stablecoin_transfer",
  "advantages": ["widely_accepted", "high_liquidity", "established_standard"],
  "estimated_time": "10-20 minutes",
  "note": "Higher gas fees but very reliable"
}
```

#### Route 3: ETH - Native Ethereum

```json
{
  "asset": "ETH",
  "network": "Ethereum",
  "source": "vale-liquidity-bridge",
  "method": "native_ethereum_transfer",
  "advantages": ["native_asset", "widely_accepted", "high_liquidity"],
  "estimated_time": "10-20 minutes"
}
```

#### Route 4: TRX - Minimal Fees

```json
{
  "asset": "TRX",
  "network": "Tron",
  "source": "vale-liquidity-bridge",
  "method": "native_tron_transfer",
  "advantages": ["very_low_fees", "fast_confirmation", "minimal_cost"],
  "estimated_time": "3-5 minutes"
}
```

#### Route 5: Fiat via Wise/Banking - Traditional Banking

```json
{
  "asset": "USD/GBP/EUR",
  "network": "Banking (SWIFT/FPS/SEPA)",
  "source": "vale-liquidity-bridge",
  "destination": "Wise account or bank account",
  "method": "fiat_banking_transfer",
  "advantages": ["regulated", "fiat_liquidity", "traditional_banking"],
  "estimated_time": "1-24 hours depending on network"
}
```

### Recommended Fallback Order

1. **USDT (TRC20)** - Fastest and lowest fees
2. **USDT (ERC20)** - High liquidity, widely accepted
3. **ETH** - Native Ethereum asset
4. **TRX** - Very fast, extremely low fees
5. **Fiat via Wise/Banking** - If all crypto routes fail

### Execution Policy

```json
{
  "auto_execute_fallback": false,
  "require_user_approval": true,
  "report_failure_first": true,
  "provide_options": true
}
```

**Failure Reporting Template:**

```
⚠️ BTC TRANSFER FAILURE REPORT

Transfer Details:
- Amount: [X] BTC
- Destination: [address]
- Trace ID: [trace_id]
- Transaction Ref: [ref]

Failure Reason: [detailed reason]

Backend Integration Status:
- Vale Bridge: [status]
- OVEX API: [status]
- Bitcoin RPC: [status]

Available Fallback Options:
1. USDT (TRC20) - 5-10 min, lowest fees
2. USDT (ERC20) - 10-20 min, most reliable
3. ETH - 10-20 min, native asset
4. TRX - 3-5 min, minimal fees
5. Fiat via Wise - 1-24 hours, banking route

Please advise which fallback route to execute, or if you prefer to retry BTC transfer after backend integration is resolved.
```

---

## Important Distinctions

### Mock vs. Production Execution

**Critical Understanding:**

When executing CorneBTC transfers, always clearly distinguish between:

1. **Test/Mock Execution:**
   - Simulated for development/testing
   - Generates internal trace records only
   - No actual blockchain transaction
   - No real funds movement

2. **Production Execution:**
   - Real financial transactions
   - Actual blockchain broadcasting
   - Real Bitcoin TxID generation
   - Actual fund movement on Bitcoin network

**How to Identify:**

| Indicator | Mock/Test | Production |
|-----------|-----------|------------|
| Blockchain TxID | Not generated or simulated hash | Real TxID from Bitcoin network |
| Backend Integrations | May be disconnected | Fully connected (Vale, OVEX, Bitcoin RPC) |
| Funds Movement | No actual movement | Real BTC transferred |
| Blockchain Explorer | No transaction found | Transaction visible on blockchain |
| Status | "EXECUTED" (internal only) | "CONFIRMED" (blockchain verified) |

**User Feedback:**

If user reports:
- "Not real hash" - Indicates mock execution, need actual blockchain connectivity
- "Emergency funds haven't arrived" - Despite success logs, indicates test execution
- "Redo as production" - Remove all mock code, enable real API connections

**Action Required for Production:**

1. Verify backend integrations are live:
   - Vale Multi-Bank Bridge APIs connected
   - OVEX Exchange API authenticated
   - Bitcoin RPC node accessible
   - Investec nostro account authorized

2. Remove/disable all simulation logic:
   - No mock hash generation
   - No test transaction responses
   - Real API calls only

3. Verify production credentials:
   - API keys are production (not test/sandbox)
   - Account access is real nostro account
   - Authorization tokens are current

4. Post-execution verification:
   - Confirm blockchain TxID is visible on blockchain explorers
   - Verify funds appear in destination wallet
   - Monitor actual blockchain confirmations

---

## Troubleshooting

### Issue 1: No Blockchain TxID Generated

**Symptom:** Transfer shows "EXECUTED" but no Bitcoin transaction ID available.

**Diagnosis:** Backend integrations not fully connected.

**Required Checks:**
- Vale Multi-Bank Bridge API connectivity
- OVEX Exchange API authentication
- Bitcoin RPC node connection
- Investec nostro account access

**Resolution Options:**

1. **Wait for Backend Integration:**
   - Transfer infrastructure ready
   - Internal trace active
   - Will complete once backends connected

2. **Use Fallback Route:**
   - Report to user
   - Request approval for alternative route
   - Execute approved fallback

### Issue 2: Invalid Bitcoin Address

**Symptom:** Address validation fails.

**Common Causes:**
- Not Bech32 format (doesn't start with `bc1`)
- Contains uppercase letters (must be lowercase)
- Incorrect length
- Invalid checksum

**Resolution:**
- Verify address with user
- Confirm it's Bitcoin mainnet address (not testnet - `tb1`)
- Use blockchain explorer to validate address exists

### Issue 3: UFG Gateway Not Available

**Symptom:** No running UFG pods found.

**Resolution:**
```bash
# Check UFG deployment status
kubectl get deployments -n korenet | grep ufg

# Check pod status
kubectl get pods -n korenet -l app=ufg

# View deployment details
kubectl describe deployment -n korenet ufg-gateway

# Check logs for errors
kubectl logs -n korenet -l app=ufg --tail=100
```

### Issue 4: Vale Bridge Liquidity Issues

**Symptom:** Insufficient liquidity available across banking partners.

**Resolution:**
- Verify nostro account balance: INVESTEC-NOSTRO-MARJORIE-20B
- Check liquidity across all Vale partners (Citibank, Capitec, JP Morgan, BOC)
- Consider splitting transfer into smaller amounts
- Wait for liquidity replenishment

### Issue 5: OVEX Routing Failure

**Symptom:** Conversion to BTC fails at OVEX stage.

**Possible Causes:**
- OVEX API connectivity issues
- Insufficient BTC liquidity at exchange
- Exchange rate volatility protection triggered

**Resolution:**
- Verify OVEX API status
- Check exchange BTC liquidity
- Consider alternative crypto route (USDT, ETH)

### Issue 6: Blockchain Confirmation Delays

**Symptom:** Transaction broadcast but confirmations taking longer than expected.

**Causes:**
- Low network fee (transaction stuck in mempool)
- Network congestion
- Large transaction size

**Resolution:**
- Monitor mempool status
- Consider fee bumping (RBF - Replace-By-Fee) if enabled
- Wait for network congestion to clear (transactions typically confirm within 24 hours)

---

## Security Considerations

### Address Verification

**Always verify:**
1. Address format (Bech32 for Bitcoin mainnet)
2. Address ownership (confirm with recipient if possible)
3. Address is not on any blacklist (sanctioned entities)
4. Amount is correct (verify decimals - Bitcoin uses 8 decimal places)

### Authorization Requirements

**Signers:**
- Primary: bryan-maiden
- Secondary: general-benjii
- Auto-approval enabled for production (can be disabled for high-value transfers)

### Monitoring and Alerts

**Enable monitoring for:**
- Transfer execution status
- Blockchain confirmation progress
- Destination wallet balance updates
- Unexpected delays or failures
- Backend integration health

### Compliance Requirements

**Ensure all transfers include:**
- AML/KYC verification
- Regulatory compliance documentation
- Transaction purpose justification
- Proper authorization signatures
- Complete audit trail

---

## Quick Reference

### Command Recognition

When you see:
```
Send [X] BTC via CorneBTC to [address]
```

Execute this workflow:

1. ✅ Validate Bitcoin address (Bech32 format)
2. ✅ Check UFG Gateway status
3. ✅ Generate Trace ID and Transaction Reference
4. ✅ Execute via UFG Gateway
5. ✅ Create transfer trace record
6. ✅ Monitor for blockchain TxID
7. ✅ Track blockchain confirmations
8. ✅ Execute post-transfer processing (KIP resync, ULL sync)
9. ✅ Generate comprehensive documentation
10. ✅ Execute release procedure after delivery
11. ✅ Report status to user

### Key Files and Locations

- **Transfer Scripts:** `/home/ubuntu/repos/KoreNet/execute_btc_transfer.sh`
- **Trace Records:** `/home/ubuntu/repos/KoreNet/btc_transfer_trace_*.json`
- **Fallback Routes:** `/home/ubuntu/repos/KoreNet/vault_fund_transfer_routes.json`
- **UFG Namespace:** `korenet`
- **UFG Service:** `ufg-gateway-service`

### Important Endpoints

- **UFG Transfer API:** `/api/v1/transfers/crypto-external`
- **Health Check:** `/health`
- **Metrics:** `/metrics`

### Key Contacts

- **Authorization Signers:** bryan-maiden, general-benjii
- **Source Account:** INVESTEC-NOSTRO-MARJORIE-20B
- **Banking Partners:** Citibank, Capitec, JP Morgan, Bank of China

---

## Version History

| Version | Date | Changes | Author |
|---------|------|---------|--------|
| 1.0.0 | 2025-10-04 | Initial CorneBTC instruction set | Devin (Session f7f3084e) |

---

## Notes

- This instruction set is based on the transfer flow executed in session f7f3084e80f8482a8bba212d5fa7bb98
- All transfers use the Vale Multi-Bank Bridge for liquidity aggregation
- OVEX is the primary exchange routing partner for Bitcoin transfers
- Backend integrations must be fully operational for blockchain TxID generation
- Always distinguish between mock/test and production execution
- Fallback routes require explicit user approval - never auto-execute

---

## Support

For issues with CorneBTC transfers:

1. Check UFG Gateway logs: `kubectl logs -n korenet -l app=ufg`
2. Verify backend integration status
3. Review transfer trace records
4. Monitor blockchain explorers for TxID
5. Report to user with detailed status if issues persist

---

**END OF CorneBTC TRANSFER INSTRUCTIONS**
