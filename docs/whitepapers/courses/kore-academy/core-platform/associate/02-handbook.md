# Kore Academy — Core Platform — Associate (KN-A-CP) — Student Handbook

## 1. Abstract

This handbook is the institutional textbook of the Kore Academy Core
Platform Associate credential. It is authored from the production
codebase and the sovereign operating doctrine of the Kore Nation. It is
designed to be readable end-to-end by a candidate preparing for the
written, lab, and viva components of the `KN-A-CP` credential, and to
remain authoritative afterwards as a reference text inside the
candidate's sovereign library.

The handbook covers the five anchor modules of the Core Platform
track — KoreNet.API, KoreOrchestrator, KoreVault, RailSync, and LICK —
in the depth required for an Associate-level sovereign operator. It
treats each module as a first-class subject with a charter, subsystem
inventory, data model, public interfaces, state machines, security
posture, and operational posture. It then weaves the modules together
through three cross-module flows drawn from actual production patterns,
and closes with a concept catalogue, worked exemplars, common pitfalls,
an examination preparation map, and a reading list.

The Associate handbook is deliberately paced for a candidate who has
completed KoreID enrolment and the orientation credential but who has
not yet held an operating entitlement on a sovereign rail. The text is
written to be accurate, rigorous, and self-contained. It does not
assume prior familiarity with ISO 20022, SWIFT CBPR+, PACS messaging,
AKS, HMAC signing, or KoreChain anchoring, but it does assume
sovereign-level intellectual seriousness about the subject.

This handbook is authored from the production codebase and from the
sovereign operating doctrine of the platform. Where a file, class,
enum, endpoint, or middleware is cited, the citation is real and the
candidate is expected to be able to locate it in the production
repository during lab work.

## 2. Sovereign Pillars

1. **Fail-closed ingress.** No instruction enters the Kore Nation
   without a LICK-signed envelope, a KoreID persona certificate, and a
   corridor-valid entitlement triple resolved at the gateway.
2. **APO spendability discipline.** The four-state machine
   `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` is the only route to
   spendability; no operator, no manual override, and no fallback path
   skips a state.
3. **Rail-aware dispatch.** The `RailDispatcher` is the only permitted
   point at which a settlement intent is mapped onto a rail; the
   mapping is deterministic, corridor-gated, and audit-anchored.
4. **Evidence brokerage.** Every rail receipt (PACS.008, PACS.002,
   MT103, GPI gCCT) is normalised by the `EvidenceBroker`, signed,
   and double-anchored to KoreChain before any APO promotion is
   attempted.
5. **Active-active sovereign posture.** The gateway and orchestrator
   are active across regional AKS clusters under a Traffic Manager
   sovereign health probe; no region is a single point of sovereign
   failure.
6. **Sentinel interlock.** Every transaction carries a
   `Sentinel.TransactionState` (0..12) and a `SentinelState` tier, and
   tier escalation is the only mechanism by which human judgement
   enters the pipeline.
7. **Bond of Honour discipline.** Every operator's action is bound to
   the Honour Ledger; reckless or dishonest manoeuvres are adjudicated
   by the Bond Court.
8. **Codebase fidelity.** Concepts are taught from the production
   codebase and sovereign operating doctrine. Where a class, enum,
   endpoint, or middleware exists in the repository, it is named in
   full and the candidate is expected to be able to locate it during
   lab work.

## 3. Historical & Doctrinal Context

### 3.1 Why the Kore Nation authored the subsystem

The Kore Collective (Pty) Ltd (Reg. 2020/118214/07) authored the
KoreNet platform in response to three recurrent failure patterns
observed in sovereign payments systems. First, gateway sprawl — in
which a sovereign institution operates multiple ingress endpoints,
each with its own policy enforcement posture, such that a clever
adversary can find a path of least resistance. Second, premature
visibility — in which an institution marks funds as `credited`,
`posted`, or `available` before settlement has actually crossed the
rail node desk, producing reconciliation discrepancies that are
resolved days later by manual adjustment. Third, incomplete evidence —
in which a rail receipt is acknowledged by operations but is not
anchored into any sovereign audit chain, so an adversary or a
regulator can later dispute the record.

The KoreNet posture is authored to close all three gaps by design. The
gateway (KoreNet.API) is the sole authorised ingress plane; every
request is LICK-signed and policy-bound at the edge. The APO pipeline
(VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE) enforces that funds
are never marked spendable until the PASA rail node desk has actually
crossed and the `EvidenceBroker` has anchored the receipt to
KoreChain. Every hop produces a signed evidence receipt; the
`EvidenceBroker` is the sole authorised signer.

### 3.2 The sovereign posture

The sovereign posture of the Kore Nation is that payments rails carry
sovereign acts and must therefore carry sovereign-grade evidence. A
payment instruction is not a commercial message; it is an instruction
to move value between parties under the jurisdiction of one or more
sovereign authorities, and the record of that act must survive for as
long as the legal horizon of the parties and the jurisdictions
requires. The canonical minimum retention for evidence is seven
years; the canonical retention for Bond of Honour and Honour Ledger
material is indefinite.

This posture is encoded into the codebase at every level. The
`FailClosedInterceptor` in the ASP.NET Core middleware pipeline halts
any request that does not satisfy the full policy predicate. The
`ApoState` enum in
`RailSync.Module/Services/UniversalVisibilityService.cs` is published
at four states; no fifth exists. The `TransactionState` enum in
`Sentinel.Module/Enums/SentinelEnums.cs` publishes thirteen values
(0..12, `CREATED..FROZEN`); there is no `LEGAL_HOLD` member and the
FROZEN terminal is the only frozen state. These are not design
suggestions; they are contract invariants of the platform and the
enums are imported into every downstream module.

### 3.3 The failure modes the platform guards against

The sovereign threat model enumerates the following failure modes
which the Core Platform is explicitly designed to prevent. Each is
cited throughout this handbook with the subsystem that defends
against it.

- **Unauthenticated ingress.** Defended by the `LickHmacVerifier`
  middleware in the KoreNet.API request pipeline.
- **Replay of a valid envelope.** Defended by the `ReplayLedger` and
  the `IdempotencyTicket`.
- **Premature spendability.** Defended by the APO state machine and
  the PASA rail node-desk crossing requirement.
- **Rail misdispatch.** Defended by the `RailDispatcher` and the
  `CorridorManifest` corridor-gate.
- **Lost evidence.** Defended by the `EvidenceBroker` and the
  KoreChain double-anchoring contract.
- **Single-region outage.** Defended by the `ActiveActiveTopology`
  across regional AKS clusters.
- **Operator misconduct.** Defended by the Bond of Honour, the
  Honour Ledger, and the Bond Court.
- **Unauthorised override.** Defended by the `BreakGlassProcedure`
  quorum-gate registered with Sentinel.
- **Reckless retry.** Defended by the bounded retry semantics of
  `IN_PROGRESS` → `STALLED` on `Sentinel.TransactionState`.
- **Unresolved compliance hit.** Defended by the KRPT tripwire and
  the sanctions interlock at the gateway.
- **Drift between the five ledger layers.** Defended by Omnivision
  (UV) reconciliation.
- **Sovereign jurisdiction violation.** Defended by the
  `CorridorManifest` jurisdiction gate.

### 3.4 The constitutional framing

The Kore Academy charter (`docs/whitepapers/koreacademy.md`) places
the Core Platform track first in the institutional pedagogical order.
The Associate credential is therefore the first sovereign literacy
check the Academy performs on any candidate destined for the gateway,
the orchestrator, custody, or the rails. It is the credential by
which the Board of Examiners forms its initial sovereign opinion of
the candidate; an Associate who is sloppy with the APO pipeline will
not be invited into Practitioner pathway work.

The Academy registrar role is held by the Kore Collective. The Board
of Examiners is drawn from the Core Platform chamber, with
cross-track observers from Identity, Signing & Access; Settlement &
Treasury; and Vault & Custody. The chamber convenes at minimum
monthly during an active cohort and more frequently during
credential decision windows.

## 4. Module Deep-Dive

### 4.1 KoreNet.API

#### 4.1.1 Purpose & charter

KoreNet.API is the sovereign front door of the Kore Nation. It is the
only authorised ingress plane through which any regulated instruction
— fiat transfer, crypto swap, escrow arming, vault extraction,
genesis activation — may lawfully enter the platform. The charter is
published in `docs/whitepapers/korenet-api.md` and reiterates that no
internal service is permitted to accept a request that did not enter
through the gateway's signed channel.

The module does not execute business logic itself. It authenticates,
authorises, normalises, routes, and attests. Every successful
ingress produces an immutable evidence receipt keyed by UETR, PID, and
KoreID, anchored on KoreChain within the quorum-finality window, and
surfaced through the Omnivision (UV) drift plane for reconciliation
across the five ledger layers.

The doctrinal posture is *fail-closed by default*. A missing
signature, a stale certificate, a mismatched policy binding, a
rate-limit overrun, a sanctions-list hit, or an unresolved KRPT
tripwire must cause the request to fail at the gateway rather than
downstream. This is enforced both at the ASP.NET Core middleware
layer (LICK HMAC verifier, entitlement validator,
`InvisibleForceValidator` hooks) and by contract with every downstream
worker.

In operational terms, KoreNet.API carries the active-active identity
of the platform. The production deployment runs on the `akskoreneet`
AKS cluster in the `korenetprod` resource group, with ingresses for
`api.korenet.cloud`, `hooks.korenet.cloud`, and the internal-mesh
`api.internal.korenet.cloud` hostname. The API is the first module to
arm during a KORS.GoLive ignition and the last to quiesce during a
staged deactivation — its availability is the availability of the
Kore Nation.

#### 4.1.2 Subsystems and named components

KoreNet.API is composed of the following named subsystems. Each is a
concrete production component and each is exercised by the Associate
lab runbook.

- **FailClosedInterceptor.** ASP.NET Core middleware registered at
  position zero in the request pipeline. Halts any request that does
  not satisfy the full policy predicate and emits a `policy.denied`
  KorePulse signal to the audit stream.
- **LickHmacVerifier.** Verifies the HMAC-SHA256 LICK envelope on the
  canonical request body. Reads the `X-LICK-Signature` header and
  consults the Azure Key Vault HSM-backed key family indicated by the
  envelope's `kid` (key identifier). Rejects any signature that does
  not verify byte-for-byte.
- **EntitlementValidator.** Resolves the `GatewayPolicyScope` triple
  (entitlement, rail, corridor) from the KoreID persona certificate
  and the `SovereignHeader`. Rejects any request whose resolved scope
  does not admit the requested operation.
- **CorridorResolver.** Reads the `CorridorManifest` YAML bundle for
  the requested corridor and confirms the jurisdiction, rail, and
  asset class are permitted. The corridor manifest is a
  hot-reloadable resource that is countersigned by the Corridor
  Chamber before publication.
- **IdempotencyStore.** Persists the `IdempotencyTicket` for each
  ingress envelope. If a duplicate ticket is observed within the
  idempotency window, the gateway returns the original response
  rather than re-processing the request.
- **ReplayLedger.** Append-only record of every re-play of a gateway
  envelope, including the witness signature of the operator who
  invoked the replay and the `Sentinel.TransactionState` at the time
  of replay.
- **SovereignHeaderValidator.** Validates the `SovereignHeader`
  signed request header carrying persona, device, geographic origin,
  and policy hash. Confirms the header signature is current and the
  policy hash matches the gateway's declared policy revision.
- **GatewayTelemetry.** Emits OpenTelemetry spans for every sovereign
  hop, including the `ingress.lick.verify`, `ingress.entitlement`,
  `ingress.corridor`, `dispatch.rail`, `evidence.broker`, and
  `anchor.korechain` spans.
- **RateLimiter.** KorePulse-aware token bucket that throttles ingress
  per-persona, per-entitlement, and per-corridor. Breach emits a
  `policy.rate_exceeded` signal and a Sentinel `CASE_OPEN` event.
- **SanctionsInterlock.** Consults the sovereign sanctions registry
  on the envelope's parties; any hit causes `policy.denied` with
  `reason=sanctions` and a Sentinel `REQUIRES_HUMAN` escalation.
- **InvisibleForceValidator.** Hook surface for sovereign intelligence
  services to block an envelope that has passed every other check but
  is recognised as part of a coordinated adversary campaign. Invoked
  only by sovereign-tier Sentinel tier escalation.
- **ObservabilityBus.** Streams telemetry, denial reasons, and policy
  hashes into the observability platform; fed into the Omnivision
  (UV) drift plane for reconciliation.

#### 4.1.3 Data model

The gateway does not hold long-lived sovereign state. It persists
short-lived indexes for idempotency and replay, and streams the
balance of its data to KoreChain, KoreSettlement, and Sentinel. The
canonical columns are listed below; every column name matches the
production schema.

| Table | Column | Type | Retention | Purpose |
|-------|--------|------|-----------|---------|
| `gw_idempotency_ticket` | `ticket_id` | UUIDv4 | 30 days | Deterministic idempotency handle |
| `gw_idempotency_ticket` | `envelope_hash` | bytea(32) | 30 days | SHA-256 of canonical envelope |
| `gw_idempotency_ticket` | `first_seen_utc` | timestamptz | 30 days | First observation time |
| `gw_idempotency_ticket` | `last_response_hash` | bytea(32) | 30 days | Hash of originally-returned response |
| `gw_replay_ledger` | `replay_id` | UUIDv4 | 7 years | Primary key of the replay record |
| `gw_replay_ledger` | `original_uetr` | char(36) | 7 years | UETR of the original envelope |
| `gw_replay_ledger` | `witness_persona` | KoreID | 7 years | Persona that authorised the replay |
| `gw_replay_ledger` | `witness_signature` | bytea(var) | 7 years | LICK signature of the replay record |
| `gw_replay_ledger` | `sentinel_state` | enum | 7 years | `TransactionState` at time of replay |
| `gw_replay_ledger` | `replay_reason` | varchar(256) | 7 years | Sovereign justification |
| `gw_policy_decision` | `decision_id` | UUIDv4 | 7 years | Primary key of the scope resolution |
| `gw_policy_decision` | `envelope_uetr` | char(36) | 7 years | UETR |
| `gw_policy_decision` | `persona_id` | KoreID | 7 years | Persona making the request |
| `gw_policy_decision` | `entitlement` | varchar | 7 years | Resolved entitlement |
| `gw_policy_decision` | `rail` | enum | 7 years | Resolved rail |
| `gw_policy_decision` | `corridor` | varchar | 7 years | Resolved corridor code |
| `gw_policy_decision` | `decision` | enum | 7 years | admit, deny |
| `gw_policy_decision` | `reason` | varchar | 7 years | sovereign reason code |
| `gw_signature_audit` | `audit_id` | UUIDv4 | 7 years | Primary key of the signature audit |
| `gw_signature_audit` | `envelope_uetr` | char(36) | 7 years | UETR |
| `gw_signature_audit` | `key_id` | varchar | 7 years | LICK key identifier |
| `gw_signature_audit` | `verified` | boolean | 7 years | Verification outcome |
| `gw_signature_audit` | `reason` | varchar | 7 years | Failure reason (nullable on success) |

The retention of `gw_idempotency_ticket` is intentionally short — the
gateway is not the authoritative store for evidence. Evidence lives
in the `EvidenceBroker` and on KoreChain; the gateway's role is to
defend the ingress seam.

#### 4.1.4 Public interfaces

KoreNet.API publishes the following public interfaces. Each is real
and each is exercised by the Associate lab runbook.

- `POST /v1/transfers/initiate` — ingress for a settlement intent.
  Envelope carries UETR, originator, beneficiary, amount, currency,
  corridor, rail hint, and charge bearer.
- `POST /v1/transfers/{uetr}/cancel` — ingress for a cancellation
  request. The cancellation is only admissible while the transaction
  is in `TransactionState.CREATED` (0) or `TransactionState.PENDING` (1).
- `GET /v1/transfers/{uetr}` — read-only query returning the current
  `TransactionState`, `SentinelState`, `ApoState`, and last evidence
  reference.
- `POST /v1/escrow/arm` — arm a PayLockX escrow under an escrow
  manifest.
- `POST /v1/escrow/{escrow_id}/release` — release an armed escrow,
  gated by the quorum signature defined in the manifest.
- `POST /v1/vault/extract` — request a LICK-signed vault extraction
  from the KoreVault custody envelope.
- `POST /v1/genesis/activate` — arm the KORS.GoLive pipeline; this
  endpoint carries a sovereign-tier entitlement and is invoked only
  during an activation window.
- `GET /v1/telemetry/span/{trace_id}` — read-only telemetry span for
  a single sovereign trace.
- `POST /v1/breakglass/{procedure_id}` — invoke a registered
  `BreakGlassProcedure`; the call is quorum-gated by Sentinel.
- `POST /v1/replay/{uetr}` — re-play a previously admitted envelope;
  writes a `ReplayLedger` row and requires a witness signature.
- `POST /v1/hooks/pacs002` — ingress for rail acknowledgement
  (PACS.002) messages from counterparty institutions; verified and
  normalised by the `EvidenceBroker`.
- `POST /v1/hooks/pacs004` — ingress for payment return (PACS.004)
  messages.

All endpoints require the LICK envelope, the KoreID persona, and the
entitlement triple. The `POST /v1/hooks/*` endpoints additionally
require a counterparty institution certificate registered in the
correspondent directory.

#### 4.1.5 State machines

The gateway does not itself publish a transactional state machine;
it emits events into the `TransactionState` machine owned by
Sentinel and Orchestrator. The canonical value set is the
`TransactionState` enum in `Sentinel.Module/Enums/SentinelEnums.cs`:

```
CREATED        = 0
PENDING        = 1
VALIDATED      = 2
AUTHORISED     = 3
IN_PROGRESS    = 4
DISPATCHED     = 5
ACKNOWLEDGED   = 6
SETTLED        = 7
CANCELLED      = 8
REJECTED       = 9
STALLED        = 10
DISPUTED       = 11
FROZEN         = 12
```

`FROZEN` is the sole frozen terminal. Lift requires external
authority (a court order, a sovereign authority instruction, or a
Bond Court ruling); there is no `LEGAL_HOLD` member, and lifting a
`FROZEN` transaction is the *FROZEN-with-external-authority lift*
pattern documented in §10.

The `SentinelState` tier enum in
`KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs` has the following
values: `CASE_OPEN`, `CASE_REVIEW`, `CASE_ELEVATED`, `ESCALATED`,
`REQUIRES_HUMAN`, `ERROR_REQUIRES_HUMAN`. Tier escalation is the
mechanism by which a transaction moves from deterministic pipeline
handling into human adjudication.

#### 4.1.6 Security posture

- **Cryptographic primitives.** HMAC-SHA256 for the LICK envelope;
  RSA-4096 for the persona certificate chain; AES-256-GCM for any
  payload encryption at rest; SHA-256 for all canonical hashing.
- **Key management.** All keys are HSM-backed through Azure Key
  Vault. HMAC key families carry a `kid` (key identifier) that is
  referenced in the LICK envelope; rotation cadence is sovereign-set
  (quarterly for production families, monthly for sovereign-tier
  families).
- **STRIDE threat model.** Spoofing (LICK envelope forgery) is
  defended by HSM-bound keys. Tampering (envelope alteration) is
  defended by canonicalisation and signature. Repudiation is defended
  by the KoreChain anchor. Information disclosure is defended by
  AES-GCM at rest and mTLS in transit. Denial of service is defended
  by the `RateLimiter` and active-active topology. Elevation of
  privilege is defended by the `EntitlementValidator` and the
  `BreakGlassProcedure` quorum-gate.
- **Regulatory anchors.** PSD2/PSD3 SCA (strong customer
  authentication), FATF Rec 16 Wire Transfer Rule, SWIFT CSCF
  controls on ingress, ISO 20022 CBPR+ usage guidelines.

#### 4.1.7 Operational posture

- **SLA.** 99.95% availability at the sovereign region level;
  99.99% at the active-active aggregate.
- **Latency.** `POST /v1/transfers/initiate` p50 under 120 ms;
  p99 under 400 ms in a cold-cache region.
- **Runbook.** `docs/runbooks/korenet-api.md` (sovereign internal).
- **Observability.** OpenTelemetry traces into the sovereign
  observability platform; KorePulse signals for every denial; Sentinel
  tier-escalation events for every policy override.
- **Region layout.** `akskoreneet` AKS cluster, `korenetprod`
  resource group, Traffic Manager sovereign health probe,
  `api.korenet.cloud` as the public ingress.
- **Deployment discipline.** Blue/green with sovereign canary; no
  deployment may land during a KORS.GoLive ignition window; every
  deployment is countersigned by the Reliability chamber.

### 4.2 KoreOrchestrator

#### 4.2.1 Purpose & charter

KoreOrchestrator is the command surface of the Kore Nation. It
receives admitted envelopes from KoreNet.API and orchestrates the
workflow that carries the envelope from `CREATED` (0) through to
`SETTLED` (7) or a terminal adverse state. It does not handle custody
directly — custody is KoreVault's province — and it does not dispatch
to rails directly — dispatch is RailSync's province. Its role is to
compose, in the correct sequence, the subsystem calls that realise a
sovereign payment, and to emit Sentinel state-transition events at
every material step.

The charter is published in `docs/whitepapers/koreorchestrator.md` and
positions KoreOrchestrator as the only subsystem that may transition
a `TransactionState` forward by more than one step; every other
subsystem is contractually obliged to transition a single step at a
time.

#### 4.2.2 Subsystems and named components

- **IntentCompiler.** Translates a settlement intent envelope into an
  orchestration plan. Selects the candidate rails, resolves the
  charge bearer, determines the evidence requirements, and emits a
  signed orchestration plan.
- **PipelineRunner.** Executes the orchestration plan step-by-step,
  emitting `TransactionState` transitions and capturing evidence at
  each step.
- **SagaCoordinator.** Maintains the transactional semantics of the
  orchestration across subsystem boundaries. If a downstream step
  fails, the `SagaCoordinator` emits the compensating action.
- **EvidenceRequestEmitter.** Emits signed requests to the
  `EvidenceBroker` at each step; collects the signed evidence
  receipts and attaches them to the orchestration plan.
- **TimerService.** Drives the bounded retry semantics. When a
  subsystem is in `IN_PROGRESS` (4) for longer than the rail's
  timeout window, the timer escalates the transaction to `STALLED`
  (10) and emits a Sentinel `CASE_OPEN` event.
- **HookDispatcher.** Routes inbound hook messages (PACS.002,
  PACS.004, MT103 gCCT) to the correct orchestration plan.
- **OrchestrationLedger.** Append-only ledger of every orchestration
  step, signed and anchored to KoreChain.

#### 4.2.3 Data model

| Table | Column | Type | Retention | Purpose |
|-------|--------|------|-----------|---------|
| `orch_plan` | `plan_id` | UUIDv4 | 7 years | Primary key |
| `orch_plan` | `uetr` | char(36) | 7 years | UETR of the envelope |
| `orch_plan` | `intent_hash` | bytea(32) | 7 years | Canonical hash of the intent |
| `orch_plan` | `rails_candidate` | varchar[] | 7 years | Ordered candidate rails |
| `orch_plan` | `rails_resolved` | varchar | 7 years | Actually-dispatched rail |
| `orch_plan` | `evidence_chain` | jsonb | 7 years | Chain of evidence receipt hashes |
| `orch_step` | `step_id` | UUIDv4 | 7 years | Primary key |
| `orch_step` | `plan_id` | UUIDv4 | 7 years | Foreign key to plan |
| `orch_step` | `state_from` | enum | 7 years | TransactionState before |
| `orch_step` | `state_to` | enum | 7 years | TransactionState after |
| `orch_step` | `evidence_ref` | varchar | 7 years | Evidence receipt reference |
| `orch_step` | `anchor_tx` | varchar | 7 years | KoreChain anchor reference |
| `orch_step` | `wall_clock_utc` | timestamptz | 7 years | Wall clock |
| `orch_step` | `signed_by` | KoreID | 7 years | Persona that signed the step |
| `orch_saga` | `saga_id` | UUIDv4 | 7 years | Saga identifier |
| `orch_saga` | `plan_id` | UUIDv4 | 7 years | Foreign key |
| `orch_saga` | `compensation` | jsonb | 7 years | Recorded compensating actions |

#### 4.2.4 Public interfaces

KoreOrchestrator is an internal subsystem; its public surface is
reached only via KoreNet.API. The internal gRPC surface includes:

- `IntentCompiler/Compile(IntentEnvelope) → OrchestrationPlan`
- `PipelineRunner/Step(StepRequest) → StepOutcome`
- `SagaCoordinator/Compensate(CompensationRequest) → CompensationOutcome`
- `EvidenceRequestEmitter/Emit(EvidenceRequest) → EvidenceReceipt`
- `TimerService/Schedule(TimerRequest) → TimerHandle`
- `HookDispatcher/Dispatch(HookMessage) → DispatchOutcome`

These are cited for handbook completeness; the Associate lab runbook
calls these only through KoreNet.API.

#### 4.2.5 State machines

KoreOrchestrator drives transitions on the `TransactionState` enum.
The permitted transitions are as follows, read as `from → to`:

- `CREATED (0) → PENDING (1)`: `IntentCompiler` has produced a plan.
- `PENDING (1) → VALIDATED (2)`: `EvidenceBroker` has validated the
  envelope against the CBPR+ usage guideline.
- `VALIDATED (2) → AUTHORISED (3)`: The `EntitlementValidator` in the
  gateway authorised the envelope (echoed by the orchestrator).
- `AUTHORISED (3) → IN_PROGRESS (4)`: `PipelineRunner` has entered
  rail dispatch.
- `IN_PROGRESS (4) → DISPATCHED (5)`: `RailDispatcher` has emitted
  the `SubmissionEnvelope`.
- `DISPATCHED (5) → ACKNOWLEDGED (6)`: The rail counterparty has
  returned a PACS.002 positive acknowledgement.
- `ACKNOWLEDGED (6) → SETTLED (7)`: The PASA rail node desk has
  crossed and the `EvidenceBroker` has anchored the terminal receipt.
- `IN_PROGRESS (4) → STALLED (10)`: The `TimerService` escalated due
  to a missed rail timeout.
- `DISPATCHED (5) → REJECTED (9)`: The rail counterparty returned a
  PACS.002 negative acknowledgement.
- `* → CANCELLED (8)`: A `POST /v1/transfers/{uetr}/cancel` admitted
  while the transaction was in `CREATED` or `PENDING`.
- `* → DISPUTED (11)`: A dispute was opened post-settlement.
- `* → FROZEN (12)`: External authority (court order, sovereign
  instruction) caused the freeze.

#### 4.2.6 Security posture

- Every `orch_step` row is LICK-signed by the persona that drove the
  transition. In automated flows that persona is the service persona
  bound to the KORS.GoLive ignition identity.
- Every orchestration plan is signed and the hash is anchored to
  KoreChain.
- Compensating actions are bound to the original plan and are
  themselves signed.
- The orchestrator operates under the sovereign rule that no step
  may be retried more than `N` times (default 3) before the
  `TimerService` escalates.

#### 4.2.7 Operational posture

- **SLA.** 99.95% availability at the aggregate; per-region plan
  scheduling latency p50 under 60 ms.
- **Runbook.** `docs/runbooks/koreorchestrator.md` (sovereign internal).
- **Observability.** Plan hash, step count, saga count, compensation
  count per UETR.
- **Region layout.** Co-located with KoreNet.API on `akskoreneet`.
- **Deployment discipline.** Cannot land during a KORS.GoLive
  ignition window.

### 4.3 KoreVault

#### 4.3.1 Purpose & charter

KoreVault is the sovereign custody engine. It holds every unit of
institutional liquidity the Kore Nation is authorised to manage —
fiat reserves, crypto inventories, NCD positions, escrow balances,
nostro/vostro books, rail-pre-funding floats, and the reserve assets
supporting the KoreCard product stack. The charter is published in
`docs/whitepapers/korevault.md` and positions the canonical flagship
vault as `KORE-KCSA-EUR500B` with a €500,000,000,000 institutional
capacity.

The module owns the *APO spendability pipeline* on the custody side:
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`, with the optional
terminal state `EXTRACTED` representing capital that has been lawfully
released beyond the vault envelope. Nothing transitions forward
without the full evidence required and without a PASA rail node desk
crossing where the APO state requires it.

#### 4.3.2 Subsystems and named components

- **VaultCompartmentRegistry.** Registers every compartment — asset
  class, jurisdiction, custody tier, policy hash.
- **PositionLedger.** Double-entry ledger of all positions.
- **ApoSpendabilityService.** Owns the APO state machine on the
  custody side; exposes the `ApoState` enum transitions.
- **EvidenceBindingService.** Binds each APO state transition to the
  evidence receipt emitted by the `EvidenceBroker`.
- **ExtractionEngine.** Drives the `EXTRACTED` transition under a
  quorum-signed extraction ticket.
- **ReconciliationService.** Drives the Omnivision (UV) drift report
  against the five ledger layers.
- **NostroVostroService.** Maintains the correspondent nostro/vostro
  books for Investec (ZAR/USD), Bank ABC Zimbabwe (USD/ZAR), and the
  other registered correspondents.
- **PreFundingFloatService.** Maintains the rail pre-funding floats
  per rail and corridor.

#### 4.3.3 Data model

| Table | Column | Type | Retention | Purpose |
|-------|--------|------|-----------|---------|
| `vault_compartment` | `compartment_id` | varchar | indefinite | Compartment identifier |
| `vault_compartment` | `asset_class` | enum | indefinite | FIAT, CRYPTO, NCD, ESCROW, PREFUND |
| `vault_compartment` | `jurisdiction` | varchar(2) | indefinite | ISO 3166 alpha-2 |
| `vault_compartment` | `custody_tier` | enum | indefinite | Custody tier |
| `vault_compartment` | `policy_hash` | bytea(32) | indefinite | Policy hash |
| `vault_position` | `position_id` | UUIDv4 | 7 years | Primary key |
| `vault_position` | `compartment_id` | varchar | 7 years | FK |
| `vault_position` | `uetr` | char(36) | 7 years | UETR |
| `vault_position` | `apo_state` | enum | 7 years | VISIBLE..SPENDABLE, EXTRACTED |
| `vault_position` | `amount_minor` | int8 | 7 years | Minor units (cents) |
| `vault_position` | `currency` | char(3) | 7 years | ISO 4217 |
| `vault_position` | `last_promotion_utc` | timestamptz | 7 years | Last APO promotion |
| `vault_position` | `evidence_chain` | jsonb | 7 years | Chain of receipt hashes |
| `vault_extraction` | `extraction_id` | UUIDv4 | 7 years | Primary key |
| `vault_extraction` | `position_id` | UUIDv4 | 7 years | FK |
| `vault_extraction` | `quorum_signers` | jsonb | 7 years | Signers and their LICK signatures |
| `vault_extraction` | `anchor_tx` | varchar | 7 years | KoreChain anchor |

#### 4.3.4 Public interfaces

- `ApoSpendabilityService/Promote(PromotionRequest) → PromotionOutcome`
- `ApoSpendabilityService/Demote(DemotionRequest) → DemotionOutcome`
- `ExtractionEngine/Request(ExtractionRequest) → ExtractionTicket`
- `ExtractionEngine/Release(ReleaseRequest) → ReleaseOutcome`
- `ReconciliationService/DriftReport(DriftRequest) → DriftReport`
- `PreFundingFloatService/Query(QueryRequest) → FloatSnapshot`

Each interface is reached only via KoreNet.API through a LICK-signed
envelope bound to a vault entitlement.

#### 4.3.5 State machines

The `ApoState` enum in
`RailSync.Module/Services/UniversalVisibilityService.cs` publishes the
following four transactional states, with `EXTRACTED` as the
terminal-out-of-vault state:

```
VISIBLE    = 0
DEPENDABLE = 1
AVAILABLE  = 2
SPENDABLE  = 3
EXTRACTED  = 4   // terminal-out-of-vault
```

Permitted transitions:

- `VISIBLE (0) → DEPENDABLE (1)`: evidence that the incoming instruction is
  verified against CBPR+ usage guidelines.
- `DEPENDABLE (1) → AVAILABLE (2)`: evidence that the PASA rail node
  desk has crossed.
- `AVAILABLE (2) → SPENDABLE (3)`: evidence that the corridor
  entitlement has been verified against the current manifest.
- `SPENDABLE (3) → EXTRACTED (4)`: evidence of a quorum-signed
  extraction ticket and a terminal PACS.002 acknowledgement from the
  withdrawing rail.
- `* → VISIBLE (0)` (rollback): only via a Sentinel tier escalation
  and only with a Bond Court order.

No other transitions are admissible. The critical doctrinal rule:
funds may never be marked `AVAILABLE (2)` until the PASA rail node
desk has actually crossed; premature visibility is a sovereign
reporting offence with Bond Court consequences.

#### 4.3.6 Security posture

- Quorum signing on every extraction — default quorum 3 of 5
  sovereign signers, HSM-bound.
- Double-entry ledger with cross-layer reconciliation across the five
  ledger layers (primary, mirror, Sentinel, KoreChain, observability).
- Every position row bound to an evidence chain; no unbound rows
  admissible.

#### 4.3.7 Operational posture

- **SLA.** 99.99% availability at the aggregate.
- **Reconciliation.** End-of-day Omnivision drift report; zero-tolerance
  posture for drift above the sovereign threshold.
- **Runbook.** `docs/runbooks/korevault.md` (sovereign internal).

### 4.4 RailSync

#### 4.4.1 Purpose & charter

RailSync is the settlement plane of the Kore Nation. It is the module
that actually dispatches signed instructions onto real rails and
receives their acknowledgements. Its charter is published in
`docs/whitepapers/korenet-api.md` §5 and reiterated in the PayLockX
companion whitepaper. It owns the `RailDispatcher`, the
`SubmissionEnvelope` emitter, and the rail-adapter farm.

#### 4.4.2 Subsystems and named components

- **RailDispatcher.** Deterministic rail-selection engine. Given a
  settlement intent and the resolved corridor, chooses a single rail
  (SWIFT, RTGS, CBDC, Bitcoin–Fiat relay) and emits a
  `SubmissionEnvelope`.
- **SubmissionEnvelope.** Signed ISO 20022 PACS.008 framing emitted
  onto the rail. Carries the UETR, originator, beneficiary,
  intermediary chain, amount, currency, charge bearer, and evidence
  hash.
- **SwiftAdapter.** Emits MT103 and MX (PACS.008) on the SWIFT rail
  via the gPI pipeline; receives PACS.002 and MT103 gCCT messages
  back.
- **RtgsAdapter.** Emits against domestic RTGS rails (ZAR, EUR TARGET2,
  USD Fedwire where corridor permits).
- **CbdcAdapter.** Emits against CBDC rails (central bank digital
  currency gateways).
- **BitcoinFiatRelay.** Emits against the sovereign Bitcoin–Fiat
  relay for crypto–fiat bridges.
- **RailTelemetry.** OpenTelemetry span set emitted for every rail
  hop.
- **UniversalVisibilityService.** Owns the `ApoState` enum and
  drives the APO promotions on the RailSync side.
- **HubNodeConnector.** Maintains connectivity to the hub nodes
  required for UETR approval visibility; without hub node
  connectivity UETR approval cannot be observed.

#### 4.4.3 Data model

| Table | Column | Type | Retention | Purpose |
|-------|--------|------|-----------|---------|
| `railsync_submission` | `submission_id` | UUIDv4 | 7 years | Primary key |
| `railsync_submission` | `uetr` | char(36) | 7 years | UETR |
| `railsync_submission` | `rail` | enum | 7 years | SWIFT, RTGS, CBDC, BTC_FIAT |
| `railsync_submission` | `envelope_hash` | bytea(32) | 7 years | Hash of PACS.008 envelope |
| `railsync_submission` | `submitted_utc` | timestamptz | 7 years | Submission time |
| `railsync_submission` | `ack_hash` | bytea(32) | 7 years | PACS.002 hash |
| `railsync_submission` | `apo_state` | enum | 7 years | Current APO state |
| `railsync_receipt` | `receipt_id` | UUIDv4 | 7 years | Primary key |
| `railsync_receipt` | `submission_id` | UUIDv4 | 7 years | FK |
| `railsync_receipt` | `message_type` | enum | 7 years | PACS002, PACS004, MT103, GPI_gCCT |
| `railsync_receipt` | `wire_text` | text | 7 years | Canonicalised wire text |
| `railsync_receipt` | `anchor_tx` | varchar | 7 years | KoreChain anchor |

#### 4.4.4 Public interfaces

- `RailDispatcher/Dispatch(DispatchRequest) → SubmissionEnvelope`
- `SwiftAdapter/Send(SendRequest) → SendOutcome`
- `RtgsAdapter/Send(SendRequest) → SendOutcome`
- `CbdcAdapter/Send(SendRequest) → SendOutcome`
- `BitcoinFiatRelay/Send(SendRequest) → SendOutcome`
- `UniversalVisibilityService/Promote(ApoPromotionRequest) → ApoPromotionOutcome`
- `HubNodeConnector/ProbeApproval(ProbeRequest) → ProbeOutcome`

Each is reached only via the orchestrator; the Associate lab runbook
exercises these through KoreNet.API.

#### 4.4.5 State machines

The `ApoState` enum is owned here (see §4.3.5). The RailSync
contract on the enum is that the promotion from `DEPENDABLE (1)` to
`AVAILABLE (2)` requires a PASA rail node-desk crossing verified by
the `HubNodeConnector`.

#### 4.4.6 Security posture

- All rail adapter credentials are HSM-bound.
- SwiftAdapter is operated under SWIFT CSCF controls and the sovereign
  CSP posture.
- All submission hashes anchored to KoreChain.

#### 4.4.7 Operational posture

- **SLA.** 99.95% availability per rail adapter.
- **Runbook.** `docs/runbooks/railsync.md` (sovereign internal).

### 4.5 LICK

#### 4.5.1 Purpose & charter

LICK is the signing fabric of the Kore Nation. Every gateway call
carries a LICK envelope and every sovereign artefact is signed with a
LICK signature. The charter is published in `docs/whitepapers/lick.md`
and positions LICK as the only authorised signing envelope.

#### 4.5.2 Subsystems and named components

- **LickSigner.** Produces the HMAC-SHA256 signature over the
  canonicalised request body, keyed by a HSM-backed key family.
- **LickVerifier.** Verifies the signature on the receiving side.
- **KeyFamilyRegistry.** Registers the HMAC key families with their
  `kid`, rotation cadence, and sovereign owner.
- **Canonicaliser.** Produces the canonical request body from the
  incoming request; a deterministic JSON canonicalisation suitable
  for HMAC stability.
- **ReplayDefence.** Enforces the timestamp window and nonce
  uniqueness through the `ReplayLedger`.
- **KeyRotationOrchestrator.** Drives the periodic key rotation.

#### 4.5.3 Data model

| Table | Column | Type | Retention | Purpose |
|-------|--------|------|-----------|---------|
| `lick_key_family` | `kid` | varchar | indefinite | Key identifier |
| `lick_key_family` | `owner` | varchar | indefinite | Sovereign owner |
| `lick_key_family` | `rotation_cadence` | interval | indefinite | Rotation |
| `lick_key_family` | `hsm_handle` | varchar | indefinite | Azure KV handle |
| `lick_signature_audit` | `audit_id` | UUIDv4 | 7 years | Primary key |
| `lick_signature_audit` | `kid` | varchar | 7 years | Key identifier |
| `lick_signature_audit` | `envelope_uetr` | char(36) | 7 years | UETR |
| `lick_signature_audit` | `result` | enum | 7 years | Verified, Failed |
| `lick_signature_audit` | `reason` | varchar | 7 years | Failure reason |

#### 4.5.4 Public interfaces

LICK is exposed through the SDK surface consumed by every sovereign
client. The verifier surface is consumed by the gateway.

- `LickSigner/Sign(bytes body, string kid) → bytes signature`
- `LickVerifier/Verify(bytes body, bytes signature, string kid) → bool`
- `Canonicaliser/Canonicalise(string body) → bytes canonical_body`
- `KeyFamilyRegistry/Resolve(kid) → KeyFamily`

#### 4.5.5 State machines

LICK does not own a public state machine; its internal
`KeyRotationState` (`ACTIVE`, `ROTATING`, `RETIRED`) is an
operational concern of the `KeyRotationOrchestrator`.

#### 4.5.6 Security posture

- **Primitives.** HMAC-SHA256 on a 32-byte HSM-backed key.
- **Rotation.** Sovereign-set cadence; no key family exceeds its
  rotation cadence without a Sovereign Auditor override.
- **Canonicalisation.** Deterministic JSON canonicalisation; no
  whitespace difference may change the signature.
- **Replay defence.** Timestamp window default 5 minutes, nonce
  uniqueness enforced by the `ReplayLedger`.

#### 4.5.7 Operational posture

- **SLA.** Signing SLA embedded in the callers; verification SLA p99
  under 3 ms.
- **Observability.** Every verification is recorded on
  `lick_signature_audit`; failures trigger a Sentinel `CASE_OPEN`.

## 5. Cross-Module Flows

### 5.1 Flow A — Cross-border payment from initiation to settlement

This flow narrates an ISO 20022 PACS.008 cross-border payment from
initiation to settlement on the SWIFT rail. The corridor is
`ZA→GB` (South Africa to the United Kingdom). The originator is a
Kore Nation corporate persona; the beneficiary is a UK counterparty
bank client. The rail is SWIFT gPI, with GBP as the settlement
currency.

| # | Step | Actor | TransactionState | ApoState | Evidence |
|---|------|-------|------------------|----------|----------|
| 1 | Client signs a LICK envelope for `POST /v1/transfers/initiate` | Sovereign client | — | — | — |
| 2 | `FailClosedInterceptor` admits the envelope | KoreNet.API | — | — | — |
| 3 | `LickHmacVerifier` verifies the HMAC | KoreNet.API | — | — | `lick_signature_audit` row |
| 4 | `EntitlementValidator` resolves scope | KoreNet.API | CREATED (0) | VISIBLE (0) | `gw_policy_decision` row |
| 5 | `IntentCompiler` produces an orchestration plan | KoreOrchestrator | PENDING (1) | VISIBLE (0) | `orch_plan` row |
| 6 | `EvidenceBroker` validates envelope | KoreOrchestrator | VALIDATED (2) | DEPENDABLE (1) | `EvidenceReceipt` anchored |
| 7 | `EntitlementValidator` confirms authorisation | KoreOrchestrator | AUTHORISED (3) | DEPENDABLE (1) | `orch_step` row |
| 8 | `PipelineRunner` enters dispatch | KoreOrchestrator | IN_PROGRESS (4) | DEPENDABLE (1) | `orch_step` row |
| 9 | `RailDispatcher` selects SWIFT | RailSync | IN_PROGRESS (4) | DEPENDABLE (1) | `railsync_submission` row |
| 10 | `SwiftAdapter` emits PACS.008 | RailSync | DISPATCHED (5) | DEPENDABLE (1) | `railsync_submission.envelope_hash` |
| 11 | Counterparty returns PACS.002 | Counterparty | ACKNOWLEDGED (6) | DEPENDABLE (1) | `railsync_receipt` row |
| 12 | PASA rail node desk crosses | RailSync | ACKNOWLEDGED (6) | AVAILABLE (2) | `HubNodeConnector` probe |
| 13 | `EvidenceBroker` anchors terminal receipt | KoreOrchestrator | SETTLED (7) | SPENDABLE (3) | KoreChain anchor |
| 14 | Drift reconciliation | KoreVault | SETTLED (7) | SPENDABLE (3) | Omnivision UV report |

Failure modes at each step:

- At step 3, signature failure → `policy.denied` with
  `reason=lick_verification` and `CASE_OPEN` on Sentinel.
- At step 4, scope denial → `policy.denied` with
  `reason=entitlement` and `CASE_OPEN` on Sentinel.
- At step 6, envelope invalid → `TransactionState` does not leave
  `PENDING (1)`; the envelope is cancelled.
- At step 9, no eligible rail → `CASE_OPEN` on Sentinel and
  orchestration halted.
- At step 11, PACS.002 negative → `TransactionState` moves to
  `REJECTED (9)`; ApoState returns to `VISIBLE (0)`.
- At step 12, hub node not reachable → `IN_PROGRESS (4)` →
  `STALLED (10)` via `TimerService`.

### 5.2 Flow B — Escrow arming, funding, and release

This flow narrates an escrow arming under PayLockX, funding by the
originator, and release to the beneficiary on a ZAR RTGS rail.

| # | Step | Actor | TransactionState | ApoState |
|---|------|-------|------------------|----------|
| 1 | Client signs `POST /v1/escrow/arm` | Sovereign client | — | — |
| 2 | Gateway admits | KoreNet.API | CREATED (0) | VISIBLE (0) |
| 3 | Orchestrator compiles escrow plan | KoreOrchestrator | PENDING (1) | VISIBLE (0) |
| 4 | KoreVault reserves compartment | KoreVault | VALIDATED (2) | DEPENDABLE (1) |
| 5 | Originator funds the escrow via RTGS | RailSync | AUTHORISED (3)..DISPATCHED (5) | DEPENDABLE (1) |
| 6 | RTGS acknowledges | RailSync | ACKNOWLEDGED (6) | AVAILABLE (2) |
| 7 | Escrow armed | KoreVault | ACKNOWLEDGED (6) | SPENDABLE (3) |
| 8 | Beneficiary triggers release | Sovereign client | ACKNOWLEDGED (6) | SPENDABLE (3) |
| 9 | Quorum signers on release | KoreVault | ACKNOWLEDGED (6) | SPENDABLE (3) |
| 10 | Release dispatched on RTGS | RailSync | DISPATCHED (5) | SPENDABLE (3) |
| 11 | RTGS acknowledges release | RailSync | ACKNOWLEDGED (6) | EXTRACTED (4) |
| 12 | Terminal settlement | KoreOrchestrator | SETTLED (7) | EXTRACTED (4) |

### 5.3 Flow C — Cancellation and compensation

This flow narrates the cancellation of an in-flight transfer after it
has left `PENDING (1)` state, requiring compensation.

| # | Step | Actor | TransactionState | ApoState |
|---|------|-------|------------------|----------|
| 1 | Transfer in `AUTHORISED (3)` | KoreOrchestrator | AUTHORISED (3) | DEPENDABLE (1) |
| 2 | Client signs `POST /v1/transfers/{uetr}/cancel` | Sovereign client | — | — |
| 3 | Gateway admits but orchestrator refuses cancel | KoreOrchestrator | AUTHORISED (3) | DEPENDABLE (1) |
| 4 | Client escalates with a breakglass | Sovereign client | — | — |
| 5 | Quorum approval | Sentinel | — | — |
| 6 | `SagaCoordinator` compensates | KoreOrchestrator | AUTHORISED (3) → CANCELLED (8) | DEPENDABLE (1) → VISIBLE (0) |
| 7 | Compensation evidence anchored | EvidenceBroker | CANCELLED (8) | VISIBLE (0) |
| 8 | KoreVault releases reserved compartment | KoreVault | CANCELLED (8) | VISIBLE (0) |
| 9 | Sentinel closes the case | Sentinel | CANCELLED (8) | VISIBLE (0) |

Timing diagram (table form):

| Time (T+ms) | Event |
|------------:|-------|
| 0 | Gateway admits cancel |
| 50 | Orchestrator refuses |
| 400 | Breakglass signed |
| 520 | Quorum approved |
| 600 | Saga compensation emitted |
| 720 | Evidence anchored |
| 820 | Vault compartment released |
| 900 | Sentinel case closed |

## 6. Regulatory & Standards Anchors

### 6.1 ISO 20022 (FIserv CBPR+ usage guidelines)

The Core Platform treats ISO 20022 CBPR+ as the binding usage
guideline for cross-border SWIFT traffic. Every `SubmissionEnvelope`
emitted on the SWIFT rail conforms to CBPR+ shape; every PACS.002
received on the ingress hook is verified against CBPR+. The sovereign
interpretation is that CBPR+ usage guidance is binding on the
institution's operating doctrine; a deviation is not a local choice,
it is a breach reportable to the Reliability chamber.

### 6.2 SWIFT CSP (Customer Security Programme)

The Core Platform is operated under SWIFT CSP with the CSCF (Customer
Security Controls Framework) controls satisfied at the highest
sovereign tier. The sovereign interpretation is that CSP alignment is
the minimum floor; the Kore Nation adds a second layer of
sovereign-tier controls under the KorePulse observability stack and
the Sentinel tier-escalation enum.

### 6.3 FATF Recommendation 16 (Wire Transfer Rule)

FATF Rec 16 requires the originator and beneficiary information to
travel with every wire transfer. The Core Platform's `EvidenceBroker`
binds this information into every envelope and enforces it at ingress
via the `EntitlementValidator`. The sovereign interpretation is that
Rec 16 requires a complete and attributable information chain; the
gateway fails closed on any omission.

### 6.4 PSD2 / PSD3 SCA

PSD2 (Directive (EU) 2015/2366) and its PSD3 successor require
strong customer authentication on every electronic payment. The LICK
signing envelope paired with the KoreID persona certificate
satisfies the SCA inherence-and-possession factor; the Bond of
Honour and the Honour Ledger add a sovereign-layer behavioural
binding. The sovereign interpretation is that SCA is a continuous
posture, not a one-shot check.

### 6.5 BIS Principles for Financial Market Infrastructures

The BIS CPMI-IOSCO Principles for Financial Market Infrastructures
(PFMI) are the global operating floor for any institution that runs
payment rails. The Core Platform is authored against the 24
principles, with particular emphasis on Principle 17 (operational
risk) and Principle 23 (disclosure of rules). The sovereign
interpretation is that PFMI compliance is continuous and that
disclosure is the Kore Nation's obligation to the counterparties
using its rails.

## 7. Concept Catalogue

### 7.1 LICK

LICK is the HMAC-SHA256 signing envelope used by every gateway call.
The signature is computed over the canonicalised request body, keyed
by an HSM-backed key family identified by a `kid`. The envelope is
carried in the `X-LICK-Signature` header, alongside `X-LICK-Kid` and
`X-LICK-Timestamp`. The gateway rejects any request whose signature
does not verify byte-for-byte, any request with a stale timestamp,
and any request whose nonce is already present in the `ReplayLedger`.

### 7.2 UETR

UETR (Unique End-to-End Transaction Reference) is the UUIDv4
propagated across every sovereign hop. In reference framing the UETR
is displayed as 36 characters with hyphens; in operational framing
(payment slips, MT103, MX messages) the UETR is rendered as 32 hex
characters without hyphens. Duplicates within the idempotency window
are rejected by the `IdempotencyTicket` and recorded on the
`ReplayLedger`.

### 7.3 APO Pipeline

The APO spendability ladder is the four-state machine
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` published by the
`ApoState` enum in
`RailSync.Module/Services/UniversalVisibilityService.cs`. The
pipeline is enforced by both RailSync (via
`UniversalVisibilityService`) and KoreVault (via
`ApoSpendabilityService`). A PASA rail node desk must cross before
funds are marked `AVAILABLE (2)`.

### 7.4 RailDispatcher

The `RailDispatcher` is the deterministic rail-selection engine. It
takes a settlement intent and the resolved corridor and chooses a
single rail. The choice is deterministic in the sense that the same
intent under the same corridor produces the same rail; randomness is
not admissible. The dispatcher's output is a signed
`SubmissionEnvelope`.

### 7.5 GatewayPolicyScope

The `GatewayPolicyScope` is the triple (entitlement, rail, corridor)
resolved by the `EntitlementValidator` on every ingress. The
entitlement is the persona's resolved capability on the requested
operation; the rail is the requested rail; the corridor is the
requested corridor. A scope triple is either admitted or denied; no
partial admission is possible.

### 7.6 EvidenceBroker

The `EvidenceBroker` persists and anchors signed rail receipts to
KoreChain. It is the sole authorised signer of evidence receipts in
the platform. An evidence receipt carries the UETR, the subsystem of
origin, the receipt hash, the anchor hash, and the signing persona.

### 7.7 FailClosedInterceptor

The `FailClosedInterceptor` is the ASP.NET Core middleware that
halts on any validation gap. It is registered at position zero in
the gateway request pipeline, ahead of the `LickHmacVerifier`. When
it halts a request, it emits a `policy.denied` KorePulse signal and
writes a row to `gw_policy_decision`.

### 7.8 SovereignHeader

The `SovereignHeader` is the signed request header carrying persona,
device, geographic origin, and policy hash. It is validated by the
`SovereignHeaderValidator` subsystem and its hash is included in the
LICK signature.

### 7.9 GatewayTelemetry

`GatewayTelemetry` is the OpenTelemetry span set emitted by the
gateway. The canonical spans are `ingress.lick.verify`,
`ingress.entitlement`, `ingress.corridor`, `dispatch.rail`,
`evidence.broker`, and `anchor.korechain`.

### 7.10 ActiveActiveTopology

`ActiveActiveTopology` is the regional AKS posture under a Traffic
Manager sovereign health probe. At minimum two regions serve
ingress at any time; a third region is available in standby for a
sovereign failover.

### 7.11 IdempotencyTicket

The `IdempotencyTicket` is the deterministic de-dup handle. The
ticket is a SHA-256 hash of the canonicalised envelope; duplicate
tickets within the idempotency window are recognised and the
original response is returned.

### 7.12 SubmissionEnvelope

The `SubmissionEnvelope` is the signed ISO 20022 PACS.008 framing
emitted onto a rail by RailSync. It carries the UETR, originator,
beneficiary, intermediary chain, amount, currency, charge bearer,
and evidence hash.

### 7.13 CorridorManifest

The `CorridorManifest` is the YAML-declared jurisdiction, rail, and
asset-class triple bundle. It is consulted by the gateway
`CorridorResolver` and by the orchestrator `IntentCompiler`. The
bundle is countersigned by the Corridor Chamber before publication.

### 7.14 BreakGlassProcedure

The `BreakGlassProcedure` is the quorum-gated override sequence
registered with Sentinel. Every breakglass invocation produces a
`ReplayLedger` row, a Sentinel tier escalation, and a Bond Court
notification.

### 7.15 ReplayLedger

The `ReplayLedger` is the append-only record of every replay of a
gateway envelope. It carries the witness persona, the replay reason,
and the `TransactionState` at the time of replay. Anchored to
KoreChain.

### 7.16 HubNode connectivity

Hub node connectivity is the requirement that the Core Platform
gateway is connected to the rail hub nodes required for UETR
approval visibility. Without this connectivity UETR approval on
incoming credits cannot be observed by the platform, and APO
promotions cannot be performed lawfully.

## 8. Worked Exemplars

### 8.1 Exemplar 1 — Admission of a clean ZA→GB SWIFT PACS.008 envelope

**Scenario.** A Kore Nation corporate persona initiates a GBP 1,250,000
cross-border payment from a ZAR nostro to a GB beneficiary bank.

**Actors.** The corporate persona (originator), the KoreNet.API
gateway, the KoreOrchestrator, KoreVault, RailSync (SwiftAdapter),
Sentinel, the counterparty correspondent bank.

**Pre-conditions.** The corporate persona holds KoreID enrolment at
CorporateTreasury tier. The LICK key family has rotation-current
`kid=lick-cp-2026Q2`. The ZAR nostro compartment holds sufficient
balance in `AVAILABLE (2)` state. The corridor `ZA-GB` is registered
with rail set `[SWIFT]` and asset class `FIAT`.

**Step-by-step narrative.**

1. The client canonicalises the envelope, computes
   `X-LICK-Signature` under the key family, and sets
   `X-LICK-Timestamp` to the current UTC. A UUIDv4 UETR is
   generated (36-char reference form; 32-char operational form).
2. The client POSTs to `/v1/transfers/initiate`.
3. `FailClosedInterceptor` admits. `LickHmacVerifier` verifies the
   signature. `SovereignHeaderValidator` validates the header.
4. `EntitlementValidator` resolves scope: entitlement
   `corp-treasury.initiate`, rail `SWIFT`, corridor `ZA-GB`. Admitted.
5. `CorridorResolver` confirms the corridor admits SWIFT and FIAT.
6. `IdempotencyStore` records the envelope hash. A new record.
7. Gateway enqueues the envelope for the orchestrator.
   `TransactionState=CREATED (0)`, `ApoState=VISIBLE (0)`.
8. `IntentCompiler` produces a plan. `TransactionState=PENDING (1)`.
9. `EvidenceBroker` validates against CBPR+ usage guideline.
   `TransactionState=VALIDATED (2)`, `ApoState=DEPENDABLE (1)`.
10. Orchestrator confirms entitlement echo.
    `TransactionState=AUTHORISED (3)`.
11. `PipelineRunner` enters dispatch.
    `TransactionState=IN_PROGRESS (4)`.
12. `RailDispatcher` chooses SWIFT.
13. `SwiftAdapter` emits PACS.008 on the SWIFT gPI pipeline.
    `TransactionState=DISPATCHED (5)`.
14. Counterparty returns PACS.002 positive.
    `TransactionState=ACKNOWLEDGED (6)`.
15. `HubNodeConnector` confirms PASA rail node desk crossing.
    `ApoState=AVAILABLE (2)`.
16. `EvidenceBroker` anchors the terminal receipt.
    `TransactionState=SETTLED (7)`, `ApoState=SPENDABLE (3)`.
17. Omnivision UV reconciliation records zero drift.

**Expected outcomes.** `TransactionState=SETTLED (7)`,
`ApoState=SPENDABLE (3)`, one `gw_policy_decision` row,
one `orch_plan` and seven `orch_step` rows, one `railsync_submission`
row, two `railsync_receipt` rows (PACS.002 and GPI gCCT), two
KoreChain anchors.

**Failure branches.** Signature failure at step 3 → `policy.denied`.
CBPR+ invalid at step 9 → `TransactionState` stays `PENDING (1)`;
envelope cancelled. PACS.002 negative at step 14 →
`TransactionState=REJECTED (9)`, `ApoState=VISIBLE (0)`.

**Evidentiary artefacts.** Envelope (PACS.008), PACS.002, GPI gCCT,
KoreChain anchor references, OpenTelemetry trace, Omnivision UV
report excerpt.

### 8.2 Exemplar 2 — Hub node unreachable — STALLED then recovered

**Scenario.** A Kore Nation sovereign persona dispatches an EUR
settlement against TARGET2 RTGS, but the hub node connector is
temporarily unreachable during PASA rail node desk crossing.

**Actors.** Sovereign persona, KoreNet.API, Orchestrator, RailSync
(`RtgsAdapter`, `HubNodeConnector`), Sentinel, Reliability chamber.

**Pre-conditions.** Corridor `EU-EU`, rail `RTGS`, asset class `FIAT`.
The EUR nostro compartment is adequately funded in
`AVAILABLE (2)` state.

**Step-by-step narrative.**

1. Envelope admitted; orchestrator runs to `DISPATCHED (5)` on the
   RTGS rail.
2. RTGS acknowledges with a PACS.002 positive.
   `TransactionState=ACKNOWLEDGED (6)`.
3. `HubNodeConnector` is unreachable. `ApoState` stays at
   `DEPENDABLE (1)`.
4. `TimerService` holds the transaction in `IN_PROGRESS (4)` for the
   rail timeout window.
5. Timeout expires; `TimerService` escalates.
   `TransactionState=STALLED (10)`. Sentinel emits `CASE_OPEN`.
6. Reliability chamber intervenes; hub node restored.
7. Orchestrator `PipelineRunner` re-runs the APO promotion step.
8. `HubNodeConnector` confirms crossing. `ApoState=AVAILABLE (2)`.
9. `EvidenceBroker` anchors the terminal receipt. `SETTLED (7)`.
10. Sentinel closes the case; `SentinelState=CASE_OPEN → CASE_CLOSED`.

**Expected outcomes.** `TransactionState=SETTLED (7)`, `ApoState=SPENDABLE (3)`.
One `STALLED (10)` row, one Sentinel case, one reliability
intervention recorded.

**Failure branches.** If the hub node does not recover within 24
hours, Sentinel tiers to `ESCALATED` and the transaction is
surfaced to the Board of Reliability.

**Evidentiary artefacts.** `STALLED` transition record, Sentinel case
file, reliability intervention record, terminal PACS.002.

### 8.3 Exemplar 3 — Duplicate envelope suppressed by idempotency

**Scenario.** A sovereign client retries an envelope after a transient
network error; the gateway recognises the duplicate.

**Actors.** Sovereign client, KoreNet.API, `IdempotencyStore`.

**Pre-conditions.** The original envelope was admitted and produced
`TransactionState=PENDING (1)`.

**Step-by-step narrative.**

1. Client re-POSTs the same envelope (same canonical body → same
   SHA-256 hash → same `IdempotencyTicket`).
2. `FailClosedInterceptor` admits; `LickHmacVerifier` verifies.
3. `IdempotencyStore` finds an existing ticket; the gateway returns
   the original response (HTTP 200 with the prior `TransactionState`).
4. No new orchestration plan is created.
5. A `gw_replay_ledger` row is not written because this is not a
   replay, it is an idempotent retry.

**Expected outcomes.** No duplicate envelope dispatched.

**Failure branches.** If the canonical body differs by a single byte
(for example, a different `amount_minor` field), the ticket differs
and the gateway treats the second envelope as a new request; this
is a misuse by the client and is surfaced on a sovereign report.

### 8.4 Exemplar 4 — FROZEN-with-external-authority lift

**Scenario.** A transaction has been frozen by external authority
(for example, a South African Reserve Bank instruction). The
sovereign lift procedure is engaged.

**Actors.** External authority (SARB), Sentinel, Board of Examiners,
Orchestrator, the frozen transaction.

**Pre-conditions.** `TransactionState=FROZEN (12)` with the freeze
order on record in the Sentinel case file.

**Step-by-step narrative.**

1. External authority issues a lift order.
2. The order is recorded on the Sentinel case; a Bond Court notice is
   issued.
3. A `BreakGlassProcedure` is invoked with the lift order as the
   sovereign justification.
4. Quorum signers (3 of 5) approve.
5. Sentinel transitions the case from `ERROR_REQUIRES_HUMAN` to
   `CASE_REVIEW`.
6. Orchestrator transitions the transaction from `FROZEN (12)` to the
   prior state recorded on the case file (in this exemplar,
   `ACKNOWLEDGED (6)`).
7. The orchestration resumes from there.

**Expected outcomes.** Transaction resumes, Sentinel closes the
case. Honour Ledger records the lift.

**Failure branches.** If the external authority instruction is
invalid (for example, a forged order), the Bond Court rules on
misconduct. Quorum that approved under a forged order is
themselves adjudicated.

### 8.5 Exemplar 5 — Sanctions interlock denies ingress

**Scenario.** A counterparty appears on the sovereign sanctions
registry; the gateway denies ingress.

**Actors.** Sovereign client, KoreNet.API, `SanctionsInterlock`,
Sentinel.

**Pre-conditions.** The counterparty appears on the sovereign
sanctions registry; the registry is consulted in-band by the
`SanctionsInterlock`.

**Step-by-step narrative.**

1. Envelope arrives. Signature verified, persona admitted, scope
   resolved.
2. `SanctionsInterlock` consults the registry. A hit is returned.
3. `policy.denied` emitted with `reason=sanctions`.
4. Sentinel opens a case at `REQUIRES_HUMAN` tier.
5. Reliability chamber and Compliance chamber review.
6. If the hit is a false positive, the case is closed with a recorded
   reason and the client may re-submit.
7. If the hit is a true positive, the transaction is permanently
   barred and the persona is subject to Honour Ledger review.

**Expected outcomes.** No dispatch; Sentinel case logged.

**Failure branches.** A false-positive hit that is not reviewed in
the SLA window is itself a breach; the Reliability chamber is
escalated.

## 9. Common Pitfalls & Corrective Doctrine

### 9.1 Pitfall 1 — Marking funds AVAILABLE before PASA node desk

**Pitfall.** An operator promotes an APO state from `DEPENDABLE (1)`
to `AVAILABLE (2)` on the strength of a PACS.002 positive alone,
without confirming the PASA rail node desk has actually crossed.

**Sovereign cost.** Reconciliation discrepancies; Omnivision drift
beyond threshold; Sentinel tier escalation; Bond Court jurisdiction.

**Corrective doctrine.** The `HubNodeConnector.ProbeApproval` step
is mandatory before any `DEPENDABLE (1) → AVAILABLE (2)` transition.
No exception. Read the APO state machine section of this handbook
(§4.3.5) until the discipline is reflex.

### 9.2 Pitfall 2 — Re-using a LICK key family past its rotation

**Pitfall.** A LICK key family is used beyond its rotation cadence
because the client did not pick up the new key.

**Sovereign cost.** Every request under the stale family is
`policy.denied`. The client will be throttled for rate breach.

**Corrective doctrine.** The client SDK must consult the
`KeyFamilyRegistry` on every start-up and on a configured polling
cadence (default 10 minutes). Never hard-code a `kid`.

### 9.3 Pitfall 3 — Assuming `LEGAL_HOLD` is a TransactionState member

**Pitfall.** A candidate or operator writes a runbook that refers
to a `LEGAL_HOLD` TransactionState value.

**Sovereign cost.** Procedural incoherence — no such enum value
exists.

**Corrective doctrine.** `TransactionState` has thirteen values
(0..12), `CREATED..FROZEN`. `FROZEN` is the sole frozen terminal;
lift requires external authority via the
FROZEN-with-external-authority pattern.

### 9.4 Pitfall 4 — Treating the gateway as a business-logic engine

**Pitfall.** A developer puts business logic (for example, fee
calculation or FX rate resolution) inside the gateway.

**Sovereign cost.** The gateway loses its property of being a
transparent authenticator and attester; the blast radius of any
change multiplies.

**Corrective doctrine.** KoreNet.API authenticates, authorises,
normalises, routes, and attests. Business logic lives in
KoreOrchestrator and the downstream modules.

### 9.5 Pitfall 5 — Bypassing the gateway on the internal mesh

**Pitfall.** A service calls a downstream module directly on the
internal mesh, bypassing the gateway's signed channel.

**Sovereign cost.** Breach of the ingress contract; Sentinel
escalation; revocation of service persona.

**Corrective doctrine.** Every request, including internal
service-to-service requests, traverses KoreNet.API through the
internal-mesh host `api.internal.korenet.cloud`.

### 9.6 Pitfall 6 — Emitting UETR with hyphens in operational messages

**Pitfall.** The UETR is rendered with hyphens (36 chars) in an
operational MT103 or MX message.

**Sovereign cost.** Counterparty rejects the message; the UETR is
not normalised across the institution's evidence chain.

**Corrective doctrine.** In operational framing the UETR is
rendered as 32 hex characters without hyphens. In reference
framing (for example, this handbook) the UETR may be shown in
36-char canonical form for human readability. The production
codebase strips hyphens at the RailSync submission layer.

### 9.7 Pitfall 7 — Retrying without an IdempotencyTicket

**Pitfall.** A client retries a failed submission without
re-using the idempotency ticket, creating a new envelope.

**Sovereign cost.** Double-dispatch on the rail; reconciliation
anomaly; possible Bond Court jurisdiction.

**Corrective doctrine.** Clients must use the same
`IdempotencyTicket` on a retry. The ticket is not a
client-secret; it is a canonical hash of the envelope body.

### 9.8 Pitfall 8 — Trusting canonicalisation between languages

**Pitfall.** A Python client and a C# service produce different
canonical bodies for the same logical JSON, causing the signature
to fail on verification.

**Sovereign cost.** Avoidable `policy.denied`; client-side
engineering time; operational incident.

**Corrective doctrine.** The Canonicaliser is a published
specification; client SDKs must conform. Round-trip tests are a
release-blocker.

### 9.9 Pitfall 9 — Treating the ReplayLedger as a debugging tool

**Pitfall.** An operator invokes `/v1/replay/{uetr}` to "test" a
behaviour in production.

**Sovereign cost.** Replay is a sovereign act. Every replay
triggers a Sentinel case and a Bond Court notice. The operator
personally carries the consequence.

**Corrective doctrine.** Use the sandbox corridor for tests. The
production replay endpoint is for sovereign recovery only.

### 9.10 Pitfall 10 — Omitting the SovereignHeader

**Pitfall.** A client omits the `SovereignHeader` and expects
the gateway to pass through.

**Sovereign cost.** `policy.denied`. No exception.

**Corrective doctrine.** Every client SDK must set the
`SovereignHeader` automatically on every request. The gateway's
`FailClosedInterceptor` halts the request at position zero of the
pipeline.

### 9.11 Pitfall 11 — Using the same sandbox persona across cohorts

**Pitfall.** An Academy cohort inherits the sandbox persona from
the previous cohort instead of rotating.

**Sovereign cost.** Lab evidence cannot be reliably attributed to a
single candidate; Board of Examiners cannot ratify evidence.

**Corrective doctrine.** Sandbox personas are rotated per cohort;
they are minted at cohort open and revoked at cohort close. The
Instructor Guide §3 details the rotation schedule.

### 9.12 Pitfall 12 — Trusting a PACS.002 without verifying signature

**Pitfall.** An operator accepts a PACS.002 positive without
verifying the counterparty institution's signature chain.

**Sovereign cost.** A forged PACS.002 could trigger an APO
promotion on fraudulent evidence; the Bond Court has jurisdiction.

**Corrective doctrine.** Every counterparty PACS.002 must be
verified against the correspondent directory; the
`EvidenceBroker` performs this check; operators do not override it.

## 10. Exam Preparation Map

This section maps each topic to the learning outcomes, the mock-exam
sections, and the lab exercises. Candidates revising for the
written paper should use this map to ensure every outcome is
rehearsed against at least one exam item.

| Topic | Outcomes covered | Mock-exam sections | Lab exercises |
|-------|------------------|--------------------|---------------|
| 1. KoreNet.API | LO-CP-A-01, 02, 10 | A (Q1–Q6), B (S1) | L-01, L-02 |
| 2. LICK | LO-CP-A-03, 04 | A (Q7–Q10), C (I1) | L-03 |
| 3. KoreID & SovereignHeader | LO-CP-A-04, 05 | A (Q11–Q13), B (S2) | L-03 |
| 4. Entitlements & GatewayPolicyScope | LO-CP-A-05, 12 | A (Q14–Q16), B (S3) | L-04 |
| 5. APO Pipeline | LO-CP-A-01, 11, 14 | A (Q17–Q19), C (I2) | L-05 |
| 6. RailDispatcher | LO-CP-A-08 | A (Q20–Q22), B (S4) | L-06 |
| 7. ISO 20022 | LO-CP-A-07, 09 | A (Q23–Q25), C (I3) | L-07 |
| 8. Idempotency & Replay | LO-CP-A-11, 14 | B (S5), C (I4) | L-08 |
| 9. Compliance interlock | LO-CP-A-16 | B (S6), D (E1) | L-09 |
| 10. Sentinel interlock | LO-CP-A-06, 13 | B (S7), C (I5) | L-09 |
| 11. Active-active topology | LO-CP-A-10, 15 | B (S8), D (E2) | L-10 |
| Cross | LO-CP-A-17 | D (E3) | L-10 |

### 10.1 The FROZEN-with-external-authority lift pattern

The FROZEN-with-external-authority lift pattern is drawn directly
from §4.1.5 of this handbook and is mandatory to memorise for the
credential. The pattern is:

1. External authority issues a lift order (court order, central
   bank instruction, sovereign directive).
2. Sentinel case is annotated with the order.
3. `BreakGlassProcedure` is invoked with the order as sovereign
   justification.
4. Quorum signers approve (default 3 of 5).
5. `TransactionState` transitions from `FROZEN (12)` to the prior
   state captured on the case file.
6. Orchestration resumes from that state.
7. Honour Ledger records the lift.

There is no `LEGAL_HOLD` member on `TransactionState`. The enum is
0..12, `CREATED..FROZEN`.

## 11. Reading List

1. `docs/whitepapers/koreacademy.md` — Kore Academy charter.
2. `docs/whitepapers/korechain-certification.md` — KoreChain-DLT
   certification programme.
3. `docs/whitepapers/korenet-certification-roles.md` — Role families.
4. `docs/whitepapers/korenet-api.md` — KoreNet.API.
5. `docs/whitepapers/koreorchestrator.md` — KoreOrchestrator.
6. `docs/whitepapers/korevault.md` — KoreVault.
7. `docs/whitepapers/sentinel.md` — Sentinel.
8. `docs/whitepapers/lick.md` — LICK.
9. `docs/whitepapers/koreid.md` — KoreID.
10. `docs/whitepapers/kors-golive.md` — KORS.GoLive.
11. `docs/whitepapers/korenation.md` — Kore Nation constitutional.
12. `docs/whitepapers/paylockx.md` — PayLockX (escrow).
13. `docs/whitepapers/koretreasury.md` — KoreTreasury.
14. `docs/whitepapers/koresettlement.md` — KoreSettlement.
15. `docs/whitepapers/omniview.md` — Omnivision / UV.
16. `docs/whitepapers/korepulse.md` — KorePulse.
17. `docs/whitepapers/gbcc.md` — GBCC.
18. `docs/whitepapers/hummingbird.md` — Hummingbird.
19. ISO 20022 Universal Financial Industry Message Scheme, CBPR+ Usage
    Guidelines, current edition.
20. SWIFT Customer Security Controls Framework, current edition.
21. FATF Recommendation 16 — Wire Transfers.
22. PSD2 Directive (EU) 2015/2366 and EBA guidelines on SCA.
23. PSD3 draft and EBA consultation papers.
24. BIS CPMI-IOSCO Principles for Financial Market Infrastructures.
25. NIST SP 800-63-3 — Digital Identity Guidelines.
26. NIST SP 800-57 — Key Management Recommendations.
27. FIPS 140-3 — Security Requirements for Cryptographic Modules.
28. RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.
29. RFC 8259 — JSON.
30. RFC 7515 — JSON Web Signature (referenced for canonicalisation
    discipline, not as the signing scheme of LICK).
31. RFC 4122 — UUID (UETR is UUIDv4).
32. Kore Nation Bond of Honour template, `docs/whitepapers/koreacademy.md` §3.
33. Honour Ledger sovereign operating doctrine.
34. `Sentinel.Module/Enums/SentinelEnums.cs` — TransactionState enum.
35. `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs` — SentinelState enum.
36. `RailSync.Module/Services/UniversalVisibilityService.cs` — ApoState enum.

## 12. Appendix A — Canonical envelopes

### 12.1 A sample PACS.008 SubmissionEnvelope (illustrative shape)

The following is the canonical shape (names only) of a
`SubmissionEnvelope` emitted on the SWIFT rail. The envelope is
ISO 20022 CBPR+ conformant.

```
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>...</MsgId>
      <CreDtTm>...</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
      </SttlmInf>
      <InstgAgt>...</InstgAgt>
      <InstdAgt>...</InstdAgt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>...</InstrId>
        <EndToEndId>...</EndToEndId>
        <TxId>...</TxId>
        <UETR>...</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="GBP">...</IntrBkSttlmAmt>
      <ChrgBr>SHAR</ChrgBr>
      <Dbtr>...</Dbtr>
      <DbtrAgt>...</DbtrAgt>
      <CdtrAgt>...</CdtrAgt>
      <Cdtr>...</Cdtr>
      <RmtInf>...</RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>
```

The envelope is signed at the RailSync boundary with a LICK
signature before submission onto the SWIFT gPI pipeline.

### 12.2 A sample LICK envelope header set

```
X-LICK-Signature: base64(hmac-sha256(canonical_body, key_family))
X-LICK-Kid: lick-cp-2026Q2
X-LICK-Timestamp: 2026-04-20T12:45:00Z
X-LICK-Nonce: 7d0af3d7-ee9f-4f0b-9e74-2b3c1fbd4f20
X-Sovereign-Persona: persona:kn:corp-treasury:AB12C3
X-Sovereign-Device: device:korenet:issued:42fe
X-Sovereign-Policy-Hash: sha256:...
X-Sovereign-Origin: ZA
```

### 12.3 A sample PolicyDecision row

```
decision_id      | 3d8c9f6f-73d8-4b9e-8f6a-24b6b58aeb4f
envelope_uetr    | f81d4fae7dec11d0a76500a0c91e6bf6
persona_id       | persona:kn:corp-treasury:AB12C3
entitlement      | corp-treasury.initiate
rail             | SWIFT
corridor         | ZA-GB
decision         | admit
reason           | scope.admit
```

## 13. Appendix B — Sentinel states and transitions

### 13.1 TransactionState

```
CREATED        = 0     // envelope has entered the system
PENDING        = 1     // plan compiled
VALIDATED      = 2     // CBPR+ validated
AUTHORISED     = 3     // entitlement confirmed
IN_PROGRESS    = 4     // dispatch in flight
DISPATCHED     = 5     // envelope emitted on rail
ACKNOWLEDGED   = 6     // counterparty positive PACS.002
SETTLED        = 7     // terminal settlement anchored
CANCELLED      = 8     // client cancellation admitted
REJECTED       = 9     // counterparty negative PACS.002
STALLED        = 10    // timer escalation
DISPUTED       = 11    // post-settlement dispute
FROZEN         = 12    // external authority freeze
```

Permitted forward transitions:

- `CREATED → PENDING`
- `PENDING → VALIDATED`
- `VALIDATED → AUTHORISED`
- `AUTHORISED → IN_PROGRESS`
- `IN_PROGRESS → DISPATCHED`
- `DISPATCHED → ACKNOWLEDGED`
- `ACKNOWLEDGED → SETTLED`

Permitted side transitions:

- `IN_PROGRESS → STALLED` (timer)
- `STALLED → IN_PROGRESS` (recovery)
- `DISPATCHED → REJECTED` (negative ack)
- `* → CANCELLED` (client admissible before dispatch)
- `* → DISPUTED` (post-settlement)
- `* → FROZEN` (external authority)
- `FROZEN → prior` (external authority lift)

### 13.2 SentinelState

```
CASE_OPEN
CASE_REVIEW
CASE_ELEVATED
ESCALATED
REQUIRES_HUMAN
ERROR_REQUIRES_HUMAN
```

Tier escalation is the only mechanism by which human judgement
enters the pipeline. The gateway emits tier events and the Sentinel
chamber adjudicates.

## 14. Appendix C — Corridor manifest shape

The `CorridorManifest` is YAML and has the following canonical shape.

```
version: 2
jurisdiction:
  originator: ZA
  beneficiary: GB
rails:
  - SWIFT
  - RTGS
asset_classes:
  - FIAT
  - NCD
charge_bearer_policy:
  default: SHAR
  permitted:
    - SHAR
    - DEBT
    - CRED
entitlements_required:
  - corp-treasury.initiate
  - corp-treasury.settle
countersigners:
  - persona:kn:corridor-chamber:E1
  - persona:kn:corridor-chamber:E2
effective_from: 2026-01-01T00:00:00Z
effective_to: 2027-01-01T00:00:00Z
```

## 15. Appendix D — Reconciliation map

The Omnivision UV drift plane reconciles across the five ledger
layers:

| Layer | Source | Refresh cadence |
|-------|--------|-----------------|
| Primary | PostgreSQL primary in `korenetprod` | real-time |
| Mirror | PostgreSQL read replica | real-time (<1s) |
| Sentinel | Sentinel case store | event-driven |
| KoreChain | KoreChain anchors | quorum-finality |
| Observability | Observability platform | streaming |

Drift is measured per UETR and per compartment; the sovereign
threshold is zero material drift at end-of-day. Any residual drift
triggers a Sentinel `CASE_OPEN` and a reliability intervention.

## 16. Appendix E — Glossary (short form)

- **APO** — spendability pipeline (VISIBLE → DEPENDABLE →
  AVAILABLE → SPENDABLE).
- **CBPR+** — Cross-Border Payments and Reporting Plus.
- **EvidenceBroker** — signer and anchorer of evidence receipts.
- **FailClosed** — halt on any validation gap.
- **LICK** — HMAC-SHA256 signing envelope.
- **PACS** — Payment Clearing and Settlement (ISO 20022 messages).
- **PASA** — Payments Association of South Africa (rail node desk
  reference in the canonical ZAR corridor).
- **RailDispatcher** — deterministic rail-selection engine.
- **Sentinel** — monitoring chamber with `TransactionState` and
  `SentinelState` enums.
- **Sovereign Persona** — KoreID persona bound to a sovereign
  responsibility.
- **UETR** — Unique End-to-End Transaction Reference (UUIDv4).

## 17. Closing Statement

The Kore Academy Core Platform Associate handbook is the institutional
textbook for the first sovereign credential on the Core Platform
track. It is authored from the production codebase and from the
sovereign operating doctrine of the Kore Nation. Its reader, on
completing the assessment pack, emerges able to read the gateway,
orchestrator, vault, and rail-sync contracts and to contribute
responsibly to a sovereign corridor. The handbook is a living
reference; subsequent revisions will incorporate regulatory updates
and codebase changes in step with the Board of Examiners' sovereign
revision cadence.

The candidate, on completion of this handbook, is reminded that the
Bond of Honour is the governing undertaking of the sovereign
operator. The Bond is not a ceremonial observance; it is a
constitutional commitment to the discipline described in this text.
An operator who comprehends the content but does not embody the
Bond is not a sovereign operator and will be adjudicated as such by
the Bond Court.

The material in this handbook is dense by design. It is intended to
reward repeated reading and to be returned to after lab exercises
and after sitting the mock examination. The Associate who reads
this text once will pass; the Associate who reads it three times
will earn Distinction; the Associate who internalises every section
will be invited into the Practitioner pathway.

## 18. Appendix F — Extended module cross-references

### 18.1 KoreNet.API to KoreOrchestrator

Every admitted envelope is enqueued by the gateway onto the
orchestrator's intent topic. The topic is a sovereign event bus
backed by Azure Service Bus; ordering is preserved per UETR and
per corridor. The orchestrator consumes the topic via a Saga host
and emits state-transition events onto the Sentinel topic.

The contract between gateway and orchestrator is captured by the
`IntentEnvelope` shape. Fields are:

| Field | Type | Purpose |
|-------|------|---------|
| `uetr` | char(36) | End-to-end reference |
| `persona` | KoreID | Requesting persona |
| `entitlement` | varchar | Resolved entitlement |
| `rail_hint` | enum | Requested rail |
| `corridor` | varchar | Corridor code |
| `amount_minor` | int8 | Minor units |
| `currency` | char(3) | ISO 4217 |
| `charge_bearer` | enum | CBPR+ charge bearer |
| `originator` | jsonb | Originator tree |
| `beneficiary` | jsonb | Beneficiary tree |
| `intermediary_chain` | jsonb | Optional intermediaries |
| `policy_hash` | bytea(32) | Policy hash seen |
| `evidence_hash` | bytea(32) | Pre-computed evidence hash |

### 18.2 KoreOrchestrator to RailSync

The orchestrator dispatches to RailSync via the `DispatchRequest`
contract. Fields:

| Field | Type | Purpose |
|-------|------|---------|
| `uetr` | char(36) | UETR |
| `rail` | enum | Chosen rail |
| `envelope_body` | bytea | PACS.008 body |
| `corridor` | varchar | Corridor code |
| `policy_hash` | bytea(32) | Policy hash |
| `plan_id` | UUIDv4 | Orchestration plan |

### 18.3 RailSync to KoreVault

The RailSync settlement side signals APO promotions to KoreVault via
the `ApoPromotionRequest`:

| Field | Type | Purpose |
|-------|------|---------|
| `uetr` | char(36) | UETR |
| `compartment_id` | varchar | Compartment |
| `from_state` | enum | ApoState from |
| `to_state` | enum | ApoState to |
| `evidence_ref` | varchar | Evidence reference |
| `node_desk_attested` | boolean | PASA crossing confirmed |

### 18.4 All modules to Sentinel

Every module emits Sentinel case events on material transitions.
The canonical event is `SentinelTierEvent`:

| Field | Type | Purpose |
|-------|------|---------|
| `case_id` | UUIDv4 | Sentinel case |
| `uetr` | char(36) | UETR |
| `from_tier` | enum | SentinelState from |
| `to_tier` | enum | SentinelState to |
| `reason` | varchar | Sovereign reason |
| `signed_by` | KoreID | Signing persona |

## 19. Appendix G — Extended worked exemplar set

### 19.1 Exemplar 6 — Corridor manifest hot-reload mid-flight

**Scenario.** A corridor manifest is updated (for example, a new
counterparty certificate is registered) while several envelopes are
in flight. The `CorridorResolver` hot-reloads the manifest; in-flight
envelopes continue under their admitted scope; newly ingressing
envelopes see the new manifest.

**Actors.** Corridor Chamber, gateway `CorridorResolver`, in-flight
envelopes.

**Step-by-step narrative.**

1. Corridor Chamber ratifies an updated manifest.
2. The manifest is published; `CorridorResolver` picks up the update
   on the hot-reload cadence (default 30s).
3. In-flight envelopes that have already been admitted continue
   under their admitted scope (the policy hash of their admission
   is recorded on the `gw_policy_decision` row).
4. Newly ingressing envelopes see the new manifest and resolve
   against it.
5. Observability records a manifest version transition event.

**Evidentiary artefacts.** Manifest version transition event,
observability dashboard excerpt.

### 19.2 Exemplar 7 — Rate-limit breach and KorePulse back-pressure

**Scenario.** A sovereign client exceeds its rate-limit envelope
under a burst of retries. The `RateLimiter` returns
`429 Too Many Requests` with `policy.rate_exceeded` and emits a
KorePulse back-pressure signal.

**Actors.** Sovereign client, gateway `RateLimiter`, KorePulse,
Sentinel.

**Step-by-step narrative.**

1. Client issues envelopes at a cadence exceeding its tokens.
2. `RateLimiter` exhausts the token bucket.
3. Gateway returns `429` with `policy.rate_exceeded`.
4. KorePulse emits `BACKPRESSURE.ACTIVE`.
5. Sentinel opens a case at `CASE_OPEN` tier.
6. Reliability chamber reviews; if the client is still within
   sovereign tolerance, the case closes; if not, the persona is
   throttled.

### 19.3 Exemplar 8 — Active-active regional failover

**Scenario.** The primary region is declared degraded by the Traffic
Manager sovereign health probe. The active-active topology shifts
ingress to the secondary region.

**Actors.** Traffic Manager, `akskoreneet` secondary, Reliability
chamber.

**Step-by-step narrative.**

1. Health probe fails on primary.
2. Traffic Manager shifts ingress.
3. Secondary region serves. In-flight envelopes on the primary are
   drained; new envelopes land on the secondary.
4. Reliability chamber confirms the region switch on the
   observability dashboard.
5. A Sentinel case is opened at `CASE_OPEN`, tracking the failover.
6. Recovery: primary region re-armed; ingress re-balanced.

### 19.4 Exemplar 9 — CBPR+ validation failure at orchestrator

**Scenario.** An envelope admitted by the gateway fails the CBPR+
usage-guideline validation at the orchestrator
`EvidenceBroker` step.

**Actors.** Orchestrator, `EvidenceBroker`, sovereign client.

**Step-by-step narrative.**

1. Envelope admitted at gateway, `TransactionState=CREATED (0)`.
2. Orchestrator compiles plan, `PENDING (1)`.
3. `EvidenceBroker` validates against CBPR+ — finds a missing
   intermediary chain field.
4. The envelope does not transition to `VALIDATED (2)`; orchestrator
   emits a `VALIDATION_FAILED` Sentinel event at `CASE_OPEN`.
5. Orchestrator emits a cancellation; `TransactionState=CANCELLED (8)`.
6. Client is notified with a sovereign reason code.

### 19.5 Exemplar 10 — Hub node connectivity drill

**Scenario.** Reliability chamber drills the hub node connectivity
path during a sandbox window.

**Actors.** Reliability chamber, `HubNodeConnector`, sandbox corridor.

**Step-by-step narrative.**

1. Drill scheduled for sandbox corridor.
2. `HubNodeConnector.ProbeApproval` exercised with a synthetic
   transaction.
3. Approval event observed on the observability dashboard.
4. APO promotion recorded in the sandbox ledger.
5. Drill closed with an evidence excerpt appended to the
   reliability chamber log.

## 20. Appendix H — Additional pitfalls

### 20.1 Pitfall 13 — Embedding fee logic in the gateway response

An operator embeds fee calculation inside the gateway's
`/v1/transfers/initiate` response path. The response drifts from
the authoritative fee stream held by KoreTreasury; reconciliation
is broken. Corrective doctrine: fees are the province of
KoreTreasury and surface through the orchestrator; the gateway
response carries only the authenticated acknowledgement.

### 20.2 Pitfall 14 — Storing LICK keys on operator workstations

Operator workstations must not store LICK keys. Keys are
HSM-backed in Azure Key Vault; the signer surface is exposed via
HSM-bound handles, not exportable bytes. Corrective doctrine: use
the sovereign client SDK which binds to HSM; never export key
material.

### 20.3 Pitfall 15 — Using wall-clock time for replay defence

Some clients use local wall-clock time for the `X-LICK-Timestamp`
header. If the workstation clock drifts beyond the 5-minute
window, every request is rejected. Corrective doctrine: bind the
SDK to NTP-synced time; observe drift; alert on divergence.

### 20.4 Pitfall 16 — Trusting CORS to replace LICK

A front-end developer believes cross-origin resource sharing
(CORS) rules are a substitute for LICK signatures. They are not;
CORS is a browser-side protection and is irrelevant to the
sovereign signing envelope. Corrective doctrine: LICK is
mandatory; CORS is a browser concern.

### 20.5 Pitfall 17 — Assuming rail availability across corridors

An operator assumes that because SWIFT is available for
`ZA-GB`, it is also available for `ZW-ZA`. The corridor manifest
is the authority; `ZW-ZA` may be RTGS-only for asset-class FIAT.
Corrective doctrine: always consult the `CorridorManifest`.

## 21. Appendix I — Extended regulatory sovereign interpretation

### 21.1 ISO 20022 CBPR+ — sovereign interpretation

The Kore Nation treats CBPR+ as the binding usage-guideline for
cross-border SWIFT traffic. Every PACS.008 envelope emitted is
CBPR+ conformant; PACS.009 (bank-to-bank) usage follows the
CBPR+ corresponding guidance when a corridor escalates to
bank-to-bank relaying. The sovereign interpretation beyond the
guideline is that field population must be *exhaustive*: any
optional field that is applicable must be populated. The
gateway's `EvidenceBroker` enforces this posture with a policy
hash baked into the corridor manifest.

### 21.2 SWIFT CSCF — sovereign interpretation

SWIFT CSCF controls are satisfied at the institution's highest
sovereign tier. Kore Nation adds tier-one controls beyond
CSCF — operator personas are bound to the Bond of Honour,
persona-device bindings are continuous, and every CSCF control
breach opens a Sentinel case rather than a ticket.

### 21.3 FATF Rec 16 — sovereign interpretation

FATF Recommendation 16 is interpreted in the Kore Nation as
requiring a complete originator and beneficiary attribution chain
on every transfer. The sovereign interpretation extends this to
include the full persona identity of the originator's operator
(bound to the LICK envelope) and the corridor certificate of the
counterparty institution.

### 21.4 PSD2 / PSD3 — sovereign interpretation

The PSD2 and PSD3 strong-customer-authentication regime is
satisfied by the LICK envelope plus KoreID persona certificate
plus behavioural binding (device, geographic origin, cadence). The
sovereign interpretation treats SCA as continuous posture: a
persona that behaves anomalously is tiered on Sentinel even where
every individual request is SCA-compliant.

### 21.5 BIS PFMI — sovereign interpretation

The BIS Principles for Financial Market Infrastructures are
interpreted as defining the sovereign operating discipline of the
rail infrastructure. Principle 3 (framework for risk management)
corresponds to the Sentinel tier-escalation discipline. Principle
17 (operational risk) corresponds to the reliability chamber's
end-to-end monitoring. Principle 23 (disclosure) corresponds to
the evidence chain published on KoreChain.

### 21.6 NIST SP 800-63-3 — sovereign interpretation

The sovereign interpretation of NIST SP 800-63-3 is that Identity
Assurance Level (IAL), Authenticator Assurance Level (AAL), and
Federation Assurance Level (FAL) are continuous postures. A
KorePassport at `CitizenOnly` tier carries a known AAL; an
operator may not act against a sovereign entitlement that
requires a higher AAL without first escalating the passport.

### 21.7 FIPS 140-3 — sovereign interpretation

FIPS 140-3 module validation is the floor for cryptographic
modules used by the Kore Nation. HSM key families that are not
FIPS-validated may not be registered in the `KeyFamilyRegistry`
for sovereign use.

## 22. Appendix J — Canonical reconciliation walk-through

### 22.1 End-of-day reconciliation

The end-of-day reconciliation walk is performed by the
Omnivision UV drift plane against the five ledger layers. The
canonical walk is:

1. Primary database snapshot taken at `T-0` (end-of-day).
2. Mirror snapshot taken at `T+1s`.
3. Sentinel store snapshot taken at `T+2s`.
4. KoreChain anchors up to `T-0` collected.
5. Observability platform materialised view as of `T-0`.
6. UV computes per-UETR drift across layers.
7. Any residual drift emits a `CASE_OPEN` on Sentinel.

### 22.2 Zero-drift posture

The sovereign threshold is zero material drift at end-of-day.
"Material" is defined as any drift that would change either the
`TransactionState` or the `ApoState` on any UETR. Non-material
drift (for example, a cosmetic field on observability) is
tolerated subject to a reliability-chamber review.

### 22.3 Drift resolution

Drift resolution is by Reliability chamber escalation. A drift
that is caused by a lost anchor event is re-anchored under a
recovery envelope; a drift that is caused by a Sentinel case
mis-close is re-opened for adjudication.

## 23. Appendix K — Observed anti-patterns during Associate cohorts

The following anti-patterns have been observed during previous
Associate cohorts. They are documented here so candidates can
recognise and reject them during lab work.

### 23.1 Hand-crafting envelopes by concatenation

Some candidates hand-craft JSON envelopes by string concatenation
and are surprised when the signature fails. The cause is almost
always whitespace or UTF-8 normalisation drift. The remedy is to
use the sovereign client SDK's canonicaliser.

### 23.2 Copy-pasting UETR from previous envelopes

Some candidates copy a UETR from a previous envelope and reuse
it. The idempotency store then returns the original response and
the candidate believes the new envelope was accepted. The remedy
is to generate a fresh UUIDv4 UETR per envelope.

### 23.3 Treating `CANCELLED (8)` as a success state

Some candidates treat `CANCELLED (8)` as a success. It is not;
cancellation is a terminal adverse state. The remedy is to
understand that success is `SETTLED (7)`.

### 23.4 Mis-reading the ApoState axis

Some candidates conflate the APO axis (custody) with the
`TransactionState` axis (transaction lifecycle). The two axes are
orthogonal; a transaction can be `ACKNOWLEDGED (6)` while the
corresponding compartment is still at `ApoState.DEPENDABLE (1)`.
The remedy is to study §4.3.5 and §5.1 repeatedly.

### 23.5 Misinterpreting the hub-node probe

Some candidates believe the hub-node probe is a ping of the
rail counterparty. It is not; it is a confirmation that the PASA
rail node desk has actually crossed and that UETR approval
visibility has been observed.

## 24. Appendix L — Cohort pace guidance

The Associate programme is a 6-week intensive (or 12-week
extended evening) schedule. The indicative pace is:

| Week | Focus | Handbook coverage | Lab coverage |
|------|-------|-------------------|--------------|
| 1 | Orientation and gateway | §3–§4.1 | Pre-flight + L-01 |
| 2 | LICK and KoreID | §4.5 | L-02, L-03 |
| 3 | Entitlements and corridor | §4.1, §7.5 | L-04 |
| 4 | Orchestrator and APO | §4.2, §4.3 | L-05, L-06 |
| 5 | RailSync and evidence | §4.4, §5.1 | L-07, L-08 |
| 6 | Integration and assessment | §5, §8 | L-09, L-10 |

Each week closes with a self-study brief derived from §10.

## 25. Appendix M — Advisory reading beyond the syllabus

The following advanced readings are not required for the
Associate credential but are strongly commended to candidates
who plan to advance to Practitioner.

- SWIFT gpi Tracker API documentation (latest).
- BIS report on cross-border payments (latest).
- FSB report on correspondent banking relationships (latest).
- IMF FinTech Notes on CBDC interoperability.
- Kore Nation internal reliability reviews (Board-of-Reliability
  reading room).

The Associate is invited but not required to engage with these
materials before the credential is awarded.

## 26. Appendix N — Glossary (long form)

- **Active-Active Topology.** Regional AKS clusters serving
  ingress simultaneously under a Traffic Manager sovereign
  health-probe. The Kore Nation posture is that no single region
  is a sovereign point of failure.
- **APO Pipeline.** The four-state custody spendability machine
  `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`. Published by the
  `ApoState` enum in
  `RailSync.Module/Services/UniversalVisibilityService.cs`.
- **Bond of Honour.** The sovereign undertaking countersigned by
  every Kore Nation operator. Breaches are adjudicated by the
  Bond Court.
- **BreakGlassProcedure.** The quorum-gated override sequence
  registered with Sentinel. Default quorum 3 of 5.
- **CBPR+.** Cross-Border Payments and Reporting Plus — the
  ISO 20022 usage guideline governing cross-border SWIFT traffic.
- **Corridor Chamber.** The sovereign chamber that ratifies
  corridor manifests.
- **CorridorManifest.** The YAML-declared jurisdiction, rail, and
  asset-class triple bundle consulted by the gateway and
  orchestrator.
- **EvidenceBroker.** The sole authorised signer of evidence
  receipts in the platform. Anchors to KoreChain.
- **FailClosedInterceptor.** The ASP.NET Core middleware at
  position zero of the gateway pipeline.
- **GatewayPolicyScope.** The triple (entitlement, rail, corridor)
  resolved on every ingress.
- **GatewayTelemetry.** OpenTelemetry span set emitted by the
  gateway.
- **HubNodeConnector.** The RailSync subsystem that maintains
  connectivity to rail hub nodes required for UETR approval
  visibility.
- **Honour Ledger.** The sovereign record of operator conduct.
- **IdempotencyTicket.** The deterministic de-dup handle.
- **KoreChain.** The sovereign chain to which evidence anchors
  land.
- **KoreID.** The sovereign identity plane.
- **KoreNet.API.** The sovereign front door (gateway).
- **KoreOrchestrator.** The command surface of the Kore Nation.
- **KoreVault.** The sovereign custody engine.
- **KorePassport.** A verifiable sovereign credential bound to a
  persona and device.
- **LICK.** The HMAC-SHA256 signing envelope.
- **PACS.008.** The ISO 20022 cross-border credit transfer
  message.
- **PACS.002.** The ISO 20022 payment status report.
- **PASA.** The reference payments association whose rail node
  desk crossing is the canonical gate for APO AVAILABLE promotion.
- **RailDispatcher.** The deterministic rail-selection engine.
- **RailSync.** The settlement plane.
- **ReplayLedger.** The append-only record of envelope replays.
- **Sentinel.** The monitoring chamber.
- **SentinelState.** The tier-escalation enum
  (`CASE_OPEN..ERROR_REQUIRES_HUMAN`).
- **SovereignHeader.** The signed request header.
- **SubmissionEnvelope.** The signed ISO 20022 framing emitted
  onto a rail.
- **TransactionState.** The per-transaction state enum (0..12,
  `CREATED..FROZEN`).
- **UETR.** The UUIDv4 Unique End-to-End Transaction Reference.
- **UV / Omnivision.** The drift plane reconciling the five
  ledger layers.

## 27. Appendix O — Hand-examination checklist

At the end of the course the candidate should, without
consulting notes, be able to perform the following hand
examinations on a sovereign artefact presented to them:

1. Identify the `X-LICK-Signature` header.
2. Identify the `kid` in the `X-LICK-Kid` header.
3. Recognise the UETR in either 36-char or 32-char form.
4. Recognise a CBPR+-conformant PACS.008 envelope shape.
5. Recognise a PACS.002 positive acknowledgement.
6. Identify the `TransactionState` value from a Sentinel event.
7. Identify the `SentinelState` tier from an event.
8. Identify the `ApoState` from a vault ledger snapshot.
9. Read a `gw_policy_decision` row and identify the triple.
10. Read a `ReplayLedger` row and identify the witness.
11. Identify a corridor manifest version.
12. Identify a `BreakGlassProcedure` invocation on an audit row.
13. Identify a `FROZEN` lift on a case file.
14. Recognise an idempotency match response.
15. Recognise a rate-limit breach response.

The hand-examination checklist is rehearsed in Lab L-01 and is
tested under Mock Exam Section C (Artefact Inspection).

## 28. Appendix P — Sample corridor manifest library

The following is a curated list of canonical corridors commonly
exercised during Associate labs. Candidates are expected to be
familiar with their shape.

| Corridor | Rails permitted | Asset classes | Notes |
|----------|-----------------|---------------|-------|
| ZA-GB | SWIFT | FIAT | ZAR→GBP corporate treasury |
| GB-ZA | SWIFT | FIAT | GBP→ZAR inbound |
| ZA-ZA | RTGS | FIAT | Domestic ZAR RTGS |
| EU-EU | RTGS (TARGET2) | FIAT | EU domestic |
| US-US | RTGS (Fedwire) | FIAT | US domestic — entitlement-gated |
| ZA-ZW | SWIFT, RTGS | FIAT | Bank ABC Zimbabwe nostro |
| EU-ZA | SWIFT | FIAT | EUR→ZAR inbound |
| ZA-EU | SWIFT | FIAT, NCD | ZAR→EUR outbound |
| CBDC-ZA | CBDC | FIAT | Sovereign CBDC pilot |
| BTC-FIAT-ZA | Bitcoin–Fiat relay | CRYPTO, FIAT | Sovereign relay |

## 29. Appendix Q — Handbook revision history

| Revision | Date | Summary |
|----------|------|---------|
| 001 | Associate inaugural edition | Initial authoring per `docs/whitepapers/build/courses/AUTHORING_BRIEF.md` |

Subsequent revisions are ratified by the Board of Examiners (Core
Platform chamber) and recorded here with the rationale. This
handbook is a living document and will be revised as the
production codebase and regulatory environment evolve.
