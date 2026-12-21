# Vector Zulu — API Reference

**Kore Collective (Pty) Ltd** · Registration: 2020/118214/07
**Classification:** SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
**Base URL:** `https://api.korenet.cloud`
**Rails URL:** `https://vector.korenet.cloud`
**Vault URL:** `https://vault.korenet.cloud/v1`
**Auth URL:** `https://auth.korenet.cloud`
**Version:** 7.7.7

All endpoints require:
- mTLS (KoreNet Issuing CA G1, CN: `vector.korenet.cloud`)
- `Authorization: Bearer <JWT>` — HS256, `tenant:vector-zulu`
- `X-Tenant-Id: vector-zulu`
- LICK headers on all `POST`, `PUT`, `PATCH`, `DELETE` requests

---

## Contents

1. [Authentication](#1-authentication)
2. [Health & Status](#2-health--status)
3. [Oracle / Enrichment](#3-oracle--enrichment)
4. [Token Launch](#4-token-launch)
5. [Payment Mirroring](#5-payment-mirroring)
6. [Stablecoin Operations](#6-stablecoin-operations)
7. [Vault Operations](#7-vault-operations)
8. [Treasury Transfers](#8-treasury-transfers)
9. [Settlement Operations](#9-settlement-operations)
10. [Escrow Operations](#10-escrow-operations)
11. [KIP (KoreNet Interbank Protocol)](#11-kip-korenet-interbank-protocol)
12. [Compliance & Audit](#12-compliance--audit)
13. [ULL (Universal Ledger Layer)](#13-ull-universal-ledger-layer)
14. [Tenant Administration](#14-tenant-administration)

---

## 1. Authentication

### POST `/oauth2/token`
**Base:** `https://auth.korenet.cloud`
Obtain an OAuth 2.0 access token via client credentials flow.

**Request:**
```
Content-Type: application/x-www-form-urlencoded
Authorization: Basic base64(client_id:client_secret)

grant_type=client_credentials
&scope=rails:read rails:write vault:admin admin:full
```

**Response `200`:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "rails:read rails:write vault:admin admin:full"
}
```

---

## 2. Health & Status

### GET `/api/v1/health`
System health check. **No LICK required.**

**Response `200`:**
```json
{
  "status": "healthy",
  "version": "7.7.7",
  "timestamp": "2026-05-01T12:00:00Z",
  "korechain": "connected",
  "koreChainBlockNumber": 47219,
  "sentinel": "active",
  "sentinelTier": "A",
  "rails": "vector.korenet.cloud",
  "tenant": "vector-zulu"
}
```

### GET `/api/v1/health/components`
Detailed component health. **No LICK required.**

**Response `200`:**
```json
{
  "database":    { "status": "healthy", "latencyMs": 2 },
  "korechain":   { "status": "healthy", "blockNumber": 47219 },
  "sentinel":    { "status": "active",  "tier": "A" },
  "servicebus":  { "status": "healthy", "pendingMessages": 0 },
  "vault":       { "status": "healthy" }
}
```

---

## 3. Oracle / Enrichment

### POST `/api/v1/oracle/enrich`
Enrich an entity or transaction for risk and compliance.

**Required scopes:** `compliance:read`
**LICK required:** Yes

**Request:**
```json
{
  "entityName": "Vector Zulu Test Entity",
  "jurisdiction": "GLOBAL",
  "transactionAmount": 25000000.00,
  "currency": "USD",
  "requestedBy": "vector-zulu",
  "tenantId": "vector-zulu"
}
```

**Response `200`:**
```json
{
  "enrichmentId": "enr_550e8400e29b41d4a716446655440001",
  "riskScore": 0.12,
  "riskLevel": "LOW",
  "sanctionsHit": false,
  "pepHit": false,
  "jurisdictions": ["GLOBAL"],
  "dataProviders": ["OFAC", "UN", "EU", "UK-HMT"],
  "timestamp": "2026-05-01T12:00:00Z",
  "sentinelTrace": "st_abc123"
}
```

### GET `/api/v1/oracle/fx-rate`
Retrieve live FX rates. **No LICK required.**

**Query params:**
- `base` — ISO 4217 currency code (e.g. `USD`)
- `target` — ISO 4217 currency code (e.g. `ZAR`)

**Response `200`:**
```json
{
  "base": "USD",
  "target": "ZAR",
  "rate": 18.4521,
  "timestamp": "2026-05-01T12:00:00Z",
  "source": "KoreNet Oracle Aggregator v2"
}
```

### POST `/api/v1/oracle/sanctions`
Perform a targeted sanctions screening. **LICK required.**

**Request:**
```json
{
  "entityName": "Test Entity Ltd",
  "entityType": "INSTITUTION",
  "jurisdiction": "GLOBAL",
  "listsToCheck": ["OFAC", "UN", "EU", "UK-HMT"],
  "tenantId": "vector-zulu"
}
```

**Response `200`:**
```json
{
  "screeningId": "scr_550e8400",
  "result": "CLEAR",
  "matchCount": 0,
  "listsChecked": ["OFAC", "UN", "EU", "UK-HMT"],
  "timestamp": "2026-05-01T12:00:00Z"
}
```

---

## 4. Token Launch

### POST `/api/v1/token/launch`
Launch a new KoreNet token instrument. **LICK required.**
**Required scopes:** `rails:write`, `blockchain:anchor`

**Request:**
```json
{
  "tokenName":     "Vector Zulu Trade Finance Token",
  "tokenSymbol":   "VZTFT",
  "totalSupply":   100000000,
  "decimals":      18,
  "assetBacking":  "USD",
  "vaultId":       "VZ-USD-VAULT",
  "tenantId":      "vector-zulu",
  "adminAddress":  "0x794968DF4c9a9C13088D24A39F3b7050E62000f7"
}
```

**Response `201`:**
```json
{
  "tokenId":               "tok_vz_abc123",
  "contractAddress":       "0x...",
  "koreChainAnchorHash":   "0x...",
  "koreChainBlockNumber":  47220,
  "status":                "DEPLOYED",
  "timestamp":             "2026-05-01T12:00:00Z"
}
```

### POST `/api/v1/token/mint`
Mint additional supply for an existing token. **LICK required.**
**Required scopes:** `rails:write`, `blockchain:anchor`

**Request:**
```json
{
  "tokenId":    "tok_vz_abc123",
  "amount":     50000000,
  "recipient":  "0x794968DF4c9a9C13088D24A39F3b7050E62000f7",
  "tenantId":   "vector-zulu",
  "reference":  "Series B issuance"
}
```

**Response `200`:**
```json
{
  "transactionId":       "txn_mint_001",
  "koreChainTxHash":     "0x...",
  "koreChainAnchorHash": "0x...",
  "newTotalSupply":      150000000,
  "status":              "CONFIRMED"
}
```

### POST `/api/v1/token/burn`
Burn supply. **LICK required.**

**Request:**
```json
{
  "tokenId":   "tok_vz_abc123",
  "amount":    10000000,
  "from":      "0x794968DF4c9a9C13088D24A39F3b7050E62000f7",
  "tenantId":  "vector-zulu",
  "reference": "Series A redemption"
}
```

**Response `200`:**
```json
{
  "transactionId":       "txn_burn_001",
  "koreChainTxHash":     "0x...",
  "koreChainAnchorHash": "0x...",
  "newTotalSupply":      140000000,
  "status":              "CONFIRMED"
}
```

### POST `/api/v1/token/deploy-multisig`
Deploy a multi-sig governance wrapper. **LICK required.**
**Required scopes:** `rails:write`, `admin:full`

**Request:**
```json
{
  "tokenId":       "tok_vz_abc123",
  "threshold":     2,
  "signers": [
    "0xGeneralBenjiiAddress",
    "0xBWMaidenAddress",
    "settlement.executor@korenet.vip",
    "vector-zulu-admin@korenet.cloud"
  ],
  "tenantId": "vector-zulu"
}
```

---

## 5. Payment Mirroring

### POST `/api/v1/mirror/mint`
Mint a payment mirror token for an incoming payment.
**LICK required.** **Scopes:** `rails:write`, `vault:write`

**Request:**
```json
{
  "uetr":       "550e8400-e29b-41d4-a716-446655440000",
  "customerId": "vector-zulu",
  "asset":      "USD",
  "amount":     25000000.00,
  "railRef":    "SWIFT-MT103-001",
  "vaultId":    "VZ-USD-VAULT",
  "tenantId":   "vector-zulu"
}
```

**Response `201`:**
```json
{
  "mirrorId":            "mir_550e8400",
  "uetr":                "550e8400-e29b-41d4-a716-446655440000",
  "status":              "MINTED",
  "mirrorTokenAmount":   25000000.00,
  "koreChainAnchorHash": "0x...",
  "timestamp":           "2026-05-01T12:00:00Z"
}
```

### POST `/api/v1/mirror/settle`
Record settlement of a mirrored payment. **LICK required.**

**Request:**
```json
{
  "uetr":     "550e8400-e29b-41d4-a716-446655440000",
  "tenantId": "vector-zulu"
}
```

**Response `200`:**
```json
{
  "mirrorId": "mir_550e8400",
  "status":   "SETTLED",
  "settledAt": "2026-05-01T12:05:00Z"
}
```

### POST `/api/v1/mirror/redeem`
Redeem for fiat or underlying asset. **LICK required.**

**Request:**
```json
{
  "uetr":     "550e8400-e29b-41d4-a716-446655440000",
  "amount":   25000000.00,
  "tenantId": "vector-zulu"
}
```

### POST `/api/v1/mirror/burn-sell`
Burn mirror tokens and execute liquidity bridge. **LICK required.**
**Scopes:** `rails:write`, `vault:write`, `crypto:transfer`

**Request:**
```json
{
  "uetr":     "550e8400-e29b-41d4-a716-446655440000",
  "amount":   25000000.00,
  "venue":    "cryptohost",
  "tenantId": "vector-zulu"
}
```

### POST `/api/v1/mirror/close`
Close and finalize a mirror tranche. **LICK required.**

**Request:**
```json
{
  "uetr":     "550e8400-e29b-41d4-a716-446655440000",
  "tenantId": "vector-zulu"
}
```

**Response `200`:**
```json
{
  "mirrorId":            "mir_550e8400",
  "status":              "CLOSED",
  "koreChainAnchorHash": "0x...",
  "closedAt":            "2026-05-01T12:30:00Z"
}
```

### POST `/api/v1/mirror/pause`
Pause a tranche (Sentinel freeze or manual review). **LICK required.**

**Request:**
```json
{
  "uetr":     "550e8400-e29b-41d4-a716-446655440000",
  "reason":   "Sentinel Tier-A anomaly — pending 4-signatory quorum review",
  "tenantId": "vector-zulu"
}
```

### GET `/api/v1/mirror/{uetr}`
Get mirror tranche status. **No LICK required.**

**Response `200`:**
```json
{
  "mirrorId":  "mir_550e8400",
  "uetr":      "550e8400-e29b-41d4-a716-446655440000",
  "status":    "SETTLED",
  "asset":     "USD",
  "amount":    25000000.00,
  "vaultId":   "VZ-USD-VAULT",
  "lifecycle": ["MINTED","SETTLED","REDEEMED","BURN_SOLD","CLOSED"]
}
```

### GET `/api/v1/mirror`
List mirror tranches. **No LICK required.**

**Query params:**
- `status` — `Active`, `Settled`, `Closed`, `Paused`
- `limit` — max records (default 50, max 200)
- `offset` — pagination offset

---

## 6. Stablecoin Operations

### GET `/api/v1/stablecoin`
List available stablecoins. **No LICK required.**

### GET `/api/v1/stablecoin/{symbol}/balance`
Get stablecoin balance for the Vector Zulu tenant. **No LICK required.**

**Response `200`:**
```json
{
  "symbol":           "KUSD",
  "balance":          1000000000.00,
  "totalSupply":      1000000000.00,
  "contractAddress":  "0x851356ae760d987E095750cCeb3bC6014560891C",
  "koreChainId":      7777
}
```

### POST `/api/v1/stablecoin/transfer`
Transfer stablecoins. **LICK required.** **Scopes:** `crypto:transfer`

**Request:**
```json
{
  "symbol":    "KUSD",
  "to":        "0xRecipientAddress",
  "amount":    500000,
  "tenantId":  "vector-zulu",
  "reference": "KUSD disbursement"
}
```

### POST `/api/v1/stablecoin/mint`
Mint stablecoins (requires MonetaryLayerV2 OPERATOR_ROLE). **LICK required.**

**Request:**
```json
{
  "symbol":     "KUSD",
  "amount":     1000000,
  "recipient":  "0x794968DF4c9a9C13088D24A39F3b7050E62000f7",
  "tenantId":   "vector-zulu"
}
```

### POST `/api/v1/stablecoin/burn`
Burn stablecoins. **LICK required.**

### POST `/api/v1/stablecoin/bridge`
Cross-chain bridge. **LICK required.** **Scopes:** `crypto:transfer`, `blockchain:anchor`

### POST `/api/v1/stablecoin/swap`
Stablecoin-to-stablecoin swap. **LICK required.**

---

## 7. Vault Operations

### GET `/v1/vaults`
List all vaults for the Vector Zulu tenant. **No LICK required.**
**Base:** `https://vault.korenet.cloud`

**Response `200`:**
```json
{
  "vaults": [
    {
      "id":          "VZ-USD-VAULT",
      "currency":    "USD",
      "type":        "SOVEREIGN_INSTITUTIONAL",
      "capacity":    50000000000.00,
      "utilization": 0.00,
      "failClosed":  true,
      "lickSigning": "required"
    },
    {
      "id":          "VZ-USDT-VAULT",
      "currency":    "USDT",
      "tokenStandard": "ERC-20",
      "contractAddress": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
      "capacity":    25000000000.00,
      "failClosed":  true
    },
    {
      "id":          "VZ-BTC-VAULT",
      "currency":    "BTC",
      "capacity":    5000.00000000,
      "failClosed":  true
    }
  ],
  "tenantId": "vector-zulu",
  "adminLevel": "FULL_ADMIN"
}
```

### GET `/v1/vaults/{vaultId}/balance`
Get vault balance. **No LICK required.**

**Response `200`:**
```json
{
  "vaultId":           "VZ-USD-VAULT",
  "currency":          "USD",
  "availableBalance":  50000000000.00,
  "reservedBalance":   0.00,
  "pendingBalance":    0.00,
  "lastUpdated":       "2026-05-01T12:00:00Z",
  "koreChainAnchorHash": "0x..."
}
```

### POST `/v1/vaults/{vaultId}/transfer`
Vault-to-vault transfer. **LICK required.** **Scopes:** `vault:write`

**Request:**
```json
{
  "toVaultId":   "RECIPIENT-VAULT",
  "amount":      10000000.00,
  "currency":    "USD",
  "reference":   "Inter-vault settlement",
  "tenantId":    "vector-zulu"
}
```

**Response `200`:**
```json
{
  "transferId":          "vt_abc123",
  "status":              "SETTLED",
  "koreChainAnchorHash": "0x...",
  "timestamp":           "2026-05-01T12:00:00Z"
}
```

---

## 8. Treasury Transfers

### POST `/api/transfer/treasury`
Large-value treasury disbursement. **LICK required.**
**Scopes:** `transfer:execute`, `treasury:write`

**Request:**
```json
{
  "fromVaultId":   "VZ-USD-VAULT",
  "toVaultId":     "RECIPIENT-VAULT",
  "amount":        100000000.00,
  "currency":      "USD",
  "reference":     "Treasury disbursement Q2-2026",
  "signers":       ["vector-zulu"],
  "transferType":  "TREASURY_TRANSFER"
}
```

**Response `200`:**
```json
{
  "transferId":          "tr_treasury_001",
  "status":              "SETTLED",
  "amount":              100000000.00,
  "currency":            "USD",
  "koreChainAnchorHash": "0x...",
  "koreChainBlockNumber": 47221,
  "sentinelApproval":    "APPROVED",
  "timestamp":           "2026-05-01T12:00:00Z"
}
```

---

## 9. Settlement Operations

### POST `/api/v1/settlement/initiate`
Initiate a bilateral settlement. **LICK required.**
**Scopes:** `transfer:execute`, `ledger:write`

**Request:**
```json
{
  "debtorVaultId":   "VZ-USD-VAULT",
  "creditorVaultId": "COUNTERPARTY-VAULT",
  "amount":          5000000.00,
  "currency":        "USD",
  "valueDate":       "2026-05-02",
  "tenantId":        "vector-zulu"
}
```

### GET `/api/v1/settlement/{settlementId}`
Get settlement status. **No LICK required.**

### POST `/api/v1/settlement/{settlementId}/confirm`
Confirm a pending settlement. **LICK required.**

---

## 10. Escrow Operations

### POST `/api/v1/escrow/create`
Create an escrow arrangement. **LICK required.**
**Scopes:** `transfer:write`, `vault:write`

**Request:**
```json
{
  "fromVaultId":     "VZ-USD-VAULT",
  "beneficiaryId":   "BENEFICIARY-VAULT",
  "amount":          1000000.00,
  "currency":        "USD",
  "releaseCondition": "PAYMENT_CONFIRMED",
  "expiry":          "2026-06-01T00:00:00Z",
  "tenantId":        "vector-zulu"
}
```

### POST `/api/v1/escrow/{escrowId}/release`
Release escrow to beneficiary. **LICK required.**

### POST `/api/v1/escrow/{escrowId}/reclaim`
Reclaim expired escrow. **LICK required.**

---

## 11. KIP (KoreNet Interbank Protocol)

### POST `/api/v1/kip/submit`
Submit a KIP inter-bank instruction. **LICK required.**
**Scopes:** `kip:submit`

**Request:**
```json
{
  "instructionType":  "INTERBANK_TRANSFER",
  "debtorBIC":        "VZULZAJJ",
  "creditorBIC":      "KOREZAJJ",
  "amount":           50000000.00,
  "currency":         "USD",
  "valueDate":        "2026-05-02",
  "reference":        "KIP-VZ-001",
  "tenantId":         "vector-zulu"
}
```

**Response `201`:**
```json
{
  "kipId":               "kip_abc123",
  "status":              "SUBMITTED",
  "koreChainAnchorHash": "0x...",
  "expectedSettlement":  "2026-05-02T09:00:00Z"
}
```

### POST `/api/v1/kip/{kipId}/approve`
Approve a KIP instruction. **LICK required.** **Scopes:** `kip:approve`

### POST `/api/v1/kip/{kipId}/reject`
Reject a KIP instruction. **LICK required.** **Scopes:** `kip:reject`

### GET `/api/v1/kip/{kipId}`
Get KIP instruction status. **No LICK required.**

---

## 12. Compliance & Audit

### POST `/api/v1/compliance/report`
Submit a compliance report. **LICK required.**
**Scopes:** `compliance:write`

**Request:**
```json
{
  "reportType":  "TRANSACTION_MONITORING",
  "period":      "2026-Q2",
  "tenantId":    "vector-zulu",
  "submittedBy": "vector-zulu-compliance@korenet.cloud"
}
```

### GET `/api/v1/compliance/audit-trail`
Retrieve the Sentinel Tier-A audit trail. **Scopes:** `compliance:read`

**Query params:**
- `from` — ISO 8601 date
- `to` — ISO 8601 date
- `limit` — max 1000

### POST `/api/v1/compliance/approve`
Approve a compliance item. **LICK required.** **Scopes:** `compliance:approve`

### GET `/api/v1/compliance/sentinel-events`
Retrieve Sentinel Tier-A events for this tenant. **Scopes:** `sentinel:read`

---

## 13. ULL (Universal Ledger Layer)

### GET `/api/ull/transaction/{uetr}`
Get ULL transaction status. **No LICK required.**

**Response `200`:**
```json
{
  "uetr":       "550e8400-e29b-41d4-a716-446655440000",
  "status":     "ANCHORED",
  "lifecycle":  ["POSTED","SETTLED","SYNCED","ANCHORED","VERIFIED"],
  "blockNumber": 47219,
  "anchorHash":  "0x..."
}
```

Status progression: `POSTED` → `SETTLED` → `SYNCED` → `ANCHORED` → `VERIFIED`

### GET `/api/ull/ledger/balance`
Get ULL ledger balance snapshot. **Scopes:** `ledger:read`

### POST `/api/ull/ledger/reconcile`
Trigger ULL ledger reconciliation. **LICK required.** **Scopes:** `ledger:reconcile`

---

## 14. Tenant Administration

### GET `/api/v1/admin/tenant`
Get Vector Zulu tenant configuration. **Scopes:** `admin:tenant`

**Response `200`:**
```json
{
  "tenantId":        "vector-zulu",
  "subdomain":       "vector.korenet.cloud",
  "adminLevel":      "FULL_ADMIN",
  "sentinelTier":    "A",
  "failClosed":      true,
  "lickSigning":     "required",
  "multiSig": {
    "threshold": 2,
    "signers": [
      "General Benjii",
      "BW Maiden",
      "settlement.executor@korenet.vip",
      "vector-zulu-admin@korenet.cloud"
    ]
  },
  "koreChainAnchoring": "KoreChain",
  "contractAddresses": {
    "MonetaryLayerV2":  "0x95401dc811bb5740090279Ba06cfA8fcF6113778",
    "KoreStableV2":     "0x851356ae760d987E095750cCeb3bC6014560891C",
    "KoreSovereignV2":  "0xf5059a5D33d5853360D16C683c16e67980206f36"
  }
}
```

### GET `/api/v1/admin/users`
List tenant users. **Scopes:** `admin:users`

### GET `/api/v1/admin/audit`
Get full admin audit log. **Scopes:** `admin:audit`

---

## LICK Headers Reference

All mutating (`POST`, `PUT`, `PATCH`, `DELETE`) requests must include:

| Header | Format | Notes |
|---|---|---|
| `x-lick-ts` | Unix timestamp (seconds) | Must be within 5 minutes of server time |
| `x-lick-sig` | Hex-encoded HMAC-SHA256 | `HMAC(base64Decode(LICK_KEY), canonicalJSON(payload) + "\n" + ts)` |
| `x-lick-nonce` | UUID v4 | Unique per request — replay-protected |
| `x-lick-signer` | `vector-zulu` | Always this value for Vector Zulu |
| `x-sentinel-trace` | UUID v4 | Sentinel audit trail identifier |
| `Idempotency-Key` | UUID v4 | Deduplication — use new UUID for each retry |
| `X-Tenant-Id` | `vector-zulu` | Always required |
| `Authorization` | `Bearer <JWT>` | HS256 JWT, tenant: `vector-zulu` |
| `Content-Type` | `application/json` | Required for all request bodies |

---

*Kore Collective (Pty) Ltd · 2020/118214/07 · KoreNet Omega Ultra Sovereign Edition v7.7.7*
*Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General Benjii*
