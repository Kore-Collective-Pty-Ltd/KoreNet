# Kore Academy — Core Platform — Practitioner (KN-P-CP) — Student Handbook

## 1. Abstract

This handbook is the institutional textbook of the Kore Academy Core Platform
Practitioner credential (`KN-P-CP`, reference `KN-CM-KA-CP-P-001`). It carries
the doctrinal weight of the sovereign gateway plane of the Kore Nation. The
reader completing this handbook in full is equipped to pilot, without
supervision, the LICK-signed ingress surface of `KoreNet.API`, the saga engine
of `KoreOrchestrator`, the institutional custody of `KoreVault`, the APO
spendability pipeline of `RailSync`, and the HMAC-SHA256 envelope discipline of
`LICK`. The handbook is written from the production codebase of the Kore
Collective (Pty) Ltd (Reg. 2020/118214/07) and from the sovereign operating
doctrine authored by the Kore Society Sovereign DAO Cooperative.

The Practitioner level is the operational authority level of the Core Platform
track. It sits between the Associate (doctrinal grounding) and the Engineer
(subsystem design authority). A Practitioner is not yet authorised to
re-architect the gateway, but is fully authorised to dispatch, arbitrate, and
close corridor transactions end-to-end under real regulatory pressure. This
handbook prepares the candidate for that authority by teaching the module
surfaces, the doctrinal commitments, and the sovereign defence posture that
must accompany every sovereign hop.

The handbook is dense by design. Its sections are numbered, its tables are
operational, its code blocks are real, and its worked exemplars are
reproducible on a sandbox corridor. Every anchor module is treated on its own
terms — purpose and charter, subsystems and named components, data model with
concrete field inventory, public interfaces with real paths, state machines
with real enum values, security posture with STRIDE analysis and regulatory
anchors, and operational posture with SLAs and runbook pointers. Cross-module
flows are narrated with timing and failure branches. Regulatory anchors are
mapped to the pillars they enforce. A full concept catalogue closes the loop
on every canonical concept listed in the track register.

The handbook is to be read linearly at first, then repeatedly as a reference
during the ten lab weeks. The candidate is expected to finish the handbook
with fifteen `EvidenceBroker` packs, ten `ReplayLedger` anchors, and a signed
Bond of Honour counter-signature in their enrolment jacket. Anything less is
not a Practitioner.

## 2. Sovereign Pillars

1. **Fail-closed ingress** — nothing spends without a LICK-signed envelope,
   a KoreID persona, and a corridor-valid entitlement.
2. **APO spendability ladder** — `VISIBLE → DEPENDABLE → AVAILABLE →
   SPENDABLE`; no balance skips a state, no balance regresses without a
   signed intervention.
3. **Rail dispatcher supremacy** — `RailDispatcher` alone selects rails;
   Practitioners propose, the dispatcher decides.
4. **Entitlement-aware gateway** — `GatewayPolicyScope` triple
   `(entitlement, rail, corridor)` gates every ingress.
5. **Evidence brokerage** — `EvidenceBroker` pack closes every corridor;
   partial packs do not close.
6. **Active-active sovereignty** — `ActiveActiveTopology` across
   `akskoreneet` regional clusters under sovereign health probes.
7. **Replay as a right** — `ReplayLedger` discipline is absolute; every
   envelope is reconstructable bit-identically.
8. **Honour over throughput** — the Bond of Honour outranks the SLA.

## 3. Historical & Doctrinal Context

### 3.1 Why the Kore Nation authored its own sovereign gateway

The Kore Nation was constituted to settle cross-border institutional value at
sovereign scale — SWIFT rails, RTGS corridors, CBDC relays, and a
cross-ledger Bitcoin–Fiat bridge — with evidentiary integrity that meets or
exceeds the Bank for International Settlements *Principles for Financial
Market Infrastructures* (PFMI). The sovereign founders rejected the
prevailing pattern of re-using a correspondent bank's own gateway for three
reasons. First, no correspondent-bank gateway enforces a LICK-grade
fail-closed posture; every one of them ships with at least one "convenience
exception" documented in its customer security manual, and every one of them
logs that exception in a correspondent-side ledger outside the sovereign's
control. Second, no correspondent-bank gateway emits a multi-layer
`EvidenceBroker` pack with a KoreChain double-anchor; the best of them emit a
PACS.002 acknowledgement and an MT900, and offer no cryptographic binding
between the two. Third, no correspondent-bank gateway honours a Bond of
Honour counter-signature as a sovereign instrument; they treat such
signatures as ornaments. The Kore Nation therefore authored `KoreNet.API` as
the *only* lawful ingress plane into its platform, with the doctrinal
commitment that no instruction enters the Kore Nation outside it.

The second doctrinal choice was to author the APO spendability pipeline at
the custody plane (`KoreVault` / `RailSync`) rather than in a downstream
reconciliation job. In the prevailing pattern, "availability" is a flag
toggled after the correspondent bank clears; in the Kore Nation pattern,
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` is a four-state machine
with signed transitions, every transition accompanied by the evidence that
licences it, and every evidence fragment anchored on KoreChain. This
posture was reinforced after the PASA settlement incident of 2023, in which
a competing platform posted a balance as "available" before the Payments
Association of South Africa node desk had crossed the settlement, and had
to reverse a nine-figure inventory move under a regulator observer. No
such reversal is lawful under the Kore Nation pattern because the APO
state cannot be promoted without the PASA node-desk crossing evidence.

The third doctrinal choice was to author the saga layer (`KoreOrchestrator`)
as the *only* lawful authority for multi-step corridor instructions, with
every compensating step authored up-front, every saga LICK-signed, and every
saga subject to Sentinel's dual-enum state model. The saga layer replaces
the older "transaction table" pattern, in which partial failures were
resolved by a nightly sweeper; sweeper-resolved incidents are
indistinguishable from sovereign crises, and the Kore Nation cannot
tolerate that ambiguity.

### 3.2 The sovereign posture — fail-closed, evidence-heavy, quorum-gated

Three words summarise the Core Platform posture. *Fail-closed* means the
platform halts and emits when any validation step fails, rather than
continuing. *Evidence-heavy* means the platform refuses to close a corridor
instruction without the full `EvidenceBroker` pack, including the KoreChain
inclusion proof. *Quorum-gated* means every override is a quorum decision
recorded in the `SentinelIntervention` ledger. These three words govern
every line of gateway code, every saga step, every vault release, every
RailSync broadcast, and every LICK signature.

The Practitioner inherits these three words as personal commitments. A
Practitioner who reroutes a fail-closed event to a success branch is a Bond
Court defendant. A Practitioner who closes a corridor instruction without
an `EvidenceBroker` pack is a Bond Court defendant. A Practitioner who
executes an override without quorum authority is a Bond Court defendant.
These are sovereign commitments, not guidelines.

### 3.3 Failure modes the Core Platform is constitutionally designed to guard against

- **Replay** — an attacker attempts to re-submit a valid signed envelope.
  The `ReplayLedger` rejects the duplicate; the `IdempotencyTicket`
  de-duplicates the dispatch; the `FailClosedInterceptor` emits
  `policy.denied` with the replay reason; Sentinel opens a dossier.
- **Stale LICK** — an operator signs with a rotated key. The LICK envelope
  verification fails at the gateway; the envelope is rejected; the KoreID
  persona is notified; the Sovereign Examinations Board is notified if the
  operator is a credentialed Practitioner.
- **Entitlement mis-binding** — an operator attempts to dispatch on a rail
  their KoreID persona is not entitled to. The `GatewayPolicyScope` triple
  fails; the envelope is rejected; Sentinel opens a dossier; the
  Practitioner's enrolment jacket is reviewed.
- **Corridor drift** — a corridor manifest is mutated without the
  Convenor's counter-signature. The mutation is rejected; the manifest
  snapshot is preserved; the author is referred to the Bond Court.
- **APO premature promotion** — a balance is promoted from `AVAILABLE` to
  `SPENDABLE` without the PASA node-desk crossing evidence. The promotion
  is rejected; OmniView drift vector rises above zero; RailSync halts the
  corridor.
- **Evidence gap** — a corridor instruction is closed without a KoreChain
  inclusion proof. The closure is rejected; the instruction is reopened;
  the evidence is demanded.
- **Regional partition** — the `akskoreneet` primary region is partitioned
  from the sovereign secondary. The Azure Traffic Manager health probe
  demotes the primary; the secondary promotes; UETR continuity is
  preserved; the `IdempotencyTicket` de-duplicates the cross-region
  retransmission.
- **Insider abuse** — an operator attempts to suppress a fail-closed
  event. The `FailClosedInterceptor` cannot be suppressed at the
  middleware layer; the suppression attempt is logged in
  `GatewayTelemetry` with a `suppression.attempted` tag; Sentinel opens a
  `BondCourtDossier`.
- **Regulatory observer intervention** — a regulator enters the
  corridor observer role. The corridor enters
  `SentinelState.REGULATOR_OBSERVING`; no corridor close is permitted
  without the observer's counter-signature; all `EvidenceBroker` packs
  are mirrored to the observer.
- **Sovereign crisis mid-sitting** — the Kore Nation declares a sovereign
  crisis while a candidate is in examination. The candidate's sitting is
  suspended; their partial evidence is sealed under KoreChain; their
  re-examination is scheduled by the Sovereign Examinations Board.

### 3.4 The sovereign operator covenant — why the Practitioner exists

The Kore Nation does not run on software alone. Every sovereign
subsystem documented in this handbook — `KoreNet.API`,
`KoreOrchestrator`, `KoreVault`, `RailSync`, `LICK` — is operated by a
named human under a named commitment. The Practitioner credential is the
formal definition of that human and that commitment at the operational
authority level. The covenant is four-fold:

1. **The Practitioner is the ingress.** No instruction enters the Kore
   Nation without passing through a Practitioner's console; no envelope
   is signed by an anonymous pipeline; no corridor is arbitrated by a
   daemon alone.
2. **The Practitioner defends the evidence.** Every `EvidenceBroker` pack
   is composed under a Practitioner's authority; every KoreChain anchor
   is witnessed; every OmniView drift vector is reconciled by the same
   Practitioner who dispatched the envelope, or by the Practitioner who
   relieves them on watch.
3. **The Practitioner is accountable to the Bond of Honour.** The
   credential is counter-signed into the Honour Ledger at issuance; a
   breach is heard by the Bond Court; a revocation is anchored in the
   same ledger that anchored the enrolment.
4. **The Practitioner is revocable.** The credential is not a
   perpetuity. It expires at twenty-four months, it may be suspended on
   an incident, and it may be revoked on an Honour breach. This is a
   sovereign feature, not an administrative convenience.

### 3.5 Why the Practitioner sits between Associate and Engineer

The Associate credential is doctrinal literacy. A credentialed Associate
can read an `EvidenceBroker` pack, explain the APO pipeline in
sovereign prose, and describe the `FailClosedInterceptor` pipeline
without piloting it. The Engineer credential is subsystem design
authority. A credentialed Engineer can re-architect a gateway middleware,
propose a new APO evidence class, and sign off on a `CorridorManifest`
schema change. The Practitioner sits between them.

A Practitioner may dispatch. A Practitioner may arbitrate. A
Practitioner may close. A Practitioner may escalate. A Practitioner may
counter-sign another Practitioner's `BondCourtDossier`. A Practitioner
may not re-architect, may not author a manifest schema change, and may
not sign off on a new APO evidence class. Those authorities belong to
the Engineer and the Architect.

This boundary is a sovereign boundary. A Practitioner who exceeds it is
not promoted; they are referred. A Practitioner who stays inside it and
acquits their watch is promoted on merit.

## 4. Module Deep-Dive

The five anchor modules of the track are treated on their own terms. The
section numbering follows AUTHORING_BRIEF §4.2: `4.x.1 Purpose`,
`4.x.2 Subsystems`, `4.x.3 Data model`, `4.x.4 Public interfaces`,
`4.x.5 State machines`, `4.x.6 Security posture`, `4.x.7 Operational
posture`.

### 4.1 KoreNet.API — sovereign gateway for institutional transfer orchestration

#### 4.1.1 Purpose & charter

`KoreNet.API` is the sovereign front door of the Kore Nation. It is the only
authorised ingress plane through which any regulated instruction — fiat
transfer, crypto swap, escrow arming, vault extraction, genesis activation —
may lawfully enter the platform. It owns the LICK-signed ingress surface, the
KoreID persona certificate verification, the corridor policy evaluation, the
rail dispatcher handoff, and the OmniView-visible `GatewayTelemetry` span.
It does not execute business logic itself; it authenticates, authorises,
normalises, routes, and attests.

The module's constitutional mandate is a single sentence: *no instruction
enters the Kore Nation without a LICK-signed envelope, a KoreID persona, and
a corridor-valid entitlement.* Every architectural decision inside the
module is derived from that sentence.

#### 4.1.2 Subsystems and named components

1. **`SovereignHeaderBinder`** — binds persona, device, policy hash and
   replay nonce into the `SovereignHeader` that every downstream hop
   propagates.
2. **`LickEnvelopeVerifier`** — verifies the HMAC-SHA256 signature on the
   envelope against the Azure Key Vault `koreconfigsa`
   `KORE-LICK-HMAC-KEY` family.
3. **`KoreIdPersonaResolver`** — resolves the persona certificate from the
   KoreID plane and binds its entitlement set to the envelope.
4. **`GatewayPolicyScopeEvaluator`** — evaluates the
   `(entitlement, rail, corridor)` triple against the live
   `CorridorManifest`.
5. **`FailClosedInterceptor`** — ASP.NET Core middleware that halts on any
   validation gap and emits a `policy.denied` event on KorePulse.
6. **`IdempotencyTicketIssuer`** — issues the deterministic de-dup ticket
   keyed by `(UETR, corridor, envelope-hash)`.
7. **`RailDispatcherAdapter`** — hands off the envelope to the
   `RailDispatcher` downstream.
8. **`GatewayTelemetryEmitter`** — emits the canonical OpenTelemetry span
   with the sovereign tags.
9. **`ReplayLedgerAdapter`** — writes the envelope into the append-only
   replay ledger.
10. **`EvidenceBrokerDispatcher`** — dispatches the envelope to the
    evidence broker for chain assembly.
11. **`SignalRTransferHub`** — pushes the envelope lifecycle into the
    operator console (`TransferHub.cs`).
12. **`ActiveActiveRegionResolver`** — resolves the serving region based
    on the Azure Traffic Manager health probe.

#### 4.1.3 Data model — concrete field inventory

The gateway persists four canonical entities into `Fabric.Data`.

**`GatewayEnvelope`**

| Column | Type | Retention | Notes |
|---|---|---|---|
| `EnvelopeId` | UUIDv4 | Forever | Primary key; equal to the envelope's `UETR`. |
| `SignatureFingerprint` | `bytea(32)` | Forever | SHA-256 over the LICK signature. |
| `PersonaId` | UUIDv4 | Forever | KoreID persona identifier. |
| `EntitlementSet` | `text[]` | Forever | Canonical entitlement strings. |
| `RailRequested` | `text` | Forever | Requested rail (SWIFT, RTGS, CBDC, BTC-FIAT). |
| `CorridorId` | `text` | Forever | Corridor manifest entry reference. |
| `SubmittedAt` | `timestamptz` | Forever | Envelope submission timestamp. |
| `VerifiedAt` | `timestamptz` | Forever | Post-verification timestamp. |
| `DispatchedAt` | `timestamptz` | Forever | Hand-off to RailDispatcher. |
| `ClosedAt` | `timestamptz` | Forever | Closure timestamp. |
| `OutcomeCode` | `text` | Forever | `ACCEPTED | POLICY_DENIED | REPLAY_REJECTED | CORRIDOR_MANIFEST_MISMATCH`. |

**`ReplayLedgerEntry`**

| Column | Type | Retention | Notes |
|---|---|---|---|
| `LedgerId` | UUIDv4 | Forever | Primary key. |
| `EnvelopeId` | UUIDv4 | Forever | Foreign key to GatewayEnvelope. |
| `Nonce` | `bytea(24)` | Forever | Sovereign replay nonce. |
| `ObservedAt` | `timestamptz` | Forever | First observation timestamp. |
| `DuplicateOf` | UUIDv4 | Forever | Set when the entry is a duplicate. |
| `AnchorBlock` | `bytea(32)` | Forever | KoreChain block hash anchoring the entry. |

**`IdempotencyTicket`**

| Column | Type | Retention | Notes |
|---|---|---|---|
| `TicketId` | UUIDv4 | Seven years | Primary key. |
| `EnvelopeId` | UUIDv4 | Seven years | Foreign key. |
| `DispatchAttempt` | `int` | Seven years | Monotonic counter. |
| `LastAttemptAt` | `timestamptz` | Seven years | Most recent attempt. |
| `OutcomeCode` | `text` | Seven years | Terminal outcome code. |

**`GatewayTelemetrySpan`**

| Column | Type | Retention | Notes |
|---|---|---|---|
| `TraceId` | `bytea(16)` | Ninety days | OpenTelemetry trace id. |
| `SpanId` | `bytea(8)` | Ninety days | OpenTelemetry span id. |
| `EnvelopeId` | UUIDv4 | Ninety days | Foreign key. |
| `Name` | `text` | Ninety days | Span name. |
| `StartedAt` | `timestamptz` | Ninety days | Start timestamp. |
| `EndedAt` | `timestamptz` | Ninety days | End timestamp. |
| `Attributes` | `jsonb` | Ninety days | Canonical sovereign tags. |

#### 4.1.4 Public interfaces

The gateway publishes three lawful surfaces.

**REST / HTTPS** — the `api.korenet.cloud`, `hooks.korenet.cloud`,
`api.internal.korenet.cloud` ingresses. Every request carries:

```
POST /v1/transfers/initiate
Host: api.korenet.cloud
Content-Type: application/json
Authorization: Bearer <KoreID-bearer>
X-Kore-LICK: <hmac-sha256-hex>
X-Kore-LICK-KeyFamily: KORE-LICK-HMAC-KEY/01
X-Kore-Sovereign-Header: <b64-sovereign-header>
X-Kore-UETR: 7581c2150c7a4f1b9a2d4b7e2a2f6a77
X-Kore-Corridor: KE-ZAR-SWIFT-FNB
X-Kore-Entitlement: transfer.initiate:swift:treasury-desk
X-Kore-Replay-Nonce: <b64-24>
```

The request body is an ISO 20022 PACS.008 envelope normalised to the
sovereign JSON shape:

```
{
  "UETR": "7581c2150c7a4f1b9a2d4b7e2a2f6a77",
  "OrigInst": { "BICFI": "FIRNZAJJXXX", "Name": "First National Bank" },
  "DbtrAgt": { "BICFI": "FIRNZAJJXXX" },
  "CdtrAgt": { "BICFI": "INVEZAJJXXX" },
  "IntrmyAgt1": null,
  "SttlmAmt": { "Ccy": "ZAR", "Value": "150000000.00" },
  "ChrgBr": "SHAR",
  "RmtInf": { "Ustrd": "Sovereign corridor practitioner drill" },
  "Purp": { "Prtry": "TRSY" }
}
```

**gRPC (internal mesh)** — `Korenet.Gateway.v1.TransferService/Initiate`,
`/Close`, `/Replay`. The internal mesh is not reachable from the public
internet; it is reachable only from the `kore-mesh` VNet peer of the
`korenetprod` resource group.

**Event plane (KorePulse)** — the gateway emits `gateway.accepted`,
`gateway.policy-denied`, `gateway.replay-rejected`,
`gateway.corridor-manifest-mismatch`, and `gateway.evidence-ready`
events onto the KorePulse event envelope.

#### 4.1.5 State machines

The gateway contributes two state surfaces.

**`GatewayOutcomeState`** — `ACCEPTED | POLICY_DENIED |
REPLAY_REJECTED | CORRIDOR_MANIFEST_MISMATCH | VERIFIED_PENDING_DISPATCH
| DISPATCHED | CLOSED`. Each transition is LICK-signed and anchored.

**`Sentinel.TransactionState`** (shared across the platform, from
`Sentinel.Module/Enums/SentinelEnums.cs`) —

```
0  CREATED
1  VALIDATED
2  AUTHORISED
3  DISPATCHED
4  IN_FLIGHT
5  AWAITING_ACK
6  ACKED
7  POSTED
8  RECONCILED
9  CLOSED
10 REJECTED
11 COMPENSATED
12 FROZEN
```

There is no `LEGAL_HOLD` member. A freeze imposed by external authority
(court order, regulator observer) is expressed as the `FROZEN` terminal
under the FROZEN-with-external-authority lift pattern: the freeze is
applied by Sentinel, the lift requires a counter-signed external
authority envelope, and the lift is anchored on KoreChain.

**`SentinelState`** (tier escalation, from
`KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs`) —

```
CASE_OPEN
CASE_TRIAGED
CASE_ESCALATED
CASE_REGULATOR_OBSERVING
CASE_SOVEREIGN_OVERRIDE
CASE_CLOSED
ERROR_REQUIRES_HUMAN
```

#### 4.1.6 Security posture

**Crypto primitives.**

- HMAC-SHA256 for the LICK envelope (`KORE-LICK-HMAC-KEY` family, Azure
  Key Vault, HSM-backed).
- RSA-4096 for persona certificate signatures (KoreID plane).
- SHA-256 for the signature fingerprint and the replay ledger anchor.
- BLAKE3 for the `ReplayLedger` Merkle tree (sovereign performance).
- X.509 (NIST SP 800-52 Rev. 2) for the TLS channel.

**STRIDE threat model.**

| Threat | Vector | Mitigation |
|---|---|---|
| Spoofing | Forged KoreID persona certificate | RSA-4096 signature verification; persona binding into `SovereignHeader`. |
| Tampering | Mutation of the PACS.008 body in transit | LICK HMAC-SHA256 over the canonical body; fingerprint persisted. |
| Repudiation | Operator denies issuing the envelope | LICK signature fingerprint + KoreID persona binding + KoreChain anchor. |
| Information disclosure | Envelope contents leaked in transit | TLS 1.3, NIST SP 800-52 Rev. 2; no body logging outside the replay ledger. |
| Denial of service | Envelope storm against the public ingress | Per-persona rate limit; per-corridor rate limit; regional fail-over. |
| Elevation of privilege | Operator dispatches a rail they are not entitled to | `GatewayPolicyScope` triple; persona binding into `SovereignHeader`; Sentinel dossier. |

**Regulatory anchors.**

- ISO 20022 CBPR+ usage guidelines — the sovereign PACS.008 framing.
- SWIFT Customer Security Programme (CSP) — operator control framework.
- FATF Recommendation 16 — wire transfer rule, propagated through the
  corridor manifest.
- PSD2 / PSD3 — strong-customer-authentication on consumer-facing hops.
- NIST SP 800-52 Rev. 2 — TLS posture.
- BIS PFMI — active-active posture and operational resilience.

#### 4.1.7 Operational posture

**SLAs.**

| Dimension | Target | Enforcement |
|---|---|---|
| Ingress verification latency (P99) | 95 ms | OpenTelemetry `gateway.verify.latency` metric. |
| Ingress rejection emission latency | 10 ms | OpenTelemetry `gateway.deny.emit.latency` metric. |
| Corridor dispatch latency (P99) | 250 ms | Rail dispatcher SLA. |
| Regional handover RTO | 60 seconds | Azure Traffic Manager probe cadence. |
| Regional handover RPO | 0 (zero) | Replay ledger durable across regions. |
| Evidence pack assembly latency (P99) | 30 seconds | Evidence broker SLA. |

**Runbooks.**

- `scripts/runbooks/gateway/ingress-health.md` — fifteen-step ingress
  health check.
- `scripts/runbooks/gateway/handover.md` — regional handover runbook.
- `scripts/runbooks/gateway/replay-defence.md` — replay defence
  procedure.
- `scripts/runbooks/gateway/evidence-rebuild.md` — evidence pack
  rebuild procedure.

**Observability.** The gateway emits into the `kore-otel-collector` with
the canonical sovereign tag set: `kore.unit.transfer`, `kore.rail`,
`kore.corridor`, `kore.koreid`, `kore.entitlement`, `kore.envelope.id`,
`kore.envelope.fingerprint`, `kore.region`, `kore.outcome`. Prometheus
scrapes the collector; Grafana dashboards live under
`grafana.internal.korenet.cloud/d/korenet-api`.

### 4.2 KoreOrchestrator — saga engine for sovereign corridor instructions

#### 4.2.1 Purpose & charter

`KoreOrchestrator` is the saga engine of the Kore Nation. It authors
multi-step corridor instructions as compensating sagas, supervises every
step, records every compensation, and closes every instruction with a
terminal evidence pack. It is the *only* lawful authority for multi-step
corridor instructions; no other module is permitted to run a multi-step
sequence under its own supervision.

#### 4.2.2 Subsystems and named components

1. **`SagaAuthor`** — authors a canonical saga from a `SubmissionEnvelope`.
2. **`SagaSupervisor`** — supervises the saga lifecycle, heart-beating,
   and timeout escalation.
3. **`CompensationStepLedger`** — records every compensating step in the
   `OrchestratorCompensationLog`.
4. **`SagaClock`** — the sovereign saga clock (monotonic, regional-safe).
5. **`SagaReplay`** — replays a closed saga from the `ReplayLedger`.
6. **`SagaEvidenceAssembler`** — assembles the terminal evidence pack.
7. **`SagaQuarantine`** — quarantines a saga that cannot be supervised.
8. **`SagaTerminalCloser`** — closes the saga by reconciling the APO
   state at `SPENDABLE` with the posted `KoreVault` balance.

#### 4.2.3 Data model

**`Saga`**

| Column | Type | Retention |
|---|---|---|
| `SagaId` | UUIDv4 | Forever |
| `EnvelopeId` | UUIDv4 | Forever |
| `CorridorId` | `text` | Forever |
| `RailDispatched` | `text` | Forever |
| `OpenedAt` | `timestamptz` | Forever |
| `ClosedAt` | `timestamptz` | Forever |
| `TerminalState` | `text` | Forever |

**`SagaStep`**

| Column | Type | Retention |
|---|---|---|
| `StepId` | UUIDv4 | Forever |
| `SagaId` | UUIDv4 | Forever |
| `Name` | `text` | Forever |
| `Ordinal` | `int` | Forever |
| `StartedAt` | `timestamptz` | Forever |
| `EndedAt` | `timestamptz` | Forever |
| `Outcome` | `text` | Forever |
| `CompensationName` | `text` | Forever |
| `CompensatedAt` | `timestamptz` | Forever |

**`OrchestratorCompensationLog`**

| Column | Type | Retention |
|---|---|---|
| `LogId` | UUIDv4 | Forever |
| `StepId` | UUIDv4 | Forever |
| `CompensationKind` | `text` | Forever |
| `CompensationAt` | `timestamptz` | Forever |
| `CompensationSignature` | `bytea(32)` | Forever |
| `AnchorBlock` | `bytea(32)` | Forever |

#### 4.2.4 Public interfaces

**gRPC.** `Korenet.Orchestrator.v1.SagaService/Open`, `/Step`,
`/Compensate`, `/Close`, `/Replay`.

**REST (internal).**

```
POST /v1/sagas/{sagaId}/steps
POST /v1/sagas/{sagaId}/compensate/{stepId}
POST /v1/sagas/{sagaId}/close
GET  /v1/sagas/{sagaId}/state
```

**Event plane.** `saga.opened`, `saga.step.started`, `saga.step.ended`,
`saga.step.compensated`, `saga.closed`, `saga.quarantined`.

#### 4.2.5 State machines

**`SagaState`** — `OPENED | IN_FLIGHT | AWAITING_EVIDENCE | CLOSED |
COMPENSATED | QUARANTINED`.

The `SagaState` maps to `Sentinel.TransactionState` as follows. `OPENED`
is `CREATED | VALIDATED | AUTHORISED`. `IN_FLIGHT` is `DISPATCHED |
IN_FLIGHT | AWAITING_ACK`. `AWAITING_EVIDENCE` is `ACKED | POSTED`.
`CLOSED` is `RECONCILED | CLOSED`. `COMPENSATED` is `COMPENSATED`.
`QUARANTINED` is `FROZEN`.

#### 4.2.6 Security posture

Every saga step is LICK-signed by the `SagaAuthor`. Every compensation
is LICK-signed by the `SagaSupervisor`. Every close is LICK-signed by
the `SagaTerminalCloser` and counter-signed by the `EvidenceBroker`.

STRIDE.

- Spoofing — forged saga step authorship: LICK signature per step, KoreID
  persona binding.
- Tampering — mutation of the compensation log: append-only storage,
  KoreChain anchor per append.
- Repudiation — denial of authorship of a compensation: LICK signature
  fingerprint and KoreID binding.
- Information disclosure — envelope contents leak: same TLS 1.3 posture
  as the gateway.
- Denial of service — saga storm against the supervisor: per-corridor
  rate limit; per-persona rate limit.
- Elevation of privilege — execution of a compensating step beyond
  persona scope: `GatewayPolicyScope` re-check on every step.

Regulatory anchors: ISO 20022 (transaction status reporting), BIS PFMI
(operational resilience), SWIFT CSP (operator discipline).

#### 4.2.7 Operational posture

**SLAs.**

| Dimension | Target |
|---|---|
| Saga open latency (P99) | 50 ms |
| Saga step dispatch latency (P99) | 120 ms |
| Saga timeout (default) | 300 seconds; corridor-configurable |
| Saga close latency (P99) | 800 ms (rail-dependent) |
| Compensation latency (P99) | 400 ms |

**Runbooks.** `scripts/runbooks/orchestrator/timeout.md`,
`scripts/runbooks/orchestrator/quarantine.md`,
`scripts/runbooks/orchestrator/replay.md`.

### 4.3 KoreVault — institutional custody with APO spendability pipeline

#### 4.3.1 Purpose & charter

`KoreVault` is the institutional custody surface of the Kore Nation. It
holds fiat reserves, crypto inventories, NCD positions, escrow balances,
and rail-pre-funding floats. It enforces the APO pipeline, maintains the
double-anchored balance of record, and honours the PayLockX encumbrance
layer. Practitioners interact with `KoreVault` through the orchestrator
saga layer and the `UniversalVisibilityService`.

#### 4.3.2 Subsystems and named components

1. **`BalanceOfRecord`** — the authoritative per-account balance.
2. **`EncumbranceLayer`** — PayLockX-backed reservations.
3. **`ApoPromotionService`** — the LICK-signed APO promotion authority.
4. **`MultiPartyReleaseCoordinator`** — the quorum-signed release.
5. **`VaultReplay`** — deterministic vault replay against Fabric.Data.
6. **`VaultTelemetry`** — drift emission into OmniView.
7. **`VaultInterventionLedger`** — records `SentinelIntervention`
   applications that cause an APO regression.
8. **`VaultEvidenceEnvelope`** — the vault's fragment of the evidence
   pack.

#### 4.3.3 Data model

**`VaultAccount`**

| Column | Type | Retention |
|---|---|---|
| `AccountId` | UUIDv4 | Forever |
| `Bank` | `text` | Forever |
| `Currency` | `text` | Forever |
| `Jurisdiction` | `text` | Forever |
| `Class` | `text` (`NOSTRO | VOSTRO | NCD | ESCROW | FLOAT`) | Forever |

**`VaultBalance`**

| Column | Type | Retention |
|---|---|---|
| `AccountId` | UUIDv4 | Forever |
| `AsOf` | `timestamptz` | Forever |
| `GrossMinor` | `bigint` | Forever |
| `EncumberedMinor` | `bigint` | Forever |
| `SpendableMinor` | `bigint` | Forever |
| `AnchorBlock` | `bytea(32)` | Forever |

**`ApoLedger`**

| Column | Type | Retention |
|---|---|---|
| `EntryId` | UUIDv4 | Forever |
| `AccountId` | UUIDv4 | Forever |
| `UETR` | `text(36)` | Forever |
| `ApoState` | `text` (`VISIBLE | DEPENDABLE | AVAILABLE | SPENDABLE`) | Forever |
| `AmountMinor` | `bigint` | Forever |
| `AttestingEvidenceKind` | `text` | Forever |
| `AttestingEvidenceRef` | `text` | Forever |
| `SignatureFingerprint` | `bytea(32)` | Forever |
| `AnchorBlock` | `bytea(32)` | Forever |
| `Ts` | `timestamptz` | Forever |

#### 4.3.4 Public interfaces

**gRPC.** `Korenet.Vault.v1.ApoService/Promote`,
`/Regress`, `/Encumber`, `/Release`, `/Inspect`.

**REST (internal).**

```
POST /v1/vault/apo/promote
POST /v1/vault/apo/regress
POST /v1/vault/encumber
POST /v1/vault/release
GET  /v1/vault/accounts/{id}/balance
GET  /v1/vault/apo/{uetr}
```

**Event plane.** `vault.apo.promoted`, `vault.apo.regressed`,
`vault.encumbered`, `vault.released`, `vault.drift.exceeded`.

#### 4.3.5 State machines

**`ApoState`** (from
`RailSync.Module/Services/UniversalVisibilityService.cs`) —

```
VISIBLE       — balance is seen at the edge ledger.
DEPENDABLE    — balance is confirmed on the settlement rail + KoreChain.
AVAILABLE     — balance has crossed the PASA node desk and is
                double-anchored.
SPENDABLE     — balance is entitlement-confirmed, risk-cleared,
                behavioural-matched, treasury-signed.
```

`EXTRACTED` is a terminal state, not a pipeline state. A balance that has
been lawfully released beyond the vault envelope is `EXTRACTED`; it is
not addressable by the APO pipeline.

There is no `ACCEPTED`, `POSTED`, `INVISIBLE`, `LOCKED`, or `SETTLED`
state in the APO pipeline. The four-state pipeline is canonical.

#### 4.3.6 Security posture

- HMAC-SHA256 LICK signatures on every promotion, regression,
  encumbrance and release.
- RSA-4096 quorum signatures for `MultiPartyReleaseCoordinator`.
- Sentinel cross-check on every promotion (Hummingbird behavioural,
  sanctions, tripwire).
- OmniView drift enforcement on every promotion (non-zero drift halts).
- STRIDE: spoofing (LICK + KoreID), tampering (append-only ledger +
  KoreChain), repudiation (signature fingerprint), disclosure (TLS
  1.3), DoS (rate limits), EoP (entitlement re-check).

Regulatory anchors: BIS PFMI (custody operational resilience), ISO
20022 (settlement messaging), FATF Travel Rule, NIST FIPS 180-4.

#### 4.3.7 Operational posture

**SLAs.**

| Dimension | Target |
|---|---|
| APO promote latency (P99) | 150 ms |
| APO regress latency (P99) | 120 ms |
| Encumbrance latency (P99) | 100 ms |
| Release latency (P99) | 400 ms |
| Drift reconciliation convergence | 60 seconds |

### 4.4 RailSync — correspondent bridge and APO spendability enforcement

#### 4.4.1 Purpose & charter

`RailSync` is the correspondent bridge of the Kore Nation. It owns the
`UniversalVisibilityService` (the APO enforcement authority), the
`RailDispatcher`, the per-bank SLA bands, the PASA node-desk crossing
evidence, and the `SubmissionEnvelope` emission.

#### 4.4.2 Subsystems and named components

1. **`UniversalVisibilityService`** — owns the APO state machine.
2. **`RailDispatcher`** — deterministic rail selection engine.
3. **`CorridorManifestResolver`** — resolves the live corridor manifest.
4. **`PasaNodeDeskCrossingWitness`** — witnesses PASA node-desk
   crossing evidence.
5. **`SubmissionEnvelopeEmitter`** — emits the signed PACS.008 framing.
6. **`RailAckInterpreter`** — interprets PACS.002, MT900, MT910,
   MT103, and the GBCC ack envelope.
7. **`RailTelemetry`** — emits rail-hop spans into OpenTelemetry.
8. **`RailEvidenceContributor`** — contributes the rail fragment to
   the evidence pack.
9. **`RailHeartbeat`** — per-rail heartbeat to the RailDispatcher.
10. **`RailFailoverCoordinator`** — coordinates rail-level failover
    within a corridor.

#### 4.4.3 Data model

**`CorridorManifestEntry`**

| Column | Type | Retention |
|---|---|---|
| `CorridorId` | `text` | Forever |
| `Jurisdiction` | `text` | Forever |
| `Rail` | `text` | Forever |
| `AssetClass` | `text` | Forever |
| `Counterparty` | `text` | Forever |
| `SlaPostingMax` | `interval` | Forever |
| `RiskClass` | `text` | Forever |
| `RiskBudgetMinor` | `bigint` | Forever |
| `SignedBy` | UUIDv4 | Forever |
| `ValidFrom` | `timestamptz` | Forever |
| `ValidTo` | `timestamptz` | Forever |

**`RailDispatch`**

| Column | Type | Retention |
|---|---|---|
| `DispatchId` | UUIDv4 | Forever |
| `UETR` | `text(36)` | Forever |
| `CorridorId` | `text` | Forever |
| `RailSelected` | `text` | Forever |
| `IdempotencyTicketId` | UUIDv4 | Forever |
| `DispatchedAt` | `timestamptz` | Forever |
| `OutcomeCode` | `text` | Forever |

**`RailAck`**

| Column | Type | Retention |
|---|---|---|
| `AckId` | UUIDv4 | Forever |
| `DispatchId` | UUIDv4 | Forever |
| `AckKind` | `text` (`PACS.002 | MT900 | MT910 | MT103 | GBCC`) | Forever |
| `ReceivedAt` | `timestamptz` | Forever |
| `PayloadRef` | `text` | Forever |

#### 4.4.4 Public interfaces

**gRPC.** `Korenet.RailSync.v1.DispatcherService/Dispatch`,
`/Ack`, `/AckReplay`.

**REST (internal).**

```
POST /v1/railsync/dispatch
POST /v1/railsync/acks
GET  /v1/railsync/corridors/{id}
```

**Event plane.** `rail.dispatched`, `rail.acked`, `rail.rejected`,
`rail.downgraded`, `rail.exited`, `rail.pasa.crossed`.

#### 4.4.5 State machines

`ApoState` (see §4.3.5).

`RailDispatchOutcome` — `QUEUED | DISPATCHED | ACKED | CONFIRMED |
DOWNGRADED | EXITED | FROZEN`.

#### 4.4.6 Security posture

- LICK signatures on every dispatch and ack envelope.
- Per-rail HMAC key family (SWIFT, RTGS, CBDC, BTC-FIAT).
- TLS 1.3 over correspondent channels; sovereign mTLS over the
  `kore-mesh` VNet peer.
- STRIDE: spoofing (LICK + correspondent persona), tampering
  (append-only dispatch ledger + KoreChain), repudiation (signature
  fingerprint), disclosure (TLS + sovereign mTLS), DoS (per-rail
  heartbeat; corridor exit on sustained breach), EoP (persona
  re-check on every ack).

Regulatory anchors: ISO 20022 CBPR+, SWIFT CSP, FATF Recommendation 16,
BIS PFMI.

#### 4.4.7 Operational posture

**Per-bank SLA bands (production manifest, corridor excerpt).**

| Bank | Rail | Jurisdiction | SLA posting max | Risk class | On breach |
|---|---|---|---|---|---|
| FNB | SWIFT | ZA | 6 h | HIGH | GBCC force-withdrawal prep at T+6h; downgrade at T+12h; regulator pack at T+24h. |
| ABSA | SWIFT | ZA | 24 h | MEDIUM | GBCC compliance escalation at T+24h; regulator pack at T+36h. |
| Capitec | RTGS | ZA | 2 h | VERY_HIGH | Exit on first breach; route exit at T+12h. |
| Deutsche Bank | SWIFT | DE | 24 h | MEDIUM_LOW | GBCC notice only; no withdrawal until repeat breach. |
| ABN AMRO | SWIFT | NL | 36 h | LOW | Notice only; no early withdrawal. |
| JPMorgan | SWIFT / Fedwire | US | 6 h | MEDIUM | Treasury escalation at T+6h; downgrade at T+12h. |
| Citibank | SWIFT | US | 24 h | HIGH | Legal prep at T+24h; regulator pack at T+36h. |
| Investec | SWIFT / RTGS | ZA | 6 h | MEDIUM | Treasury reconciliation at T+6h; compliance escalation at T+24h. |
| Bank ABC Zimbabwe | SWIFT | ZW | 24 h | HIGH | Corridor downgrade at T+24h; regulator pack at T+36h. |

### 4.5 LICK — signing envelope for sovereign ingress and saga steps

#### 4.5.1 Purpose & charter

`LICK` is the signing envelope discipline of the Kore Nation. It is the
HMAC-SHA256 signature surface that authenticates every sovereign hop —
every ingress, every saga step, every vault promotion, every rail
dispatch, every evidence pack closure. LICK keys are HSM-backed in Azure
Key Vault (`koreconfigsa`); LICK is never stored plaintext; LICK is
never logged.

#### 4.5.2 Subsystems and named components

1. **`LickKeyFamily`** — a family of HMAC-SHA256 keys, rotated on a
   sovereign cadence.
2. **`LickEnvelopeSigner`** — signs a canonical envelope.
3. **`LickEnvelopeVerifier`** — verifies the HMAC against the family.
4. **`LickFingerprint`** — the SHA-256 over the signature.
5. **`LickKeyRotator`** — rotates the key family on cadence.
6. **`LickOperatorHandle`** — the operator's handle to the family.
7. **`LickRevocationLedger`** — append-only revocation ledger.
8. **`LickReplayDefence`** — envelope replay defence under
   `FailClosedInterceptor`.

#### 4.5.3 Data model

**`LickKeyFamily`**

| Column | Type | Retention |
|---|---|---|
| `FamilyId` | `text` (e.g. `KORE-LICK-HMAC-KEY/01`) | Forever |
| `Active` | `bool` | Forever |
| `Kid` | `text` | Forever |
| `KeyRef` | `text` (Azure Key Vault reference) | Forever |
| `RotatedAt` | `timestamptz` | Forever |
| `RetiresAt` | `timestamptz` | Forever |

**`LickSignature`**

| Column | Type | Retention |
|---|---|---|
| `SignatureId` | UUIDv4 | Forever |
| `FamilyId` | `text` | Forever |
| `EnvelopeRef` | `text` | Forever |
| `Fingerprint` | `bytea(32)` | Forever |
| `OperatorHandle` | UUIDv4 | Forever |
| `SignedAt` | `timestamptz` | Forever |

**`LickRevocation`**

| Column | Type | Retention |
|---|---|---|
| `RevocationId` | UUIDv4 | Forever |
| `FamilyId` | `text` | Forever |
| `OperatorHandle` | UUIDv4 | Forever |
| `Reason` | `text` | Forever |
| `RevokedAt` | `timestamptz` | Forever |

#### 4.5.4 Public interfaces

LICK does not expose a public HTTP surface. Its surface is internal and
mesh-only, accessed via the `Korenet.Lick.v1.SigningService` gRPC
service (`/Sign`, `/Verify`, `/Rotate`, `/Revoke`).

The LICK envelope shape:

```
X-Kore-LICK: <hmac-sha256-hex>
X-Kore-LICK-KeyFamily: <family-id>
X-Kore-LICK-Ts: <rfc3339-utc>
X-Kore-LICK-Nonce: <b64-24>
X-Kore-LICK-Algorithm: HMAC-SHA256
```

Canonicalisation: the signer builds a canonical signing string from
`(method, host, path, body-sha256, ts, nonce)`, joins with `\n`, and
signs with the active key.

#### 4.5.5 State machines

`LickKeyState` — `ACTIVE | RETIRING | RETIRED | REVOKED`.

`LickOperatorHandleState` — `ISSUED | ACTIVE | SUSPENDED | REVOKED`.

#### 4.5.6 Security posture

- Keys are HSM-backed in Azure Key Vault (`koreconfigsa`).
- The `LickEnvelopeSigner` never reads the plain key; it calls the
  vault's HMAC-sign operation.
- Rotation cadence is ninety sovereign days; retired keys are kept for
  seven years for audit.
- STRIDE: spoofing (vault-backed signing; no plain key on disk),
  tampering (envelope canonicalisation), repudiation (signature
  fingerprint + operator handle + KoreID persona), disclosure (vault
  HSM), DoS (per-handle rate limit), EoP (handle state machine).

Regulatory anchors: NIST SP 800-131A (HMAC-SHA256 accepted), ISO
20022 (envelope signing), SWIFT CSP (operator control framework).

#### 4.5.7 Operational posture

**SLAs.**

| Dimension | Target |
|---|---|
| Sign latency (P99) | 15 ms |
| Verify latency (P99) | 10 ms |
| Rotate latency (P99) | 500 ms |
| Revocation propagation | 2 seconds |

**Runbooks.** `scripts/runbooks/lick/rotate.md`,
`scripts/runbooks/lick/revoke.md`, `scripts/runbooks/lick/incident.md`.

## 5. Cross-Module Flows

### 5.1 Flow A — LICK-signed ZAR SWIFT dispatch, single corridor, happy path

**Actors.** Practitioner operator on the `kore-academy-corridor-practitioner-cp`
namespace; `KoreNet.API` gateway; `KoreOrchestrator` saga; `KoreVault`
balance of record; `RailSync` dispatcher; FNB correspondent; KoreChain
anchor.

**Narrative.**

| Hop | Time (T+) | Actor | Action | Outcome |
|---|---|---|---|---|
| 1 | 0 ms | Operator | Compose envelope. `UETR` allocated. | PACS.008 framed. |
| 2 | 15 ms | LICK signer | Sign envelope. | LICK header set. |
| 3 | 80 ms | Gateway | `FailClosedInterceptor` pipeline. | Verified. |
| 4 | 150 ms | Gateway | `IdempotencyTicketIssuer` issues ticket. | Ticket issued. |
| 5 | 160 ms | Gateway | Dispatch to `RailDispatcher`. | Dispatched. |
| 6 | 200 ms | Orchestrator | `SagaAuthor` authors saga. | Saga open. |
| 7 | 260 ms | RailSync | `SubmissionEnvelopeEmitter` emits PACS.008. | On wire. |
| 8 | 1.2 s | FNB | Emits PACS.002 ack. | Ack received. |
| 9 | 1.4 s | Vault | `ApoPromotionService` — `VISIBLE → DEPENDABLE`. | Promoted. |
| 10 | 4.0 s | FNB | Emits MT900 (debit confirmation). | Received. |
| 11 | 6.0 s | PASA witness | Node-desk crossing. | Witness issued. |
| 12 | 6.5 s | Vault | `ApoPromotionService` — `DEPENDABLE → AVAILABLE`. | Promoted. |
| 13 | 8.0 s | KoreChain | Double-anchor committed. | Anchored. |
| 14 | 10.0 s | Vault | `SPENDABLE`. | Promoted. |
| 15 | 12.0 s | Evidence broker | Assemble pack. | Pack complete. |
| 16 | 12.5 s | Saga | `SagaTerminalCloser`. | Saga closed. |

**Failure branches.**

- Step 3 failure (LICK invalid) → gateway rejects with
  `POLICY_DENIED`; KorePulse `gateway.policy-denied` emitted.
- Step 8 failure (no PACS.002 within SLA) → `RailHeartbeat` fires;
  `RailFailoverCoordinator` may reroute.
- Step 11 failure (PASA node-desk not crossed) → `ApoState` held at
  `DEPENDABLE`; OmniView drift rises; corridor halts.

### 5.2 Flow B — compensating saga on rail rejection

**Actors.** Operator; gateway; orchestrator; RailSync; KoreVault; Sentinel.

**Narrative.**

1. Operator composes envelope; envelope passes gateway verification.
2. Saga opens; RailSync emits PACS.008; correspondent returns PACS.002
   `RJCT` with reason code `AM05` (duplicate payment).
3. `RailAckInterpreter` classifies the ack as `REJECTED`.
4. `SagaSupervisor` triggers `SagaCompensate` on the dispatch step.
5. `CompensationStepLedger` records the compensation; LICK signature on
   compensation is taken.
6. `ApoPromotionService` regresses `VISIBLE → ∅` (no promotion, balance
   never left `VISIBLE`).
7. Sentinel opens `CASE_OPEN` on the rejection; `TransactionState`
   transitions to `REJECTED`.
8. Evidence broker assembles a rejection pack; pack is anchored on
   KoreChain.
9. Saga closes with terminal state `COMPENSATED`.

### 5.3 Flow C — regional handover under sovereign health probe demotion

**Actors.** Primary region (`akskoreneet-za-jhb`); secondary region
(`akskoreneet-za-cpt`); Azure Traffic Manager; gateway replicas;
orchestrator replicas; vault replicas; rail sync replicas.

**Narrative.**

1. Traffic manager probe detects primary degradation (three consecutive
   failures).
2. Traffic manager demotes primary, promotes secondary.
3. In-flight envelopes in primary are preserved in the `ReplayLedger`.
4. Secondary begins serving. New envelopes on secondary issue new
   `IdempotencyTicket`s; cross-region retransmissions of primary-origin
   envelopes are de-duplicated by the shared `IdempotencyTicket` store.
5. In-flight sagas in primary are replayed on secondary from the
   `ReplayLedger`. `SagaReplay` reconstructs each saga bit-identically.
6. Active-active UETR continuity is preserved. No envelope is lost;
   no envelope is re-executed.
7. Drift vector is computed across five layers; drift returns to zero
   within 60 seconds.

### 5.4 Flow D — BreakGlass lift of a FROZEN terminal

**Actors.** Sovereign Corridor Convenor; on-shift Practitioner; Sovereign
Auditor; Sentinel; external authority envelope (court order / regulator
instruction).

**Pre-conditions.** The corridor instruction has been frozen under
`Sentinel.TransactionState.FROZEN` after a tripwire fire. The external
authority envelope is present and signed.

**Narrative.**

1. Convenor verifies the external authority envelope (regulator or court
   identity, seal, jurisdiction, instrument reference). Sentinel
   cross-checks the envelope against the sovereign authority register.
2. Convenor opens a `BreakGlassProcedure` instance; Sentinel transitions
   the case from `CASE_ESCALATED` to
   `CASE_SOVEREIGN_OVERRIDE`.
3. On-shift Practitioner authors the lift envelope; LICK signs it with
   their operator handle.
4. Sovereign Auditor counter-signs; quorum is complete
   (three signatures: Practitioner, Convenor, Auditor).
5. Sentinel applies the lift. `TransactionState` transitions from
   `FROZEN` to the prior in-flight state (`ACKED` or `POSTED`).
6. `ApoPromotionService` resumes the APO pipeline from its held
   state. Drift vector is checked before any promotion advances.
7. `EvidenceBroker` appends the external-authority envelope, the
   quorum signatures, and the Sentinel override event to the evidence
   pack.
8. KoreChain anchors the lift; the anchor is mirrored to the
   regulatory observer channel.
9. Saga closes; incident report filed; Honour Ledger records the
   lift.

**Failure branches.** Missing authority envelope → lift rejected.
Missing quorum → lift rejected. Drift non-zero → lift held pending
reconciliation.

**Evidentiary artefacts.** External authority envelope reference;
three LICK signature fingerprints; Sentinel override event; KoreChain
lift anchor; drift vector snapshot at lift.

### 5.5 Flow E — Replay Ledger audit slice for sovereign regulator observer

**Actors.** Regulator observer; Sovereign Auditor; OmniView; KoreChain
proof service.

**Pre-conditions.** The regulator has entered
`CASE_REGULATOR_OBSERVING` on a named corridor. An audit slice has
been requested for a calendar window.

**Narrative.**

1. Regulator lodges an audit request through the observer channel;
   the request carries the regulator persona, the corridor id, and
   the window bounds.
2. Sovereign Auditor authorises the request; LICK signs the
   authorisation; Sentinel records
   `CASE_REGULATOR_OBSERVING.audit_requested`.
3. `ReplayLedger` slices every envelope in the window; every entry is
   returned with its canonical signing string and its signature
   fingerprint.
4. `KoreChain` proof service returns the Merkle inclusion proofs for
   every entry, plus the external anchor proofs (Bitcoin
   `OP_RETURN`, Ethereum `AnchorContract`, TRON `AnchorTx`).
5. OmniView returns the drift vector time series for the window.
6. `EvidenceBroker` assembles the composite audit pack; the pack is
   LICK-signed by the Sovereign Auditor.
7. The pack is delivered to the regulator via the observer channel;
   delivery is anchored.
8. Observer response is recorded in the Honour Ledger.

**Failure branches.** Missing Merkle root for an entry → audit
slice rejected and replayed after KoreChain catch-up. Drift vector
non-zero across the window → audit slice extended; corridor halted
pending reconciliation.

**Evidentiary artefacts.** Audit request envelope; Sovereign Auditor
authorisation; ReplayLedger slice; KoreChain proof pack; drift vector
time series; observer delivery anchor.

## 6. Regulatory & Standards Anchors

### 6.1 ISO 20022 CBPR+ usage guidelines

ISO 20022 is the canonical message language of the Core Platform. Every
outgoing correspondent instruction is a PACS.008 envelope framed by
`SubmissionEnvelopeEmitter`. Every acknowledgement is a PACS.002. The
Kore Nation honours the CBPR+ usage guidelines — charge bearer `SHAR`
by default on sovereign treasury moves, UETR on every envelope,
structured remittance information preferred over unstructured,
settlement date in UTC. The sovereign interpretation is that CBPR+ is
the *floor* — the Kore Nation adds the LICK signature, the KoreID
persona binding, the corridor manifest binding, and the KoreChain
anchor to every envelope before it leaves the gateway.

### 6.2 SWIFT Customer Security Programme (CSP)

SWIFT CSP defines the operator control framework. The sovereign
interpretation is that every CSP control translates to a named
subsystem in the Core Platform. The CSP secure zone is the
`kore-mesh` VNet; the CSP reduced attack surface is the
`FailClosedInterceptor` pipeline; the CSP detection controls are
`GatewayTelemetry` and `RailTelemetry`; the CSP response controls are
the `Sentinel.Module` enforcement posture.

### 6.3 FATF Recommendation 16 (Wire Transfer Rule)

FATF Rec 16 requires originator and beneficiary information on every
wire transfer. The sovereign interpretation is that the PACS.008
envelope carries the full originator and beneficiary information in
the canonical structured fields, and that the `CorridorManifest`
rejects corridors where the correspondent cannot propagate the
structured fields downstream.

### 6.4 PSD2 / PSD3 strong-customer-authentication

PSD2 and the draft PSD3 require strong-customer-authentication (SCA)
on consumer-facing payment instructions. The sovereign interpretation
is that the `KoreID` persona provides two SCA elements (possession —
the persona certificate; inherence — the biometric enrolment); the
third element (knowledge — a KoreID PIN) is required for any
consumer-facing corridor hop under PSD2/PSD3 scope. The
`GatewayPolicyScope` enforces this at the gateway.

### 6.5 BIS Principles for Financial Market Infrastructures

The BIS PFMI define the operational posture of a financial market
infrastructure. The sovereign interpretation is the active-active
posture of the `ActiveActiveTopology`, the five-layer drift discipline
of OmniView, the evidence envelope discipline of `EvidenceBroker`, and
the quorum-gated release discipline of `MultiPartyReleaseCoordinator`.

## 7. Concept Catalogue

### 7.1 LICK

LICK is the HMAC-SHA256 signing envelope used by every sovereign hop.
The signer canonicalises the request and signs with an HSM-backed key
family in Azure Key Vault. Every signature yields a fingerprint that is
persisted in the `LickSignature` ledger and linked back to the operator
handle and the KoreID persona. LICK keys are rotated every ninety
sovereign days; retired keys are kept for seven years for audit.
Practitioners use the LICK envelope without ever handling the key
material; the `LickOperatorHandle` is the sole surface they interact
with.

### 7.2 UETR

UETR is the Unique End-to-End Transaction Reference. It is a UUIDv4
propagated across every sovereign hop — gateway, orchestrator, vault,
rail sync, evidence broker, KoreChain — and across correspondent rails
(SWIFT, RTGS). Duplicates are rejected by the `IdempotencyTicket`. The
canonical UETR format is a lowercase hex string with no hyphens,
thirty-six characters in length as required by the Kore Nation
UETR discipline. UETR is immutable once generated; mutation is a
fail-closed condition.

### 7.3 APO Pipeline

The APO pipeline is the four-state spendability ladder enforced by
`RailSync`'s `UniversalVisibilityService`. The states are, in order,
`VISIBLE`, `DEPENDABLE`, `AVAILABLE`, `SPENDABLE`. Each state is
promoted by the evidence required to licence the next state. A balance
that has lawfully left the vault envelope is `EXTRACTED`. Nothing
transitions forward without the evidence; nothing regresses without a
`SentinelIntervention`.

### 7.4 RailDispatcher

`RailDispatcher` is the deterministic rail selection engine. It
evaluates the `CorridorManifest` against the envelope, applies the
corridor filters, and selects one rail from `{SWIFT, RTGS, CBDC,
BTC-FIAT}`. Its output is the `RailDispatch` ledger entry. It is the
*only* lawful authority for rail selection; no operator may override
its output.

### 7.5 GatewayPolicyScope

`GatewayPolicyScope` is the triple `(entitlement, rail, corridor)`
evaluated on every ingress. The entitlement is resolved from the
KoreID persona certificate; the rail is resolved from the envelope;
the corridor is resolved from the `CorridorManifest`. A mismatch is
a fail-closed condition.

### 7.6 EvidenceBroker

`EvidenceBroker` assembles the terminal evidence pack. The pack
contains the PACS.008 originator envelope, the correspondent PACS.002
acknowledgement, the MT103 mirror where required, the KoreChain
inclusion proof, the OmniView drift vector at close, and the LICK
signature fingerprints for every hop. The pack is anchored on
KoreChain and retained for seven years.

### 7.7 FailClosedInterceptor

The `FailClosedInterceptor` is the ASP.NET Core middleware that halts
on any validation gap. Its pipeline is five stages:
`SovereignHeader → GatewayPolicyScope → EntitlementBinding →
CorridorManifest → ReplayLedger`. A gap in any stage yields a
`policy.denied` emission, a KoreChain anchor, and a Sentinel dossier.

### 7.8 SovereignHeader

`SovereignHeader` is the signed request header carrying persona,
device, policy hash, replay nonce, and the active LICK family id.
It is propagated across every sovereign hop and anchors the
`GatewayTelemetry` span to the persona.

### 7.9 GatewayTelemetry

`GatewayTelemetry` emits OpenTelemetry spans for every sovereign hop.
Canonical tags: `kore.unit.transfer`, `kore.rail`, `kore.corridor`,
`kore.koreid`, `kore.entitlement`, `kore.envelope.id`,
`kore.envelope.fingerprint`, `kore.region`, `kore.outcome`.

### 7.10 ActiveActiveTopology

`ActiveActiveTopology` is the regional AKS cluster fleet under an
Azure Traffic Manager sovereign health probe. The primary and the
sovereign secondary share the `ReplayLedger` and the
`IdempotencyTicket` store.

### 7.11 IdempotencyTicket

`IdempotencyTicket` is the deterministic de-dup handle for rail
retransmissions. It is keyed by `(UETR, corridor, envelope-hash)` and
prevents double-movement of funds under rail flap.

### 7.12 SubmissionEnvelope

`SubmissionEnvelope` is the signed ISO 20022 PACS.008 framing emitted
by RailSync. It is canonicalised, LICK-signed, and bound to the
corridor manifest entry.

### 7.13 CorridorManifest

`CorridorManifest` is the YAML-declared jurisdiction × rail ×
asset-class triple register. It is counter-signed by the Sovereign
Corridor Convenor; unauthorised mutation is a Bond Court offence.

### 7.14 BreakGlassProcedure

`BreakGlassProcedure` is the quorum-gated override registered with
Sentinel. It requires three signatures: the on-shift operator, the
Sovereign Corridor Convenor, and an independent Sovereign Auditor.
It is reversible and anchored.

### 7.15 ReplayLedger

`ReplayLedger` is the append-only record of every replay attempt. It
anchors every envelope to a BLAKE3 Merkle tree; the root is committed
to KoreChain on a sixty-second cadence.

### 7.16 CompensationStepLedger

`CompensationStepLedger` records every compensating saga step. It is
append-only and anchored; it is the audit surface for every
compensation.

### 7.17 SentinelIntervention

`SentinelIntervention` is the quorum-signed primitive that applies a
`FROZEN` terminal to a transaction or regresses an APO state. It is
counter-signed by an external authority and anchored.

### 7.18 BondOfHonour

The Bond of Honour is the real sovereign undertaking countersigned at
enrolment. Breaches land in the Honour Ledger and may trigger credential
revocation via a `BondCourtDossier`.

## 8. Worked Exemplars

### 8.1 Exemplar A — Sovereign ZAR treasury move, FNB correspondent

**Scenario.** A Practitioner on the sovereign Kore Nation treasury desk
is asked to move ZAR 150,000,000 from the `KORE-KCSA-ZAR` treasury
account to the Investec nostro float, via FNB as originating
correspondent.

**Actors.** Practitioner; KoreID operator persona
`persona:kore-p-cp-2026-017`; LICK operator handle
`lick:op:2026:017`; FNB correspondent; Investec correspondent; KoreVault
accounts `kore-vault-za-kcsa-zar`, `kore-vault-za-investec-nostro-zar`.

**Pre-conditions.**

- Corridor `KE-ZAR-SWIFT-FNB-INVESTEC` is active on the manifest.
- Persona is entitled to `transfer.initiate:swift:treasury-desk`.
- LICK family `KORE-LICK-HMAC-KEY/01` is active and not retiring.
- APO state of `kore-vault-za-kcsa-zar` is `SPENDABLE` on the
  requested amount.

**Step-by-step.**

1. Operator opens the TransferHub console; selects corridor and
   persona.
2. Operator composes the PACS.008 envelope. `UETR` is allocated as
   `7581c2150c7a4f1b9a2d4b7e2a2f6a77` (thirty-six characters,
   lowercase, no hyphens per Kore Nation UETR discipline).
3. LICK signer signs the envelope.
4. Gateway `FailClosedInterceptor` passes all five stages.
5. `RailDispatcher` selects SWIFT via FNB.
6. Saga opens. `SubmissionEnvelopeEmitter` emits.
7. PACS.002 `ACSC` received from FNB at T+1.2 s.
8. Vault promotes APO `VISIBLE → DEPENDABLE` on `kore-vault-za-investec-
   nostro-zar`.
9. MT900 received from Investec at T+5.0 s.
10. PASA node-desk crossing witnessed at T+6.5 s.
11. Vault promotes APO `DEPENDABLE → AVAILABLE`.
12. KoreChain double-anchor committed at T+8.0 s.
13. Vault promotes APO `AVAILABLE → SPENDABLE`.
14. Evidence broker assembles the pack.
15. Saga terminal closer reconciles the APO `SPENDABLE` balance with
    the posted vault balance. Saga closes.

**Expected UV / state / ledger outcomes.**

- OmniView drift vector returns to zero within 60 s.
- `ApoLedger` shows four entries for the UETR, one per state.
- `KoreChain` anchor block is known.
- `EvidenceBroker` pack is present and retrievable.

**Failure branches.**

- Missing PACS.002 at T+6h (FNB SLA band) → GBCC force-withdrawal
  prep per FNB band.
- Non-zero drift at T+60s post-close → corridor halts, incident
  opened, Sentinel dossier authored.

**Evidentiary artefacts.**

- LICK signature fingerprint.
- PACS.008 envelope reference.
- PACS.002 ack reference.
- MT900 ack reference.
- KoreChain inclusion proof.
- OmniView drift vector at close.

### 8.2 Exemplar B — USD corridor with Citibank, sovereign distinction

**Scenario.** USD 250,000,000 sovereign corridor instruction, Citibank
as correspondent. Citibank is a HIGH risk class under the production
manifest; the Practitioner must pilot the corridor with the
appropriate escalation discipline.

**Actors.** Practitioner; Citibank correspondent; Fedwire rail;
KoreVault USD float.

**Pre-conditions.** Corridor `KE-USD-SWIFT-CITI` active; persona
entitled; LICK family active; APO state `SPENDABLE` on
`kore-vault-us-float-usd`.

**Step-by-step.**

1. Envelope composed and signed.
2. Gateway verification passes.
3. RailDispatcher selects SWIFT (Fedwire leg) via Citibank.
4. PACS.008 emitted.
5. PACS.002 received at T+3.5 s.
6. APO promotion `VISIBLE → DEPENDABLE`.
7. Fedwire IMAD/OMAD evidence received at T+12 s.
8. PASA-equivalent node-desk crossing (Fedwire confirmation)
   witnessed.
9. APO promotion `DEPENDABLE → AVAILABLE`.
10. KoreChain double-anchor at T+22 s.
11. APO promotion `AVAILABLE → SPENDABLE`.
12. Evidence broker pack assembled.
13. Saga closed.

**Failure branches.**

- Fedwire IMAD/OMAD not received within 24 h → Citibank band:
  legal preparation at T+24h, regulator pack (OCC, FED) at T+36h.
- Provisional credit without posting → escalate before withdrawal
  per Citibank band doctrine.

**Evidentiary artefacts.** As in 8.1, plus the Fedwire IMAD/OMAD
tokens.

### 8.3 Exemplar C — Capitec retail corridor, very-high risk posture

**Scenario.** Capitec is a VERY_HIGH risk class on the production
manifest. The SLA posting max is two hours; early escalation is
immediate. The Practitioner must pilot with a pre-armed exit.

**Actors.** Practitioner; Capitec correspondent; RTGS rail;
KoreVault ZAR float.

**Pre-conditions.** Corridor `KE-ZAR-RTGS-CAPITEC` active; persona
entitled; LICK family active.

**Step-by-step.**

1. Envelope composed and signed.
2. Gateway verification passes.
3. RailDispatcher selects RTGS via Capitec.
4. PACS.008 emitted.
5. PACS.002 received at T+45 s.
6. APO `VISIBLE → DEPENDABLE`.
7. At T+2h no MT900 received → Capitec band triggers GBCC
   force-withdrawal prep.
8. RailFailoverCoordinator exits Capitec, reroutes to Investec RTGS.
9. Saga `COMPENSATED` on Capitec leg; new saga opens on Investec leg.
10. Investec returns MT900 within SLA.
11. APO promotions complete.
12. Evidence pack assembled with both legs — Capitec reject leg and
    Investec success leg.
13. Saga closed.

**Failure branches.** Investec also fails → retail corridor halted,
Sentinel dossier authored, regulator pack (SARB, FSCA) prepared.

**Evidentiary artefacts.** Capitec reject envelope, Investec success
envelope, both KoreChain anchors, drift vector, Sentinel dossier.

### 8.4 Exemplar D — replay attack defence

**Scenario.** An attacker captures a signed envelope on the public
ingress and attempts to replay it twenty minutes later.

**Actors.** Attacker; gateway; replay ledger; Sentinel.

**Pre-conditions.** Replay ledger holds the original envelope.

**Step-by-step.**

1. Attacker submits the replayed envelope to `api.korenet.cloud`.
2. Gateway verifies the LICK signature — it is valid.
3. Gateway verifies the replay nonce against `ReplayLedgerAdapter` —
   the nonce is already present.
4. `FailClosedInterceptor` emits `gateway.replay-rejected` with the
   reason `replay.nonce.duplicate`.
5. KorePulse propagates the event.
6. Sentinel opens `CASE_OPEN` on the attacker persona.
7. `GatewayTelemetry` span is emitted with
   `kore.outcome=REPLAY_REJECTED`.
8. KoreChain anchors the rejection.
9. The attacker's persona is suspended; the persona's LICK operator
   handle is revoked via the `LickRevocationLedger`.

**Expected outcomes.**

- No envelope dispatched.
- No vault movement.
- Attacker persona suspended.
- Sentinel dossier authored.

### 8.5 Exemplar E — controlled regional handover, sovereign drill

**Scenario.** The Practitioner executes a controlled handover between
`akskoreneet-za-jhb` (primary) and `akskoreneet-za-cpt` (secondary)
during a sovereign corridor drill.

**Actors.** Practitioner; Azure Traffic Manager; gateway replicas;
orchestrator replicas.

**Pre-conditions.** Both regions active; drift vector zero; no
in-flight corridor instruction above the drill threshold.

**Step-by-step.**

1. Practitioner sets the traffic manager probe to demote primary.
2. Traffic manager observes three consecutive probe failures within
   thirty seconds; demotes primary.
3. Secondary is promoted.
4. In-flight envelopes in primary are preserved in the replay ledger;
   none are lost.
5. Orchestrator replays each in-flight saga on secondary.
6. APO states are preserved across regions; vault balance of record
   is consistent across regions.
7. Drift vector returns to zero within sixty seconds.
8. Evidence pack at saga close carries both region identifiers.

**Expected outcomes.** RTO ≤ 60 s, RPO = 0. No envelope lost; no
envelope re-executed.

**Evidentiary artefacts.** Traffic manager probe history, replay
ledger cross-region diff, drift vector time series.

### 8.6 Exemplar F — CBDC relay dispatch, Bank of China stablecoin bridge

**Scenario.** A sovereign stablecoin corridor moves the USD equivalent of
€500,000,000 from the KORE-KCSA-EUR500B vault into a USDT TRC-20 inventory
pool via the Bank of China CBDC bridge. The Practitioner pilots the CBDC
leg.

**Actors.** Practitioner; KoreBridge; Bank of China CBDC bridge;
KoreVault; RailDispatcher (CBDC leg).

**Pre-conditions.** Corridor `KE-EUR-CBDC-BOC-USDT-TRC20` is active on
the manifest; risk budget is non-zero; persona is entitled.

**Step-by-step.**

1. Envelope composed and LICK-signed.
2. Gateway verification passes.
3. RailDispatcher selects CBDC relay via Bank of China bridge.
4. KoreBridge opens an HTLC pair — fiat leg on KoreVault (encumbrance
   via PayLockX) and crypto leg on the USDT TRC-20 inventory pool.
5. CBDC bridge acknowledges the relay at T+2.5 s; PACS.002-equivalent
   received.
6. APO `VISIBLE → DEPENDABLE` on the destination inventory.
7. Crypto leg claim proof presented within the ClaimProofWindow.
8. APO `DEPENDABLE → AVAILABLE` on the inventory (TRC-20 confirmations
   satisfied; KoreChain double-anchor committed).
9. Treasury sign-off by the KoreTreasury desk; APO `AVAILABLE →
   SPENDABLE`.
10. Evidence pack: CBDC relay ack, HTLC preimage, TRON `AnchorTx`,
    KoreChain anchor, drift vector snapshot.
11. Saga closed.

**Failure branches.** ClaimProofWindow expiry → refund path on the
fiat leg (PayLockX release), refund on the crypto leg (HTLC refund
timelock). OFAC Virtual Currency Guidance match on the beneficiary →
fail-closed at gateway.

**Evidentiary artefacts.** HTLC preimage, TRON `AnchorTx` reference,
KoreChain inclusion proof, KoreVault encumbrance/release pair,
drift vector snapshot.

### 8.7 Exemplar G — Sovereign audit replay of a closed corridor

**Scenario.** A Sovereign Auditor requests a deterministic replay of a
closed corridor transaction for the purpose of a quarterly sovereign
audit.

**Actors.** Sovereign Auditor; Practitioner (authoring the replay);
OmniView; KoreChain proof service; Fabric.Data persistence dump.

**Pre-conditions.** Corridor instruction is `CLOSED` and anchored.
Auditor holds a valid audit authorisation envelope.

**Step-by-step.**

1. Practitioner retrieves the `EvidenceBroker` pack and the
   `ReplayLedger` slice for the UETR.
2. Practitioner retrieves the Fabric.Data persistence dump at the
   closing epoch.
3. `SagaReplay` replays the saga. Every step is re-executed against
   the replay environment.
4. Replay state is compared against the closing state bit-identically.
5. OmniView drift vector is recomputed against the replay; drift is
   zero.
6. KoreChain inclusion proofs are re-verified; all anchors are
   consistent.
7. Auditor receives the replay pack; LICK-signs the audit finding;
   finding is anchored on KoreChain.

**Failure branches.** Replay divergence → sovereign crisis; corridor
halted; Sentinel opens `ERROR_REQUIRES_HUMAN`; Bond Court referral
depending on root cause.

**Evidentiary artefacts.** Replay pack, audit finding, drift vector
snapshot, KoreChain re-verification output.

## 9. Common Pitfalls & Corrective Doctrine

### 9.1 Pitfall — signing the wrong body canonicalisation

**Sovereign cost.** Gateway rejects the envelope; operator appears to
have forged a signature. Repeated incidents are referred to the Bond
Court.

**Corrective doctrine.** Always use the canonical body — `method`,
`host`, `path`, `body-sha256`, `ts`, `nonce` joined with `\n`. Use
the SDK helper; never hand-roll canonicalisation.

### 9.2 Pitfall — mutating the `CorridorManifest` without Convenor counter-signature

**Sovereign cost.** Manifest mutation rejected; author referred to
Bond Court.

**Corrective doctrine.** All manifest changes flow through the
manifest review workflow; every fragment carries the Convenor's
counter-signature before merge.

### 9.3 Pitfall — promoting APO state without the rail evidence

**Sovereign cost.** Premature promotion rejected; drift vector
rises; corridor halted.

**Corrective doctrine.** `ApoPromotionService` requires the
attesting evidence kind on every call (`RailAck.PACS002`,
`RailAck.MT900`, `PasaNodeDeskCrossing`, `KoreChainAnchor`).

### 9.4 Pitfall — closing a saga without the full evidence pack

**Sovereign cost.** Close rejected; saga reopens; audit finding.

**Corrective doctrine.** `SagaTerminalCloser` calls
`EvidenceBroker.Pack(uetr)` before closing; pack completeness is a
precondition of close.

### 9.5 Pitfall — re-using a LICK operator handle across personas

**Sovereign cost.** Handle suspended; operator referred for
re-attestation.

**Corrective doctrine.** One persona, one handle. Handle issuance is
one-to-one.

### 9.6 Pitfall — ignoring `IdempotencyTicket` under rail flap

**Sovereign cost.** Double-movement of funds under rail
retransmission.

**Corrective doctrine.** Always present the `IdempotencyTicketId`
on retransmissions; `RailSync` de-duplicates on the ticket.

### 9.7 Pitfall — suppressing a `policy.denied` emission

**Sovereign cost.** Bond Court referral. The
`FailClosedInterceptor` cannot be suppressed, but an operator who
routes a denial to a success branch in their own console is
considered to have suppressed it.

**Corrective doctrine.** Never route a denial to a success branch.
Denials are sovereign events; they are routed to the honour jacket.

### 9.8 Pitfall — hand-rolling PACS.008 outside `SubmissionEnvelopeEmitter`

**Sovereign cost.** Envelope fails CBPR+ validation; rail rejects.

**Corrective doctrine.** Always use `SubmissionEnvelopeEmitter`;
it guarantees CBPR+ compliance.

### 9.9 Pitfall — confusing `Sentinel.TransactionState.FROZEN` with a non-existent `LEGAL_HOLD`

**Sovereign cost.** Practitioner authors a ticket against a
non-existent state; ticket rejected.

**Corrective doctrine.** `FROZEN` is the sole frozen terminal;
lifts require the FROZEN-with-external-authority pattern (external
authority envelope, counter-signature, anchor).

### 9.10 Pitfall — ignoring OmniView drift vector

**Sovereign cost.** Drift persists; corridor halted; incident
opened.

**Corrective doctrine.** At every saga close, the Practitioner
reads the drift vector; non-zero drift is reconciled before the
session ends.

### 9.11 Pitfall — ignoring per-bank SLA bands

**Sovereign cost.** GBCC force-withdrawal prep triggered; corridor
downgraded.

**Corrective doctrine.** The Practitioner memorises the per-bank
SLA bands in §4.4.7 and pilots accordingly.

### 9.12 Pitfall — executing a `BreakGlassProcedure` without quorum

**Sovereign cost.** Procedure rejected; Bond Court referral.

**Corrective doctrine.** Quorum is three — on-shift operator,
Convenor, independent Sovereign Auditor.

### 9.13 Pitfall — treating internal liquidity dispatch as SWIFT FIN dispatch

**Sovereign cost.** Unnecessary SWIFT fees, double-evidence (a SWIFT
receipt that does not correspond to an outbound wire), and a drift
vector spike that halts the corridor.

**Corrective doctrine.** When the corridor selects the KoreBridge
internal liquidity bridge (as for Vale bridge cryptohost
operations), do not emit SWIFT MT103 FIN files. Use the internal
liquidity dispatch path; the evidence pack is composed of the
bridge attestation and the KoreChain anchor, not an MT103.

### 9.14 Pitfall — treating visibility as posting

**Sovereign cost.** Funds are reported as credited before the PASA
rail has crossed the node desk; on a subsequent reconciliation,
the visibility is reversed and the counterparty observes a
negative balance event.

**Corrective doctrine.** A balance transitions from `VISIBLE` to
`DEPENDABLE` only on rail acknowledgement, and from `DEPENDABLE` to
`AVAILABLE` only on PASA node-desk crossing. The credit/debit ledger
service does not surface a credit as posted until the node-desk
crossing is witnessed.

### 9.15 Pitfall — failing to connect to hub nodes for UETR approval

**Sovereign cost.** UETR tracker cannot see the incoming credit on
the correspondent bank side; corridor appears to have completed but
the receiving bank cannot locate the payment; SWIFT GPI tracker
returns no result.

**Corrective doctrine.** Ensure the hub-node connectivity is
active before dispatching on a corridor that depends on UETR
visibility. The `RailSync.HubNodeConnector` emits a heartbeat every
fifteen seconds; if the heartbeat is stale the corridor is held
at the gateway.

### 9.16 Pitfall — regenerating a UETR after envelope composition

**Sovereign cost.** UETR continuity is broken across the corridor;
the new UETR cannot be resolved against the original replay ledger
entry; the corridor is rejected at the gateway.

**Corrective doctrine.** A UETR is immutable once generated. If the
envelope must be re-authored, the re-authored envelope carries a new
UETR; the original envelope is retired in the replay ledger with a
retirement reason.

## 10. Exam Preparation Map

| Topic (§6 of the syllabus) | Learning outcomes | Handbook deep-dive | Mock exam section | Lab exercise |
|---|---|---|---|---|
| 6.1 Sovereign gateway ingress | LO-CP-P-01, -05, -13, -14, -16, -17 | 4.1 | A.01..A.08, B.01..B.02, C.01 | L-01, L-02, L-06 |
| 6.2 Corridor routing | LO-CP-P-03, -04, -07 | 4.4 | A.09..A.12, B.03 | L-03 |
| 6.3 Transfer orchestration | LO-CP-P-06, -08 | 4.2 | A.13..A.16, B.04 | L-04 |
| 6.4 Custody and APO pipeline | LO-CP-P-02, -11, -15 | 4.3 | A.17..A.20, B.05..B.06, C.02 | L-05 |
| 6.5 RailSync and evidence | LO-CP-P-11, -16 | 4.4, 4.2 | A.21..A.25, B.07..B.08, C.03 | L-07 |
| 6.6 LICK operator discipline | LO-CP-P-01, -14 | 4.5 | A.02..A.03, C.04 | L-08 |
| 6.7 Observability plane | LO-CP-P-12, -15 | 4.1 | A.21, B.09 | L-09 |
| 6.8 Active-active sovereignty | LO-CP-P-07 | 4.1 | B.10 | L-10 |
| 6.9 Sentinel integration | LO-CP-P-09, -10 | 4.1, 4.3 | C.05 | L-06 |
| 6.10 Regulatory anchors | LO-CP-P-17 | 6 | D.01..D.03 | — |
| 6.11 Sovereign defence | LO-CP-P-16, -18 | 9 | D.01..D.03 | L-06, L-08 |
| 6.12 Practitioner ethics | LO-CP-P-18 | 3 | D.01..D.03 | — |

## 11. Reading List

1. `docs/whitepapers/koreacademy.md` — Kore Academy constitutional
   charter.
2. `docs/whitepapers/korechain-certification.md` — KoreChain-DLT
   credential framework.
3. `docs/whitepapers/korenet-certification-roles.md` — Role Family
   charter.
4. `docs/whitepapers/korenet-api.md` — KoreNet.API whitepaper.
5. `docs/whitepapers/korevault.md` — KoreVault whitepaper.
6. `docs/whitepapers/korechain.md` — KoreChain whitepaper.
7. `docs/whitepapers/sentinel.md` — Sentinel whitepaper.
8. `docs/whitepapers/lick.md` — LICK whitepaper.
9. `docs/whitepapers/koreorchestrator.md` — KoreOrchestrator
   whitepaper.
10. `docs/whitepapers/omniview.md` — OmniView whitepaper.
11. `docs/whitepapers/korepulse.md` — KorePulse whitepaper.
12. `docs/whitepapers/koresettlement.md` — KoreSettlement whitepaper.
13. `docs/whitepapers/kors-golive.md` — KORS.GoLive whitepaper.
14. ISO 20022 *Payments — Maintenance 2023*, CBPR+ Usage Guidelines.
15. SWIFT *Customer Security Programme — Customer Security Controls
    Framework*, current version.
16. FATF *International Standards on Combating Money Laundering and
    the Financing of Terrorism and Proliferation*, Recommendation 16
    with Interpretive Note.
17. European Union, Regulation (EU) 2015/2366 (PSD2) and draft
    Regulation on Payment Services (PSD3).
18. BIS CPMI-IOSCO, *Principles for Financial Market
    Infrastructures*.
19. NIST FIPS 180-4, *Secure Hash Standard*.
20. NIST SP 800-52 Rev. 2, *Guidelines for TLS Implementations*.
21. NIST SP 800-131A Rev. 2, *Transitioning the Use of Cryptographic
    Algorithms and Key Lengths*.
22. IETF RFC 8446, *TLS 1.3*.
23. IETF RFC 9380, *Hashing to Elliptic Curves*.
24. IETF RFC 4226, *HOTP*, and RFC 6238, *TOTP* (for operator
    2FA enrolment, out of scope for this track).
25. ISO 19005-3, *PDF/A-3*, for credential archiving.
26. Microsoft Azure Key Vault reference documentation, RSA-4096 key
    family and HMAC key family.
27. Microsoft Azure Traffic Manager reference documentation,
    health-probe semantics.
28. OpenTelemetry Specification, current version, for the
    `GatewayTelemetry` and `RailTelemetry` spans.
29. The Payments Association of South Africa (PASA) settlement
    guidelines.
30. South African Reserve Bank (SARB), *National Payment System
    Framework and Strategy*.

## 11.A Extended Concept Catalogue — Sovereign companions to §7

The following concepts are not named in the track register but are
repeatedly cited across the handbook, the lab runbook, the mock exam and
the case defences. A Practitioner must be able to articulate each.

### 11.A.1 SovereignCorridorConvenor

The Sovereign Corridor Convenor is the human authority that counter-signs
the `CorridorManifest`. The Convenor is drawn from the Kore Society
Sovereign DAO Cooperative operator quorum and holds a non-delegable
signing authority for a rolling twelve-week watch. The Convenor's
counter-signature is a constitutional precondition for any change to the
manifest; without it, the manifest is not live.

### 11.A.2 BondCourtDossier

A `BondCourtDossier` is the canonical referral instrument used to escalate
a suspected Honour breach. The dossier contains the originating evidence
(gateway telemetry spans, saga compensation ledger entries, vault
ledger anomalies), the persona and operator handle of the referred party,
the sovereign narrative authored by the referrer, and the counter-
signature of a second Practitioner or Engineer. Dossiers are heard by the
Bond Court — a panel of three Sovereign Auditors — within fifteen
sovereign business days of filing.

### 11.A.3 HonourLedger

The `HonourLedger` is the append-only ledger of Honour undertakings and
Honour breaches. Every enrolment contributes a counter-signature entry;
every dossier contributes an outcome entry; every credential revocation
contributes a revocation entry. The ledger is anchored on KoreChain on a
thirty-minute cadence and is mirrored to the sovereign regulatory
observer where a corridor is under observation.

### 11.A.4 KoreIdPersona

A `KoreIdPersona` is the operator's sovereign identity envelope. It carries
the persona's certificate (RSA-4096), the persona's entitlement set, the
persona's device attestations, the persona's inherence attestations (where
enrolled), and the persona's Bond of Honour counter-signature. A persona
is bound to exactly one natural person; persona-sharing is a fail-closed
condition and an Honour breach.

### 11.A.5 OmniView drift vector

The OmniView drift vector is the five-element vector expressing the
delta between the edge ledger (KoreNet.API), the core ledger
(Fabric.Data), the vault ledger (KoreVault), the chain ledger
(KoreChain), and the rail ledger (RailSync / GBCC). Any non-zero
element halts the affected corridor. The vector is recomputed on a
continuous cadence and surfaced on the OmniView dashboard.

### 11.A.6 KoreChain double-anchor

The `KoreChain` double-anchor binds a Fabric.Data persistence commit and
a KoreChain block hash into a single receipt. External anchors land on
Bitcoin (`OP_RETURN`), Ethereum (`AnchorContract`), and TRON
(`AnchorTx`). Practitioners treat the double-anchor as the definition of
truth; nothing is considered settled until the double-anchor is in
place.

### 11.A.7 KorePulse event envelope

The KorePulse event envelope is the canonical sovereign event shape used
across the platform. Its minimal fields are `type`, `ts`, `unitRef`,
`uetr`, `corridor`, `rail`, `actor`, `persona`, `outcome`. Every event
is LICK-signed and anchored.

### 11.A.8 PasaNodeDeskCrossing

The `PasaNodeDeskCrossing` is the witness of a PASA settlement event
that attests that the institutional node desk has crossed the
settlement. It is the canonical APO-pipeline promotion evidence for
ZAR corridors; analogous evidence is defined for Fedwire (US),
TARGET2 (EU), and CHAPS (UK) corridors.

### 11.A.9 Hummingbird behavioural match

The Hummingbird behavioural match is the AI-driven behavioural signal
that attests the envelope's behavioural profile matches the persona's
historical profile. A behavioural-match failure is a soft-closed signal
— the corridor is held pending a second-operator counter-signature.

### 11.A.10 PayLockX encumbrance

The PayLockX encumbrance is the threading-aware vault lock. It reserves
the units for the duration of the saga and prevents any other actor
from spending them. Encumbrance is released on saga close or saga
compensation.

## 10.A Exam technique for the Practitioner sitting

Three disciplines recur across every sitting and must be internalised.

- **Cite the subsystem by its real name.** Do not say "the gateway"
  where you mean `FailClosedInterceptor`. Do not say "the vault" where
  you mean `KoreVault.ApoPromotionService`. The marker reads for
  named components and named fields; generic language loses marks
  even where the general principle is correct.
- **Cite the real standard by section.** "ISO 20022" is not a
  citation; "ISO 20022 CBPR+ usage guidelines, business justification
  field" is a citation. The marker reads for specific clauses.
- **Cite the real sovereign posture.** "We halt on failure" is not a
  citation; "`FailClosedInterceptor` halts, Sentinel opens
  `CASE_ESCALATED`, `EvidenceBroker` captures the halt, KoreChain
  anchors the halt" is a citation.

Practise these three disciplines in every exemplar before you sit.

A fourth discipline becomes decisive at Distinction level: **read the
question for the sovereign posture it requires**. A question that asks
"what is the correct action" requires a posture of action and a
citation of the authority that sanctions the action. A question that
asks "what is the correct halt" requires a posture of restraint and a
citation of the fail-closed doctrine that sanctions the halt. A
question that asks "what is the correct escalation" requires a
posture of referral and a citation of the quorum that receives the
referral. Reading the question for the posture is a Distinction
discipline; candidates who answer every question as if it were an
action question, or as if it were a halt question, under-score.

## 11.B Doctrinal reading companion

The following companion notes accompany the reading list in §11 and
should be read alongside the lab runbook. Each entry anchors a point in
§4 or §5 of this handbook.

- **Kore Academy charter (koreacademy.md)** — for the constitutional
  framing of the credential ladder and the Bond of Honour. Read §1–3
  before your first lab session.
- **KoreNet.API whitepaper (korenet-api.md)** — for the full charter of
  the sovereign gateway, including the LICK ingress posture and the
  `FailClosedInterceptor` pipeline. Read in full before attempting
  L-01.
- **KoreVault whitepaper (korevault.md)** — for the custody surface
  and the APO pipeline. Read in full before attempting L-05. Pay
  particular attention to the PayLockX encumbrance model.
- **KoreChain whitepaper (korechain.md)** — for the double-anchor
  discipline and the external-anchor cadence. Read §1–5 before L-07.
- **LICK whitepaper (lick.md)** — for the envelope canonicalisation
  and the key-family rotation cadence. Read §1–4 before L-08.
- **Sentinel whitepaper (sentinel.md)** — for the dual-enum model
  and the escalation ladder. Read §1–3 before L-06 and L-10.
- **OmniView whitepaper (omniview.md)** — for the five-layer drift
  discipline. Read §1–3 before L-09.
- **ISO 20022 CBPR+ Usage Guidelines** — for the canonical PACS.008
  framing. Skim before L-02; reference throughout.
- **SWIFT CSP Framework** — for the operator control posture. Skim
  before enrolment briefing.
- **BIS PFMI** — for the operational resilience posture. Skim
  annually.
- **GBCC Authority per-bank overrides** — for the bank-specific
  risk classifications and SLA bands (FNB, ABSA, Capitec, Deutsche,
  ABN AMRO, JPMorgan, Citibank). Internalise before any live watch.
- **KORS GoLive 19-section autonomous activation pipeline** — for
  the go-live choreography. Skim before any activation drill.

## 12. Closing Statement

The Core Platform Practitioner is authorised to pilot the sovereign
gateway, the saga engine, the custody surface, the APO pipeline and
the signing envelope of the Kore Nation. That authorisation is a
sovereign commitment, not a convenience. It is countersigned into the
Bond of Honour, it is anchored on KoreChain, and it is defended at
viva under sovereign conditions. The Practitioner who completes this
handbook, the ten lab exercises, the mock exam and the case defence
is ready to hold that commitment. The Practitioner who does not
complete it is not.
