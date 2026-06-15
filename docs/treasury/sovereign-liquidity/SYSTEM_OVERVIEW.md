# Sovereign Multi-Chain Liquidity � System Overview

**Document class:** Architecture overview (non-executable)  
**System:** Treasury-controlled multi-chain liquidity  
**Vaults:** VII (BTC), VIII (ETH), IX (USDC/USDT), X (bridge escrow)  
**Assets:** BTC, ETH, USDC, USDT, KBTC (wrapped BTC)  

---

## 1. Purpose

This document maps the sovereign liquidity system from raw chain reserves through internal tokens, treasury structure, liquidity pools, and the trading/bridge layer. It is the architectural companion to the approval playbook, audit pack, exchange plan, and dashboard spec.

---

## 2. Design Principles


| Principle           | Statement                                                                |
| ------------------- | ------------------------------------------------------------------------ |
| Treasury control    | All deployable liquidity originates from Vaults VII�IX under multisig    |
| Fail-closed         | No SPENDABLE state without full governance chain (see APPROVAL_PLAYBOOK) |
| Atomic bridge       | Bridge operations complete fully or roll back per corridor policy        |
| Reserve-backed KBTC | KBTC supply never exceeds attested BTC in Vault VII � policy ratio       |
| Segregated escrow   | Vault X isolates in-flight bridge assets from pool reserves              |
| Observable          | Every layer surfaces VISIBLE ? AVAILABLE ? SPENDABLE states              |
| Auditable           | UETR-indexed evidence across pools, bridges, and exchanges               |


---

## 3. Layer Model (M0 ? M4)

### 3.1 Layer summary

```
???????????????????????????????????????????????????????????????????
? M4 � Trading Layer                                              ?
?  Swaps, bridge quotes, exchange routing, slippage governance    ?
???????????????????????????????????????????????????????????????????
? M3 � Liquidity Pools                                            ?
?  ETH/BTC, ETH/USDC, ETH/USDT, BTC/USDC, BTC/USDT                ?
???????????????????????????????????????????????????????????????????
? M2 � Treasury Structure                                         ?
?  Vault VII, VIII, IX, X � multisig � deployed vs reserved      ?
???????????????????????????????????????????????????????????????????
? M1 � Internal Sovereign Tokens                                  ?
?  KUSD, KSOV (policy tokens � ledger representations)            ?
???????????????????????????????????????????????????????????????????
? M0 � Chain Reserves                                             ?
?  Native BTC � Native ETH � USDC/USDT on-chain � KBTC            ?
???????????????????????????????????????????????????????????????????
```

### 3.2 M0 � BTC + ETH reserves (and on-chain stables)


| Component             | Vault          | Placeholder               | Role                             |
| --------------------- | -------------- | ------------------------- | -------------------------------- |
| Native BTC            | Vault VII      | `<BTC_VAULT_SOURCE>`      | Sovereign BTC reserve            |
| Native ETH            | Vault VIII     | `<ETH_VAULT_SOURCE>`      | Sovereign ETH reserve            |
| USDC / USDT           | Vault IX       | `<STABLE_VAULT_SOURCE>`   | Stablecoin reserves              |
| KBTC                  | On-chain (ETH) | `<KBTC_TOKEN_ADDRESS>`    | Wrapped BTC; backed by Vault VII |
| Bridge escrow custody | Vault X        | `<BRIDGE_ESCROW_ADDRESS>` | In-flight bridge assets          |


**M0 outputs:** Attested balances feeding M2; KBTC as tradeable M0 asset on Ethereum.

### 3.3 M1 � Internal sovereign tokens (KUSD / KSOV)


| Token    | Role                                                         | Backing                             |
| -------- | ------------------------------------------------------------ | ----------------------------------- |
| **KUSD** | Internal USD-denominated ledger unit for treasury accounting | Stable reserves (Vault IX) + policy |
| **KSOV** | Sovereign unit for cross-module position keeping             | Aggregate treasury envelope         |


M1 tokens are **not** retail stablecoins in this design pack; they are internal accounting and policy instruments that map to M0/M2 positions for KoreTreasury-style position books.


| Property       | Rule                                                                            |
| -------------- | ------------------------------------------------------------------------------- |
| Mint authority | Treasurer + multisig                                                            |
| Visibility     | VISIBLE when ledger published; SPENDABLE only when parent vault layer SPENDABLE |
| Traceability   | Every KUSD/KSOV movement references vault UETR                                  |


### 3.4 M2 � Treasury structure


| Vault      | Asset scope          | Deployment targets                       |
| ---------- | -------------------- | ---------------------------------------- |
| Vault VII  | BTC                  | BTC pools, BTC bridge legs, KBTC backing |
| Vault VIII | ETH                  | ETH pools, ETH bridge legs               |
| Vault IX   | USDC, USDT           | Stable-side pools, stable bridge legs    |
| Vault X    | Escrow (multi-asset) | All bridge lock/release paths            |


**M2 controls:**

- 2-of-3 multisig on material movements
- `reserved` vs `deployed` vs `in-flight` buckets
- Daily `deployed-vs-reserved` reconciliation
- Commander policy on concentration and corridors

**Treasury terminus:** `<TREASURY_SAFE_ADDRESS>` � sovereign custody anchor for LP ownership and governance.

### 3.5 M3 � Liquidity pools


| Pool ID         | Pair     | Primary vault sources  |
| --------------- | -------- | ---------------------- |
| `POOL-ETH-BTC`  | ETH/BTC  | Vault VIII + Vault VII |
| `POOL-ETH-USDC` | ETH/USDC | Vault VIII + Vault IX  |
| `POOL-ETH-USDT` | ETH/USDT | Vault VIII + Vault IX  |
| `POOL-BTC-USDC` | BTC/USDC | Vault VII + Vault IX   |
| `POOL-BTC-USDT` | BTC/USDT | Vault VII + Vault IX   |


**Registry anchor:** `<POOL_REGISTRY_ADDRESS>`

Pools are constant-product or policy-selected AMM design (implementation outside this pack); governance owns LP positions.

### 3.6 M4 � Trading layer


| Function             | Description                                                   |
| -------------------- | ------------------------------------------------------------- |
| Internal swap        | Trade against M3 pools within slippage bands                  |
| Bridge orchestration | Quote ? lock ? swap ? settle ? release via Vault X            |
| Exchange assist      | Kraken / Bybit backfill when internal depth insufficient      |
| KBTC mint/burn       | Wrapped BTC operations tied to Vault VII                      |
| Risk gates           | Oracle staleness, depth floors, corridor budgets, kill-switch |


M4 is the only layer that accepts **external operational traffic** when system state = SPENDABLE.

---

## 4. Component Map


| Component           | Layer       | Interacts with                   |
| ------------------- | ----------- | -------------------------------- |
| Vault VII           | M0/M2       | Pools, bridge, KBTC backing      |
| Vault VIII          | M0/M2       | Pools, bridge                    |
| Vault IX            | M0/M2       | Pools, bridge                    |
| Vault X             | M2          | Bridge escrow only               |
| KBTC                | M0          | Vault VII, ETH pools, bridge     |
| KUSD / KSOV         | M1          | Treasury ledger, dashboard       |
| Pool registry       | M3          | All pools, M4 swap router        |
| Bridge coordinator  | M4          | Vault X, observers, pools        |
| Exchange mirror     | M4          | Kraken, Bybit, M2 reconciliation |
| Multisig governance | M2/M4       | All spend paths                  |
| Dashboard           | Cross-layer | VISIBLE / AVAILABLE / SPENDABLE  |


---

## 5. Asset Flow Diagram (Textual)

### 5.1 Treasury seeding ? pools

```
[BTC cold / custody] ??? Vault VII (<BTC_VAULT_SOURCE>)
[ETH custody]          ??? Vault VIII (<ETH_VAULT_SOURCE>)
[Stable inventory]     ??? Vault IX (<STABLE_VAULT_SOURCE>)
         ?
         ?  Phase C liquidity authorisation (multisig)
         ?
    ??????????????     ??????????????     ??????????????
    ? POOL-ETH-  ?     ? POOL-ETH-  ?     ? POOL-BTC-  ?
    ? BTC        ?     ? USDC/USDT  ?     ? USDC/USDT  ?
    ??????????????     ??????????????     ??????????????
         ?                   ?                   ?
         ?????????????????????????????????????????
                             ?
                    Treasury-owned LP
                    (<TREASURY_SAFE_ADDRESS>)
```

### 5.2 KBTC mint and redemption

```
Vault VII BTC reserve
        ?
        ?  Reserve attestation PASS
        ?  Treasurer + multisig mint auth
        ?
   KBTC mint (<KBTC_TOKEN_ADDRESS>)
        ?
        ???? Pool inventory (e.g. POOL-ETH-BTC KBTC leg if policy allows)
        ???? Bridge operations
        ?
   Burn path ??? KBTC burned
        ?
        ?
   BTC released to authorised recipient
   (Vault VII or whitelisted exit)
```

### 5.3 Bridge flow (BTC ? ETH ? stables)

```
User / treasury bridge request (M4)
        ?
        ?
   Quote (corridor budget check)
        ?
        ?
   Lock on source chain ??? Vault X escrow (<BRIDGE_ESCROW_ADDRESS>)
        ?
        ???? Internal swap in M3 pool (if policy routes via pool)
        ?
        ?
   Settle (both legs ready � HTLC / atomic policy)
        ?
        ?
   Release on destination chain
        ?
        ???? Destination vault (VII / VIII / IX)
        ???? Destination pool reserve update
```

### 5.4 Exchange backfill flow

```
Large swap depletes pool depth (M3)
        ?
        ?
M4 routing: EXCHANGE_ASSIST
        ?
        ???? Kraken (primary) or Bybit (failover)
        ?
        ?
Trade execution (conceptual � evidence only)
        ?
        ?
Withdraw to vault sources (<BTC_VAULT_SOURCE>, etc.)
        ?
        ?
Re-inject to M3 pool or M2 reserve
```

### 5.5 End-to-end sovereign liquidity cycle

```
M0 reserves ??? M2 vault buckets ??? M3 pools ??? M4 swaps/bridges
      ?              ?                ?              ?
      ?              ?                ?              ?
      ????????????????????????????????????????????????
              Returns, burns, bridge releases,
              exchange withdrawals, reconciliation
```

---

## 6. Pool Interaction Model

### 6.1 Actors


| Actor                     | Interaction                                        |
| ------------------------- | -------------------------------------------------- |
| Treasury (LP owner)       | Seeds pools; receives fees; authorizes rebalancing |
| Internal swap router (M4) | Executes swaps against pool curves                 |
| Bridge coordinator (M4)   | May route through pools for asset conversion       |
| Exchange assist (M4)      | Refills pool reserves from CEX                     |
| Observers                 | Confirm on-chain reserve changes                   |
| Dashboard                 | Displays depth, state, exposure                    |


### 6.2 Swap interaction sequence


| Step | Action                                             | State required         |
| ---- | -------------------------------------------------- | ---------------------- |
| 1    | Validate system SPENDABLE                          | SPENDABLE              |
| 2    | Load pool reserves from M3                         | AVAILABLE or SPENDABLE |
| 3    | Simulate slippage vs policy band                   | �                      |
| 4    | If slippage OK ? execute against pool              | SPENDABLE              |
| 5    | If slippage fail ? route EXCHANGE_ASSIST or reject | SPENDABLE              |
| 6    | Update vault deployed-vs-reserved                  | Post-trade             |
| 7    | Emit evidence + dashboard metrics                  | Always                 |


### 6.3 Pool ? vault accounting


| Event                    | Vault VII     | Vault VIII    | Vault IX                      |
| ------------------------ | ------------- | ------------- | ----------------------------- |
| Seed POOL-ETH-BTC        | ?BTC deployed | ?ETH deployed | �                             |
| Swap ETH?BTC in pool     | +BTC deployed | ?ETH deployed | �                             |
| Seed POOL-ETH-USDC       | �             | ?ETH deployed | ?USDC deployed                |
| Bridge draws stable pool | �             | �             | ?stable deployed / +in-flight |


### 6.4 Pool risk parameters (governance-owned)


| Parameter          | Purpose                       |
| ------------------ | ----------------------------- |
| `minDepth`         | Trigger exchange backfill     |
| `maxTradeSize`     | Per-swap cap                  |
| `maxSlippageBps`   | Reject or escalate            |
| `concentrationCap` | Max % of vault in single pool |


---

## 7. Bridge Interaction Model

### 7.1 Bridge components


| Component                | Role                                                   |
| ------------------------ | ------------------------------------------------------ |
| Corridor register        | Authorised paths, rate bands, risk budgets             |
| Vault X escrow           | Custody during in-flight                               |
| Bridge coordinator       | Orchestrates lifecycle stages                          |
| Chain observers          | BTC, ETH confirmation tracking                         |
| Pool router              | Optional conversion leg                                |
| Preimage / quorum policy | Release authorization (governance; no secrets in docs) |


### 7.2 Bridge path topology

```
                    ???????????????????
                    ?   Vault X       ?
                    ?   Escrow        ?
                    ? <BRIDGE_ESCROW> ?
                    ???????????????????
                             ?
        ???????????????????????????????????????????
        ?                    ?                    ?
        ?                    ?                    ?
   Vault VII            Vault VIII           Vault IX
   (BTC)                (ETH)                (USDC/USDT)
        ?                    ?                    ?
        ???????????????????????????????????????????
                             ?
                    M3 pools (optional convert)
```

### 7.3 Bridge operation states


| State      | Description                       | SPENDABLE required  |
| ---------- | --------------------------------- | ------------------- |
| `QUOTED`   | Rate and corridor budget reserved | Yes                 |
| `LOCKED`   | Source asset in escrow            | Yes                 |
| `SWAPPING` | Internal conversion if applicable | Yes                 |
| `SETTLING` | Both legs approaching finality    | Yes                 |
| `RELEASED` | Destination credited              | Yes (at quote time) |
| `FAILED`   | Rollback or manual resolution     | �                   |
| `HOLD`     | Risk gate or kill-switch          | �                   |


### 7.4 Bridge ? pool interactions


| Scenario                | Pool involvement                                      |
| ----------------------- | ----------------------------------------------------- |
| ETH?USDC bridge         | May draw `POOL-ETH-USDC` or direct vault transfer     |
| BTC?ETH bridge          | May involve `POOL-ETH-BTC` after BTC?KBTC policy step |
| Stable bridge           | Stable pools or direct Vault IX movement              |
| Insufficient pool depth | EXCHANGE_ASSIST before bridge release                 |


### 7.5 Failure modes


| Failure                        | Response                              |
| ------------------------------ | ------------------------------------- |
| Lock without release (timeout) | Escrow rollback per timelock policy   |
| Destination reorg              | HOLD releases; observer re-validation |
| Corridor budget exhausted      | Reject new quotes; Commander review   |
| Escrow undercollateralized     | BLOCK new locks; Treasurer alert      |
| Kill-switch armed              | All bridge states ? HOLD              |


---

## 8. Governance and Multisig Overlay

```
????????????????????????????????????????????
?  Commander � Operator � Treasurer        ?
?  2-of-3 multisig on spend paths            ?
????????????????????????????????????????????
                   ?
     ?????????????????????????????
     ?             ?             ?
  Vault moves   Contract auth   Go-live arm
  Pool seed     Bridge params   Exchange envelope
```

---

## 9. Cross-Document Index


| Topic                         | Document                     |
| ----------------------------- | ---------------------------- |
| Approval phases and SPENDABLE | APPROVAL_PLAYBOOK.md         |
| Evidence artifacts            | AUDIT_EVIDENCE_PACK.md       |
| Kraken / Bybit                | EXCHANGE_INTEGRATION_PLAN.md |
| Dashboard metrics             | TREASURY_DASHBOARD_SPEC.md   |


---

## 10. Document Control


| Version | Date         | Author              | Change                  |
| ------- | ------------ | ------------------- | ----------------------- |
| 1.0.0   | `<DOC_DATE>` | Treasury Governance | Initial system overview |


