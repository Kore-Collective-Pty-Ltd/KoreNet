---
title: "KorePaymentMirror — Ecosystem White Paper"
subtitle: "Mint-on-Egress · Burn-on-Spend · Fail-Closed · Yield-Backed"
author: "Kore Collective (Pty) Ltd · KoreNet Engineering"
version: "v1.1"
date: "2026-04-19"
---

# KorePaymentMirror — Ecosystem White Paper

> *Every KoreNet payment that leaves a rail mints a 1:1 on-chain digital twin into
> the recipient's KMA-paired wallet. Every customer redemption or off-ramp burns
> the equivalent token, sweeping yield-bearing collateral back to treasury. The
> banks settle in the background; the customer always has live, usable funds.*

---

## 1. Executive Summary

The **KorePaymentMirror** is a payment-mirror token system that decouples
**bank-side settlement latency** from **recipient usability** without sacrificing
auditability, reconciliation, or solvency.

For every outbound KoreNet payment that the destination rail positively
acknowledges (egress ACK, not credit-side ACK), the system mints a **1:1
KoreStable mirror token** into the recipient's wallet. The customer can hold,
transfer, swap, or off-ramp the token instantly while the bank-side cash
proceeds through its own settlement and posting cycle. As the customer redeems
or burns tokens, the equivalent fiat is released from a tombstone account back
to KoreNet treasury, USDT/USDC proceeds are captured, and the captured value is
allocated to **BENJI** (Franklin Templeton's tokenized US Money Market Fund) via
the **BENJIIP** workflow — yielding T-bill returns that overcollateralize the
remaining outstanding mirror supply.

The system is **fail-closed by design**:

- No mint on payment failure (`EgressOutcome != Dispatched` → no token issued)
- No mint on rail not explicitly enabled (per-rail toggle, opt-in)
- No mint on KMA recipient resolution failure (no fallback wallet derivation)
- No off-chain status drift (revert on the chain → revert in the repository)

**Invariant (per UETR):**

```
mintedAmount(UETR) == outstanding(UETR)
                    + fiatRedeemed(UETR)
                    + proceedsCaptured(UETR)
```

**Collateralization invariant (treasury-wide):**

```
sum(outstanding) <= tombstoneFiat
                  + benjiNAV  (Standard Chartered custody mirror)
                  + infinityCreditHeadroom  (Citi backstop)
```

---

## 2. Topology

```
                      ┌─────────────────────────────────────────┐
                      │           KoreNet Treasury               │
                      │  (sender of every mirrored payment)      │
                      └──────────────┬──────────────────────────┘
                                     │  initiates payment
                                     ▼
       ┌────────────────────────────────────────────────────────────┐
       │  Rail dispatcher (SAMOS / BankservAfrica / RTC / PayShap   │
       │                  / SWIFT MT103/MT202 / RTGS / KoreChain)   │
       └──────────────┬─────────────────────────────────────────────┘
                      │ EgressOutcome.Dispatched
                      ▼                                ┌──────────┐
   ┌──────────────────────────────────────┐  resolves │   KMA    │
   │   KorePaymentMirrorService (v1.1)    │──────────►│ (Kore    │
   │   - per-rail toggle                  │           │  Money   │
   │   - egress-outcome guard             │           │ Access)  │
   │   - LICK signing                     │◄──────────┤ HMAC     │
   └──────────────┬───────────────────────┘ recipient │ signed   │
                  │                                   └──────────┘
                  │ mintForPayment(UETR, recipient, amount, railRef, lickSig)
                  ▼
   ┌──────────────────────────────────────┐
   │ KorePaymentMirror.sol (KoreChain 7777)│
   │ - mints KoreStable to recipient      │
   │ - mints MasterWallet ERC-721 receipt │
   │ - records tranche state per UETR     │
   └──────────────┬───────────────────────┘
                  │
                  ▼
   ┌──────────────────────────────────────┐
   │ IPaymentMirrorEventPublisher         │
   │ Fan-out (Common.Fabric.Messaging /   │
   │ Azure Service Bus):                  │
   │   1. korenet-payment-mirror-events   │──► canonical audit / analytics
   │   2. korenet-realtime-broadcast      │──► SignalR (KoreNetHub)
   │   3. korenet-teams-notifications     │──► Teams.Integration.Module
   │   4. korenet-fleet-events            │──► KORS / Sentinel / Hummingbird
   └──────────────────────────────────────┘
```

**Customer side**

```
        ┌─────────────────────────────────────────────┐
        │   Recipient KMA-paired wallet               │
        │   - mirror tokens (KoreStable, 1:1 USD/EUR) │
        │   - receipt NFT (MasterWallet ERC-721)      │
        │   - unified balance view                    │
        └────────────┬────────────────────────────────┘
                     │
       ┌─────────────┼──────────────────────┐
       ▼             ▼                      ▼
 ┌───────────┐ ┌──────────────┐ ┌─────────────────────────┐
 │ Hold &    │ │ Transfer to  │ │ Burn-via-sell at venue: │
 │ wait for  │ │ another KMA  │ │  CryptoHost private pool│
 │ bank to   │ │ wallet       │ │  → KoreExchange         │
 │ post the  │ │              │ │  → Private Uniswap pool │
 │ credit    │ │              │ │  → OKX (brokered via    │
 │           │ │              │ │     BENJIIP off-chain)  │
 └────┬──────┘ └──────────────┘ └──────────┬──────────────┘
      │                                    │
      │ bank credits arrive                │ proceeds (USDT/USDC)
      │ → tombstone fiat releases          │ swept to treasury
      │ → tokens burn 1:1                  │ → Token absorbed into
      │                                    │   pool, mirror burns
      ▼                                    ▼
 ┌───────────────────────────────────────────────────────┐
 │   IBenjiipProceedsSweeper                              │
 │   Allocates USDT/USDC to BENJI (Franklin Templeton)    │
 │   tokenized US Money Market Fund via BENJIIP off-chain │
 │   workflow.                                            │
 │                                                        │
 │   BENJI position custody-mirrored at                   │
 │   Standard Chartered (collateral mirror) — yields      │
 │   T-bill returns that further overcollateralize the    │
 │   remaining outstanding mirror supply.                 │
 └───────────────────────────────────────────────────────┘
```

**Backstop (gap between tombstone fiat and outstanding tokens)**

```
   IFlashLoanClient ──► CryptoHost DEX bridge USDT (TTL-bounded, 15min default)
                  │     collateralized by Citibank Infinity credit headroom
                  │
   IFlashMintClient ─► zero-collateral peg/AMM maintenance against
                       CryptoHost DEX pool (repay-in-same-tx enforced;
                       cap = 10% of mirror supply per block)
```

---

## 3. Component Roster

### 3.1 On-chain

| Contract | Chain | Role |
|---|---|---|
| `KorePaymentMirror.sol` | KoreChain mainnet 7777 (v2: Polygon mirror) | Tranche state per UETR; mint/settle/redeem/burn-sell/close/pause |
| `KoreStable.sol` | KoreChain 7777 + Ethereum + Polygon + BSC + Tron | ERC-20 stablecoin minted as the mirror token (v2 adds `GoldBackedToken` / KGOLD as alternative asset) |
| `MasterWallet.sol` | KoreChain 7777 | ERC-721 receipt NFT minted per UETR (5B supply, on-chain JSON metadata) |
| `KoreVault.sol` | KoreChain 7777 | Quantum-resistant vault for KMA-paired wallet custody |

### 3.2 Off-chain (.NET / KoreNet)

| Module | Role |
|---|---|
| `KorePaymentMirror.Module` | Orchestrator (mint/settle/redeem/burn-sell/close/pause) + RailSync + Teams commands |
| `KMA.Module` | Unified account view; resolves destination bank account → on-chain recipient (vault-paired wallet OR KMA default wallet). HMAC-signed (Azure Key Vault: `KMA-API-KEY` / `KMA-API-SECRET`) |
| `Common.Fabric` | `IMessageBus` (Azure Service Bus); `IAuditTrail` |
| `Teams.Integration.Module` | Subscribes `korenet-teams-notifications` topic; sends adaptive cards via Bot Framework |
| `KoreNet.Teams` | LICK signature verifier for privileged Teams operations |
| `CryptoHostService.Module` | Burn-sell venue routing (private pool → KoreExchange → private Uniswap; OKX brokered via BENJIIP) |
| `FlashLoan.Module` / `FlashMint.Module` | TTL-bounded bridge USDT, peg/AMM maintenance |
| `Citibank Infinity` | Credit-line backstop for tombstone gaps (config: `CitibankInfinityCreditLine`) |
| `LICK.Module` | Signature authority for every privileged on-chain mutation |

### 3.3 External counterparties

| Counterparty | Role |
|---|---|
| **Franklin Templeton (BENJI)** | Issuer of tokenized US Money Market Fund used as yield-bearing collateral mirror |
| **Standard Chartered** | Custody mirror for the BENJI position (collateral chain of custody) |
| **OKX** | Off-chain liquidity venue, brokered via BENJIIP (no direct API integration in v1.1) |
| **Citibank** | Infinity credit-line backstop for pre-settlement tombstone gaps |
| **SARB (NPS)** | South African settlement-of-record; full bank acceptance via SARB admin user (v1.2) |

### 3.4 South African rail adapters (v1.1)

| Adapter | BIC examples | Rail toggle key |
|---|---|---|
| `SaRailEgressBridge` over `SamosRtgsRailAdapter` | `ABSAZAJJ`, `FIRNZAJJ`, `SBZAZAJJ`, `NEDSZAJJ`, `CABLZAJJ`, `IVESZAJJ`, `SARBZAJP` | `SAMOS_RTGS` |
| `SaRailEgressBridge` over `BankservAfricaEftRailAdapter` | All ZA banks | `BANKSERV_EFT` |
| `SaRailEgressBridge` over `RtcRailAdapter` | All RTC participants | `RTC` |
| `SaRailEgressBridge` over `PayShapRailAdapter` | PayShap participants | `PAYSHAP` |

All toggles default to `false` in v1.1 (opt-in). Operators flip per-rail in
`KorePaymentMirror:RailToggles:{Rail}` after rail-specific UAT.

---

## 4. Lifecycle Events & Fan-Out

Every state transition emits a typed `PaymentMirrorEvent` via
`IPaymentMirrorEventPublisher`. The publisher fans out to **four** topics:

| Topic | Subscriber | Purpose |
|---|---|---|
| `korenet-payment-mirror-events` | KORS analytics + audit warehouse | Canonical event log |
| `korenet-realtime-broadcast` | Portal SignalR (`KoreNetHub`) | Live UI updates |
| `korenet-teams-notifications` | `Teams.Integration.Module` Bot Framework worker | Adaptive cards to Ops / Treasury / Compliance / Bank-Escalations channels |
| `korenet-fleet-events` | KORS / Sentinel / Hummingbird agents | Drift detection, GBCC enforcement, agent-fleet workflows |

### 4.1 Event hierarchy

| Event type | Emitted by | Trigger |
|---|---|---|
| `PaymentMirrorMintedEvent` | `MintForPaymentAsync` | Successful mint after egress ACK |
| `PaymentMirrorMintAbortedEvent` | `MintForPaymentAsync` | `EgressOutcome != Dispatched` OR rail toggle disabled OR KMA resolution failure |
| `PaymentMirrorSettledEvent` | `RecordSettlementAsync` | Bank-side settlement recorded on-chain |
| `PaymentMirrorRedeemedEvent` | `RedeemForFiatAsync` | Customer drew fiat at destination bank (token burn 1:1) |
| `PaymentMirrorProceedsCapturedEvent` | `BurnSellForProceedsAsync` | Burn-via-sell completed; USDT/USDC proceeds captured at venue |
| `PaymentMirrorClosedEvent` | `CloseTrancheAsync` | Tranche fully reconciled (`outstanding == 0`) |
| `PaymentMirrorPausedEvent` | `PauseTrancheAsync` | Sentinel / GBCC flagged the tranche |

Publication is **best-effort**: a topic-publish failure is logged + audited
(`KorePaymentMirror.EventPublishFailed`) but **never** rolls back the
authoritative on-chain state. This is deliberate: the mint/settle/redeem path
is the source of truth; subscribers eventually consistent.

### 4.2 Two-way Teams integration

**Outbound** (KoreNet → Teams): adaptive cards composed by
`Teams.Integration.Module` from `korenet-teams-notifications` events. Card
posts to channels listed in `teams-secrets` Kubernetes secret
(`ops-channel-id`, `treasury-channel-id`, `compliance-channel-id`,
`bank-escalations-channel-id`).

**Inbound** (Teams → KoreNet): `PaymentMirrorTeamsCommandsController` accepts
slash commands at `POST /api/payment-mirror/teams/commands`:

| Command | LICK required | Action |
|---|---|---|
| `/mirror status <uetr>` | No | Returns tranche state JSON |
| `/mirror pause <uetr> <reason>` | **Yes** | Calls `PauseTrancheAsync` (LICK-signed) |
| `/mirror close <uetr>` | **Yes** | Calls `CloseTrancheAsync` (LICK-signed) |

Privileged verbs **fail-closed** if no LICK signature is provided
(`401 Unauthorized`).

---

## 5. Trust & Solvency Model

### 5.1 Why this is solvent

Three independent collateral legs cover every outstanding mirror token:

1. **Tombstone fiat** — KoreNet-treasury-controlled account at the destination
   rail's settlement bank; reserved 1:1 against the customer's mirror balance
   until customer redemption / burn-sell.
2. **BENJI position (Franklin Templeton MMF, custody-mirrored at Standard
   Chartered)** — yield-bearing offset accumulated from burn-sell proceeds.
   BENJI's NAV is daily-published and Standard Chartered is the chain-of-custody
   mirror.
3. **Citibank Infinity credit headroom** — last-resort bridge for pre-settlement
   tombstone gaps. Drawdown is TTL-bounded; auto-unwinds when tombstone settles.

The collateralization invariant is enforced **continuously** by Sentinel /
Hummingbird drift checks; any breach pauses the affected tranches via the
`KorePaymentMirror:RailToggles` flip + `pauseTranche` on-chain.

### 5.2 Why this is auditable

Every lifecycle event is:

- **Anchored on KoreChain** — `KorePaymentMirror.sol` writes per-UETR tranche
  state with on-chain transaction hashes for mint, settle, redeem, proceeds,
  close, pause.
- **Audited via `IAuditTrail`** — Common.Fabric writes audit rows to the
  Postgres `korenet_fabric.audit_log` table (Azure PostgreSQL Flexible Server).
- **Topic-fan-out** — canonical, realtime, Teams, fleet topics.
- **Receipt-NFT'd** — MasterWallet ERC-721 per UETR with on-chain JSON metadata
  containing the off-chain payment reference (UETR, sender, amount, currency,
  rail).

### 5.3 Why this is fail-closed

The v1.1 hardening fixes (PR #4426 + this PR) ensure:

- **No fallback wallet derivation.** If KMA resolution fails, mint reverts —
  tokens cannot land at an uncontrollable address.
- **No off-chain drift on pause.** `pauseTranche` validates status before chain
  call and aborts on revert; off-chain repository never flips Paused if on-chain
  reverted.
- **No mint on egress failure.** `MintForPaymentAsync` short-circuits with
  audit `KorePaymentMirror.MintAborted.EgressFailed` for any
  `EgressOutcome != Dispatched`.
- **No mint on disabled rail.** Per-rail toggle defaults to `false`; opt-in
  required.

---

## 6. Security & Compliance

### 6.1 Authorization surface

| Operation | Authority | Mechanism |
|---|---|---|
| `MintForPaymentAsync` | KoreNet rail dispatcher (egress event) | LICK-signed; rail toggle gated; egress-outcome gated |
| `RecordSettlementAsync` | KorePulse credit listener / Treasury | LICK-signed |
| `RedeemForFiatAsync` | Customer (via Portal) / KORS | LICK-signed |
| `BurnSellForProceedsAsync` | Treasury | LICK-signed; venue-router enforces priority |
| `CloseTrancheAsync` | Treasury / Sentinel | LICK-signed; on-chain only after `outstanding == 0` |
| `PauseTrancheAsync` | Sentinel / GBCC / Bank-Escalations Teams channel | LICK-signed; status-validated |

### 6.2 Secrets

Stored exclusively in **Azure Key Vault** (`koreconfigsa`):

- `KMA-API-KEY` / `KMA-API-SECRET` — HMAC signing for KMA API
- `JWT-API-KEY` — superadmin JWT generation
- `teams-secrets` (Kubernetes) — Microsoft Graph + Teams channel IDs

Per repo convention: never plaintext in `appsettings.json`; never committed.

### 6.3 Database

All persistence on **Azure PostgreSQL Flexible Server** (`korenetprog`), per
the Fabric DB + DB-per-module pattern. SQL Server is not used. SQLite is not
used — fail rather than fall back.

---

## 7. Roadmap (v1.2 – v1.7)

| Version | Scope |
|---|---|
| **v1.2** | SARB NPS rail adapter (auth scheme + base URL TBC); per-rail adapters wired explicitly (Citi, HSBC, FNB, ABSA, BPER, JPM, Wise, VX, Capitec, KIP T0, ABSA Nostro, Central Bank vault, KoreVault egress, KoreNow, KoreBridge, AtomicSwap); Graph + AgentFleet wiring once IGraphClient / IFleetDispatcher land in repo |
| **v1.3** | KorePulse full on-ingestion pipeline; Sentinel / GBCC / KORS enforcement gates; Hummingbird drift scoring across the 5 ledger layers (CoreLedger / KoreLedger / FabricLedger / SovereignVault / OmniLedger) |
| **v1.4** | OmniVision visibility integration (UV); KoreOracle; KoreChain anchoring; KoreESC / E2E / KoreRouter / ULL; KoreSafe; KoreVault Infinity Vortex |
| **v1.5** | KoreDEX; CryptoHost; KoreExchange; KoreBridge; AtomicSwap; KoreMesh / Global Mesh / Infinity Mesh; Satellite Network; Symbolic Passport; KoreHQ; OneKore; KESF; Quantum Handshake |
| **v1.6** | ArgoCD deployment; Helm umbrella chart values; KoreUp / KoreNext / control-plane topology; AgentFleet / Quest agents bidirectional bot wiring; LICK signing on every privileged mutation across the fleet |
| **v1.7** | Final BENJI completed state; global activation under Sentinel / GBCC / KORS ACTIVE; GlobalAutonomyState ACTIVE; KGOLD asset added as alternative mirror token |

---

## 8. Glossary

- **APO** — Available, Pending, Outstanding visibility pipeline
  (`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`)
- **BENJI** — Franklin Templeton's tokenized US Money Market Fund
- **BENJIIP** — BENJI Integration Program; the off-chain workflow that routes
  burn-sell proceeds into BENJI (and brokers OKX liquidity)
- **EgressOutcome** — Enum of `Dispatched | Nacked | TimedOut | Rejected | Cancelled | Unknown`
- **GBCC** — Global Banking Compliance Coordinator (Sentinel sibling)
- **KMA** — Kore Money Access; unified account / wallet visibility layer
- **KORS** — KoreNet Operations Reconciliation Sentinel (agent fleet)
- **LICK** — Ledger Integrity Compliance Key; signature authority for every
  privileged mutation
- **MMF** — Money Market Fund
- **NPS** — National Payment System (SARB)
- **PASA** — Payments Association of South Africa
- **RTGS** — Real-Time Gross Settlement (e.g. SAMOS for ZAR)
- **SAMOS** — South African Multiple Options Settlement (SARB-operated)
- **SARB** — South African Reserve Bank
- **Tombstone account** — KoreNet-treasury-controlled account at the receiving
  bank; 1:1 fiat reserve against outstanding mirror tokens
- **UETR** — Unique End-to-End Transaction Reference (36-char alphanumeric, no
  hyphens, immutable)

---

*— Kore Collective (Pty) Ltd · KoreNet Engineering · v1.1 · 2026-04-19*
