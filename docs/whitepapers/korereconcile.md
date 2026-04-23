# KoreReconcile — Five-layer reconciliation engine with drift scoring and break workflow

**Publication.** KN-WP-028 · Core Platform · Reconciliation
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreReconcile is the standing reconciliation engine of the Kore Nation.
Its mandate is to detect, score and resolve any divergence between the
five ledger layers the platform keeps — *Core* (counterparty book of
record), *Kore* (internal KoreVault position), *Chain* (KoreChain
anchor record), *Mirror* (rail-dispatch mirror maintained by KorePulse
and KoreSettlement) and *Universal Visibility* (Omnivision drift plane)
— and to keep their inter-layer drift below the sovereign tolerance band
at all times. Every corridor, every counterparty and every currency
slice carries a continuously updated *drift score*; any score outside
its envelope raises a structured break that is worked end-to-end by the
module's break workflow.

The doctrine embedded in the module is *drift is observable before it is
material*. KoreReconcile is therefore architected to surface divergence
proactively: it performs scheduled matches at intraday cadence, ad-hoc
matches on demand, and event-driven matches triggered by anomalies
reported by Sentinel, KorePulse or OmniView. The match engine keys on
UETR as the primary identifier, falling back to the composite of
amount / value-date / correspondent / purpose when UETR propagation has
been lost across a rail. Every match pass emits a signed reconciliation
manifest, anchored on KoreChain, that the regulator handover pack can
replay without access to the live ledgers.

Break workflow is not a manual afterthought — it is a first-class
lifecycle. A break moves through `OPEN → TRIAGE → ASSIGN → RESOLVE →
ANCHOR`; each transition requires LICK-signed evidence and, for
escalations above the auto-resolvable class, a second operator
signature. Resolutions that close a break produce the compensating
posting through KoreOrchestrator (never directly) and re-run the match
engine to prove the drift has cleared. KoreReconcile never writes a
compensating entry of its own authority; it is the arbiter, not the
actor. In that capacity it is the only module in the Kore Nation with
authority to declare two layers *in agreement*.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreReconcile inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreReconcile operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreReconcile carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Five-Layer Compare | Core · Kore · Chain · Mirror · UV |
| Drift Score | Continuous divergence metric per corridor |
| Break Workflow | Structured exception lifecycle |
| Match Engine | UETR · amount · value-date · correspondent |
| Evidence Envelope | Every break backed by signed proof |
| KoreChain-Anchored Closure | Every resolved break anchored |

## 3. Scope & Positioning

**KoreReconcile is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Five-Layer Compare, Drift Score, Break Workflow, Match Engine, Evidence Envelope, KoreChain-Anchored Closure |
| Primary flow | Extract → Match → Score → Resolve → Anchor |
| Upstream dependencies (authoritative sources) | KoreLedger, KoreChain, KoreVault, KorePulse, OmniView |
| Downstream consumers (authoritative sinks) | Sentinel, KoreOrchestrator, KoreAudit, RegulatoryGateway, QU.E.S.T. |
| Regulatory classification | BCBS 239, SOX Section 404, ISO 27037 |

**KoreReconcile is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreReconcile is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreReconcileService

**Role.** Orchestration surface for match and break cycles.

Coordinates scheduled, ad-hoc and event-driven match cycles across the five ledger layers. Every cycle produces a signed manifest that is anchored on KoreChain; every divergence surfaces a structured `Break` record that moves through the module's break workflow.

### 4.2 KoreReconcileUetrSearchService

**Role.** UETR-keyed cross-layer lookup.

Resolves a UETR to its five-layer state fingerprint (Core / Kore / Chain / Mirror / UV) in a single call, returning per-layer timestamps, amounts, states and the hash of the supporting evidence. Used by operator tooling, auditor consoles and regulator handover composers.

### 4.3 FiveLayerMatcher

**Role.** Core · Kore · Chain · Mirror · UV compare engine.

Computes per-UETR agreement across the five layers with a deterministic matching contract — amount, value-date, corridor, purpose, counterparty, APO state. Emits a match hash per UETR; mismatches become `Break` records.

### 4.4 DriftScoreComputer

**Role.** Continuous divergence scoring.

Computes a rolling drift score per corridor and counterparty from the match rate, the unresolved-break count and the weighted materiality of each open break. Scores outside envelope raise a KorePulse signal graded by size.

### 4.5 BreakWorkflow

**Role.** Structured exception lifecycle.

Every break moves through `OPEN → TRIAGE → ASSIGN → RESOLVE → ANCHOR`, with LICK-signed evidence required on each transition and a second operator signature required for breaks above the auto-resolvable materiality band. Resolutions drive compensating postings through KoreOrchestrator, never directly.

### 4.6 MatchManifestRenderer

**Role.** Signed per-cycle reconciliation evidence.

Produces a signed, KoreChain-anchored manifest summarising every match pass — UETRs checked, agreement hashes, breaks surfaced, scores emitted. The manifest is the canonical replayable artefact for independent auditor verification of reconciliation discipline.

### 4.7 SentinelEscalator

**Role.** Break-class-to-Sentinel tier bridge.

Maps break materiality onto Sentinel posture — Low → `TIER_0_OBSERVATION`, Medium → `TIER_1_TECH_NUDGE`, High → `TIER_2_OPERATIONAL_REVIEW`, Catastrophic → `CRIT-1` freeze. Every escalation carries the break id and the supporting five-layer snapshot.

### 4.8 RetryAndBackoffScheduler

**Role.** Cadence controller for auto-resolvable breaks.

Manages the exponential-backoff retry loop for auto-resolvable classes (rail-side delay, late mirror write, chain-reorg absorption), moving the break through `TRIAGE → ASSIGN` without operator attention while the auto-resolution envelope remains open.

### 4.9 AuditPackEmitter

**Role.** Regulator-grade reconciliation pack.

Composes the regulator handover pack for a requested window: every match manifest, every break's full lifecycle with signatures, the anchor proofs, the drift-score trajectory, and a canonical summary. ISO 27037-aligned.

### 4.99 Operational Flow

The canonical operational flow of KoreReconcile is:

**Extract → Match → Score → Resolve → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreReconcile exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Match cycle manifest (canonical)

```json
{
  "manifest_id": "rcm_01HQY5D1Z1AQKPE8H3V4M2B7WX",
  "cycle_at": "2026-04-19T08:00:00Z",
  "window": {"from": "2026-04-19T07:00:00Z", "to": "2026-04-19T08:00:00Z"},
  "corridor_id": "ZA-USD-CBPR",
  "layers_checked": ["core", "kore", "chain", "mirror", "uv"],
  "uetr_count": 18432,
  "agreement_hash": "0x61a8b2f0...c4",
  "breaks_opened": 3,
  "drift_score": 0.0012,
  "anchor_id": "kcn_0x5aa1...7d",
  "quorum_signers": ["kid:op_za_1", "kid:op_za_2", "kid:op_recon_primary"]
}
```

### 5.2 Break lifecycle (gRPC stream)

```proto
service KoreReconcile {
  rpc StreamBreaks(StreamBreaksRequest) returns (stream BreakEvent);
  rpc ResolveBreak(BreakResolution) returns (BreakReceipt);
}

message BreakEvent {
  string break_id = 1;
  string uetr = 2;
  string stage = 3;                // OPEN | TRIAGE | ASSIGN | RESOLVE | ANCHOR
  FiveLayerSnapshot snapshot = 4;
  LickEnvelope lick = 5;
  int64  emitted_at_utc_ms = 6;
}

message BreakResolution {
  string break_id = 1;
  string compensating_saga_id = 2; // KoreOrchestrator saga driving compensation
  LickEnvelope operator_a = 3;
  LickEnvelope operator_b = 4;     // required above auto-resolvable band
  string sentinel_clearance_id = 5;
}
```

### 5.3 Drift alert (KorePulse)

```yaml
event: reconcile.drift.alert
emitted_at: 2026-04-19T08:05:14Z
corridor_id: ZA-USD-CBPR
drift_score: 0.0121
envelope:
  steady_state_max: 0.0050
  posture_threshold: 0.0100
  emergency_threshold: 0.0200
sentinel_posture: TIER_2_OPERATIONAL_REVIEW
supporting_manifest: rcm_01HQY5D1Z1AQKPE8H3V4M2B7WX
```

## 6. Security & Compliance

Security in KoreReconcile is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Forged match manifest | Manifests are LICK-quorum-signed and KoreChain-anchored; any tampering invalidates the anchor verification. |
| Repudiation | Operator denies having resolved a break | Break workflow transitions are all LICK-signed; second-operator signature required above the auto-resolvable materiality band. |
| Elevation of Privilege | Direct compensating write bypassing workflow | KoreReconcile has no write authority on KoreLedger; all compensations flow through KoreOrchestrator, which enforces the break-linked authorisation. |
| Denial of Service | Flood of synthetic breaks | Deduplication by break fingerprint + per-corridor break cap + Sentinel anomaly escalation on rate anomalies. |
| Information Disclosure | Sensitive reconciliation pack leakage | Handover packs are entitlement-gated, watermarked and delivered only through RegulatoryGateway channels. |
| Tampering | Drift-score manipulation | DriftScoreComputer is deterministic from five-layer inputs; scores are independently recomputable by auditors from the anchored manifests. |
| Spoofing | Inbound break from a spoofed source | Every break source carries a LICK envelope; unsigned break inputs are discarded at ingress. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK signatures on every workflow transition
- BLS threshold signatures on per-cycle manifests
- SHA-256 hash chain on break evidence envelopes
- KoreChain anchoring on every manifest and every resolved break

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| BCBS 239 | Risk data aggregation and reporting discipline |
| SOX Section 404 | Internal control over financial reporting |
| ISO 27037 | Digital evidence chain of custody |
| FATF Rec. 10 | Customer due diligence continuity across reconciliation breaks |

### 6.4 Fail-Closed Posture

KoreReconcile is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreReconcile is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Drift score | ≤ 0.05% | steady-state per corridor |
| Auto-resolvable break MTTR p95 | ≤ 30 min | open-to-resolve |
| Straight-through match rate | ≥ 99.8% | per cycle |
| Manifest anchor p99 | ≤ 60 s | post-cycle |
| Cycle cadence | intraday + event-driven | per corridor |
| Availability | ≥ 99.95% | rolling 30-day |

### 7.2 Runbook Triggers

- **Drift score out of envelope.** Surface to Sentinel at graded posture; pause affected corridor's outbound traffic if posture reaches CRIT-1; compose incident pack.
- **Auto-resolution loop exhausted.** Escalate break to operator review with the five-layer snapshot; require second-operator signature on resolution.
- **Manifest anchor fail.** Hold next cycle; re-attempt anchor via DR sibling; escalate if two consecutive cycles fail to anchor.
- **Match-engine determinism breach.** Halt further cycles; replay from anchored manifest; dispatch CRIT-2 if replay does not reproduce.
- **Break backlog growth.** Scale break workflow workers; engage supervisor quorum if backlog exceeds policy cap.

### 7.3 Observability Surface

- KorePulse signals: `reconcile.cycle.started`, `reconcile.break.opened`, `reconcile.break.resolved`, `reconcile.drift.alert`.
- Metrics: `match_rate`, `break_open_count`, `break_mttr_seconds`, `drift_score`.
- Per-cycle manifest summary in structured logs with counts and anchors.
- Traces: cycle spans with per-layer child spans.
- Dashboards: Reconciliation Health, Drift Trajectory, Break Backlog.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-cycle signed manifest | KoreChain-anchored |
| Per-break lifecycle record | Signatures on each transition persisted to KoreAudit |
| Per-resolution compensating posting | Evidence via KoreOrchestrator saga |
| Regulator handover pack | Composed on request, signed by governance quorum |

## 8. Deployment Footprint

The production footprint of KoreReconcile is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korereconcile namespace |
| Namespace | korereconcile-prod |
| Runtime | .NET 10 + Fabric.Data + Azure Service Bus |
| Container image | kmsacr.azurecr.io/korereconcile:v1.0.0-gd4bcbd2055e4 |
| Replica topology | 6 match / 4 break-workflow / 2 manifest / 2 handover |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; elevated memory for match engine |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreReconcile holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreLedger | Kore-layer posting stream |
| KoreChain | Chain-layer anchor records |
| KoreVault | Kore-layer account slices (core / kore) |
| KorePulse | Mirror-layer dispatch signals |
| OmniView | UV-layer snapshots |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| Sentinel | Break-class-to-tier escalation |
| KoreOrchestrator | Compensating posting dispatch |
| KoreAudit | Per-cycle manifest + break lifecycle evidence |
| RegulatoryGateway | Regulator reconciliation packs |
| QU.E.S.T. | Operator break-workflow surface |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreReconcile. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Five-Layer Compare | A standing sovereign commitment of KoreReconcile — core · kore · chain · mirror · uv. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Drift Score | A standing sovereign commitment of KoreReconcile — continuous divergence metric per corridor. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Break Workflow | A standing sovereign commitment of KoreReconcile — structured exception lifecycle. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Match Engine | A standing sovereign commitment of KoreReconcile — uetr · amount · value-date · correspondent. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Envelope | A standing sovereign commitment of KoreReconcile — every break backed by signed proof. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain-Anchored Closure | A standing sovereign commitment of KoreReconcile — every resolved break anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Extract | A declared step in the canonical operational flow of KoreReconcile. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Match | A declared step in the canonical operational flow of KoreReconcile. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Score | A declared step in the canonical operational flow of KoreReconcile. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Resolve | A declared step in the canonical operational flow of KoreReconcile. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreReconcile. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreReconcile. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to omniview | A versioned, signed, policy-bound interface with omniview. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreReconcile falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreReconcile is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreReconcile is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreReconcile operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreReconcile produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korereconcile' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreReconcile in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Forged match manifest

**Adversary intent.** An actor attempts the following against KoreReconcile: forged match manifest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Manifests are LICK-quorum-signed and KoreChain-anchored; any tampering invalidates the anchor verification.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korereconcile.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Operator denies having resolved a break

**Adversary intent.** An actor attempts the following against KoreReconcile: operator denies having resolved a break. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Break workflow transitions are all LICK-signed; second-operator signature required above the auto-resolvable materiality band.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korereconcile.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Elevation of Privilege: Direct compensating write bypassing workflow

**Adversary intent.** An actor attempts the following against KoreReconcile: direct compensating write bypassing workflow. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** KoreReconcile has no write authority on KoreLedger; all compensations flow through KoreOrchestrator, which enforces the break-linked authorisation.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korereconcile.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreReconcile from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreReconcile. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreReconcile over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Extract.**

KoreReconcile performs the `extract` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Match.**

KoreReconcile performs the `match` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Score.**

KoreReconcile performs the `score` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Resolve.**

KoreReconcile performs the `resolve` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

KoreReconcile performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreReconcile are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-REC-01 | Unresolved break backlog | High | Supervisor quorum + priority queue + Sentinel escalation; residual Low. |
| RR-REC-02 | Drift-score manipulation | High | Deterministic computation from anchored inputs; independent replay; residual Low. |
| RR-REC-03 | Direct compensating write | Catastrophic | No ledger write authority; compensations only via KoreOrchestrator; residual Low. |
| RR-REC-04 | Manifest anchor fail | High | Retry via DR sibling + cycle-hold on two consecutive fails; residual Low. |
| RR-REC-05 | Break-class misclassification | Medium | Materiality engine governance-signed + audited; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Drift tolerance | ≤ 0.05% | steady-state layer divergence |
| Break MTTR | ≤ 30 min p95 | auto-resolvable classes |
| Match rate | ≥ 99.8% | straight-through reconciliation |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- BCBS 239 — Risk data aggregation principles
- SOX Section 404 — Internal control over financial reporting
- ISO 27037 — Evidence chain of custody
- FATF Recommendation 10 — CDD continuity across reconciliation
- ISO 20022 camt.053 / camt.054 — Statement and notification
- IETF RFC 6234 — SHA-based hashing
- KoreNet internal: `KoreReconcile.Module/Services/KoreReconcileUetrSearchService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-028.*
