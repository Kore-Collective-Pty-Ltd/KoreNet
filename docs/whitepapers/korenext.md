# KoreNext — Sovereign forward-window scheduler for deferred and recurring settlements

**Publication.** KN-WP-073 · Core Platform · Forward Settlement
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreNext is the sovereign forward-window scheduler of the Kore
Nation. It is the authoritative module for deferred, scheduled
and recurring settlement — end-of-day batch legs, T+1 / T+2
forward-value settlements, recurring mandate-driven payments
and the window-bound corridor lanes that do not crystallise in
real time. Every forward leg admitted into KoreNext carries
its originator UETR end-to-end, its window binding, its
corridor identity and its quorum-signed release envelope; no
forward leg is rewritten, re-ordered or silently re-priced once
it has been admitted.

A forward window is a named construct with a defined open and
close clock, a corridor scope, a release quorum and a quota
envelope. KoreNext queues forward legs under their window,
honouring the corridor's ordering rule (FIFO, priority, or
mandate-first), and releases the queue at window open under the
sovereign release quorum. When a window is cancelled, deferred
or held — by governance action, corridor-close event or
Sentinel incident — KoreNext unwinds the queue atomically, with
each reversal hashed into the window's tape and anchored on
KoreChain. Forward legs whose release fails their last
permitted window are escalated to governance rather than
silently expired.

KoreNext is paired with KoreLedger (posting), CorridorManagement
(corridor scope and window clock), RTGSConnector (central-bank
release), SettlementClearing (cycle coupling), KoreOrch (saga
coupling), PaymentFinality (crystallisation), Sentinel (window
incident escalation) and RegulatoryGateway (forward-settlement
disclosure). It operates under the Kore Society Sovereign DAO
Cooperative's forward-settlement mandate, with the Sovereign
Operator accountable for window discipline, ordering integrity
and rollback completeness.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreNext inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreNext operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreNext carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Window-Aware Scheduling | Every deferred leg bound to a named settlement window |
| Deterministic Release | Release discipline governed by quorum-signed window policy |
| Quota-Governed Queue | Per-corridor forward-queue quota envelopes |
| UETR-Preserved | Forward legs carry their admission UETR end-to-end |
| Rollback Discipline | Cancelled or failed windows unwind atomically |
| Governance Visibility | Forward backlog surfaced to OmniView and Sentinel |

## 3. Scope & Positioning

**KoreNext is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Window-Aware Scheduling, Deterministic Release, Quota-Governed Queue, UETR-Preserved, Rollback Discipline, Governance Visibility |
| Primary flow | Queue → Schedule → Release → Dispatch → Finalise |
| Upstream dependencies (authoritative sources) | KoreID, CorridorManagement, LICK, Sentinel, KoreOracle |
| Downstream consumers (authoritative sinks) | KoreLedger, RTGSConnector, SettlementClearing, PaymentFinality, KoreOrch, RegulatoryGateway |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8, Basel III LCR / NSFR, ISO 27001 Annex A.12 |

**KoreNext is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreNext is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreNextService

**Role.** Forward-admission and queue surface.

Admits a forward leg, binds it to its corridor window, places it on the forward queue and threads the originator UETR; drives the state machine through release and dispatch.

### 4.2 WindowScheduler

**Role.** Window-clock scheduler.

Honours the per-corridor window clock defined in CorridorManagement; opens, extends and closes windows under quorum policy and drives the per-window release.

### 4.3 ForwardQueue

**Role.** Hash-linked forward-queue tape.

Admits, orders and retains every forward leg under its window; the queue tape is hash-linked and anchored on KoreChain at each window open and close.

### 4.4 QuotaLimiter

**Role.** Corridor-scoped forward quota envelope.

Maintains per-corridor, per-window forward-queue quota envelopes; admissions that would breach a live envelope are held for governance review.

### 4.5 ReleaseQuorum

**Role.** Quorum-signed release envelope.

Applies the m-of-n sovereign release quorum to each window open; a window does not release without the quorum seal.

### 4.6 RollbackEngine

**Role.** Atomic cancellation path.

On a cancelled or held window, rewinds the queue tape, reverses each admitted leg's posting and anchors the rollback envelope on KoreChain.

### 4.7 DispatchFabric

**Role.** Rail-aware dispatch engine.

Dispatches released legs to RTGSConnector, SettlementClearing or KoreNow as the corridor policy dictates; dispatch is idempotency-keyed on the leg UETR.

### 4.8 SentinelGate

**Role.** Window-incident posture check.

Consults Sentinel posture for the corridor and the window at every release; a window under incident is held without release.

### 4.9 KoreNextUetrSearchService

**Role.** UETR-indexed forward-leg lookup.

Exposes the authoritative UETR-indexed forward-leg search, implemented in `KoreNext.Module/Services/KoreNextUetrSearchService.cs`; the primary handle for OmniView, KoreOps and RegulatoryGateway.

### 4.10 EvidenceVault

**Role.** Per-window evidence envelope.

Retains the queue tape, the quorum seal, the release envelope, the dispatch receipts and any rollback records under the regulatory retention class; LICK-sealed before close.

### 4.99 Operational Flow

The canonical operational flow of KoreNext is:

**Queue → Schedule → Release → Dispatch → Finalise**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreNext exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Admit a forward leg (gRPC)

```proto
rpc AdmitForward(ForwardRequest) returns (ForwardReceipt);

message ForwardRequest {
  string uetr = 1;
  string corridor = 2;
  string window_id = 3;                  // corridor window identifier
  Money amount = 4;
  string originator_kid = 5;
  string beneficiary_kid = 6;
  string purpose = 7;
}

message ForwardReceipt {
  string uetr = 1;
  string window_id = 2;
  int64 queue_index = 3;
  ForwardState state = 4;                // QUEUED | SCHEDULED | RELEASED | DISPATCHED | FINAL
  string queue_tape_hash = 5;
  google.protobuf.Timestamp admitted_at = 6;
}
```

### 5.2 Cancel a forward window (JSON)

```json
POST /v1/korenext/window/cancel
Authorization: Bearer <governance-quorum-token>

{
  "window_id": "knw_2026_w17_zar_za",
  "reason": "CORRIDOR_CLOSE",
  "quorum_signatures": [
    {"signer_kid": "kid:ops_a", "sig": "bls:0x4b8c4a9f7d2c3e5b1a8d7c9e0f1a2b3c4d5e6f7a"},
    {"signer_kid": "kid:treasury_a", "sig": "bls:0x90d4b1e3c5a6f7089b0d1e2f3a4b5c6d7e8f9a0b"},
    {"signer_kid": "kid:compliance_a", "sig": "bls:0xfe0a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f40"}
  ],
  "rollback_tape_hash": "sha256:09b1e3c5a6f7089b0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f506172839405a1b2c3"
}
```

### 5.3 Forward-queue snapshot (CLI)

```bash
korenext queue-snapshot \
    --window knw_2026_w17_zar_za \
    --depth 500 \
    --include-anchor \
    --report /var/evidence/korenext/queue-snapshot.json
```

## 6. Security & Compliance

Security in KoreNext is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on the forward-window surface | Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreNext admission gate and logged with the attempted identity. |
| Tampering | Altered forward leg payload in flight | Every forward leg carries a canonical SHA-256 hash; the KoreNext gate refuses payloads whose hash does not match the signed envelope. |
| Repudiation | Counterparty denies a completed forward leg | Every forward leg is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist. |
| Information Disclosure | Leak of forward leg evidence | KoreNext envelopes are sealed by LICK HMAC-SHA256 and scoped to the corridor's retention lens; KoreVault enforces scope and every access is logged. |
| Denial of Service | Flood against the forward-window surface | The KoreNext admission gate is KEDA-scaled on queue depth; per-corridor and per-caller rate envelopes hold requests past ceiling and escalate to Sentinel on sustained surge. |
| Elevation of Privilege | Attempt to act outside the authorised deferred-settlement corridor scope | Corridor, runbook and envelope scope is quorum-provisioned through CorridorManagement and RegulatoryGateway; out-of-scope requests fail pre-flight at the KoreNext gate. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seal on every forward leg envelope
- KoreID-bound mutual-TLS 1.3 between the module and every caller, callee and rail endpoint
- SHA-256 canonical hash on every payload, anchored on KoreChain + BTC + ETH
- Ed25519 signer identities across the quorum signer set (RFC 8032)
- BLS threshold signatures on quorum-released envelopes (IETF RFC 9380)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 | Settlement finality |
| Basel III LCR / NSFR | Liquidity coverage for forward windows |
| ISO 27001 Annex A.12 | Operations security |
| SOC 2 Type II | Forward-queue integrity controls |
| FATF R.10 / R.16 | CDD and wire-transfer transparency |

### 6.4 Fail-Closed Posture

KoreNext is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreNext is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Window-release latency p99 | ≤ 400 ms | window-open to first dispatch |
| Forward-queue integrity | 100% | no silent re-ordering of admitted legs |
| Rollback completeness | 100% | cancelled windows unwind without residue |
| Backlog freshness | ≤ 30 s | queue depth → OmniView surface |
| KoreNext evidence-seal rate | 100% | every terminal state LICK-sealed before close |
| KoreNext anchor-before-release | 100% | no value released without the triple-chain anchor |

### 7.2 Runbook Triggers

- **KoreNext window release stall.** A window release fails to advance within its SLO; the KoreNext gate holds the forward leg, emits a `next.stall` KorePulse signal and pages the responding operator; the stall is classified and either retried, compensated or escalated.
- **KoreNext sovereign-incident hold.** Sentinel raises a posture incident on the corridor or participant; the KoreNext gate holds admission, the forward leg is frozen with evidence intact, and governance clears the posture before resumption.
- **KoreNext triple-chain anchor lag.** The KoreChain + BTC + ETH anchor backlog exceeds its SLO; the KoreNext anchor gate blocks release, the anchor pipeline is replayed from the fill journal, and Sentinel opens a ticket if the backlog persists beyond two windows.
- **KoreNext evidence-seal failure.** The LICK sealer fails to seal a forward leg at close; the forward leg is held open, the LICK secret rotation is checked, and the seal is replayed under a governance-signed override if the root cause is a transient transport fault.

### 7.3 Observability Surface

- KorePulse signals: `next.admitted`, `next.advanced`, `next.held`, `next.released`, `next.anchored`, `next.closed`.
- Metrics: `next_admit_latency_ms`, `next_advance_latency_ms`, `next_anchor_latency_ms`, `next_hold_count`, `next_close_count`.
- Traces: admit → classify → advance → anchor → close, with the forward leg UETR as the span key.
- Dashboards: KoreNext Funnel, KoreNext Corridor Posture, KoreNext Anchor Health, KoreNext Evidence Integrity.
- Per-forward leg UETR in structured logs across admission, advance, anchor and close.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-forward leg envelope hash | Canonical SHA-256 retained on close |
| Per-forward leg LICK seal | HMAC-SHA256 seal keyed on the corridor |
| Per-forward leg anchor triple | KoreChain + BTC + ETH block heights |
| Per-forward leg Sentinel concurrence | Posture snapshot at terminal state |

## 8. Deployment Footprint

The production footprint of KoreNext is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korenext namespace |
| Namespace | korenext-prod |
| Runtime | .NET 10 (`KoreNext.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/korenext:v1.0.0-g0a740a48c12a |
| Replica topology | 4 queue / 4 scheduler / 6 dispatcher / 4 rollback / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; NVMe-backed PV for forward-queue tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreNext holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Originator + beneficiary identity |
| CorridorManagement | Window clocks and queue policy |
| LICK | Release envelope sealing |
| Sentinel | Window-incident posture |
| KoreOracle | Forward-rate reference on linked FX legs |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Release posting |
| RTGSConnector | Central-bank release dispatch |
| SettlementClearing | Cycle coupling on batch windows |
| PaymentFinality | Crystallisation handoff |
| KoreOrch | Saga coupling |
| RegulatoryGateway | Forward-settlement disclosure lens |
| OmniView | Forward-queue dashboards |
| KoreAudit | Window evidence retention |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreNext. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Window-Aware Scheduling | A standing sovereign commitment of KoreNext — every deferred leg bound to a named settlement window. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Release | A standing sovereign commitment of KoreNext — release discipline governed by quorum-signed window policy. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quota-Governed Queue | A standing sovereign commitment of KoreNext — per-corridor forward-queue quota envelopes. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Preserved | A standing sovereign commitment of KoreNext — forward legs carry their admission uetr end-to-end. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Rollback Discipline | A standing sovereign commitment of KoreNext — cancelled or failed windows unwind atomically. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Governance Visibility | A standing sovereign commitment of KoreNext — forward backlog surfaced to omniview and sentinel. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Queue | A declared step in the canonical operational flow of KoreNext. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Schedule | A declared step in the canonical operational flow of KoreNext. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Release | A declared step in the canonical operational flow of KoreNext. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of KoreNext. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Finalise | A declared step in the canonical operational flow of KoreNext. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreNext. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to corridormanagement | A versioned, signed, policy-bound interface with corridormanagement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to rtgsconnector | A versioned, signed, policy-bound interface with rtgsconnector. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to settlementclearing | A versioned, signed, policy-bound interface with settlementclearing. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreNext falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreNext is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreNext is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreNext operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreNext produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korenext' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreNext in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on the forward-window surface

**Adversary intent.** An actor attempts the following against KoreNext: fabricated caller identity on the forward-window surface. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreNext admission gate and logged with the attempted identity.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenext.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered forward leg payload in flight

**Adversary intent.** An actor attempts the following against KoreNext: altered forward leg payload in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every forward leg carries a canonical SHA-256 hash; the KoreNext gate refuses payloads whose hash does not match the signed envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenext.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a completed forward leg

**Adversary intent.** An actor attempts the following against KoreNext: counterparty denies a completed forward leg. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every forward leg is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenext.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreNext from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreNext. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreNext over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Queue.**

KoreNext performs the `queue` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Schedule.**

KoreNext performs the `schedule` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Release.**

KoreNext performs the `release` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Dispatch.**

KoreNext performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Finalise.**

KoreNext performs the `finalise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreNext are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KNX-01 | Window release without quorum seal | Catastrophic | ReleaseQuorum refuses release without m-of-n seal; Sentinel escalation on any bypass attempt; residual Low. |
| RR-KNX-02 | Forward queue silently re-ordered | Catastrophic | ForwardQueue tape hash-linked and anchored; re-ordering produces a divergent hash and holds the window; residual Low. |
| RR-KNX-03 | Cancelled window leaves residual postings | High | RollbackEngine rewinds the queue tape and reverses each admitted posting atomically; residuals page governance; residual Low. |
| RR-KNX-04 | Forward quota envelope breach during surge | High | QuotaLimiter hard-stop on envelope breach; governance-review queue for lift; residual Medium. |
| RR-KNX-05 | Window-clock drift against corridor policy | Medium | WindowScheduler ties open / close to the NTP-anchored corridor clock; drift beyond tolerance holds the window; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Window-release latency p99 | ≤ 400 ms | window-open to first dispatch |
| Forward-queue integrity | 100% | no silent re-ordering of admitted legs |
| Rollback completeness | 100% | cancelled windows unwind without residue |
| Backlog freshness | ≤ 30 s | queue depth → OmniView surface |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- Basel III LCR / NSFR — Liquidity coverage and net stable funding
- CPMI Recommendations for the design of payment systems — Queue management
- ISO 27001 Annex A.12 — Operations security
- SOC 2 Type II — Forward-queue integrity
- FATF Recommendations 10, 16 — CDD and wire-transfer transparency
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreNext.Module/Services/KoreNextUetrSearchService.cs`
- KoreNet internal: `CorridorManagement.Module` — window clocks and corridor scope
- KoreNet internal: `SettlementClearing.Module` — cycle coupling
- KoreNet internal: `PaymentFinality.Module` — crystallisation handover
- KoreNet internal: `Sentinel.Module` — window-incident escalation

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-073.*
