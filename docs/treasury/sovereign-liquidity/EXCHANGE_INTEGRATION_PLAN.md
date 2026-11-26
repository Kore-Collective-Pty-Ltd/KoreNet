# Sovereign Multi-Chain Liquidity - Exchange Integration Plan

**Document class:** Integration design (non-executable)  
**Venues:** Kraken, Bybit  
**System context:** Treasury-controlled pools, Vaults VII�X, KBTC, cross-chain bridge  
**Governance:** 2-of-3 multisig; Treasurer owns allocation envelope  

---

## 1. Purpose

This plan defines how centralised exchange (CEX) liquidity complements internal sovereign pools for:

- Price discovery when internal depth is insufficient
- Liquidity backfill after large internal swaps or bridge flows
- Order fulfilment for sizes beyond pool slippage tolerance

This doI am bbusy with it, we were just in the middle of a system upgrade am doing it side by side

cument is **conceptual and configurational only**. It does not contain API calls, signing logic, withdrawal scripts, or deployment instructions.

---

## 2. Strategic Objectives

### 2.1 Primary objectives


| Objective              | Description                                                              | Success metric                                  |
| ---------------------- | ------------------------------------------------------------------------ | ----------------------------------------------- |
| **Price discovery**    | Obtain executable reference prices when internal pools are thin or stale | Quote within oracle band; documented spread     |
| **Liquidity backfill** | Replenish pool inventory after drawdown                                  | Pool depth restored within SLA                  |
| **Order fulfilment**   | Complete user or treasury orders exceeding internal capacity             | Fill rate ? policy target; slippage within band |


### 2.2 Secondary objectives


| Objective             | Description                                                            |
| --------------------- | ---------------------------------------------------------------------- |
| Venue diversification | No single exchange holds majority of mirrored liquidity                |
| Fail-closed routing   | Venue outage ? internal-only mode; no silent off-venue leakage         |
| Audit traceability    | Every exchange leg indexed by UETR and filed in `/evidence/exchanges/` |
| Envelope discipline   | Allocations ? per-venue caps in `exchange-envelope-v1.json`            |


### 2.3 Non-objectives

- Retail market making on venues without treasury authorisation
- Proprietary trading outside approved corridors
- Custody of user assets on exchanges (treasury-only mirrored inventory)

---

## 3. Venue Scope

### 3.1 Kraken


| Dimension      | Design choice                                                                                                |
| -------------- | ------------------------------------------------------------------------------------------------------------ |
| Role           | Primary venue for BTC, ETH, USDC, USDT spot reference and backfill                                           |
| Typical use    | BTC/ETH legs; stablecoin inventory normalization                                                             |
| Strength       | Regulatory posture; fiat on/off ramp adjacency (policy-dependent)                                            |
| Allocation cap | 40% of total exchange-mirrored liquidity (`KRAKEN_MAX_ALLOCATION_PCT`; see DELEGATED_AUTHORITY_ALIGNMENT.md) |


### 3.2 Bybit


| Dimension      | Design choice                                                                                               |
| -------------- | ----------------------------------------------------------------------------------------------------------- |
| Role           | Secondary venue for depth redundancy and failover                                                           |
| Typical use    | ETH/stables backfill; failover when Kraken depth or health degrades                                         |
| Strength       | Depth on crypto pairs; geographic redundancy                                                                |
| Allocation cap | 35% of total exchange-mirrored liquidity (`BYBIT_MAX_ALLOCATION_PCT`; see DELEGATED_AUTHORITY_ALIGNMENT.md) |


### 3.3 Combined envelope


| Rule                             | Value                                                       |
| -------------------------------- | ----------------------------------------------------------- |
| Max total CEX-mirrored liquidity | 60% of sovereign deployable liquidity (`CEX_TOTAL_MAX_PCT`) |
| Max single-venue                 | 40% (`CEX_SINGLE_VENUE_MAX_PCT`)                            |
| Min internal pool floor          | 40% (`INTERNAL_POOL_MIN_PCT`) always retained on-chain      |


---

## 4. Execution Flow (Conceptual)

### 4.1 High-level flow

```
Internal request (swap / bridge / treasury rebalance)
        ?
        ?
?????????????????????
? 1. Check internal ???? Sufficient depth & slippage OK? ??? Execute internally only
?    liquidity      ?
?????????????????????
          ? No
          ?
?????????????????????
? 2. Route decision ???? Select venue (Kraken primary, Bybit failover)
?    (envelope)     ?
?????????????????????
          ?
?????????????????????
? 3. Execute trade  ???? Conceptual venue order lifecycle (no scripts here)
?    on exchange    ?
?????????????????????
          ?
?????????????????????
? 4. Return asset   ???? Withdraw to treasury-controlled destination
?    to treasury    ?
?????????????????????
          ?
?????????????????????
? 5. Inject into    ???? Pool seed / bridge escrow / vault reserve
?    pools / vaults ?
?????????????????????
```

### 4.2 Step 1 - Check internal liquidity


| Check                    | Threshold source                     | On fail            |
| ------------------------ | ------------------------------------ | ------------------ |
| Pool depth vs order size | `pool-risk-params-v1.json`           | Proceed to routing |
| Slippage simulation      | Per-pool band in pricing assumptions | Proceed to routing |
| Pool state               | Must be SPENDABLE                    | HOLD               |
| Oracle staleness         | `KORE_ORACLE_MAX_STALENESS_S` policy | HOLD               |


**Decision output:** `INTERNAL_ONLY` | `EXCHANGE_ASSIST` | `HOLD`

### 4.3 Step 2 - Route to exchange if required


| Input               | Routing logic                                      |
| ------------------- | -------------------------------------------------- |
| Asset pair          | Map to venue symbol catalogue                      |
| Size                | Split across venues if above single-venue clip     |
| Venue health        | Kraken health green ? primary; else Bybit if green |
| Allocation headroom | Remaining cap per venue                            |
| Corridor register   | Bridge-related backfill must match authorised path |


**Routing output record:** `/evidence/exchanges/routing/<UETR>.json`

### 4.4 Step 3 - Execute trade (conceptual)

Conceptual order lifecycle on venue (no implementation):


| Stage           | Record                                                        |
| --------------- | ------------------------------------------------------------- |
| Order intent    | Side, quantity, limit/market policy, venue                    |
| Acknowledgement | Venue order id placeholder                                    |
| Fill events     | Partial/full fill quantities and prices                       |
| Fees            | Fee asset and amount                                          |
| Completion      | Terminal state: `FILLED` | `PARTIAL` | `CANCELLED` | `FAILED` |


Evidence: `/evidence/exchanges/trades/<UETR>/`

### 4.5 Step 4 - Return asset to treasury


| Asset | Withdrawal destination placeholder                                                |
| ----- | --------------------------------------------------------------------------------- |
| BTC   | `<KRAKEN_BTC_WITHDRAW_DEST>` / `<BYBIT_BTC_WITHDRAW_DEST>` ? `<BTC_VAULT_SOURCE>` |
| ETH   | `<KRAKEN_ETH_WITHDRAW_DEST>` / `<BYBIT_ETH_WITHDRAW_DEST>` ? `<ETH_VAULT_SOURCE>` |
| USDC  | `<KRAKEN_USDC_WITHDRAW_DEST>` ? `<STABLE_VAULT_SOURCE>`                           |
| USDT  | `<KRAKEN_USDT_WITHDRAW_DEST>` ? `<STABLE_VAULT_SOURCE>`                           |


Each withdrawal produces:

- Withdrawal request authorisation (Treasurer + multisig if above threshold)
- Withdrawal evidence with venue ref and on-chain arrival proof

### 4.6 Step 5 - Inject into pools


| Destination       | Trigger                                           |
| ----------------- | ------------------------------------------------- |
| Pool reserves     | Depth below floor after internal draw             |
| Vault X escrow    | Bridge in-flight replenishment                    |
| Vault VII/VIII/IX | Reserve normalization                             |
| KBTC backing      | BTC return to Vault VII before mint policy allows |


Post-injection: update `deployed-vs-reserved` reconciliation artifact.

---

## 5. Tokenised Liquidity Concept

### 5.1 Definition

**Tokenised liquidity** is the internal ledger representation of assets held at Kraken and Bybit, mirrored 1:1 (minus documented in-flight withdrawals) against exchange sub-account balances.

### 5.2 Mirroring model


| Layer             | Representation                                                                         |
| ----------------- | -------------------------------------------------------------------------------------- |
| Exchange (actual) | Assets on Kraken/Bybit sub-accounts                                                    |
| Internal ledger   | `exchangeMirrored` bucket per venue per asset                                          |
| Dashboard         | VISIBLE when attested; AVAILABLE when reconciled; SPENDABLE only when system SPENDABLE |
| Pools             | On-chain deployed liquidity separate from mirrored CEX inventory                       |


### 5.3 Reconciliation cadence


| Cadence   | Action                                                         |
| --------- | -------------------------------------------------------------- |
| Real-time | Venue balance poll ? compare to internal mirror                |
| Hourly    | Snapshot to `/evidence/exchanges/kraken-allocation-snapshots/` |
| Hourly    | Snapshot to `/evidence/exchanges/bybit-allocation-snapshots/`  |
| Daily     | Treasurer sign-off on variance report                          |


### 5.4 Tokenised liquidity record template


| Field                | Placeholder             |
| -------------------- | ----------------------- |
| `venue`              | `KRAKEN` | `BYBIT`      |
| `asset`              | BTC | ETH | USDC | USDT |
| `exchangeBalance`    | `<AMOUNT>`              |
| `internalMirror`     | `<AMOUNT>`              |
| `inFlightWithdrawal` | `<AMOUNT>`              |
| `variance`           | `<AMOUNT>`              |
| `status`             | `MATCH` | `INVESTIGATE` |
| `snapshotTime`       | `<ISO-8601>`            |


### 5.5 Interaction with pools

- Internal pools are **primary** execution surface for approved sizes.
- Mirrored CEX inventory is **secondary** - invoked only when routing decision = `EXCHANGE_ASSIST`.
- CEX inventory is **not** double-counted in pool depth displays (dashboard separates views).

---

## 6. Required Configuration (Placeholders Only)

### 6.1 API credentials (Key Vault paths - not values)


| Venue  | Secret placeholder path         | Purpose                    |
| ------ | ------------------------------- | -------------------------- |
| Kraken | `<KV_SECRET_KRAKEN_API_KEY>`    | Read balance, order status |
| Kraken | `<KV_SECRET_KRAKEN_API_SECRET>` | Authenticated API          |
| Bybit  | `<KV_SECRET_BYBIT_API_KEY>`     | Read balance, order status |
| Bybit  | `<KV_SECRET_BYBIT_API_SECRET>`  | Authenticated API          |


**Rule:** Credentials never stored in `/evidence/` or documentation artifacts.

### 6.2 Withdrawal destination placeholders


| Venue  | Asset | Chain    | Destination placeholder       |
| ------ | ----- | -------- | ----------------------------- |
| Kraken | BTC   | Bitcoin  | `<KRAKEN_BTC_WITHDRAW_DEST>`  |
| Kraken | ETH   | Ethereum | `<KRAKEN_ETH_WITHDRAW_DEST>`  |
| Kraken | USDC  | Ethereum | `<KRAKEN_USDC_WITHDRAW_DEST>` |
| Kraken | USDT  | Ethereum | `<KRAKEN_USDT_WITHDRAW_DEST>` |
| Bybit  | BTC   | Bitcoin  | `<BYBIT_BTC_WITHDRAW_DEST>`   |
| Bybit  | ETH   | Ethereum | `<BYBIT_ETH_WITHDRAW_DEST>`   |
| Bybit  | USDC  | Ethereum | `<BYBIT_USDC_WITHDRAW_DEST>`  |
| Bybit  | USDT  | Ethereum | `<BYBIT_USDT_WITHDRAW_DEST>`  |


### 6.3 Chain routing placeholders


| Flow                 | Source chain             | Destination chain | Routing policy id         |
| -------------------- | ------------------------ | ----------------- | ------------------------- |
| BTC pool backfill    | CEX withdrawal           | Bitcoin native    | `<ROUTING_POLICY_BTC>`    |
| ETH pool backfill    | CEX withdrawal           | Ethereum          | `<ROUTING_POLICY_ETH>`    |
| Stable pool backfill | CEX withdrawal           | Ethereum ERC-20   | `<ROUTING_POLICY_STABLE>` |
| Bridge escrow top-up | CEX ? treasury ? Vault X | Per bridge path   | `<ROUTING_POLICY_BRIDGE>` |


### 6.4 Symbol mapping placeholders


| Internal asset | Kraken symbol placeholder | Bybit symbol placeholder |
| -------------- | ------------------------- | ------------------------ |
| BTC            | `<KRAKEN_SYMBOL_BTC>`     | `<BYBIT_SYMBOL_BTC>`     |
| ETH            | `<KRAKEN_SYMBOL_ETH>`     | `<BYBIT_SYMBOL_ETH>`     |
| USDC           | `<KRAKEN_SYMBOL_USDC>`    | `<BYBIT_SYMBOL_USDC>`    |
| USDT           | `<KRAKEN_SYMBOL_USDT>`    | `<BYBIT_SYMBOL_USDT>`    |


### 6.5 Feature flags (conceptual)


| Flag placeholder            | Purpose                                          |
| --------------------------- | ------------------------------------------------ |
| `<FORCE_KRAKEN_PRODUCTION>` | Live vs bench Kraken adapter                     |
| `<FORCE_BYBIT_PRODUCTION>`  | Live vs bench Bybit adapter                      |
| `<CEX_ROUTING_ENABLED>`     | Master enable for exchange assist                |
| `<CEX_FAIL_CLOSED>`         | Default true - disable routing on health failure |


---

## 7. Risk Controls

### 7.1 Allocation limits


| Control                      | Parameter placeholder                                       | Owner     |
| ---------------------------- | ----------------------------------------------------------- | --------- |
| Max allocation per exchange  | `<KRAKEN_MAX_ALLOCATION_PCT>`, `<BYBIT_MAX_ALLOCATION_PCT>` | Treasurer |
| Max single asset per venue   | `<MAX_BTC_PER_VENUE>`, `<MAX_ETH_PER_VENUE>`, etc.          | Treasurer |
| Max daily turnover per venue | `<DAILY_TURNOVER_CAP_KRAKEN>`, `<DAILY_TURNOVER_CAP_BYBIT>` | Commander |
| Max order clip               | `<MAX_ORDER_CLIP_PCT>` of venue allocation                  | Operator  |


**Enforcement:** Routing layer refuses `EXCHANGE_ASSIST` when headroom insufficient; logs `ALLOCATION_BREACH` event.

### 7.2 Withdrawal thresholds

Aligned to [DELEGATED_AUTHORITY_ALIGNMENT.md](DELEGATED_AUTHORITY_ALIGNMENT.md) and DA-HVP-001-PROD.


| Threshold                                                   | Action                            | Approvers                                            |
| ----------------------------------------------------------- | --------------------------------- | ---------------------------------------------------- |
| Below R 1,000,000 (`WITHDRAWAL_TIER_1_ZAR`, SL-B1)          | Standard operational withdrawal   | Operator + Treasurer                                 |
| R 1,000,001 – R 10,000,000 (`WITHDRAWAL_TIER_2_ZAR`, SL-B2) | Enhanced evidence pack            | Operator + Treasurer + Commander                     |
| R 10,000,001 – R 25,000,000 (SL-B3)                         | Multisig + conditional compliance | Commander + Treasurer + Compliance if DA holds apply |
| R 25,000,001 – R 50,000,000 (SL-B3-X)                       | Mandatory compliance sign-off     | Commander + Treasurer + Compliance                   |
| Above R 50,000,000 (SL-B4)                                  | CFO co-sign required              | Commander + Treasurer + Compliance + CFO             |



| Control                      | Description                                                    |
| ---------------------------- | -------------------------------------------------------------- |
| Whitelist-only destinations  | Withdrawals only to pre-registered placeholders in section 6.2 |
| Cooldown after roster change | 24 hours after destination change                              |
| Dual reconciliation          | Exchange confirmation + on-chain arrival before mirror credit  |


### 7.3 BTC confirmation requirements


| Context                                    | Minimum confirmations                             | Policy reference              |
| ------------------------------------------ | ------------------------------------------------- | ----------------------------- |
| CEX BTC withdrawal to `<BTC_VAULT_SOURCE>` | 6 confirmations (`BTC_WITHDRAW_CONFIRMATIONS`)    | `confirmation-policy-v1.json` |
| Internal BTC credit to pools               | Same as withdrawal arrival                        | Observer attestation          |
| Bridge BTC lock                            | 6 confirmations (`BTC_BRIDGE_LOCK_CONFIRMATIONS`) | Bridge Phase D policy         |
| KBTC mint after BTC return                 | 6 confirmations (`BTC_MINT_CONFIRMATIONS`)        | KBTC governance               |



| Scenario                           | Behaviour                                |
| ---------------------------------- | ---------------------------------------- |
| Confirmation below threshold       | Asset remains `IN_FLIGHT`; not SPENDABLE |
| Reorg detected within policy depth | HOLD + automatic mirror freeze           |
| Stuck withdrawal > SLA             | Escalate HIGH per APPROVAL_PLAYBOOK �11  |


### 7.4 Venue health controls


| Signal                        | Source          | Action                                   |
| ----------------------------- | --------------- | ---------------------------------------- |
| API unreachable               | Health probe    | Failover to alternate venue or HOLD      |
| Balance mismatch              | Reconciliation  | INVESTIGATE; freeze new routing to venue |
| Abnormal fee spike            | Trade evidence  | Commander notification                   |
| Regulatory / compliance alert | Compliance feed | FREEZE venue allocation                  |


### 7.5 Slippage and market risk


| Control                   | Parameter                                                      |
| ------------------------- | -------------------------------------------------------------- |
| Max slippage vs reference | 75 bps (`MAX_CEX_SLIPPAGE_BPS`)                                |
| Max spread vs oracle      | 40 bps (`MAX_CEX_SPREAD_BPS`)                                  |
| Circuit breaker           | Internal pool + CEX combined move > 5% (`CIRCUIT_BREAKER_PCT`) |


---

## 8. Evidence and Audit


| Event            | Evidence path                                                   |
| ---------------- | --------------------------------------------------------------- |
| Routing decision | `/evidence/exchanges/routing/<UETR>.json`                       |
| Trade lifecycle  | `/evidence/exchanges/trades/<UETR>/`                            |
| Withdrawal       | `/evidence/exchanges/withdrawals/<UETR>.json`                   |
| Venue snapshots  | `/evidence/exchanges/kraken-allocation-snapshots/`, `bybit-...` |
| Envelope changes | `/evidence/signatures/` + updated `exchange-envelope-v1.json`   |


---

## 9. Integration Dependencies


| Dependency          | Module / doc                        |
| ------------------- | ----------------------------------- |
| Treasury allocation | APPROVAL_PLAYBOOK Phase A5, C7      |
| Pool depth          | AUDIT_EVIDENCE_PACK �4              |
| Bridge backfill     | AUDIT_EVIDENCE_PACK �5              |
| Dashboard           | TREASURY_DASHBOARD_SPEC �4          |
| Oracle reference    | KoreOracle staleness policy         |
| Governance          | 2-of-3 multisig on envelope changes |


---

## 10. Document Control


| Version | Date         | Author              | Change                            |
| ------- | ------------ | ------------------- | --------------------------------- |
| 1.0.0   | `<DOC_DATE>` | Treasury Governance | Initial exchange integration plan |


