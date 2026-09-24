# Sovereign Multi-Chain Liquidity — Audit Evidence Pack

**Document class:** Audit and compliance specification (non-executable)  
**System:** Treasury-controlled multi-chain liquidity (Vaults VII–X)  
**Purpose:** Define mandatory evidence artifacts for internal audit, external audit, and regulatory inquiry  

---

## 1. Purpose

This pack specifies what must be produced, retained, and hash-anchored to demonstrate:

- Contract integrity and authorised deployment surface
- Liquidity pool ownership and pricing discipline
- Bridge lifecycle traceability (quote ? lock ? swap ? settle ? release)
- KBTC mint/burn and reserve backing
- Treasury vault ? pool ? bridge allocation lineage
- Multisig and governance sign-off completeness

All evidence is **read-only from an operations perspective** — this document does not authorise production of transactions; it authorises production of **records**.

---

## 2. Evidence Principles

| Principle | Requirement |
| --- | --- |
| Immutability | Write-once storage; append-only audit log for corrections |
| Hash anchoring | SHA-256 per artifact; manifest in `/evidence/audit_hashes/` |
| LICK attestation | Material packages signed with LICK-HMAC where policy requires |
| Correlation | Every artifact carries `correlationId` and `UETR` where funds-adjacent |
| Retention | Minimum 7 years for financial traceability (align to institutional policy) |
| No secrets | API keys, private material, and PII excluded from evidence tree |
| Placeholder discipline | Live addresses use attested values; never embed secrets in evidence |

---

## 3. Section A — Contract Evidence

### 3.1 Required artifacts

| Artifact | Description | Location |
| --- | --- | --- |
| Contract manifest | Canonical list of authorised contracts, versions, chains | `/evidence/contracts/manifest-v1.json` |
| Address registry | Production addresses (placeholders until attested) | `/evidence/contracts/address-registry-v1.json` |
| Verification records | Explorer verification status, compiler settings hash | `/evidence/contracts/verification/` |
| Deployment records | Chain, deployer identity, timestamp, deployment tx ref | `/evidence/contracts/deployment/` |
| Source code hash | Commit hash + bytecode hash parity | `/evidence/contracts/source-hash-v1.json` |
| Admin binding audit | Multisig addresses on all admin paths | `/evidence/contracts/admin-binding-v1.json` |
| Upgrade / proxy posture | Immutable vs proxy; timelock delays | `/evidence/contracts/upgrade-posture-v1.json` |
| External review | Third-party or internal red-team summary (if applicable) | `/evidence/contracts/external-review/` |

### 3.2 Address registry template (placeholders)

| Contract role | Chain | Address placeholder |
| --- | --- | --- |
| Treasury safe | `<CHAIN_ID_ETH>` | `<TREASURY_SAFE_ADDRESS>` |
| KBTC token | `<CHAIN_ID_ETH>` | `<KBTC_TOKEN_ADDRESS>` |
| Pool registry | `<CHAIN_ID_ETH>` | `<POOL_REGISTRY_ADDRESS>` |
| ETH/BTC pool | `<CHAIN_ID_ETH>` | `<POOL_ETH_BTC_ADDRESS>` |
| ETH/USDC pool | `<CHAIN_ID_ETH>` | `<POOL_ETH_USDC_ADDRESS>` |
| ETH/USDT pool | `<CHAIN_ID_ETH>` | `<POOL_ETH_USDT_ADDRESS>` |
| BTC/USDC pool | `<CHAIN_ID_BTC_OR_WRAPPED>` | `<POOL_BTC_USDC_ADDRESS>` |
| BTC/USDT pool | `<CHAIN_ID_BTC_OR_WRAPPED>` | `<POOL_BTC_USDT_ADDRESS>` |
| Bridge escrow | `<CHAIN_ID_ETH>` | `<BRIDGE_ESCROW_ADDRESS>` |
| Bridge coordinator | `<CHAIN_ID_ETH>` | `<BRIDGE_COORDINATOR_ADDRESS>` |

### 3.3 Verification status matrix

| Contract | Verified | Verifier | Date | Hash match |
| --- | --- | --- | --- | --- |
| KBTC | `<YES/NO>` | `<VERIFIER>` | `<DATE>` | `<YES/NO>` |
| Pool registry | `<YES/NO>` | `<VERIFIER>` | `<DATE>` | `<YES/NO>` |
| Bridge escrow | `<YES/NO>` | `<VERIFIER>` | `<DATE>` | `<YES/NO>` |
| Each pool | `<YES/NO>` | `<VERIFIER>` | `<DATE>` | `<YES/NO>` |

---

## 4. Section B — Liquidity Pools

### 4.1 Required artifacts

| Artifact | Description | Location |
| --- | --- | --- |
| Pool catalogue | IDs, pairs, vault mapping | `/evidence/pools/catalogue-v1.json` |
| Seed authorisation | Approved amounts per pool | `/evidence/pools/seed-authorisation-v1.json` |
| Liquidity snapshot | Per-pool reserves at seed and daily | `/evidence/pools/snapshots/` |
| Initial pricing assumptions | Bands, oracle sources, staleness caps | `/evidence/pools/pricing-assumptions-v1.json` |
| Treasury ownership | LP position owner = sovereign treasury | `/evidence/pools/treasury-ownership-v1.json` |
| Depth and slippage logs | Operational telemetry exports | `/evidence/pools/depth-logs/` |
| Pool risk parameters | Max trade size, concentration limits | `/evidence/pools/risk-params-v1.json` |

### 4.2 Pool identifier registry

| Pool ID | Pair | Base asset | Quote asset | Treasury owner ref |
| --- | --- | --- | --- | --- |
| `POOL-ETH-BTC` | ETH/BTC | ETH | BTC | `<TREASURY_SAFE_ADDRESS>` |
| `POOL-ETH-USDC` | ETH/USDC | ETH | USDC | `<TREASURY_SAFE_ADDRESS>` |
| `POOL-ETH-USDT` | ETH/USDT | ETH | USDT | `<TREASURY_SAFE_ADDRESS>` |
| `POOL-BTC-USDC` | BTC/USDC | BTC | USDC | `<TREASURY_SAFE_ADDRESS>` |
| `POOL-BTC-USDT` | BTC/USDT | BTC | USDT | `<TREASURY_SAFE_ADDRESS>` |

### 4.3 Liquidity amount record template

| Field | Example placeholder |
| --- | --- |
| `poolId` | `POOL-ETH-USDC` |
| `snapshotTime` | `<ISO-8601>` |
| `baseReserve` | `<AMOUNT_ETH>` |
| `quoteReserve` | `<AMOUNT_USDC>` |
| `impliedPrice` | `<PRICE>` |
| `treasuryLpShare` | `<PERCENT_OR_UNITS>` |
| `sourceVaultBase` | Vault VIII |
| `sourceVaultQuote` | Vault IX |
| `onChainTxRefs` | `<TX_REF_LIST>` |
| `reconciliationStatus` | `MATCH` \| `VARIANCE` |
| `varianceNotes` | `<NOTES>` |

### 4.4 Initial pricing assumptions template

| Pool ID | Oracle source | Band low | Band high | Staleness cap (s) | Approved by |
| --- | --- | --- | --- | --- | --- |
| `POOL-ETH-BTC` | `<ORACLE_FEED_ID>` | `<LOW>` | `<HIGH>` | 60 | Treasurer |
| `POOL-ETH-USDC` | `<ORACLE_FEED_ID>` | `<LOW>` | `<HIGH>` | 60 | Treasurer |
| ... | ... | ... | ... | ... | ... |

---

## 5. Section C — Bridge Evidence

### 5.1 Swap lifecycle (mandatory stages)

Every cross-chain or cross-asset bridge operation must produce a correlated evidence chain:

```
Quote ??? Lock ??? Swap ??? Settle ??? Release
  ?        ?        ?         ?          ?
  ?        ?        ?         ?          ??? Release proof (destination finality)
  ?        ?        ?         ??? Settlement proof (both legs ready)
  ?        ?        ??? Swap proof (venue / pool execution)
  ?        ??? Lock proof (source chain inclusion)
  ??? Quote record (rate, corridor, expiry)
```

### 5.2 Per-operation evidence bundle

| Stage | Required fields | Storage |
| --- | --- | --- |
| **Quote** | `bridgeOpId`, `correlationId`, `pathId`, rate, fee, expiry, corridor budget remaining | `/evidence/bridges/ops/<bridgeOpId>/quote.json` |
| **Lock** | Source chain, asset, amount, lock tx ref, confirmation depth | `/evidence/bridges/ops/<bridgeOpId>/lock.json` |
| **Swap** | Internal pool or bridge contract ref, execution price, slippage | `/evidence/bridges/ops/<bridgeOpId>/swap.json` |
| **Settle** | Both-leg ready state, HTLC preimage hash (not preimage), timelock refs | `/evidence/bridges/ops/<bridgeOpId>/settle.json` |
| **Release** | Destination chain, asset, amount, release tx ref, finality depth | `/evidence/bridges/ops/<bridgeOpId>/release.json` |

### 5.3 Lock and release proof records

**Lock proof minimum:**

| Field | Description |
| --- | --- |
| `lockTxRef` | Source chain transaction reference |
| `lockAddress` | `<BRIDGE_ESCROW_ADDRESS>` or source lock contract |
| `asset` | BTC \| ETH \| USDC \| USDT |
| `amount` | Locked quantity |
| `confirmations` | At lock attestation time |
| `confirmationPolicy` | Required depth at time of policy version |
| `blockHash` | Inclusion block hash |
| `observerAttestation` | Observer service attestation id |

**Release proof minimum:**

| Field | Description |
| --- | --- |
| `releaseTxRef` | Destination transaction reference |
| `releaseAddress` | Destination recipient or pool |
| `asset` | Released asset |
| `amount` | Released quantity |
| `confirmations` | At release attestation |
| `linkedLockId` | `bridgeOpId` |
| `escrowBalanceDelta` | Vault X balance change |

### 5.4 Asset traceability matrix

| `bridgeOpId` | Source vault | Escrow (Vault X) | Destination vault/pool | KBTC involved | UETR |
| --- | --- | --- | --- | --- | --- |
| `<OP_ID>` | Vault VII | `<BRIDGE_ESCROW_ADDRESS>` | Vault VIII | No | `<UETR>` |
| `<OP_ID>` | Vault VIII | `<BRIDGE_ESCROW_ADDRESS>` | Pool ETH/USDC | No | `<UETR>` |
| `<OP_ID>` | Vault VII | `<BRIDGE_ESCROW_ADDRESS>` | KBTC mint path | Yes | `<UETR>` |

### 5.5 Bridge aggregate artifacts

| Artifact | Location |
| --- | --- |
| Corridor register snapshot | `/evidence/bridges/corridor-register-snapshots/` |
| In-flight bridge register | `/evidence/bridges/in-flight-register.json` |
| Failed / rolled-back operations | `/evidence/bridges/failures/` |
| Escrow balance daily reconciliation | `/evidence/bridges/escrow-reconciliation/` |

---

## 6. Section D — Wrapped BTC (KBTC)

### 6.1 Required artifacts

| Artifact | Description | Location |
| --- | --- | --- |
| KBTC governance binding | Mint/burn roles, ratio policy | `/evidence/vaults/kbtc-governance-v1.json` |
| Mint records | Each mint event with backing proof | `/evidence/vaults/kbtc/mints/` |
| Reserve backing validation | BTC reserve attestation vs KBTC supply | `/evidence/vaults/kbtc/reserve-validation/` |
| Burn / redemption records | Each burn with BTC release proof | `/evidence/vaults/kbtc/burns/` |
| Supply snapshot | Daily total supply and backing ratio | `/evidence/vaults/kbtc/supply-snapshots/` |

### 6.2 Mint record template

| Field | Placeholder |
| --- | --- |
| `mintId` | `<MINT_ID>` |
| `correlationId` | `<CORRELATION_ID>` |
| `kbtcAmount` | `<AMOUNT_KBTC>` |
| `btcReserveDelta` | `<AMOUNT_BTC>` |
| `reserveRatioAfter` | `<RATIO>` |
| `btcVaultSource` | `<BTC_VAULT_SOURCE>` |
| `mintTxRef` | `<TX_REF>` |
| `attestationId` | Reserve attestation reference |
| `approverRoles` | Treasurer + multisig ref |
| `timestamp` | `<ISO-8601>` |

### 6.3 Reserve backing validation template

| Field | Placeholder |
| --- | --- |
| `validationId` | `<VALIDATION_ID>` |
| `snapshotTime` | `<ISO-8601>` |
| `btcReserveAttested` | `<AMOUNT_BTC>` |
| `kbtcTotalSupply` | `<AMOUNT_KBTC>` |
| `policyMinRatio` | e.g. `1.0` |
| `actualRatio` | `<RATIO>` |
| `status` | `PASS` \| `FAIL` |
| `vaultVIIBalanceRef` | `<BTC_VAULT_SOURCE>` snapshot id |

### 6.4 Burn / redemption record template

| Field | Placeholder |
| --- | --- |
| `burnId` | `<BURN_ID>` |
| `kbtcBurned` | `<AMOUNT>` |
| `btcReleased` | `<AMOUNT_BTC>` |
| `burnTxRef` | `<TX_REF>` |
| `btcReleaseTxRef` | `<BTC_TX_REF>` |
| `recipientRef` | `<RECIPIENT_PLACEHOLDER>` |
| `reserveRatioAfter` | `<RATIO>` |

---

## 7. Section E — Treasury Traceability

### 7.1 Vault inventory

| Vault | Asset class | Source placeholder | Role |
| --- | --- | --- | --- |
| Vault VII | BTC | `<BTC_VAULT_SOURCE>` | Native BTC reserve |
| Vault VIII | ETH | `<ETH_VAULT_SOURCE>` | Native ETH reserve |
| Vault IX | USDC, USDT | `<STABLE_VAULT_SOURCE>` | Stable reserves |
| Vault X | Mixed escrow | `<BRIDGE_ESCROW_ADDRESS>` | Bridge escrow |

### 7.2 Vault ? pool mapping

| Vault | Pool IDs receiving deployment | Max deployed % of vault |
| --- | --- | --- |
| Vault VII | `POOL-ETH-BTC`, `POOL-BTC-USDC`, `POOL-BTC-USDT` | `<MAX_PCT_VII>` |
| Vault VIII | `POOL-ETH-BTC`, `POOL-ETH-USDC`, `POOL-ETH-USDT` | `<MAX_PCT_VIII>` |
| Vault IX | `POOL-ETH-USDC`, `POOL-ETH-USDT`, `POOL-BTC-USDC`, `POOL-BTC-USDT` | `<MAX_PCT_IX>` |

### 7.3 Vault ? bridge allocation

| Vault | Bridge paths | Escrow allocation | In-flight cap |
| --- | --- | --- | --- |
| Vault X | All `BRIDGE-*` paths | `<ESCROW_ALLOCATION>` | `<IN_FLIGHT_CAP>` |
| Vault VII | `BRIDGE-BTC-*` | Indirect via X | `<CAP>` |
| Vault VIII | `BRIDGE-ETH-*` | Indirect via X | `<CAP>` |
| Vault IX | Stable legs | Indirect via X | `<CAP>` |

### 7.4 Deployed vs reserved tracking

Daily reconciliation artifact: `/evidence/vaults/deployed-vs-reserved/<DATE>.json`

| Field | Description |
| --- | --- |
| `vaultId` | VII \| VIII \| IX \| X |
| `totalAttested` | Attested vault balance |
| `reserved` | Not deployed; policy-held |
| `deployedPools` | Sum allocated to pools |
| `deployedBridge` | Sum in escrow / in-flight |
| `exchangeMirrored` | Tokenised liquidity at exchanges (see EXCHANGE_INTEGRATION_PLAN) |
| `available` | `total - reserved - deployed - in-flight` |
| `variance` | Ledger vs on-chain |
| `status` | `MATCH` \| `INVESTIGATE` |

### 7.5 Treasury traceability lineage diagram (textual)

```
Vault VII (BTC) ?????? POOL-ETH-BTC / POOL-BTC-USDC / POOL-BTC-USDT
                  ???? BRIDGE-BTC-* ??? Vault X escrow ??? destination

Vault VIII (ETH) ????? POOL-ETH-BTC / POOL-ETH-USDC / POOL-ETH-USDT
                  ???? BRIDGE-ETH-* ??? Vault X escrow ??? destination

Vault IX (stables) ??? stable-side pools + bridge stable legs

Vault X (escrow) ??? lock/release custody for all bridge paths

KBTC mint ??? backing proof ?? Vault VII BTC reserve
```

---

## 8. Section F — Final Evidence Package Structure

### 8.1 Directory tree

```
/evidence
  /contracts
    manifest-v1.json
    address-registry-v1.json
    source-hash-v1.json
    admin-binding-v1.json
    upgrade-posture-v1.json
    /verification
      <contract-name>-verification.json
    /deployment
      <contract-name>-deployment.json
    /external-review
      <review-id>.pdf
  /pools
    catalogue-v1.json
    seed-authorisation-v1.json
    pricing-assumptions-v1.json
    treasury-ownership-v1.json
    risk-params-v1.json
    /snapshots
      <DATE>-<POOL_ID>.json
    /depth-logs
      <DATE>-depth-export.json
  /bridges
    corridor-register-v1.json
    in-flight-register.json
    /corridor-register-snapshots
      <DATE>.json
    /escrow-reconciliation
      <DATE>.json
    /failures
      <bridgeOpId>-failure.json
    /ops
      /<bridgeOpId>
        quote.json
        lock.json
        swap.json
        settle.json
        release.json
    /dry-run-v1
      <run-id>/
  /vaults
    vault-charter-vii-x.pdf
    deployed-vs-reserved-v1.json
    /deployed-vs-reserved
      <DATE>.json
    vault-x-allocation-v1.json
    kbtc-governance-v1.json
    /kbtc
      /mints
        <mintId>.json
      /burns
        <burnId>.json
      /reserve-validation
        <validationId>.json
      /supply-snapshots
        <DATE>.json
  /signatures
    /phase-a
      <checkpointId>-approval.json
    /phase-b
      <checkpointId>-approval.json
    /phase-c
      <checkpointId>-approval.json
    /phase-d
      <checkpointId>-approval.json
    /phase-e
      <checkpointId>-approval.json
    multisig-roster-v1.json
    go-live-arming-v1.json
  /audit_hashes
    manifest-<DATE>.json
    manifest-<DATE>.sha256
    lick-signature-<DATE>.json
  /exchanges
    exchange-envelope-v1.json
    kraken-allocation-snapshots/
    bybit-allocation-snapshots/
```

### 8.2 Audit hash manifest format

`manifest-<DATE>.json` lists every file path and SHA-256 hash under `/evidence/` for the given cut-off time.

| Field | Description |
| --- | --- |
| `manifestId` | Unique id |
| `cutoffTime` | ISO-8601 UTC |
| `files` | Array of `{ "path", "sha256", "bytes" }` |
| `rootHash` | Hash of canonical JSON serialization of `files` |
| `policyVersion` | Governance policy version |
| `preparedBy` | Role (Operator) |

### 8.3 Evidence completeness checklist (for auditors)

| # | Check | Pass criteria |
| --- | --- | --- |
| 1 | Contract manifest matches address registry | Hash match |
| 2 | All spend-path contracts verified | 100% verified |
| 3 | Every pool has seed authorisation + ownership record | Files present |
| 4 | Every production bridge op has 5-stage bundle | No missing stage |
| 5 | KBTC supply ? reserve ratio policy | Daily validation PASS |
| 6 | Deployed vs reserved daily | No open INVESTIGATE > 24h |
| 7 | Phase A–E signatures complete | All checkpoints signed |
| 8 | Audit manifest published | LICK signature valid |

---

## 9. Document Control

| Version | Date | Author | Change |
| --- | --- | --- | --- |
| 1.0.0 | `<DOC_DATE>` | Treasury Governance | Initial audit evidence pack specification |
