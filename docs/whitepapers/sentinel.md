# Sentinel — Evidence-Driven Transaction Monitoring

**Modules:** `Sentinel.Module/` with `Sentinel.Core/`, `Sentinel.Escalation.Module/`, `Sentinel.Inbound.Module/`, `Sentinel.Persona.Module/`, `Sentinel.LedgerFinality/`, `Sentinel.ForceClear.*`, `SentinelLiveMonitor.Module/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework:** ASP.NET Core on .NET 10
**Status:** Production

## 1. Abstract

Sentinel is the transaction-monitoring spine of KoreNet. Every transfer
the platform handles lives inside a Sentinel state machine; every
acceptable move between states requires specific, typed evidence; and
every move produces an immutable, forward-chained record that can be
proven back to a correspondent bank from the database alone. Sentinel is
the module that makes the platform's "fail-closed, evidence-or-timeout"
promise literal.

## 2. Scope & Positioning

Sentinel **is**:

- The transaction state machine (13 canonical states).
- The evidence ingestion and validation pipeline.
- The SLA engine (per-rail timeout profiles).
- The escalation engine (when to page humans, freeze, or force-clear).
- The source of RM-proof artefacts (packs a bank auditor can consume).

Sentinel **is not**:

- A settlement executor. It observes what the executor does.
- An anomaly detector. That is `Hummingbird.Module` / `SniffSniff.Module`.
- A compliance engine. It enforces process; it does not decide policy.

## 3. Architecture

```
  rails / webhooks ─▶ KoreNet.API ─▶ ┌──────────────────────────┐
                                     │      Sentinel.Module     │
  modules ──────────────── gRPC ───▶ │                          │
                                     │  IngestObservation        │
                                     │  StateTransitionEngine    │
                                     │  SLAEngine                │
                                     │  EscalationEngine         │
                                     │  ForceClearEngine         │
                                     │  LedgerFinalityEngine     │
                                     └─────────┬────────────────┘
                                               │
                                               ▼
                                          Fabric.Data + KoreChain
```

Supporting modules:

- `Sentinel.Core/` — shared domain types.
- `Sentinel.Inbound.Worker/` — queues external observations.
- `Sentinel.Escalation.*` — human-in-the-loop escalation flows.
- `Sentinel.ForceClear.*` — time-bounded, explicitly-authorised force-clear
  path for stuck transfers.
- `Sentinel.Persona.Module/` — operator persona policies.
- `SentinelLiveMonitor.Module/` — real-time operator dashboard.

## 4. Key Concepts

**Canonical State Set.** The only permitted states are:
`CREATED, SUBMITTED, BANK_ACCEPTED, IN_CLEARING, CREDITED, FINAL,
REJECTED, RETURNED, FAILED, CANCELLED, PENDING_REVIEW, ESCALATED,
FROZEN`. No module may invent or bypass states.

**Evidence Types.** `BANK_ACK`, `PROVIDER_ACK`, `SWIFT_GPI_ACK`,
`MT910`, `MT950`, `CAMT053`, `CAMT054`, `TIMEOUT_BREACH`.

**State Transition Rule.** A pure function
`(from_state, evidence_type) → to_state | REJECT`. No other inputs are
consulted.

**Record Chain.** Each transition writes an immutable
`TransactionStateTransition` with `RecordHash`, `PreviousRecordHash`,
and `StateVersion`. Optimistic concurrency is enforced by `StateVersion`.

**SLA Profile.** Per rail-type table mapping `(from_state, evidence_type)`
to a deadline. Missing evidence at the deadline produces a system-generated
`TIMEOUT_BREACH` evidence record.

**Force-Clear.** A controlled path to move a transfer out of a stuck
`PENDING_REVIEW` / `ESCALATED` state, subject to dual authorisation,
explicit evidence packet, and Hummingbird clearance. Implemented across
`Sentinel.ForceClear.Engine/` and `Sentinel.ForceClear.Service/`.

## 5. Public Interfaces

### 5.1 REST

- `POST /api/sentinel/observations` — ingest evidence.
- `GET /api/sentinel/transactions/{uetr}` — read current state.
- `GET /api/sentinel/transactions/{uetr}/history` — read transition chain.
- `POST /api/sentinel/escalations` — escalate a transfer.
- `POST /api/sentinel/force-clear` — request force-clear.

### 5.2 gRPC

- `IngestObservation`, `GetState`, `GetHistory`, `OpenEscalation`,
  `RequestForceClear`, `FinaliseLedger`.

## 6. Security & Compliance

- Every ingested observation is SHA-256 hashed and deduplicated by
  `(TransactionId + EvidenceType + PayloadHash)`.
- Every transition is LICK-signed and anchored to KoreChain.
- Force-clear requests require two signer certificates from KoreID, a
  Hummingbird anomaly-clear, and an audit reason code.

## 7. Data & Persistence

PostgreSQL via `Fabric.Data`. Transition tables are append-only; there is
no `UPDATE` path. Migrations ship with the module (`Migrations/`).

## 8. Operations

- **Deployment.** AKS workload. Ingest worker (`Sentinel.Inbound.Worker`)
  runs as a separate deployment.
- **Observability.** Per-rail SLA hit rate, evidence-to-transition latency,
  escalation queue depth, force-clear rate.
- **SLOs.** 100% of evidence records persisted (RPO = 0 for evidence).

## 9. Integration Points

- **Upstream.** KoreNet.API (webhooks), PayLockX, KoreSettlement.Module,
  KoreBridge.Module, Rails.Module, RTGSConnector.Module,
  SwiftGateway.Module.
- **Downstream.** KorePulse.Module, KoreChain, KoreAudit.Module,
  Hummingbird.Module, SentinelLiveMonitor.Module.

## 10. References

- `Sentinel.Module/README.md`
- `Sentinel.Module/Services/`
- `Sentinel.Module/Entities/`, `Sentinel.Module/Enums/`
- `Sentinel.Core/`
- `Sentinel.ForceClear.*`
- `SentinelLiveMonitor.Module/`
- `KoreNet.Sentinel.Contracts/`
