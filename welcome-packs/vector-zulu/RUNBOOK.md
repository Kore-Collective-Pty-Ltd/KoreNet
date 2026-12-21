# Vector Zulu Operations Runbook

**Kore Collective (Pty) Ltd** · Registration: 2020/118214/07
**Classification:** SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
**Version:** 7.7.7

> Every operation in this runbook is LICK-signed, Sentinel-traced, and KoreChain-anchored.
> Fail-closed: any validation failure rejects the operation.

---

## Prerequisites

```bash
# Source environment (see VECTOR_ZULU_CREDENTIALS_AND_INSTRUCTIONS.md § 3.6)
source CREDENTIALS.env

# Verify connectivity
python tools/vz_mtls_client.py health
```

All examples below assume `vz_mtls_client.py` is on PATH or called from the
`welcome-packs/vector-zulu/` directory. cURL equivalents are provided for each
operation.

---

## 1. Vault Operations

### 1.1 List All Vaults

**CLI:**
```bash
python tools/vz_mtls_client.py vault list
```

**cURL:**
```bash
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  -H "X-Tenant-Id: vector-zulu" \
  "https://vault.korenet.cloud/v1/vaults?tenant=vector-zulu"
```

**Expected response:** JSON array of vaults with `vaultId`, `currency`, `balance`, `status`, `vaultType`.

**Vector Zulu Vaults:**

| Vault | Currency | Type | Expected Balance |
|---|---|---|---|
| VZ-USD-VAULT | USD | SOVEREIGN_INSTITUTIONAL | 50,000,000,000.00 |
| VZ-USDT-VAULT | USDT (ERC-20) | SOVEREIGN_INSTITUTIONAL | 25,000,000,000.00 |
| VZ-BTC-VAULT | BTC | SOVEREIGN_INSTITUTIONAL | 5,000.00000000 |

### 1.2 Check Vault Balance

**CLI:**
```bash
python tools/vz_mtls_client.py vault balance --id VZ-USD-VAULT
```

**cURL:**
```bash
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  "https://vault.korenet.cloud/v1/vaults/VZ-USD-VAULT/balance"
```

**Expected response:**
```json
{
  "vaultId": "VZ-USD-VAULT",
  "currency": "USD",
  "availableBalance": 50000000000.00,
  "pendingBalance": 0.00,
  "reservedBalance": 0.00,
  "totalBalance": 50000000000.00,
  "lastUpdated": "2026-05-01T09:00:00Z"
}
```

**Troubleshooting:**
- `401 mtls_required` → mTLS certificate not presented or CN mismatch
- `403 insufficient_scope` → JWT missing `vault:read` scope
- `404` → Vault ID incorrect; use `vault list` to confirm IDs

### 1.3 Treasury Transfer (Vault-to-Vault)

> **Multi-Sig:** 2-of-4 signatories required for transfers above threshold.
> **Sentinel:** Tier-A monitoring — anomalies trigger 4-signatory quorum freeze.

**CLI:**
```bash
python tools/vz_mtls_client.py vault transfer \
  --from VZ-USD-VAULT \
  --to TARGET-VAULT \
  --amount 50000000.00 \
  --currency USD \
  --reference "VZ Treasury allocation Q2-2026"
```

**cURL (LICK-signed):**
```bash
TIMESTAMP=$(date +%s)
NONCE=$(uuidgen)
PAYLOAD='{"fromVaultId":"VZ-USD-VAULT","toVaultId":"TARGET-VAULT","amount":50000000.00,"currency":"USD","reference":"VZ Treasury allocation Q2-2026","signers":["vector-zulu"],"transferType":"TREASURY_TRANSFER"}'

SIG=$(printf "%s\n%s" "$PAYLOAD" "$TIMESTAMP" \
  | openssl dgst -sha256 -mac HMAC \
    -macopt hexkey:$(echo -n "$VECTOR_ZULU_LICK_KEY" | base64 -d | xxd -p -c 256) \
  | awk '{print $2}')

curl -X POST https://api.korenet.cloud/api/transfer/treasury \
  --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  -H "x-lick-ts: $TIMESTAMP" \
  -H "x-lick-sig: $SIG" \
  -H "x-lick-nonce: $NONCE" \
  -H "x-lick-signer: vector-zulu" \
  -H "x-sentinel-trace: $(uuidgen)" \
  -H "Idempotency-Key: $(uuidgen)" \
  -H "X-Tenant-Id: vector-zulu" \
  -d "$PAYLOAD"
```

**Expected response:**
```json
{
  "transferId": "txn-...",
  "uetr": "550e8400e29b41d4a716446655440000",
  "status": "SETTLED",
  "fromVaultId": "VZ-USD-VAULT",
  "toVaultId": "TARGET-VAULT",
  "amount": 50000000.00,
  "currency": "USD",
  "koreChainAnchorHash": "a1b2c3...",
  "settledAt": "2026-05-01T09:30:00Z"
}
```

**Post-Transfer Verification:**
```bash
# Confirm source vault debited
python tools/vz_mtls_client.py vault balance --id VZ-USD-VAULT

# Confirm destination vault credited
python tools/vz_mtls_client.py vault balance --id TARGET-VAULT
```

### 1.4 Aggregated Vault Balance

**cURL:**
```bash
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  "https://vault.korenet.cloud/v1/vaults/VZ-USD-VAULT/aggregated-balance"
```

Returns the combined balance across all paired wallets, bank accounts, and cards for the vault.

---

## 2. Minting & Burning

### 2.1 Token Minting (ERC-20)

**Scenario:** Mint new tokens on an existing ERC-20 contract.

**CLI:**
```bash
python tools/vz_mtls_client.py token mint \
  --address 0xdAC17F958D2ee523a2206206994597C13D831ec7 \
  --amount 1000000.00 \
  --recipient 0xRecipientAddress... \
  --chain ethereum
```

**Expected response:**
```json
{
  "transactionHash": "0x...",
  "tokenAddress": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
  "amount": 1000000.00,
  "recipient": "0xRecipientAddress...",
  "chain": "ethereum",
  "status": "CONFIRMED",
  "blockNumber": 19876543,
  "koreChainAnchorHash": "b4c5d6..."
}
```

### 2.2 Token Burning

**Scenario:** Burn tokens from treasury holdings.

**CLI:**
```bash
python tools/vz_mtls_client.py token burn \
  --address 0xdAC17F958D2ee523a2206206994597C13D831ec7 \
  --amount 500000.00 \
  --chain ethereum
```

### 2.3 Token Launch (New ERC-20)

**Scenario:** Launch a brand-new token.

**CLI:**
```bash
python tools/vz_mtls_client.py token launch \
  --name "Vector Zulu Treasury Token" \
  --symbol VZT \
  --supply 10000000000 \
  --chain ethereum \
  --decimals 18 \
  --type ERC20
```

### 2.4 Multi-Chain Token Deploy

**Scenario:** Deploy the same token across Ethereum, Polygon, and BSC simultaneously.

**CLI:**
```bash
python tools/vz_mtls_client.py token deploy-multi \
  --name "Vector Zulu Treasury Token" \
  --symbol VZT \
  --supply 10000000000 \
  --chains ethereum polygon bsc \
  --decimals 18
```

### 2.5 Stablecoin Minting (Issuer Auth Required)

**Scenario:** Mint USDC/USDT with issuer authorization code.

**CLI:**
```bash
python tools/vz_mtls_client.py stablecoin mint \
  --symbol USDC \
  --amount 10000000.00 \
  --to 0xTreasuryAddress... \
  --chain ethereum \
  --auth-code AUTH-VZ-MINT-2026Q2
```

### 2.6 Stablecoin Burning (Issuer Auth Required)

**CLI:**
```bash
python tools/vz_mtls_client.py stablecoin burn \
  --symbol USDC \
  --amount 5000000.00 \
  --from-wallet VZ-USDC-WALLET \
  --chain ethereum \
  --auth-code AUTH-VZ-BURN-2026Q2
```

### 2.7 Mint/Burn Verification

After any mint or burn, verify:

```bash
# Token balance
python tools/vz_mtls_client.py token info --address 0xContract... --chain ethereum

# Stablecoin balance
python tools/vz_mtls_client.py stablecoin balance --wallet VZ-WALLET --symbol USDT

# KoreChain anchor confirmation
# The response includes koreChainAnchorHash — verify on-chain at:
# https://korechain.korenet.cloud/api/v1/anchor/{hash}
```

---

## 3. Oracle — Enrichment & Ethereum Reporting for Treasury

### 3.1 Entity Enrichment (Risk Score, FX Rate, Credit Rating)

**Scenario:** Enrich a counterparty entity before a treasury transaction.

**CLI:**
```bash
python tools/vz_mtls_client.py oracle enrich \
  --entity "Standard Bank of South Africa" \
  --type ORIGINATOR \
  --jurisdiction ZA
```

**Expected response:**
```json
{
  "correlationId": "uuid...",
  "riskScore": 0.3,
  "fxRate": 18.45,
  "creditRating": "A",
  "enrichedData": {
    "entity_name": "Standard Bank of South Africa",
    "entity_type": "ORIGINATOR",
    "jurisdiction": "ZA",
    "data_sources": "ORACLE_RISK_ENGINE,ORACLE_SANCTIONS_DB"
  },
  "sanctionsHits": [],
  "flags": [],
  "timestamp": 1746093600
}
```

**Risk Score Interpretation:**
| Score | Classification | Action |
|---|---|---|
| 0.0–0.3 | LOW | Auto-approve |
| 0.3–0.5 | MODERATE | Manual review recommended |
| 0.5–0.7 | ELEVATED | Requires compliance sign-off |
| 0.7–1.0 | HIGH | Auto-reject; Sentinel alert fired |

### 3.2 FX Rate Query

**CLI:**
```bash
python tools/vz_mtls_client.py oracle fx-rate --jurisdiction ZA
```

**cURL:**
```bash
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  "https://api.korenet.cloud/api/v1/oracle/fx-rate/ZA"
```

### 3.3 Sanctions Screening

**CLI:**
```bash
python tools/vz_mtls_client.py oracle sanctions \
  --entity "Target Entity Name" \
  --jurisdiction GLOBAL
```

**If hits returned:** Operation is blocked. Sentinel Tier-A alert raised. 4-signatory quorum required to override.

### 3.4 Treasury-to-Ethereum Reporting Workflow

This workflow reports treasury account state to the Ethereum blockchain via KoreChain anchoring.

**Step 1: Query Treasury Vault Balance**
```bash
python tools/vz_mtls_client.py vault balance --id VZ-USD-VAULT
```

**Step 2: Run Oracle Enrichment on Treasury Counterparties**
```bash
python tools/vz_mtls_client.py oracle enrich \
  --entity "Capiteus Pty Ltd" \
  --type BENEFICIARY \
  --jurisdiction ZA
```

**Step 3: Execute Treasury Transfer (LICK-signed, KoreChain-anchored)**
```bash
python tools/vz_mtls_client.py vault transfer \
  --from VZ-USD-VAULT \
  --to CAPITEUS-VAULT \
  --amount 1000000.00 \
  --currency USD \
  --reference "Treasury disbursement — oracle-enriched"
```

The transfer response includes `koreChainAnchorHash` — this is the SHA-256 hash
of the transaction payload anchored to KoreChain, which in turn anchors to
Ethereum via the KoreChain gateway.

**Step 4: Verify KoreChain → Ethereum Anchor**

KoreChain anchors transaction hashes to Ethereum via the gateway at
`https://korechain.korenet.cloud/api/v1/anchor`. The anchor payload includes:

```json
{
  "triggerName": "TREASURY_TRANSFER",
  "severity": "HIGH",
  "sourceSystem": "KoreVault",
  "payloadHash": "<sha256_of_transaction>",
  "ledgerRefId": "<uetr>",
  "anchorType": "KRPT_EVENT",
  "timestamp": "2026-05-01T09:30:00Z"
}
```

**Step 5: Query ULL (Universal Ledger Layer) for Confirmation**

```bash
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  "https://api.korenet.cloud/api/ull/transaction/<uetr>"
```

The ULL confirms the transaction status: `CoreStatus=SETTLED`, `KoreStatus=ANCHORED`.

**Step 6: Generate OmniView Transaction Report (includes KoreChain Anchor Hash)**

The OmniView report generator (`TransactionReportGenerator`) automatically
includes the `KoreChainAnchorHash` field in all transaction reports. This
provides the on-chain proof reference for treasury reporting.

### 3.5 Automated Oracle Pre-Check for Large Transfers

For transfers above $10M, run the full oracle enrichment pipeline:

```bash
#!/usr/bin/env bash
# pre_check.sh — run oracle checks before large treasury transfers
set -euo pipefail

ENTITY="$1"
JURISDICTION="${2:-ZA}"
AMOUNT="${3:-0}"

echo "=== Oracle Pre-Check for $ENTITY ($JURISDICTION) ==="

# 1. Sanctions screening
echo "[1/3] Sanctions screening..."
python tools/vz_mtls_client.py oracle sanctions --entity "$ENTITY" --jurisdiction GLOBAL

# 2. Entity enrichment (risk score + FX + credit)
echo "[2/3] Entity enrichment..."
python tools/vz_mtls_client.py oracle enrich --entity "$ENTITY" --type BENEFICIARY --jurisdiction "$JURISDICTION"

# 3. FX rate
echo "[3/3] FX rate for $JURISDICTION..."
python tools/vz_mtls_client.py oracle fx-rate --jurisdiction "$JURISDICTION"

echo "=== Pre-check complete ==="
```

---

## 4. Payment Mirroring — Full Lifecycle

Payment mirroring creates on-chain mirror tokens for incoming fiat payments,
enabling T+0 settlement and real-time liquidity.

### 4.1 Lifecycle Overview

```
Incoming Payment → MINT → SETTLE → REDEEM → BURN-SELL → CLOSE
                    ↓        ↓        ↓         ↓          ↓
              Mirror tokens  T+0    Fiat out  Venue sell  Tranche
              created       final   credited   proceeds    closed
```

### 4.2 Step 1: Mint Mirror Tokens

**Trigger:** Incoming SWIFT MT103 / PACS.008 payment detected.

**CLI:**
```bash
python tools/vz_mtls_client.py mirror mint \
  --uetr 550e8400e29b41d4a716446655440000 \
  --customer vector-zulu \
  --asset USD \
  --amount 25000000.00 \
  --rail-ref SWIFT-MT103-20260501-001 \
  --vault VZ-USD-VAULT
```

**cURL (LICK-signed):**
```bash
TIMESTAMP=$(date +%s)
NONCE=$(uuidgen)
PAYLOAD='{"uetr":"550e8400e29b41d4a716446655440000","customer":"vector-zulu","asset":"USD","amount":25000000.00}'

SIG=$(printf "%s\n%s" "$PAYLOAD" "$TIMESTAMP" \
  | openssl dgst -sha256 -mac HMAC \
    -macopt hexkey:$(echo -n "$VECTOR_ZULU_LICK_KEY" | base64 -d | xxd -p -c 256) \
  | awk '{print $2}')

curl -X POST https://api.korenet.cloud/api/v1/payment-mirror/mint \
  --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  -H "x-lick-ts: $TIMESTAMP" \
  -H "x-lick-sig: $SIG" \
  -H "x-lick-nonce: $NONCE" \
  -H "x-lick-signer: vector-zulu" \
  -H "x-sentinel-trace: $(uuidgen)" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d '{"uetr":"550e8400e29b41d4a716446655440000","customer":"vector-zulu","asset":"USD","amount":25000000.00,"railRef":"SWIFT-MT103-20260501-001","destinationVault":"VZ-USD-VAULT"}'
```

**Expected response:**
```json
{
  "uetr": "550e8400e29b41d4a716446655440000",
  "status": "MINTED",
  "mirrorTokenAmount": 25000000.00,
  "asset": "USD",
  "destinationVault": "VZ-USD-VAULT",
  "koreChainAnchorHash": "...",
  "mintedAt": "2026-05-01T09:15:00Z"
}
```

### 4.3 Step 2: Record Settlement

**Trigger:** Bank confirmation of T+0 flash settlement received.

**CLI:**
```bash
python tools/vz_mtls_client.py mirror settle \
  --uetr 550e8400e29b41d4a716446655440000
```

**Expected response:**
```json
{
  "uetr": "550e8400e29b41d4a716446655440000",
  "status": "SETTLED",
  "settledAt": "2026-05-01T09:15:30Z",
  "settlementType": "T+0_FLASH"
}
```

### 4.4 Step 3: Redeem for Fiat

**Trigger:** Treasury requests fiat withdrawal from mirror position.

**CLI:**
```bash
python tools/vz_mtls_client.py mirror redeem \
  --uetr 550e8400e29b41d4a716446655440000 \
  --amount 25000000.00
```

**Expected response:**
```json
{
  "uetr": "550e8400e29b41d4a716446655440000",
  "status": "REDEEMED",
  "fiatAmount": 25000000.00,
  "currency": "USD",
  "redeemedAt": "2026-05-01T09:30:00Z"
}
```

### 4.5 Step 4: Burn-Sell (Venue Routing)

**Trigger:** Convert mirror token proceeds through venue routing.

Routes through:
1. **CryptoHost** (primary) — KoreNet internal liquidity bridge
2. **KoreExchange** (secondary) — failover exchange
3. **Uniswap** (tertiary) — DEX fallback

**CLI:**
```bash
python tools/vz_mtls_client.py mirror burn-sell \
  --uetr 550e8400e29b41d4a716446655440000 \
  --amount 25000000.00 \
  --venue cryptohost
```

**Expected response:**
```json
{
  "uetr": "550e8400e29b41d4a716446655440000",
  "status": "BURNED",
  "tokensBurned": 25000000.00,
  "proceedsAmount": 24975000.00,
  "proceedsCurrency": "USD",
  "venue": "cryptohost",
  "fees": 25000.00,
  "burnedAt": "2026-05-01T09:45:00Z"
}
```

### 4.6 Step 5: Close Tranche

**Trigger:** All positions settled, proceed to close.

**CLI:**
```bash
python tools/vz_mtls_client.py mirror close \
  --uetr 550e8400e29b41d4a716446655440000
```

**Expected response:**
```json
{
  "uetr": "550e8400e29b41d4a716446655440000",
  "status": "CLOSED",
  "closedAt": "2026-05-01T10:00:00Z"
}
```

### 4.7 Pause Tranche (Emergency)

**Trigger:** Compliance hold, Sentinel alert, or manual review.

**CLI:**
```bash
python tools/vz_mtls_client.py mirror pause \
  --uetr 550e8400e29b41d4a716446655440000 \
  --reason "Sentinel Tier-A anomaly — pending 4-signatory quorum review"
```

### 4.8 Query Tranche Status

**CLI:**
```bash
# Single tranche
python tools/vz_mtls_client.py mirror get --uetr 550e8400e29b41d4a716446655440000

# List all active tranches
python tools/vz_mtls_client.py mirror list --status Active --limit 50

# List settled tranches
python tools/vz_mtls_client.py mirror list --status Settled --limit 100
```

### 4.9 Full Payment Mirroring Script

```bash
#!/usr/bin/env bash
# payment_mirror_lifecycle.sh — full mirror lifecycle for incoming payment
set -euo pipefail

UETR="$1"
CUSTOMER="vector-zulu"
ASSET="${2:-USD}"
AMOUNT="$3"
RAIL_REF="$4"
VAULT="${5:-VZ-USD-VAULT}"

echo "=== Payment Mirror Lifecycle: $UETR ==="

# Step 1: Mint
echo "[1/5] Minting mirror tokens..."
python tools/vz_mtls_client.py mirror mint \
  --uetr "$UETR" --customer "$CUSTOMER" --asset "$ASSET" \
  --amount "$AMOUNT" --rail-ref "$RAIL_REF" --vault "$VAULT"

# Step 2: Settle
echo "[2/5] Recording settlement..."
python tools/vz_mtls_client.py mirror settle --uetr "$UETR"

# Step 3: Redeem
echo "[3/5] Redeeming for fiat..."
python tools/vz_mtls_client.py mirror redeem --uetr "$UETR" --amount "$AMOUNT"

# Step 4: Burn-sell
echo "[4/5] Burning and selling via liquidity bridge..."
python tools/vz_mtls_client.py mirror burn-sell \
  --uetr "$UETR" --amount "$AMOUNT" --venue cryptohost

# Step 5: Close
echo "[5/5] Closing tranche..."
python tools/vz_mtls_client.py mirror close --uetr "$UETR"

echo "=== Lifecycle complete for $UETR ==="

# Verify final state
python tools/vz_mtls_client.py mirror get --uetr "$UETR"
```

**Usage:**
```bash
chmod +x payment_mirror_lifecycle.sh
./payment_mirror_lifecycle.sh 550e8400e29b41d4a716446655440000 USD 25000000.00 SWIFT-MT103-REF-001
```

---

## 5. Error Reference

| Error Code | Description | Resolution |
|---|---|---|
| `401 mtls_required` | mTLS certificate not presented | Check `$VECTOR_ZULU_CERT` and `$VECTOR_ZULU_KEY` paths |
| `401 token_expired` | JWT expired | Refresh via `python tools/vz_mtls_client.py oauth` or re-issue JWT |
| `401 lick_signature_invalid` | LICK HMAC mismatch | Verify `$VECTOR_ZULU_LICK_KEY` is correct base64; check timestamp sync |
| `401 lick_timestamp_expired` | Timestamp outside 5-min window | Sync clock; use server time from `/api/v1/health` |
| `401 lick_nonce_replay` | Duplicate nonce | Generate fresh UUID v4 for each request |
| `403 insufficient_scope` | JWT missing required scope | Re-issue JWT with required scopes (see credentials doc § 3.1) |
| `403 multisig_required` | Multi-sig threshold not met | Collect 2-of-4 signatory approvals |
| `409 idempotency_conflict` | Duplicate `Idempotency-Key` | Use a new UUID v4 for retries |
| `429 rate_limited` | Too many requests | Back off exponentially; default limit 100 req/min |
| `503 sentinel_frozen` | Sentinel Tier-A freeze active | 4-signatory quorum required to unfreeze |

---

## 6. Monitoring & Alerting

### 6.1 Sentinel Tier-A Alerts

All Vector Zulu operations are monitored by Sentinel Tier-A. High-risk events:
- Transfers > $100M
- Risk score > 0.7 from Oracle enrichment
- Sanctions hits from screening
- Unusual transaction velocity (> 50 txn/hour)
- KoreChain anchor failures

### 6.2 ULL Transaction Status Query

```bash
# Check transaction finality in Universal Ledger Layer
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  "https://api.korenet.cloud/api/ull/transaction/<uetr>"
```

Expected status progression: `POSTED` → `SETTLED` → `SYNCED` → `ANCHORED` → `VERIFIED`

### 6.3 Health Checks

```bash
# All endpoints
python tools/vz_mtls_client.py health

# Individual endpoint
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  "https://api.korenet.cloud/api/v1/health"
```

---

## 7. Escalation Contacts

| Severity | Channel | SLA |
|---|---|---|
| P1 (system down) | emergency@korenet.cloud | 15 min |
| P2 (degraded) | dev-support@korenet.cloud | 1 hour |
| P3 (question) | dev-support@korenet.cloud | 4 hours |
| Sentinel freeze | 4-signatory quorum via secure channel | N/A |
| Settlement identity | bryan@korenet.cloud | — |

---

*Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General Benjii*
*KoreNet Omega Ultra Sovereign Edition v7.7.7*
*Kore Collective (Pty) Ltd · 2020/118214/07 · The 4one7 Movement NPO · #NotOnMyContinent*
