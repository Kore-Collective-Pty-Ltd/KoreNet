# Rails — Sovereign rail registry and dispatch engine with corridor-bound routing, posture surfaces and atomic fan-out

**Publication.** KN-WP-115 · Core Platform · Rail Dispatch
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

Rails is the sovereign rail registry and dispatch engine of the
Kore Nation. It holds the authoritative catalogue of admitted
rails and corridors — every ACH, RTGS, card, capital-markets,
derivative-settlement, ISO 20022 and PASA corridor in active use
on the platform — and routes every outbound obligation to the
correct adapter inside MessagingRailAdapters, bound to a
quorum-signed corridor scope, with per-rail posture surfaced
live to OmniView and KorePulse.

Rails does not itself speak any single rail's dialect — that is
the adapters' responsibility — but it owns routing, admission,
posture, corridor binding, UETR propagation and atomic fan-out
for multi-leg dispatches. A dispatch across two rails (for
example a fiat leg on PASA and a settlement-token leg on the
internal stablecoin corridor) either settles as one or unwinds
as one, with the atomic coupling provided by the AtomicSettlement
primitive and the evidence anchored on KoreChain under a single
envelope. An un-admitted rail never reaches the adapter fleet;
the registry refuses the dispatch at the edge.

Rails is paired with MessagingRailAdapters (dialect fleet),
KoreLedger (posting), RailSync (UV plane), PaymentFinality and
PaymentReconciliation (downstream reconciliation), Sentinel
(escalation), CorridorManagement (scope), KoreOrchestrator
(primary orchestrator), NostroManagement (account binding) and
EnterpriseOrchestration (workflow engine). It operates under the
Kore Society Sovereign DAO Cooperative's rail-governance mandate.

This white paper defines, in sovereign institutional terms, the constitutional role of Rails inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Rails operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

Rails carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Sovereign Rail Registry | Authoritative catalogue of admitted rails and corridors |
| Corridor-Bound Routing | Every dispatch bound to a quorum-signed corridor scope |
| Posture Broadcast | Per-rail posture — OPEN / DEGRADED / FROZEN / QUARANTINED — live |
| Atomic Fan-Out | Multi-leg dispatch settles as one or none |
| UETR Propagation | Outbound UETR carried end-to-end across every rail |
| Sovereign Admission | No rail admitted without quorum-signed provisioning envelope |

## 3. Scope & Positioning

**Rails is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Sovereign Rail Registry, Corridor-Bound Routing, Posture Broadcast, Atomic Fan-Out, UETR Propagation, Sovereign Admission |
| Primary flow | Register → Route → Dispatch → Confirm → Attest |
| Upstream dependencies (authoritative sources) | KoreID, CorridorManagement, LICK, KoreOrchestrator, EnterpriseOrchestration |
| Downstream consumers (authoritative sinks) | MessagingRailAdapters, KoreLedger, RailSync, PaymentFinality, PaymentReconciliation, Sentinel |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8 / 9, FATF R.16, SOC 2 Type II |

**Rails is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

Rails is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 RailRegistry

**Role.** Authoritative rail catalogue

Holds the authoritative registry of admitted rails and corridors; every rail carries a quorum-signed provisioning envelope covering dialect, schedule, adapter binding and sovereign escalation path.

### 4.2 CorridorBinder

**Role.** Corridor-scope enforcer

Evaluates every dispatch request against the initiator's corridor policy binding and the corridor's current scope envelope; out-of-scope dispatches are refused at admission, not at execution.

### 4.3 RouteDecisioner

**Role.** Adapter-selection engine

Selects the target adapter inside MessagingRailAdapters based on the corridor, dialect, counterparty and cut-off clock; selection is deterministic and re-runnable from the canonical message plus posture snapshot.

### 4.4 AtomicFanOut

**Role.** Multi-leg coordination primitive

Coordinates multi-leg dispatches so that either all legs crystallise or all unwind, under the AtomicSettlement primitive, with the atomic-bind envelope anchored on KoreChain.

### 4.5 UetrPropagator

**Role.** UETR plumbing layer

Propagates the inbound UETR across every outbound leg, ensuring no leg loses the end-to-end identifier and no leg invents a new one; an outbound leg without a UETR never dispatches.

### 4.6 PostureBroadcaster

**Role.** Per-rail posture publisher

Publishes `OPEN`, `DEGRADED`, `FROZEN`, `QUARANTINED` posture for every admitted rail on a tight cadence to OmniView and KorePulse; a rail whose posture is not `OPEN` refuses new admissions.

### 4.7 AdmissionGate

**Role.** Provisioning-envelope verifier

Verifies the quorum-signed provisioning envelope of every rail at admission time; un-provisioned rails never reach the decisioner.

### 4.8 Scheduler

**Role.** Window-bound dispatch planner

Plans dispatch against the rail's cut-off clock; dispatches ready before cut-off are dispatched immediately; dispatches ready after cut-off are held for the next window.

### 4.9 EvidenceEmitter

**Role.** Per-dispatch evidence writer

Emits a dispatch-envelope per leg, bound to the UETR and the corridor, LICK-sealed and queued for KoreChain anchoring.

### 4.10 ChainAnchorRelay

**Role.** Dispatch-anchor dispatcher

Anchors every dispatch envelope and posture transition on KoreChain within the declared anchor window, with BLS-threshold quorum on the anchor batch.

### 4.99 Operational Flow

The canonical operational flow of Rails is:

**Register → Route → Dispatch → Confirm → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

Rails exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Admit a rail into the registry (gRPC)

```proto
rpc AdmitRail(RailProvisioning) returns (RailAdmissionReceipt);
rpc Route(DispatchRequest) returns (RoutingReceipt);
rpc GetPosture(RailId) returns (RailPosture);

message RailProvisioning {
  string rail_id = 1;               // e.g. rtgs.samos.za | ach.pasa.za
  string dialect = 2;
  string cutoff_clock = 3;
  repeated string adapter_bindings = 4;
  string escalation = 5;
  repeated Signature quorum_signatures = 6;
}

message DispatchRequest {
  string uetr = 1;
  string corridor = 2;
  string target_rail = 3;
  repeated Leg legs = 4;            // atomic fan-out legs
  string initiator_kid = 5;
}

message RailPosture {
  string rail_id = 1;
  string state = 2;                 // OPEN | DEGRADED | FROZEN | QUARANTINED
  google.protobuf.Timestamp since = 3;
  string last_anchor_block = 4;
}
```

### 5.2 Corridor-scope envelope update (JSON, quorum-signed)

```json
POST /v1/rails/corridor/scope
Authorization: Bearer <governance-quorum-token>

{
  "corridor": "kn-zar-za",
  "admitted_rails": ["rtgs.samos.za", "ach.pasa.za", "card.visa.za"],
  "persona_scope": ["kid:treasury", "kid:ops", "kid:sa.payments"],
  "effective_from": "2026-04-21T06:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:rails_gov_a", "sig": "bls:0x2c8f4a7e"},
    {"signer_kid": "kid:rails_gov_b", "sig": "bls:0x6d9a3b1c"},
    {"signer_kid": "kid:rails_gov_c", "sig": "bls:0x4e7f2a9d"}
  ]
}
```

### 5.3 Rails UETR lookup (CLI)

```bash
rails search-uetr \
    --uetr 6a4c9f2b8d1e30a7c5b9d4e2f1c3a7b8d5e6 \
    --include-leg-envelopes \
    --include-posture-snapshots \
    --report /var/evidence/rails/dispatch-trace.json
```

## 6. Security & Compliance

Security in Rails is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered rail-catalogue entry | RailRegistry entries are LICK-sealed and KoreChain-anchored; any diff between the live entry and the anchored hash halts dispatch and opens a Sentinel incident. |
| Spoofing | Forged corridor-scope credential | CorridorBinder validates the initiator's policy binding live against the corridor's current scope envelope; forged credentials fail verification. |
| Information Disclosure | Leak of dispatch metadata across rails | Corridor-scoped keys + per-rail namespace isolation; cross-rail read requires a quorum-signed lens. |
| Elevation of Privilege | Un-admitted rail brought live | AdmissionGate refuses without a quorum-signed provisioning envelope; structurally absent path. |
| Repudiation | Initiator denies requesting a dispatch | Dispatch envelopes carry the initiator KoreID attestation + LICK seal + KoreChain anchor; denial requires forging all three. |
| Denial of Service | Dispatch-flood into a saturated rail | Scheduler enforces per-rail throughput envelopes; excess shifts onto durable stream storage; PostureBroadcaster flags degradation. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seals on rail-registry entries, admission envelopes and dispatch envelopes
- BLS threshold signatures on provisioning envelopes and anchor batches
- SHA-256 canonical hash on every dispatch envelope and posture transition, anchored on KoreChain
- TLS 1.3 mutual authentication on every adapter-binding and orchestrator ingress channel
- Merkle tree (SHA-256) over per-window dispatch batches for reconciliation

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 / 9 | Settlement finality and money settlements |
| FATF R.16 | Wire-transfer transparency |
| SOC 2 Type II | Dispatch pipeline integrity controls |
| ISO 27001 Annex A.13 / A.14 | Communications and development security |
| POPIA / GDPR Article 5 | Minimisation in dispatch payload metadata |
| SARB Directive NPS 1 / 2 | Payment integrity for ZAR corridors |

### 6.4 Fail-Closed Posture

Rails is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

Rails is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Route decision p99 | ≤ 40 ms | admit to adapter-selected |
| Posture freshness | ≤ 5 s | rail-signal to posture surface |
| Atomic fan-out integrity | 100% | all legs or none |
| Un-admitted rail live | 0 | quorum admission only |
| Cut-off adherence | 100% | no post-window dispatches |

### 7.2 Runbook Triggers

- **Rail posture degraded.** Per-rail posture transitions to `DEGRADED`; CorridorBinder refuses new dispatches into the rail; Sentinel alert opens; liaison paged; posture surfaced to OmniView.
- **Atomic fan-out partial.** One leg of a multi-leg dispatch partially settles; sovereign incident opens; AtomicFanOut triggers unwind of the remaining legs; incident visible in per-window disclosure pack.
- **Un-admitted-rail attempt.** Dispatch request targets an un-admitted rail; AdmissionGate refuses; attempt logged; initiator persona reviewed for scope creep.
- **Cut-off breach attempt.** Dispatch ready after cut-off; Scheduler holds for next window; originator notified; corridor posture updated.
- **Registry-tamper detection.** RailRegistry entry hash mismatch against anchor; Sentinel incident opens; rail frozen pending sovereign review.

### 7.3 Observability Surface

- KorePulse signals: `rail.admitted`, `rail.dispatched`, `rail.posture.changed`, `rail.fanout.unwound`, `rail.admission.refused`, `rail.cutoff.rolled`.
- Metrics: `route_decision_ms`, `posture_freshness_ms`, `fanout_integrity_pct`, `un_admitted_attempt_count`, `cutoff_adherence_pct`.
- Traces: admit → bind → route → fan-out → dispatch → confirm → anchor.
- Dashboards: Rail Registry Health, Per-Rail Posture, Atomic Fan-Out Integrity, Cut-off Adherence.
- Per-rail id + corridor + UETR + leg-id in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-rail provisioning envelope | Sovereign-quorum admission anchor |
| Per-dispatch envelope | Corridor + UETR + leg binding |
| Per-posture transition | Posture-change KoreChain anchor |
| Per-atomic-bind envelope | Fan-out coherence anchor |

## 8. Deployment Footprint

The production footprint of Rails is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — rails namespace |
| Namespace | rails-prod |
| Runtime | .NET 10 (`Rails.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/rails:v1.0.0-g2e1d590be7f9 |
| Replica topology | 6 decisioner / 4 binder / 4 scheduler / 4 evidence / 2 posture |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; elevated memory for decisioner under peak |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

Rails holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Initiator identity |
| CorridorManagement | Corridor scope |
| LICK | Dispatch-envelope sealing |
| KoreOrchestrator | Primary orchestration binding |
| EnterpriseOrchestration | Workflow-scoped dispatch |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| MessagingRailAdapters | Adapter binding for dialect crystallisation |
| KoreLedger | Dispatch-tied posting |
| RailSync | UV plane |
| PaymentFinality | Downstream finality crystallisation |
| PaymentReconciliation | Layer tape contribution |
| Sentinel | Posture escalation |
| KoreChain | Dispatch + posture anchor |
| OmniView | Rail posture dashboards |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of Rails. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Sovereign Rail Registry | A standing sovereign commitment of Rails — authoritative catalogue of admitted rails and corridors. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Corridor-Bound Routing | A standing sovereign commitment of Rails — every dispatch bound to a quorum-signed corridor scope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Posture Broadcast | A standing sovereign commitment of Rails — per-rail posture — open / degraded / frozen / quarantined — live. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Atomic Fan-Out | A standing sovereign commitment of Rails — multi-leg dispatch settles as one or none. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Propagation | A standing sovereign commitment of Rails — outbound uetr carried end-to-end across every rail. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Admission | A standing sovereign commitment of Rails — no rail admitted without quorum-signed provisioning envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Register | A declared step in the canonical operational flow of Rails. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Route | A declared step in the canonical operational flow of Rails. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of Rails. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Confirm | A declared step in the canonical operational flow of Rails. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of Rails. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within Rails. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to messagingrail-adapters | A versioned, signed, policy-bound interface with messagingrail-adapters. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to paymentfinality | A versioned, signed, policy-bound interface with paymentfinality. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by Rails falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in Rails is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

Rails is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

Rails operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by Rails produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'rails' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by Rails in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered rail-catalogue entry

**Adversary intent.** An actor attempts the following against Rails: altered rail-catalogue entry. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** RailRegistry entries are LICK-sealed and KoreChain-anchored; any diff between the live entry and the anchored hash halts dispatch and opens a Sentinel incident.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.rails.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged corridor-scope credential

**Adversary intent.** An actor attempts the following against Rails: forged corridor-scope credential. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** CorridorBinder validates the initiator's policy binding live against the corridor's current scope envelope; forged credentials fail verification.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.rails.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Leak of dispatch metadata across rails

**Adversary intent.** An actor attempts the following against Rails: leak of dispatch metadata across rails. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Corridor-scoped keys + per-rail namespace isolation; cross-rail read requires a quorum-signed lens.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.rails.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing Rails from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in Rails. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to Rails over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Register.**

Rails performs the `register` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Route.**

Rails performs the `route` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Dispatch.**

Rails performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Confirm.**

Rails performs the `confirm` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

Rails performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for Rails are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-RAL-01 | Un-admitted rail brought live | Catastrophic | AdmissionGate hard-refuses without quorum envelope; structurally absent path; residual Low. |
| RR-RAL-02 | Corridor-scope bypass | High | CorridorBinder live scope check + quorum-signed scope envelope + refusal audit; residual Low. |
| RR-RAL-03 | Atomic fan-out partial undetected | Catastrophic | AtomicFanOut hard coupling + unwind chain + Sentinel incident on any partial; residual Low. |
| RR-RAL-04 | Registry-entry tampering | High | LICK seal + KoreChain anchor + startup-hash verification; residual Low. |
| RR-RAL-05 | Cut-off adherence drift | Medium | Scheduler cut-off clock + hold-and-roll behaviour + per-window evidence; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Route decision p99 | ≤ 40 ms | admit to adapter-selected |
| Posture freshness | ≤ 5 s | rail-signal to posture surface |
| Atomic fan-out integrity | 100% | all legs or none |
| Un-admitted rail live | 0 | quorum admission only |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 / 9 — Settlement finality and money settlements
- FATF Recommendation 16 — Wire-transfer transparency
- SOC 2 Type II — Dispatch-pipeline integrity controls
- ISO 27001 Annex A.13 / A.14 — Communications and development security
- POPIA / GDPR Article 5 — Minimisation and purpose limitation
- SARB Directive NPS 1 / 2 — Payment integrity for ZAR corridors
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `Rails.Module/Services/RailsService.cs`
- KoreNet internal: `MessagingRail.Adapters.Module` — dialect fleet binding

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-115.*
