# RailSync — Universal Visibility plane and APO state-machine driver for cross-rail liquidity

**Publication.** KN-WP-029 · Core Platform · Visibility Engine
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

RailSync is the Universal Visibility plane and APO state-machine driver
for the Kore Nation. It owns the canonical advancement of every
in-flight payment through the four sovereign availability states —
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` — as defined in
`RailSync.Module/Services/UniversalVisibilityService.cs` and enforced
by `UniversalVisibilityService.ApoState`. No payment is considered
final by KoreVault, KoreLedger or any settlement pathway until RailSync
has asserted the `SPENDABLE` transition with a signed evidence
envelope. No rail, correspondent, scheme or ramp is permitted to
advance a payment's APO state by writing into KoreVault or
KoreLedger directly; every advance must come through this plane.

The module's doctrinal posture is *one canonical observable per UETR*.
Whether a payment originates through KoreSwiftNet, KoreBridge, BankServ,
the card stack, a crypto ramp or an internal exchange match, the
observable state the rest of the platform sees comes through RailSync's
UniversalVisibility service. Rail-specific idioms (`PACS.002.15`,
`ISO8583 100/110`, `BTC mined depth`, `ETH block confirmation`) are
normalised at ingress into APO states by rail-specific matchers and the
`UetrSyncService`. Drift between rail-native state and APO state is
surfaced as a `universal_visibility.drift` signal on KorePulse and worked
by KoreReconcile; it is never silently reconciled.

RailSync also owns the controlled-reversal surface through its
`ReversalService` and `RestrictionOverrideService`. A payment that has
advanced to `DEPENDABLE` or `AVAILABLE` can only be reversed by a
quorum-signed reversal envelope bearing two operator signatures, a
Sentinel clearance, and a compensating KoreVault posting through
KoreOrchestrator. Restrictions lifted outside this path do not take
effect — `InvisibleForceValidator` blocks any downstream posting whose
restriction state does not match RailSync's canonical record. In that
sense RailSync is the most frequently referenced module in the sovereign
operating loop: every other major module — KoreVault, KoreLedger,
KoreChain, OmniView, Sentinel — asks RailSync, not itself, what a
payment currently is.

This white paper defines, in sovereign institutional terms, the constitutional role of RailSync inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *RailSync operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

RailSync carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| APO Pipeline | VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE |
| Universal Visibility | Normalised state across every rail |
| Reversal Engine | Safe back-out of advanced states |
| Restriction Overrides | Quorum-signed exceptions |
| UETR Sync | Canonical identifier propagation |
| Break Workflow | Controlled exception progression |

## 3. Scope & Positioning

**RailSync is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | APO Pipeline, Universal Visibility, Reversal Engine, Restriction Overrides, UETR Sync, Break Workflow |
| Primary flow | Observe → Normalise → Advance → Evidence → Anchor |
| Upstream dependencies (authoritative sources) | KoreNet.API, KoreSwiftNet, KoreBridge, BlockchainMonitor, KoreCard, KoreOrchestrator |
| Downstream consumers (authoritative sinks) | KoreVault, KoreLedger, KoreChain, OmniView, Sentinel, KoreAudit |
| Regulatory classification | ISO 20022 pacs.002, FATF Rec. 16, PSD2 / SEPA Instant |

**RailSync is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

RailSync is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 UniversalVisibilityService

**Role.** Canonical APO state authority.

Implements `UniversalVisibilityService.ApoState` — the authoritative enum `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` used by every downstream module. Holds the advancement invariant: a state may only advance on a signed observation that meets the rail's confirmation envelope.

### 4.2 UetrSyncService

**Role.** Cross-rail UETR propagation and recovery.

Ensures every in-flight payment carries a canonical UETR across every rail and every intermediary. Detects loss through rail-specific idioms (SWIFT Trace+, ISO 8583 RRN, on-chain txid) and re-establishes the UETR binding from the composite key before RailSync will advance.

### 4.3 ReversalService

**Role.** Quorum-signed controlled reversal.

Owns the only lawful path to reverse a `DEPENDABLE` or `AVAILABLE` state. Requires a two-operator quorum LICK envelope, a Sentinel clearance, and a compensating posting through KoreOrchestrator. No other module is permitted to write a reverse state.

### 4.4 RestrictionOverrideService

**Role.** Sovereign-override restriction lifecycle.

Manages the narrow, governance-signed path for lifting or applying restrictions on a payment or slice — sanctions holds, legal-hold equivalents, operator-requested freezes. Every state change is KoreChain-anchored and visible on OmniView.

### 4.5 BreakWorkflowService

**Role.** Controlled exception progression.

Formalises the progression of a payment that cannot advance cleanly through APO (e.g. missing rail ACK, partial funds, corridor freeze). Drives the payment into break workflow rather than leaving it silently stuck; integrates tightly with KoreReconcile's break engine.

### 4.6 LickService

**Role.** RailSync-side LICK envelope binding.

Every APO advance emitted by RailSync is signed with a LICK envelope binding the UETR, the pre/post APO states, the evidence source and the observer identity. This envelope is what downstream modules verify before they accept the advance as authoritative.

### 4.7 EvidenceCollectors

**Role.** Rail-specific matchers and translators.

Per-rail components that translate rail-native state into canonical APO observations — SWIFT status reports, ISO 8583 authorisation responses, BTC/ETH/TRON confirmation depths, scheme clearing files. Each matcher is governed by a per-rail policy envelope.

### 4.8 MatchingEngine

**Role.** Corridor-scoped UETR matching.

Pairs inbound and outbound observations across a corridor to derive the canonical APO advance. Uses UETR as the primary key; falls back to the composite amount / value-date / correspondent / purpose tuple when UETR has been lost.

### 4.9 DriftEmitter

**Role.** UV-plane drift surface.

Publishes per-UETR and per-corridor drift between RailSync observed state and each downstream module's cached state (KoreVault slice posture, KoreLedger posting chain, KoreChain anchor, Mirror snapshot). Fundamental input to the cross-layer drift score.

### 4.10 SentinelFeed

**Role.** Real-time signal fan-out to Sentinel.

Streams APO advances, reversals, restriction changes and break transitions to Sentinel with policy metadata. Sentinel reacts in-band, raising escalation postures on behaviour outside policy envelopes.

### 4.11 AnchorPublisher

**Role.** KoreChain finality commitment.

Batches and anchors RailSync's signed APO-advance stream onto KoreChain within the quorum finality window, providing the externally verifiable trail that a payment moved through the canonical sovereign pipeline.

### 4.99 Operational Flow

The canonical operational flow of RailSync is:

**Observe → Normalise → Advance → Evidence → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

RailSync exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 APO advance (gRPC)

```proto
rpc AdvanceApo(ApoAdvanceRequest) returns (ApoAdvanceReceipt);

enum ApoState {
  APO_UNSPECIFIED = 0;
  VISIBLE         = 1;
  DEPENDABLE      = 2;
  AVAILABLE       = 3;
  SPENDABLE       = 4;
}

message ApoAdvanceRequest {
  string uetr = 1;
  ApoState from_state = 2;
  ApoState to_state = 3;
  string rail_evidence_source = 4;   // e.g. "swift:pacs.002", "btc:txid:depth"
  bytes  rail_evidence_digest = 5;   // SHA-256 of canonical rail evidence
  LickEnvelope observer_lick = 6;
}
```

### 5.2 Controlled reversal (JSON)

```json
POST /v1/railsync/reversals
Authorization: Bearer <koreid-governance-token>

{
  "uetr": "97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11",
  "from_state": "AVAILABLE",
  "to_state": "VISIBLE",
  "cause": "misrouted_credit_returned",
  "operators": ["kid:op_za_1", "kid:op_za_2"],
  "sentinel_clearance_id": "sen_01HQY...",
  "compensating_saga_request": {
    "saga_kind": "koreorchestrator.compensation",
    "evidence_envelope_id": "env_01HQY..."
  }
}
```

### 5.3 UV drift signal (KorePulse)

```yaml
event: universal_visibility.drift
emitted_at: 2026-04-19T08:41:03Z
uetr: 97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11
corridor_id: ZA-USD-CBPR
observed_by: railsync
observed_state: DEPENDABLE
korevault_state: VISIBLE
koreledger_state: DEPENDABLE
mirror_state: DEPENDABLE
```

## 6. Security & Compliance

Security in RailSync is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Elevation of Privilege | Direct APO state write bypassing RailSync | Architectural — InvisibleForceValidator rejects any downstream posting whose APO state does not match RailSync's canonical record. |
| Tampering | Forged APO advance observation | Every advance requires a LICK-signed rail-specific evidence envelope; unsigned or mismatched envelopes are rejected at UniversalVisibilityService. |
| Repudiation | Operator denies signing a reversal | ReversalService requires a two-operator quorum LICK envelope and Sentinel clearance; the evidence is KoreChain-anchored. |
| Denial of Service | Advance-stream saturation | Per-rail ingress rate limits + priority queues per corridor criticality + fail-closed rather than fail-open on queue exhaustion. |
| Information Disclosure | UETR exposure across rails | UetrSyncService propagates UETR only to authorised rail adapters with entitlement-bound contracts. |
| Spoofing | Restriction lift from a spoofed governance signal | RestrictionOverrideService accepts only governance-quorum-signed envelopes; no single operator can lift a restriction. |
| Tampering | Silent drift between RailSync state and KoreVault slice | DriftEmitter publishes state continuously; OmniView raises drift-score alerts that Sentinel escalates through tier postures. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every APO advance and reversal
- BLS threshold signatures for KoreChain anchor batches
- SHA-256 hash-chain on the advance-evidence stream
- mTLS TLS 1.3 between rail adapters and the UV plane

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 20022 pacs.002 | Status-report mapping to APO advancement |
| FATF Rec. 16 | Wire transfer accompanying information preserved through APO |
| PSD2 / SEPA Instant | Finality and irrevocability discipline |
| Basel III LCR | Available vs dependable liquidity classification through APO |

### 6.4 Fail-Closed Posture

RailSync is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

RailSync is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| APO advance latency p99 | ≤ 400 ms | observe-to-evidence |
| UETR sync recovery p95 | ≤ 2 s | rail-loss-to-rebind |
| Reversal dispatch p99 | ≤ 5 s | post-quorum |
| UV publish cadence | ≤ 1 s | per-UETR |
| Availability | ≥ 99.99% | rolling 30-day |

### 7.2 Runbook Triggers

- **Rail adapter outage.** Fail over to secondary adapter; hold advance for affected UETRs; surface to KoreOrchestrator for alternate-corridor evaluation.
- **APO state stuck in VISIBLE.** Check rail evidence matcher; run diagnostic via UetrSyncService; escalate to corridor operations if > 4× SLA.
- **Silent reversal attempt.** InvisibleForceValidator rejects; log and raise Sentinel CRIT-1; review operator signature chain for compromise.
- **Restriction override request.** Confirm governance-quorum LICK envelope + Sentinel clearance; if any element missing, refuse and anchor refusal.
- **Drift-score alarm on a corridor.** Hold new advances in affected direction; replay from last anchor; engage KoreReconcile break workflow.

### 7.3 Observability Surface

- KorePulse signals: `railsync.apo.advanced`, `railsync.apo.reversed`, `railsync.restriction.changed`, `universal_visibility.drift`.
- Metrics: `apo_advance_latency_ms`, `reversal_count`, `uetr_sync_latency_ms`, `drift_score_per_corridor`.
- Per-advance LICK envelope summary + evidence source in structured logs.
- Traces: end-to-end from rail observation to anchor commit.
- Dashboards: APO Lifecycle, Reversal Trail, UV Drift.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-advance signed envelope | Rail evidence source + LICK envelope |
| Per-reversal quorum envelope | Two-of-N operator signatures + Sentinel clearance |
| Per-corridor UV publication log | Published continuously, anchored hourly |
| Anchor batches on KoreChain | Advance and reversal streams |

## 8. Deployment Footprint

The production footprint of RailSync is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — railsync namespace |
| Namespace | railsync-prod |
| Runtime | .NET 10 (`RailSync.Module.csproj`) + rail adapters |
| Container image | kmsacr.azurecr.io/railsync:v1.0.0-gd8768977831f |
| Replica topology | 12 UV / 8 matcher / 4 reversal / 4 UETR-sync |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HPA on advance throughput |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

RailSync holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreNet.API | Saga instruction UETR anchoring |
| KoreSwiftNet | SWIFT-rail observations |
| KoreBridge | Bridge/crypto-rail observations |
| BlockchainMonitor | On-chain credit observations |
| KoreCard | Card-rail authorisation outcomes |
| KoreOrchestrator | Saga-step completion signals |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreVault | APO advance driving slice posture |
| KoreLedger | Posting eligibility gate |
| KoreChain | Advance-stream anchor feed |
| OmniView | Canonical UV plane publication |
| Sentinel | APO-stream surveillance |
| KoreAudit | APO transition evidence |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of RailSync. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| APO Pipeline | A standing sovereign commitment of RailSync — visible → dependable → available → spendable. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Universal Visibility | A standing sovereign commitment of RailSync — normalised state across every rail. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Reversal Engine | A standing sovereign commitment of RailSync — safe back-out of advanced states. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Restriction Overrides | A standing sovereign commitment of RailSync — quorum-signed exceptions. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Sync | A standing sovereign commitment of RailSync — canonical identifier propagation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Break Workflow | A standing sovereign commitment of RailSync — controlled exception progression. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Observe | A declared step in the canonical operational flow of RailSync. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Normalise | A declared step in the canonical operational flow of RailSync. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Advance | A declared step in the canonical operational flow of RailSync. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evidence | A declared step in the canonical operational flow of RailSync. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of RailSync. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within RailSync. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korenet-api | A versioned, signed, policy-bound interface with korenet-api. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to omniview | A versioned, signed, policy-bound interface with omniview. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by RailSync falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in RailSync is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

RailSync is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

| Change class | Authority required | Posture |
|---|---|---|
| Control-plane configuration change | Operator quorum (m-of-n, m ≥ 3) | LICK-signed; anchored on KoreChain; dry-run replay mandatory |
| Cryptographic material rotation | Operator quorum + HSM attestation | FIPS 140-3 Level 3 HSM; zero downtime; overlap retention 30d |
| Policy bundle promotion | Operator quorum + corridor owner | Shadow-mode 72h before enforcement; reversible by quorum |
| Emergency freeze | Any two sovereign operators | Immediate effect; automatic KoreChain anchor; 24h quorum review |
| Capacity / scale change | Operator quorum (advisory) | Auto-scaling bounded by pre-declared envelope |
| Schema evolution | Operator quorum + codebase PR review | Backward-compatible by contract; legacy readers retained |

No change escapes this matrix. There is no operator shortcut, no deployment fast-path, no break-glass that bypasses the LICK signature, KoreID attestation, and KoreChain anchoring of the change itself. Emergency actions exist but are *louder* than normal actions — they automatically raise the alert level, notify the full operator quorum, and require post-hoc ratification within 24 hours or the action is rolled back.

## 9d. Jurisdictional Reach

RailSync operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by RailSync produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'railsync' — originating module identifier |
| `transition` | Named flow stage (see §4.99) |
| `actor.korekoid` | KoreID signer certificate thumbprint |
| `actor.persona` | Persona class (institutional, sovereign, etc.) |
| `actor.entitlement` | Entitlement token reference |
| `payload.hash` | SHA-256 over canonical payload |
| `policy.binding` | Policy binding reference (LICK-signed) |
| `corridor` | Corridor slug (e.g. `swift.mt103`) |
| `timestamp.utc` | RFC 3339 UTC timestamp (±50ms of network) |
| `signature.lick` | HMAC-SHA256 over canonical envelope |
| `anchor.korechain.tx` | KoreChain transaction ID |
| `anchor.external` | Bitcoin / Ethereum / TRON anchor refs |

Auditors, regulators, and authorised counterparties receive envelopes through the OmniView export plane under entitlement. Exports are themselves LICK-signed, KoreID-bound, anchored on KoreChain, and *replayable* — an auditor cannot receive an envelope and then have its contents silently changed. If any field on an envelope is subsequently disputed, the on-chain anchor is the authoritative reference.

## 9f. Adversarial Scenarios

The following scenarios walk through concrete adversarial conditions faced by RailSync in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Elevation of Privilege: Direct APO state write bypassing RailSync

**Adversary intent.** An actor attempts the following against RailSync: direct apo state write bypassing railsync. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Architectural — InvisibleForceValidator rejects any downstream posting whose APO state does not match RailSync's canonical record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.railsync.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Forged APO advance observation

**Adversary intent.** An actor attempts the following against RailSync: forged apo advance observation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every advance requires a LICK-signed rail-specific evidence envelope; unsigned or mismatched envelopes are rejected at UniversalVisibilityService.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.railsync.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Operator denies signing a reversal

**Adversary intent.** An actor attempts the following against RailSync: operator denies signing a reversal. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** ReversalService requires a two-operator quorum LICK envelope and Sentinel clearance; the evidence is KoreChain-anchored.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.railsync.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing RailSync from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in RailSync. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to RailSync over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Observe.**

RailSync performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Normalise.**

RailSync performs the `normalise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Advance.**

RailSync performs the `advance` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Evidence.**

RailSync performs the `evidence` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

RailSync performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for RailSync are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-RS-01 | Silent APO advance by downstream module | Catastrophic | InvisibleForceValidator architectural gate; residual Low. |
| RR-RS-02 | Reversal without quorum | Catastrophic | ReversalService quorum + Sentinel clearance required; residual Low. |
| RR-RS-03 | Rail-adapter evidence mismatch | High | Per-adapter matcher + UETR recovery + drift surfacing; residual Medium. |
| RR-RS-04 | Restriction override without governance | Catastrophic | RestrictionOverrideService quorum-gated; residual Low. |
| RR-RS-05 | UV drift undetected | High | Continuous publish + OmniView computation + Sentinel escalation; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| APO states | 4 | VISIBLE · DEPENDABLE · AVAILABLE · SPENDABLE |
| State-advance latency | ≤ 400 ms p99 | observe-to-evidence |
| Reversal safety | 0 silent | every reversal signed and anchored |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 20022 pacs.002.001.10 — Status reports driving APO
- FATF Recommendation 16 — Wire transfer accompanying information
- PSD2 / SEPA Instant — Finality and irrevocability discipline
- Basel III LCR — Available vs dependable liquidity classification
- IETF RFC 9562 — UUID v4 / UETR discipline
- KoreNet internal: `RailSync.Module/Services/UniversalVisibilityService.cs`, `UetrSyncService.cs`, `ReversalService.cs`, `RestrictionOverrideService.cs`, `BreakWorkflowService.cs`, `LickService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-029.*
