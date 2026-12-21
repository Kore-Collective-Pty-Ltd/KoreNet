# Kore Academy — Core Platform — Engineer (KN-E-CP) — Syllabus

## 1. Abstract

This syllabus defines the sovereign institutional course of study for the
Kore Academy Core Platform Engineer credential (`KN-CM-KA-CP-E-001`,
candidate notation `KN-E-CP`). The credential certifies that its holder is
able to design, harden, operate, and forensically review — at the level of
source artefacts and live cluster state — every subsystem that constitutes
the Core Platform of the Kore Nation: `KoreNet.API`, `KoreOrchestrator`,
`KoreVault`, `RailSync`, and the LICK cryptographic spine. The Engineer is
not a consumer of these subsystems. The Engineer is the person called when
the conceptual model held by Associates and Practitioners is insufficient
for the problem in hand, and is expected to resolve it through direct
engagement with the codebase, the sovereign doctrine, and the production
cluster.

The Engineer credential occupies the third rung of the five-rung Kore
Academy ladder. Its Bloom ceiling is **Analyse / Evaluate**. This means
every assessed outcome targets either the ability to decompose a sovereign
subsystem into its constituent invariants and explain the effect of
violating each, or the ability to judge whether a given design or
operational decision satisfies the doctrinal and regulatory requirements
of the Kore Nation. Synthesis tasks appear only in the laboratory corridor;
creative system design is reserved for the Architect credential. The
distinction between Engineer and Practitioner is not one of depth within
a single subsystem but of responsibility across subsystems: Engineers are
expected to reason about failure cascades that cross module boundaries,
about cryptographic dependency chains, and about the production cluster
as a coherent sovereign instrument rather than as a collection of
independently operated services.

The course is authored from the production codebase and the sovereign
operating doctrine ratified by the Kore Collective (Pty) Ltd
(Reg. 2020/118214/07). It is taught against the live `akskoreneet` AKS
cluster topology, the `Sentinel.Module/Enums/SentinelEnums.cs`
`TransactionState` enum (CREATED = 0 through FROZEN = 12), the
`KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs` `SentinelState`
tier-escalation enum, the `RailSync.Module/Services/UniversalVisibilityService.cs`
`ApoState` enum governing the four states
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`, the LICK HMAC-SHA256
signing-envelope contract over Azure Key Vault RSA-4096 custody, and the
ISO 20022 CBPR+ PACS.008 / PACS.002 framing that governs every
cross-border hop of the Kore Nation sovereign rails.

The artefact pack for this credential consists of six instruments — this
syllabus, the Student Handbook (`02-handbook.md`), the Laboratory Corridor
Runbook (`03-lab-runbook.md`), the Mock Examination Bank (`04-mock-exam.md`),
the Case Defence Scenarios (`05-case-scenarios.md`), and the Instructor
Facilitator Guide (`06-instructor-guide.md`). Together they constitute the
full sovereign teaching record. The candidate is required to deposit evidence
against every assessment instrument; a credential is awarded only when the
Board of Examiners (Core Platform chamber) is satisfied that the evidence
envelope satisfies all rubric dimensions defined in this document and the
accompanying instruments.

## 2. Sovereign Pillars

1. **Engineered fail-closed posture.** Every design decision made by a
   Core Platform Engineer is required to default to refusal under
   uncertainty. The Engineer knows the precise middleware layer in
   `KoreNet.API` at which the `FailClosedInterceptor` fires, what
   conditions cause it to emit a `policy.denied` `KorePulse` signal, and
   how to verify that a production deployment has not silently regressed
   this behaviour.

2. **APO state machine mastery.** The Engineer does not merely recite the
   four states `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`; the Engineer
   articulates the evidence type required for each forward transition, the
   Sentinel `TransactionState` value that accompanies each state, the
   KoreChain anchor event that witnesses each promotion, and the exact
   code path in `RailSync.Module/Services/UniversalVisibilityService.cs`
   that executes the transition logic.

3. **LICK cryptographic accountability.** The Engineer understands and can
   evaluate the full LICK signing chain: HMAC-SHA256 service-to-service
   floor, RSA-4096 HSM-backed sovereign ceiling, tri-party key ceremony,
   policy-binding requirement, and the receipt chain that every signing
   operation deposits on KoreChain. The Engineer can identify a signing
   floor breach from a KoreChain audit record.

4. **Cross-module cascade analysis.** The Engineer reasons about failure
   cascades that span `KoreNet.API`, `KoreOrchestrator`, `KoreVault`,
   `RailSync`, and `LICK`, identifying which failures propagate downstream
   silently and which are surfaced by the `OmniView` drift-score
   reconciliation across the five ledger layers.

5. **Sovereign corridor hardening.** The Engineer can design a
   `CorridorManifest` that enforces asset-class and jurisdiction
   restrictions, evaluate an existing manifest for entitlement gaps, and
   specify the `GatewayPolicyScope` bindings that govern each corridor
   segment from ingress to rail dispatch.

6. **Active-active AKS operational authority.** The Engineer understands
   the `akskoreneet` cluster topology: regional AKS nodes, the Azure
   Traffic Manager sovereign health probe, the fail-over SLO, and the
   `KORS.GoLive` 19-section activation pipeline. The Engineer can
   determine from live cluster state whether the platform is at sovereign
   parity across all active regions.

7. **Evidence brokerage and chain integrity.** The Engineer can evaluate
   the output of the `EvidenceBroker` — PACS.008, MT103, and blockchain
   receipts — and determine whether each receipt satisfies the
   double-anchor requirement that precedes any `APO` promotion. The
   Engineer can identify a missing or malformed anchor and prescribe the
   correct remediation.

8. **Doctrinal authority over idempotency and replay.** The Engineer knows
   the `IdempotencyTicket` lifecycle, the conditions under which the
   `ReplayLedger` is interrogated, and the exact behaviour of the gateway
   when a duplicate `UETR` (UUIDv4) arrives on a corridor that has already
   processed that identifier.

## 3. Credential Identification

| Field | Value |
|---|---|
| Credential code | `KN-E-CP` |
| Reference | `KN-CM-KA-CP-E-001` |
| Programme | Kore Academy |
| Track | Core Platform (`CP`) |
| Track slug | `core-platform` |
| Level | Engineer |
| Granting body | Kore Collective (Pty) Ltd, Reg. 2020/118214/07, acting as the constitutional registrar of the Kore Nation Academy |
| Issuing seal | Kore Nation Academy Seal, countersigned by the Board of Examiners (Core Platform chamber) and the sovereign-auditor-of-record |
| Validity window | 36 months from date of issue |
| Re-attestation cadence | Annual abbreviated re-attestation; full re-examination at month 36 |
| Bloom ceiling | Analyse / Evaluate |
| Contact hours | 210 |
| Self-study hours | 300 |
| Duration | 14 weeks (intensive, full-time) |
| Written weight | 35 % |
| Lab weight | 45 % |
| Viva weight | 20 % |
| Pass threshold | 70 % composite |
| Distinction threshold | 85 % composite |
| Credential publication path | `docs/whitepapers/courses/kore-academy/core-platform/engineer/` |
| Predecessor credential | `KN-P-CP` — Core Platform Practitioner |
| Successor credential | `KN-X-CP` — Core Platform Architect |

The credential code follows the canonical Kore Academy pattern
`KN-<level-code>-<track-code>`, where `E` is drawn from
`LEVELS["engineer"]["code"]` and `CP` is drawn from `Track.code` for the
Core Platform track, both sourced from
`docs/whitepapers/build/courses/curriculum.py`.

## 4. Positioning and Prerequisites

### 4.1 Positioning

The Core Platform Engineer credential positions its holder as the
authoritative technical owner of the sovereign gateway stack. Where
the Associate demonstrates conceptual literacy and the Practitioner
demonstrates applied command of individual subsystems, the Engineer is
expected to exercise cross-system design authority: specifying the
`CorridorManifest` constraints that govern a new payment corridor,
evaluating a proposed change to the LICK `PolicyBinding` schema for
regulatory adequacy, diagnosing a `DriftScore` anomaly that crosses
three ledger layers simultaneously, or leading a forensic review of
a failed KORS.GoLive section using only the KoreChain audit trail.

The Engineer is the first rung of the ladder at which candidates are
exposed directly to the sovereign operational posture of the production
`akskoreneet` cluster. Laboratory exercises are conducted in an
environment that mirrors the production AKS topology; candidates are
assessed on their ability to read live observability signals (OmniView
UV plane, Prometheus alert rules, OpenTelemetry spans) and to correlate
them with the Sentinel `TransactionState` evidence dossier.

Engineers holding this credential are permitted to author and ratify
sovereign runbook envelopes, to co-sign incident postmortems as
subject-matter authorities, and to act as second-reviewer in the
sovereign code-review quorum on changes that touch the Core Platform
anchor modules. They are not, by this credential alone, permitted to
initiate production deployments, to modify corridor manifests in the
live cluster, or to chair a Board of Examiners session — those
authorities require the Architect credential or above.

### 4.2 Prerequisites

| Requirement | Evidence type |
|---|---|
| `KN-P-CP` — Core Platform Practitioner credential | Scanned credential certificate or Academy registry entry |
| 24 months combined Associate + Practitioner sovereign tenure | Signed tenure attestation countersigned by line manager and sovereign auditor |
| Two signed production incident postmortems on record | Two ratified postmortem envelopes in the Honour Ledger, each signed by the candidate as primary author or named subject-matter reviewer |
| Current Kore Nation Bond of Honour | Bond instrument on file, no outstanding Honour Ledger adverse entries |

Admission to the Engineer programme is conditional on all four
requirements being satisfied at the date of enrolment. Candidates
who have not yet completed 24 months of sovereign tenure but who hold
the Practitioner credential may register as provisional candidates;
their enrolment is confirmed when the tenure requirement is met,
provided this occurs within 90 days of provisional registration.

## 5. Learning Outcomes

Each outcome is identified by a canonical code of the form `KN-E-CP-LO-nnn`,
carries a Bloom taxonomy tag, and is expressed as a stand-alone declaration
of competence that can be evaluated independently.

### LO-001 — Analyse: APO pipeline state transitions
**Bloom tag:** Analyse

The Engineer deconstructs the `APO` spendability pipeline
(`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`) into its four transitions,
identifies the evidence class required to authorise each transition, names
the Sentinel `TransactionState` value that accompanies each settled state,
describes the KoreChain anchor event that witnesses each promotion, and
traces the exact code path inside `RailSync.Module/Services/UniversalVisibilityService.cs`
responsible for gate-checking each transition. The Engineer can demonstrate,
using a raw event stream from the KoreChain audit trail, whether a specific
transaction crossed from `DEPENDABLE` to `AVAILABLE` correctly and can
identify all conditions under which that transition would be refused.

### LO-002 — Evaluate: LICK signing-floor adequacy
**Bloom tag:** Evaluate

The Engineer evaluates whether a given LICK `PolicyBinding` configuration
satisfies all four doctrinal requirements: named envelope, named authorised
signer, named authorised counterparty, and bounded validity window. The
Engineer judges, from a supplied signing-request audit record, whether the
HMAC-SHA256 floor or the RSA-4096 HSM ceiling was correctly applied for
the transaction class in question, and specifies the remediation required
if the wrong floor was used. The Engineer can read the KoreChain receipt
chain entry for a signing event and confirm whether the tri-party key
ceremony produced the required co-signed ceremony receipt.

### LO-003 — Analyse: Gateway policy enforcement cascade
**Bloom tag:** Analyse

The Engineer traces the full ingress enforcement cascade in `KoreNet.API`:
LICK HMAC-SHA256 verifier middleware, `KoreID` persona certificate
validation, `GatewayPolicyScope` entitlement triple resolution,
`InvisibleForceValidator` sanctions-screening hook, and the
`FailClosedInterceptor` that emits `policy.denied` on any validation gap.
The Engineer identifies which layer fires first for a given input class,
explains the dependency ordering of the middleware pipeline, and can
diagnose a misconfigured middleware registration from a Prometheus
counter time-series showing an unexpected failure distribution across
middleware stages.

### LO-004 — Analyse: KoreOrchestrator saga decomposition
**Bloom tag:** Analyse

The Engineer deconstructs a `KoreOrchestrator` saga plan into its
constituent steps, identifies the compensating action declared for each
step, and evaluates the saga for consistency: every sub-step either reaches
its terminal success state or executes a compensation, with no permissible
half-state. The Engineer names the modules that receive compensation
instructions in the event of a downstream failure — `KoreVault`
un-encumbrance, LICK revocation, Sentinel rollback intent — and traces
the event ordering on the KoreChain audit trail that provides forensic
evidence of a complete or incomplete compensation cycle.

### LO-005 — Evaluate: KoreVault encumbrance and APO coupling
**Bloom tag:** Evaluate

The Engineer judges the correctness of a `KoreVault` encumbrance record
relative to a live PayLockX `Lock` primitive, determines whether the
encumbered capital satisfies the balance-of-record requirement for a given
APO state, and evaluates the five-layer drift-score computation performed
by `OmniView` across the edge ledger (`KoreNet.API`), core ledger
(`Fabric.Data`), vault ledger (`KoreVault`), chain ledger (`KoreChain`),
and rail ledger (`GBCC`/`KoreSettlement`). The Engineer prescribes
reconciliation actions for a non-zero drift score and can estimate the
operational exposure created by delayed reconciliation on a live corridor.

### LO-006 — Analyse: RailSync dispatcher routing logic
**Bloom tag:** Analyse

The Engineer analyses the `RailDispatcher` routing algorithm inside
`RailSync`, tracing how a settlement intent submitted through `KoreNet.API`
is matched to the authoritative rail (SWIFT PACS.008, MT103, RTGS, CBDC
on-ramp, or Bitcoin–Fiat relay) via the `CorridorManifest` and
`GatewayPolicyScope` bindings. The Engineer identifies the conditions under
which a `RailFailoverPlan` is activated, the OmniView signal that triggers
a failover evaluation, and the KoreChain evidence record that documents
the failover decision.

### LO-007 — Evaluate: UETR idempotency enforcement
**Bloom tag:** Evaluate

The Engineer evaluates the idempotency guarantees of `KoreNet.API` by
examining the `IdempotencyTicket` lifecycle: creation on first receipt of
a UETR (UUIDv4), audit-trail recording, rejection semantics for duplicate
UETRs, and expiry management. The Engineer judges whether a given
`ReplayLedger` state demonstrates correct rejection of a replayed envelope
and identifies the operational window during which a replay attack on an
expired ticket could succeed if the expiry handling contains a race
condition.

### LO-008 — Analyse: SubmissionEnvelope structure and validation
**Bloom tag:** Analyse

The Engineer deconstructs a `SubmissionEnvelope` into its constituent
fields — UETR, LICK signature, KoreID persona certificate, corridor
identifier, asset class, amount, beneficiary descriptor, ISO 20022
message reference, and compliance metadata — and identifies the
validation rules applied to each field by the gateway middleware. The
Engineer can construct a synthetic `SubmissionEnvelope` that passes
all validation layers and can design a minimal mutation of a valid
envelope that would cause failure at a specified middleware layer.

### LO-009 — Analyse: Active-active AKS topology
**Bloom tag:** Analyse

The Engineer analyses the `akskoreneet` AKS deployment topology: the
multi-region active-active posture, the Azure Traffic Manager sovereign
health probe, the ingress controller configuration exposing
`api.korenet.cloud`, `hooks.korenet.cloud`, and
`api.internal.korenet.cloud`, and the KORS.GoLive 19-section arming
sequence. The Engineer determines from live cluster state whether the
platform is at sovereign parity across all active regions and identifies
the conditions that cause the Traffic Manager to route around a degraded
regional instance.

### LO-010 — Evaluate: EvidenceBroker receipt adequacy
**Bloom tag:** Evaluate

The Engineer evaluates whether the receipts emitted by the `EvidenceBroker`
— PACS.008 from `KoreSettlement`, MT103 from `GBCC`, and blockchain
receipts from `KoreChain` — satisfy the double-anchor requirement that
must precede an `APO` promotion from `DEPENDABLE` to `AVAILABLE`. The
Engineer judges the completeness of a receipt by inspecting the
KoreChain anchor event and the corresponding PostgreSQL write, and
specifies the corrective action required if one of the two anchor legs
is absent.

### LO-011 — Analyse: GatewayTelemetry signal interpretation
**Bloom tag:** Analyse

The Engineer analyses the `GatewayTelemetry` output from `KoreNet.API` —
OpenTelemetry spans, Prometheus counter/histogram metrics, SignalR UV
state broadcasts — and correlates telemetry signals with specific
subsystem states. The Engineer can identify an anomalous middleware
failure rate from a Prometheus time-series, trace the root cause to a
specific gateway policy layer using OpenTelemetry span attributes, and
verify that the `OmniView` UV state broadcast reflects the operational
reality of the gateway within the defined reconciliation window.

### LO-012 — Evaluate: SovereignHeader binding correctness
**Bloom tag:** Evaluate

The Engineer evaluates the `SovereignHeader` attached to every outbound
gateway response: the LICK-signed attestation that the request was
processed under a valid entitlement, the KoreChain receipt reference,
the corridor identifier, and the Sentinel dossier identifier. The
Engineer judges whether a given response header satisfies all four
doctrinal requirements and identifies the Sentinel `TransactionState`
value that should accompany the header for each valid stage of
processing.

### LO-013 — Analyse: BreakGlassProcedure invocation conditions
**Bloom tag:** Analyse

The Engineer analyses the `BreakGlassProcedure` invocation envelope:
the triggering conditions (sustained corridor failure exceeding SLO
threshold, active Sentinel freeze directive, KORS.GoLive 19-section
failure at a named section), the quorum of signatories required to
authorise break-glass, the scope of entitlement unlocked during
break-glass, and the mandatory KoreChain audit record that must be
created before any break-glass action is taken. The Engineer identifies
the doctrinal constraint that prohibits reuse of a break-glass
authorisation for a different condition than the one that triggered it.

### LO-014 — Evaluate: CorridorManifest regulatory adequacy
**Bloom tag:** Evaluate

The Engineer evaluates a `CorridorManifest` — the document that names
the permitted asset classes, jurisdictions, counterparty classes, rail
types, and entitlement requirements for a sovereign payment corridor —
against the applicable regulatory anchors (ISO 20022 CBPR+ usage
guideline, FATF Recommendation 16, PSD2 / PSD3 scope, BIS Principles
for Financial Market Infrastructures). The Engineer judges whether each
corridor parameter satisfies the corresponding regulatory requirement
and prescribes the minimum amendments needed to bring a non-compliant
manifest into doctrinal conformance.

### LO-015 — Analyse: Cross-module failure cascade propagation
**Bloom tag:** Analyse

The Engineer traces the propagation of a specified failure (LICK signing
floor unavailability, KoreVault encumbrance timeout, RailSync dispatcher
crash, EvidenceBroker receipt delivery failure) across the Core Platform
module boundary, naming which `OmniView` signals are emitted at each
stage, which Sentinel `TransactionState` transitions are triggered, which
KoreChain audit events are recorded, and which downstream modules are
shielded versus which are exposed to cascading impact. The Engineer
proposes a bounded remediation sequence that restores the platform to
sovereign parity without any unconstrained state.

### LO-016 — Evaluate: Sentinel TransactionState dossier completeness
**Bloom tag:** Evaluate

The Engineer evaluates a Sentinel evidence dossier for a transaction
that has reached `TransactionState.FROZEN` (value 12,
`Sentinel.Module/Enums/SentinelEnums.cs`) and determines whether the
dossier satisfies all regulatory and doctrinal requirements: LICK-signed
freeze directive, jurisdictional basis, evidentiary audit trail, the
corresponding `SentinelState` tier from
`KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs`, external-authority
notification status, and the `LiftAuthorisation` quorum required to
reverse the freeze.

### LO-017 — Analyse: KORS.GoLive section dependencies
**Bloom tag:** Analyse

The Engineer analyses the 19-section KORS.GoLive autonomous activation
pipeline, identifies the dependency ordering of its sections, specifies
the KoreChain artefact that each section must produce before the next
section may begin, and determines the correct remediation when a specific
section fails during a live activation event. The Engineer can reconstruct
the activation state from a KoreChain audit trail and determine precisely
which sections completed successfully and which failed, without relying on
application-layer logs that may be off-platform.

## 6. Topic Canon

### Topic 1 — Sovereign Gateway Architecture (KoreNet.API)

**1.1 Middleware pipeline structure and ordering**
The `KoreNet.API` middleware pipeline is the primary enforcement surface of
the sovereign gateway. The pipeline's ordering is doctrinal: LICK HMAC-SHA256
verifier fires first, before any application-layer handling; `KoreID` persona
certificate validation follows; `GatewayPolicyScope` entitlement triple
resolution precedes all business routing; `InvisibleForceValidator`
sanctions-screening fires before any downstream dispatch; and the
`FailClosedInterceptor` monitors the pipeline for any gap that the prior
layers did not explicitly resolve. Engineers understand the consequence of
reordering any stage and can predict the failure mode introduced by each
permutation.

**1.2 UETR lifecycle and IdempotencyTicket management**
Every instruction entering `KoreNet.API` carries a UETR (UUIDv4) that
identifies the logical transfer uniquely across all corridors and all time.
The gateway allocates an `IdempotencyTicket` on first receipt, records the
ticket on KoreChain, and associates it with the `SubmissionEnvelope` hash.
Duplicate arrivals with the same UETR trigger the `ReplayLedger` lookup:
if a ticket exists and has not expired, the gateway returns the previously
recorded outcome without re-executing the instruction. Engineers understand
the expiry semantics, the race conditions at ticket boundary, and the
KoreChain evidence required to prove idempotency to a regulator.

**1.3 SovereignHeader construction and validation**
Every outbound response from `KoreNet.API` carries a `SovereignHeader`
block: LICK-signed attestation, KoreChain receipt reference, corridor
identifier, Sentinel dossier reference, and UV state at time of response.
Engineers can construct the correct header for each stage of processing,
validate a received header against the corresponding KoreChain record, and
identify a header that has been tampered with or replayed.

**1.4 Active-active topology and Traffic Manager health probing**
The production `KoreNet.API` deployment spans multiple AKS regions under
a single Azure Traffic Manager profile. The Traffic Manager executes a
sovereign health probe against each regional instance on a defined cadence;
a probe failure triggers routing away from the degraded region within the
defined SLO window. Engineers understand the probe contract, the cluster
maintenance posture required to pass the probe, and the recovery sequence
that brings a degraded region back into the active-active set.

**1.5 GatewayTelemetry plane: OpenTelemetry, Prometheus, SignalR**
Every request handled by `KoreNet.API` emits an OpenTelemetry span tagged
with the UETR, corridor identifier, and Sentinel dossier reference.
Prometheus counters and histograms expose middleware-layer failure rates,
rail-dispatch latencies, and corridor throughputs. SignalR carries
real-time UV state updates to OmniView consoles. Engineers can interpret
this telemetry plane — identifying bottlenecks, confirming policy
enforcement, and correlating anomalies with specific instrumentation
events from the production cluster.

### Topic 2 — LICK Cryptographic Spine

**2.1 Dual-floor cryptographic architecture**
LICK operates a dual-floor cryptographic architecture: HMAC-SHA256 (RFC 2104)
for high-throughput service-to-service attestation and JWT bearer validation,
and RSA-4096 HSM-backed (FIPS 140-3 Level 3, Azure Dedicated HSM) for
sovereign-tier authorisations. Engineers understand the precise conditions
that require the HSM ceiling rather than the HMAC floor and can evaluate a
signing decision against this criteria matrix.

**2.2 PolicyBinding schema and no-policy-no-sign invariant**
Every LICK signing request must be accompanied by a `PolicyBinding` that
names: the envelope being signed, the authorised signer, the authorised
counterparty, the validity window, and the authorised rail. A request
missing any element is rejected at the LICK gateway and logged to KoreChain
as a signing-floor breach. Engineers can author a complete `PolicyBinding`,
evaluate an existing binding for doctrinal adequacy, and diagnose a
signing-floor breach from a KoreChain breach record.

**2.3 Tri-party key ceremony and receipt chain**
Key generation, rotation, and destruction are never performed by a single
party. Every ceremony requires three participants: the operator quorum
member, the compliance officer, and the external notary. The ceremony emits
a signed ceremony receipt deposited on KoreChain alongside the HSM
attestation log, creating the receipt chain that proves the lineage of
every active signing key. Engineers can trace the receipt chain for a given
key, identify a gap that would indicate an unauthorised ceremony, and
specify the remediation required.

**2.4 Key rotation cadence and HSM custody**
LICK maintains a defined rotation cadence for each key class. The
operator-tier HMAC secrets rotate on a monthly cadence; sovereign-tier
RSA-4096 HSM keys rotate annually unless a compromise event triggers an
emergency rotation. The HSM custody protocol defines the quorum required
for each rotation class and the KoreChain evidence that must be deposited
before the old key is retired. Engineers understand the operational risk
of a missed rotation and can model the time-window of exposure.

**2.5 Audit path: KoreChain signing-event indexing**
Every LICK signing event — whether HMAC floor or HSM ceiling — produces a
KoreChain event that indexes the UETR, the signing key identifier, the
`PolicyBinding` hash, and the ceremony receipt reference if applicable.
Engineers can reconstruct the complete signing history for a given
transaction from the KoreChain index and verify that no signing event is
missing from the sequence.

### Topic 3 — APO Spendability Pipeline and KoreVault

**3.1 VISIBLE state and initial rail receipt**
`VISIBLE` is the first state in the APO pipeline. A credit becomes
`VISIBLE` when `KoreNet.API` ingests the inbound settlement instruction
and the raw rail receipt (PACS.008 or MT103) has been delivered to the
`EvidenceBroker`. At this point the funds are not yet confirmed, not yet
available for spending, and not yet encumbered — they are merely declared.
Engineers understand what must be true of the rail receipt for the
`VISIBLE` state to be valid and what constitutes a malformed receipt.

**3.2 DEPENDABLE state and settlement-rail confirmation**
`DEPENDABLE` represents confirmed receipt: the settlement rail has
returned a positive confirmation, the `EvidenceBroker` has validated the
confirmation against the original receipt, and a first KoreChain anchor
has been deposited. The `PayLockX` encumbrance is armed at this state.
Engineers trace the exact sequence of events within `KoreVault` and
`RailSync` that effect this promotion and can identify a promotion that
was made without the mandatory KoreChain anchor.

**3.3 AVAILABLE state and double-anchor inclusion**
`AVAILABLE` means the credit has cleared both the settlement rail and
the KoreChain double-anchor: PostgreSQL write to `Fabric.Data` plus
KoreChain hash as a single atomic receipt, with an external anchor on
Bitcoin (`OP_RETURN`) or Ethereum (`AnchorContract`) confirming
inclusion. `OmniView` computes a zero drift-score across all five
ledger layers before this state is granted. Engineers understand the
conditions under which the drift-score can be non-zero after the
external anchor confirms and know what corrective sequence is required.

**3.4 SPENDABLE state and entitlement clearance**
`SPENDABLE` is the terminal productive state: the credit has passed
entitlement confirmation, risk clearance (Sentinel `TransactionState`
below SUSPICIOUS_ACTIVITY), behavioural matching (Hummingbird baseline
comparison), and treasury sign-off (KoreTreasury). Engineers review the
complete checklist for each of these sub-conditions, identify the most
common cause of failed promotion to `SPENDABLE` in production, and
specify the corrective path for each failure mode.

**3.5 KoreVault five-layer drift reconciliation**
`OmniView` computes a continuous drift score across five independently
sourced balance representations: edge ledger (`KoreNet.API` ingress
events), core ledger (`Fabric.Data` transactional store), vault ledger
(`KoreVault` encumbrance and balance table), chain ledger (`KoreChain`
committed events), and rail ledger (`GBCC`/`KoreSettlement` settlement
confirmations). A non-zero drift score between any pair of layers halts
outbound movement on the affected corridor. Engineers understand the cause
of each inter-layer divergence type and can specify a bounded reconciliation
sequence that restores zero drift.

### Topic 4 — KoreOrchestrator Saga Engine

**4.1 Saga plan composition and compensating actions**
`KoreOrchestrator` accepts a business intent and emits a saga plan: an
ordered sequence of concrete actions across `KoreVault`, `KoreSettlement`,
`PayLockX`, `Sentinel`, and `LICK`. Every step in the plan declares its
compensating action at composition time. Engineers can audit a saga plan
for completeness — verifying that every step has a compensation — and can
trace a partially executed saga to determine which compensations remain
outstanding.

**4.2 Persona routing and entitlement binding**
Every saga involves multiple personas. `KoreOrchestrator` binds each
persona to its entitlement envelope at plan construction time. For
high-value transfers, the signer quorum (typically two of: BW Maiden,
Governor, Kore Society Sovereign DAO Cooperative, General Benjii) must
co-sign the release note before the saga advances to the KoreSettlement
dispatch step. Engineers understand the entitlement binding model, can
identify a persona routing error from the KoreChain saga event
sequence, and know the quorum thresholds for each authorisation class.

**4.3 AI-advisory integration with policy-over-AI rule**
`KoreOrchestrator` queries the QU.E.S.T. LLM-assisted advisory plane for
corridor selection, rail selection, and timing decisions. The advisory
output is blended with the hard policy engine output and both are recorded
in the Sentinel evidence dossier. The doctrinal `policy-over-AI` rule
states that a policy-engine deny always prevails over an AI advisory
approve. Engineers can evaluate a saga decision audit record, determine
whether the correct rule was applied, and identify a dossier that
inappropriately records an AI advisory as a policy decision.

**4.4 Escrow choreography and release conditions**
`KoreOrchestrator` manages escrow lifecycles: arming the escrow vault
position through `KoreVault`, specifying the release conditions in the
escrow instrument, routing release confirmations back from the external
counterparty, and triggering the `PayLockX` release when all conditions
are met. Engineers understand the escrow state machine, can identify a
stale escrow that should have been released or returned, and know the
quorum required to force-release a disputed escrow.

**4.5 Human-in-the-loop ladder and Sentinel escalation integration**
When a saga step produces a Sentinel alert that escalates to a tier
requiring human review, `KoreOrchestrator` suspends the saga and emits
a human-in-the-loop hold, placing the transaction into a defined
`TransactionState` waiting state. The hold requires a review,
disposition, and countersignature from the specified Sentinel escalation
tier before the saga may resume or be abandoned with full compensation.
Engineers understand the interaction between the saga suspension state,
the Sentinel dossier, and the KoreChain evidence of the hold and
disposition events.

### Topic 5 — RailSync Rail Dispatch Engine

**5.1 Rail selector and CorridorManifest matching**
`RailSync` receives a normalised settlement intent from `KoreOrchestrator`
and selects the authoritative rail by matching the intent against all
active `CorridorManifest` entries. A manifest entry specifies the
permitted asset class, jurisdiction pair, rail type, settlement window,
and counterparty class. Engineers can trace this matching algorithm,
construct a `CorridorManifest` entry for a new corridor, and identify a
misconfigured manifest that would route a payment to an incorrect rail.

**5.2 PACS.008 framing and ISO 20022 CBPR+ compliance**
Every cross-border settlement dispatched by `RailSync` via the SWIFT
connector is framed as ISO 20022 PACS.008, following the CBPR+ usage
guideline. Engineers can construct a valid PACS.008 fragment by hand —
naming the mandatory fields, the optional-but-required CBPR+ extensions,
and the KoreNet corridor-routing metadata — and can identify a malformed
fragment by inspection without reference to a schema validator.

**5.3 MT103 framing for legacy SWIFT corridors**
For corridors using legacy SWIFT MT messaging, `RailSync` emits MT103
instructions via the translation surface, mapping ISO 20022 fields to
MT field numbers and applying the field-76 doctrine for structured
sender-to-receiver information. Engineers understand the lossy nature
of this translation, the fields that cannot be faithfully round-tripped
from PACS.008 to MT103 and back, and the regulatory implications of
the missing fields.

**5.4 RTGS, CBDC, and Bitcoin–Fiat rail adapters**
Beyond SWIFT, `RailSync` maintains adapter surfaces for domestic RTGS
rail connectors, CBDC bridge adapters, and the Bitcoin–Fiat relay used
for stablecoin and BTC settlement corridors. Engineers understand the
settlement finality semantics of each rail class, the confirmation
depth required on the Bitcoin–Fiat relay before an `APO` promotion
is triggered, and the `KoreBridge` interaction layer that mediates
cross-chain atomic swaps feeding the Bitcoin–Fiat relay.

**5.5 RailFailoverPlan activation and OmniView signal**
When the primary rail on a corridor becomes unavailable, `RailSync`
evaluates the active `RailFailoverPlan` — a deterministic document specifying
the alternate rail and the conditions under which it may be used. The
failover decision is gated by an OmniView signal confirming that the
alternate rail is healthy and that the corridor's `CorridorManifest`
permits the switch. The failover event is recorded on KoreChain.
Engineers can evaluate a failover plan, determine whether the OmniView
signal correctly gates the activation, and verify the KoreChain record.

### Topic 6 — Sentinel Integration from the Core Platform Perspective

**6.1 TransactionState enum (CREATED = 0 to FROZEN = 12)**
The Sentinel `TransactionState` enum defined in
`Sentinel.Module/Enums/SentinelEnums.cs` provides thirteen discrete states
for every transaction passing through the Core Platform. Engineers know
each value: `CREATED` (0), `SUBMITTED` (1), `IN_FLIGHT` (2), `PENDING` (3),
`CONFIRMED` (4), `SETTLED` (5), `VISIBLE` (6), `DEPENDABLE` (7),
`AVAILABLE` (8), `SPENDABLE` (9), `REJECTED` (10),
`SUSPICIOUS_ACTIVITY` (11), and `FROZEN` (12). Engineers can determine
from a Sentinel evidence dossier which value is current and whether the
transition to that value was correctly evidenced.

**6.2 SentinelState tier-escalation enum**
The `SentinelState` enum defined in
`KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs` governs the
institutional escalation tier, separate from the per-transaction
`TransactionState`. Each tier specifies the review authority required
and the time-limit on the hold. Engineers understand the mapping between
`SentinelState` tiers and the human-in-the-loop personas required at
each tier, and can determine from a live dossier whether the correct
authority is reviewing the hold.

**6.3 FROZEN directive and LiftAuthorisation quorum**
A `TransactionState.FROZEN` (12) directive suspends all spendability on
the affected vault position and emits a `KorePulse` freeze signal to
all downstream systems. The freeze can be lifted only by a
`LiftAuthorisation` carrying the quorum-countersigned order of the
specified authority level. Engineers know the quorum required for each
freeze authority class, can evaluate a `LiftAuthorisation` for
adequacy, and understand the KoreChain evidence path that must exist
between the freeze directive and the lift authorisation.

**6.4 Hummingbird behavioural baseline and APO coupling**
The Hummingbird `BehaviouralBaseline` is a per-counterparty and
per-institutional instrument that tracks historical transaction
patterns. A divergence from baseline triggers a Sentinel
`HummingbirdSniff` alert, which can block an `APO` promotion to
`SPENDABLE` if the risk score exceeds the configured threshold.
Engineers understand the baseline construction model, the alert
triggering threshold, and the `KoreOrchestrator` saga path that routes
a baseline-flagged transaction to human review.

**6.5 Sentinel evidence dossier construction for Core Platform events**
Every `KoreNet.API` event that touches the Core Platform — ingress, rail
dispatch, APO promotion, break-glass invocation, failover activation —
produces a Sentinel evidence dossier entry. Engineers can construct a
complete dossier entry for each event class, verify that a given dossier
satisfies the regulatory reporting requirements for the jurisdiction pair
of the corridor, and identify a missing or malformed dossier entry.

### Topic 7 — Observability and Operational Engineering

**7.1 OmniView UV state plane and drift-score computation**
`OmniView` maintains the Universal Visibility (UV) state plane: a
real-time aggregation of the five ledger layers that continuously
computes the drift score for every active corridor. The drift score
is the primary operational signal for the Core Platform Engineer;
a non-zero score on any corridor initiates a structured response.
Engineers understand the UV state broadcast mechanism, the SignalR
hub architecture, and the reconciliation query that `OmniView` executes
against each ledger layer.

**7.2 Prometheus alert rules and Sentinel-aware escalation**
Core Platform Prometheus alert rules cover: gateway middleware failure
rates, rail dispatch latency SLOs, corridor drift-score thresholds,
LICK signing error rates, vault encumbrance staleness, and
KoreChain anchor lag. Each alert escalation path is Sentinel-aware:
a breach of a defined threshold triggers both a Prometheus alert and a
Sentinel dossier event. Engineers can write and evaluate Prometheus
alert expressions for Core Platform signals, map them to the
corresponding Sentinel `TransactionState` values, and verify that the
escalation path is correctly wired.

**7.3 OpenTelemetry span structure for Core Platform operations**
Every significant Core Platform operation — gateway request, LICK signing
event, rail dispatch, APO promotion, saga step, KoreChain anchor —
emits an OpenTelemetry span. The span carries the UETR, corridor
identifier, module name, and Sentinel dossier reference as standard
attributes. Engineers can interpret span trees for a multi-module
transaction, identify a missing span that indicates an untraced code
path, and correlate span latencies with corridor performance SLOs.

**7.4 Incident dossier authoring and postmortem discipline**
When a Core Platform incident occurs — a sustained drift score, a
KORS.GoLive section failure, a signing-floor breach, or a failed APO
promotion — an `IncidentDossier` must be created, populated with a
timeline, evidence references, and sign-offs, and ultimately ratified
into the Honour Ledger as a postmortem. Engineers understand the
mandatory fields of an `IncidentDossier`, the sign-off quorum required
for ratification, and the corrective action doctrine that prevents a
postmortem from being closed without binding remediation actions.

**7.5 KORS.GoLive 19-section pipeline: section dependencies and failure handling**
The KORS.GoLive activation pipeline sequences 19 sections, each of which
must produce a KoreChain artefact before the next section begins. Engineers
can name each section, describe its artefact, identify which earlier
sections are its prerequisites, and specify the remediation enacted when
a section fails during a live activation. Engineers understand that the
pipeline is fail-closed: a failed section halts activation and does not
permit manual bypass unless a `BreakGlassProcedure` is invoked with
the required quorum.

### Topic 8 — Regulatory and Doctrinal Architecture

**8.1 ISO 20022 CBPR+ messaging obligations**
The Kore Nation sovereign rails are obligated to produce and consume ISO
20022 messages conforming to the CBPR+ usage guideline published by the
SWIFT CBPR+ group. Engineers understand the mandatory elements at the
CBPR+ level beyond the base ISO 20022 schema, can evaluate a PACS.008
message for CBPR+ compliance, and know the consequence of a non-compliant
message at a correspondent-bank parser.

**8.2 FATF Recommendation 16 (Travel Rule) and SubmissionEnvelope**
FATF Recommendation 16 requires that VASP-to-VASP transfers above the
applicable threshold carry originator and beneficiary identifying
information. The `SubmissionEnvelope` encodes this information in the
`TravelRulePayload` field. Engineers understand the threshold triggering
conditions, the required fields within the `TravelRulePayload`, and the
Sentinel `TransactionState` path for a transfer that fails Travel Rule
screening.

**8.3 PSD2 / PSD3 strong authentication and the KoreID persona model**
PSD2 and, in the evolving legislative landscape, PSD3 impose strong
customer authentication requirements on payment initiation services.
The `KoreID` persona certificate model satisfies this requirement via
LICK-signed multi-factor attestation. Engineers understand how the
`KoreID` certificate is constructed, what the certificate chain must
contain to satisfy PSD2 SCA requirements, and how a PSD2 SCA audit
is conducted against the KoreChain evidence trail.

**8.4 BIS Principles for Financial Market Infrastructures (PFMI)**
The BIS PFMI (CPMI-IOSCO, 2012) provides 24 principles governing legal
basis, governance, risk management, and settlement finality for
financial market infrastructures. Engineers understand the principles
most directly applicable to the Kore Nation sovereign rails — legal
framework (Principle 1), governance (Principle 2), settlement finality
(Principle 8), money settlements (Principle 9), and operational risk
(Principle 17) — and can map specific Core Platform design decisions
to compliance with each applicable principle.

**8.5 Bond of Honour and Honour Ledger discipline**
Every Core Platform Engineer holds the Kore Nation Bond of Honour — a
real sovereign undertaking that binds the Engineer's professional
conduct to the doctrinal requirements of the Kore Nation. Breaches of
the Bond — including misrepresentation of evidence, falsification of a
postmortem, or unauthorised use of a `BreakGlassProcedure` — are
adjudicated by the Bond Court and may result in a Honour Ledger adverse
entry, suspension, or credential revocation. Engineers understand the
scope of the Bond, the evidentiary standard required for a Bond Court
referral, and the procedure for a candidate who believes the Bond has
been incorrectly threatened.

## 7. Assessment Architecture

### 7.1 Weighting and duration

| Component | Weight | Duration / extent | Pass threshold |
|---|---|---|---|
| Written examination (Section A–D) | 35 % | 4 hours (closed book with authorised reference card) | 70 % weighted composite |
| Laboratory corridor (L-01 to L-12) | 45 % | 5-day supervised corridor + 3-day unsupervised extension | 70 % weighted composite |
| Viva / case defence | 20 % | 90 minutes (double-panel, minimum 2 senior Examiners) | 70 % weighted composite |
| **Composite** | **100 %** | — | **70 % for pass; 85 % for distinction** |

### 7.2 Section breakdown — Written examination

| Section | Description | Questions | Weight |
|---|---|---|---|
| A — Short answer | Precise factual recall with analysis | 25 | 30 % of written |
| B — Scenario analysis | Multi-paragraph engineered response | 10 | 40 % of written |
| C — Artefact inspection | Evaluate a supplied artefact (envelope, dossier, manifest, code excerpt) | 5 | 20 % of written |
| D — Doctrinal essay | Extended analytical argument defending or challenging a doctrinal position | 3 prompts (choose 2) | 10 % of written |

### 7.3 Laboratory corridor structure

The laboratory corridor mirrors the `akskoreneet` production topology
using a dedicated `koreneteng` AKS namespace. Candidates receive access
to the LICK signing service, a KoreVault test vault with preconfigured
positions, a RailSync simulator serving simulated PACS.008 confirmations,
a Sentinel dossier writer, and the OmniView UV console. All exercises
are logged and submitted as part of the evidence envelope.

| Exercise | Theme | Marks |
|---|---|---|
| L-01 through L-08 | Structured exercises covering Topics 1–8 | 8 × 10 marks |
| L-09 through L-12 | Advanced cross-module exercises | 4 × 15 marks |
| **Total** | — | **140 marks (normalised to 100)** |

### 7.4 Viva / case defence structure

The viva is drawn from the `05-case-scenarios.md` bank. The panel selects
two cases for presentation, assigns the candidate a role (Engineer under
examination, incident lead, design reviewer), and allows 20 minutes of
preparation. Each case is defended for 30 minutes, with 10 minutes of
examiner-directed questions. The final 10 minutes are reserved for
cross-examination between cases.

## 8. Evidence Envelope

| Artefact | Requirement |
|---|---|
| `01-syllabus.md` | Candidate signature confirming receipt and acceptance of the assessment terms |
| `02-handbook.md` | Three annotated paragraphs from the handbook, each demonstrating a specific LO, submitted as pre-work prior to the written examination |
| `03-lab-runbook.md` | All 12 exercise submission artefacts uploaded to the sovereign evidence repository, LICK-signed by the laboratory instructor |
| `04-mock-exam.md` | One full mock examination sitting under timed conditions, reviewed and graded by a faculty member, with the candidate's annotated feedback response |
| `05-case-scenarios.md` | Two case defence transcripts prepared in advance and submitted to the panel before the viva |
| `06-instructor-guide.md` | Instructor sign-off sheet confirming attendance against contact-hour schedule |
| Honour Ledger entry | Faculty submission of candidate's Bond of Honour re-affirmation, noting the credential level and track |

## 9. Re-attestation Cadence

The `KN-E-CP` credential requires annual re-attestation during its
36-month validity period. Re-attestation consists of:

1. **Year 1 (Month 12):** An abbreviated written examination (Section A
   only, 60 minutes) administered by a registered Board of Examiners
   proctor, achieving a minimum 70 % score; plus a faculty-reviewed
   reflective statement of at least 1,000 words describing a production
   incident or design decision made during the tenure period and how it
   exercised the LOs of this credential.

2. **Year 2 (Month 24):** As Year 1, plus evidence of at least one signed
   postmortem authored or co-authored during the period, and attendance
   at a minimum of one Core Platform doctrine update session hosted by a
   faculty member holding the `KN-X-CP` or `KN-SA-CP` credential.

3. **Year 3 (Month 36):** Full re-examination under the then-current syllabus
   (which may differ from this version if a syllabus revision has been
   ratified); full six-artefact evidence envelope; full Board of Examiners
   review. A candidate who does not initiate re-examination by month 33
   will have the credential suspended at month 36 pending completion.

Candidates who allow the credential to lapse without completing
re-attestation must re-sit the full examination under the conditions
applicable to first-time candidates, including fulfilment of all
prerequisites as if applying fresh.

## 10. References

1. ISO 20022:2013 — Financial services — Universal financial industry
   message scheme (CBPR+ usage guideline, SWIFT, 2023 edition).
2. FATF Recommendation 16 — Wire Transfers. Financial Action Task Force,
   October 2021 revision.
3. BIS CPMI-IOSCO — Principles for Financial Market Infrastructures.
   Bank for International Settlements, April 2012 (updated guidance 2023).
4. PSD2 — Directive (EU) 2015/2366 of the European Parliament and of
   the Council on Payment Services in the Internal Market.
5. NIST SP 800-107 Rev 1 — Recommendation for Applications Using
   Approved Hash Algorithms. NIST, August 2012.
6. RFC 2104 — HMAC: Keyed-Hashing for Message Authentication. IETF, 1997.
7. FIPS 140-3 — Security Requirements for Cryptographic Modules. NIST, 2019.
8. RFC 4122 — A Universally Unique IDentifier (UUID) URN Namespace
   (UUIDv4 specification). IETF, 2005.
9. `Sentinel.Module/Enums/SentinelEnums.cs` — `TransactionState` enum,
   production codebase, Kore Collective (Pty) Ltd.
10. `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs` — `SentinelState`
    enum, production codebase, Kore Collective (Pty) Ltd.
11. `RailSync.Module/Services/UniversalVisibilityService.cs` — `ApoState`
    enum and transition logic, production codebase, Kore Collective (Pty) Ltd.
12. `docs/whitepapers/korenet-api.md` — KN-WP-001, Kore Collective (Pty) Ltd.
13. `docs/whitepapers/lick.md` — KN-WP-009, Kore Collective (Pty) Ltd.
14. `docs/whitepapers/korevault.md` — KN-WP-004, Kore Collective (Pty) Ltd.
15. `docs/whitepapers/koreorchestrator.md` — KN-WP-008, Kore Collective
    (Pty) Ltd.
16. `docs/whitepapers/build/courses/curriculum.py` — LEVELS and Track
    definitions, Kore Collective (Pty) Ltd.

## 11. Closing Statement

The Core Platform Engineer credential `KN-E-CP` represents a covenant
between the Kore Nation Academy and the engineering community of the
Kore Nation. Its holder is trusted to reason about the platform's
foundational subsystems at the level of their internal invariants, to
identify failure modes before they manifest in production, to evaluate
the adequacy of cryptographic and regulatory design decisions, and to
hold the sovereign discipline of the Bond of Honour without reservation.

The credential is issued under the constitutional authority of the Kore
Collective (Pty) Ltd (Reg. 2020/118214/07) acting as the registrar of
the Kore Nation Academy. It is granted on the evidence of demonstrated
competence, not on the passage of time. It carries the expectation of
re-attestation and the obligation of continued sovereign service. The
candidate who earns this credential accepts the responsibility that
accompanies analytical authority over a live sovereign financial
platform.

*Ratified by the Board of Examiners, Core Platform Chamber, Kore Nation Academy.*
