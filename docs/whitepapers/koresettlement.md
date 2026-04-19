# KoreSettlement — SWIFT and ISO 20022 Settlement Engine

**Modules:** `KoreSettlement.Module/`, `KoreSettlement/`, `KoreS2SIBAN.Module/`, `KoreSwiftNet.Module/`, `SwiftGateway.Module/`, `SettlementClearing.Module/`, `PaymentFinality.Module/`, `AtomicSettlement.Module/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KoreSettlement is the settlement engine of KoreNet. It converts
higher-level operations (transfers, treasury moves, bridge legs, card
settlements) into on-rail settlement messages (MT103, PACS.008, CAMT
families, RTGS-native formats) and drives them to finality under
Sentinel's observation. KoreSettlement owns the end-to-end path from
"we know what we want to move" to "the correspondent bank has
acknowledged credit".

## 2. Scope & Positioning

KoreSettlement **is**:

- The settlement message assembler and dispatcher.
- The SWIFTNet and ISO 20022 adapter.
- The "payment finality" authority: the last step that marks a transfer
  as FINAL in Sentinel.
- The home of atomic settlement (simultaneous multi-leg finality) and
  S2S IBAN settlement.

KoreSettlement **is not**:

- The rail connector. Connectors live in `korenet_infrastructure`
  (Python rails) and `CoreBanking.Connectors.Module` (in-cluster
  connectors).
- The correspondence assembler. GBCC owns MT/ISO message assembly;
  KoreSettlement coordinates the flow.
- The vault. KoreVault owns balance movement.

## 3. Architecture

```
 orchestration ─▶ ┌────────────────────────────────┐
                  │     KoreSettlement.Module      │
  PayLockX ────▶ │                                 │
                  │  SettlementService              │
                  │  PaymentFinalityService         │
                  │  AtomicSettlementService        │
                  │  S2SIBANService                 │
                  │  SwiftNetAdapter                │
                  │  ClearingAdapter                │
                  └───────────┬────────────────────┘
                              │
             ┌────────────────┼─────────────────┐
             ▼                ▼                 ▼
         GBCC.Module      KoreVault         rail connectors
        (MT/ISO pack)     (debit/credit)    (RTGS/SEPA/FED/
                                             CBDC bridges)
```

## 4. Key Concepts

**Settlement Job.** A unit of settlement work tied to a UETR: target
rail, target counterparty, payload template, deadline.

**Payment Finality.** The explicit terminal event for a settlement:
observed MT910/CAMT.054 (or equivalent), LICK-signed, anchored.

**Atomic Settlement.** Multi-leg settlement where all legs must reach
finality or none do (quantum-escrow style triple-signed commit with a
bounded timeout; default 15s for CBDC paths).

**S2S IBAN.** Direct server-to-server IBAN settlement path used where
an IBAN-native counterparty is present.

**RTGS / SEPA / FEDWIRE / CHAPS / PIX.** The supported traditional
rails. Each has its own adapter and its own SLA profile.

**CBDC Bridge.** CBDC-denominated settlement (DCUSD, DCEUR, DCCNY,
DCGBP, DCBRL, DCZAR, DCNGN, DCJPY) via the SettlementMatrix.

## 5. Public Interfaces

### 5.1 REST

- `POST /api/settlement/jobs`
- `GET /api/settlement/jobs/{id}`
- `POST /api/settlement/jobs/{id}/finalise`
- `POST /api/settlement/atomic`
- `POST /api/settlement/s2siban`

### 5.2 gRPC

- `CreateJob`, `GetJob`, `FinaliseJob`, `ExecuteAtomic`, `ExecuteS2SIBAN`.

## 6. Security & Compliance

- Every job is LICK-signed at creation and at finalisation.
- Jurisdictional entitlement comes from KoreNation; jobs that fail the
  sovereignty check are rejected before dispatch.
- Sentinel observes every job; force-clear is the only path out of a
  stuck terminal state and requires Hummingbird clearance.

## 7. Data & Persistence

- Jobs in PostgreSQL with strict state history.
- Outbound messages mirrored to Blob with hashes recorded in the
  database and anchored on KoreChain.
- API integration templates and deployment checklists shipped with the
  module (`API_INTEGRATION_TEMPLATES.json`, `DEPLOYMENT_CHECKLIST.json`,
  `COMPLIANCE_CONFIGURATION.json`).

## 8. Operations

- **Deployment.** AKS workload; SWIFTNet adapters require the SWIFT
  alliance gateway to be reachable (often over KoreMesh).
- **Observability.** Per-rail finality latency, MT910 landing rate,
  atomic commit latency, timeout-breach rate.

## 9. Integration Points

- **Upstream.** KoreOrchestrator, PayLockX, KoreBridge, KoreCard,
  KoreTreasury.
- **Downstream.** GBCC.Module, KoreVault.Module, LICK.Module,
  Sentinel.Module, KoreChain, rail connectors, SwiftGateway.Module.

## 10. References

- `KoreSettlement.Module/`
- `KoreSettlement/Module/`
- `KoreS2SIBAN.Module/`
- `KoreSwiftNet.Module/`
- `SwiftGateway.Module/`
- `SettlementClearing.Module/`
- `PaymentFinality.Module/`
- `AtomicSettlement.Module/`
- `RTGSConnector.Module/`
- `KoreISO20022.Module/`
