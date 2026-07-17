# KoreNow — Sovereign real-time immediate-settlement front door for KoreNet rails

**Publication.** KN-WP-072 · Core Platform · Real-Time Settlement
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreNow is the sovereign real-time front door of the Kore
Nation. It is the authoritative module for submit-to-final
payment and settlement flows that must crystallise inside a
single settlement window — domestic instant rails, SWIFT
universal settlement, and the corridor-scoped real-time lanes
the KoreNation treaty admits. A payment admitted through
KoreNow carries a UETR at the moment of admission, is posted
to KoreLedger before any rail-side dispatch, is anchored on
the triple-chain before value is released, and is handed to
PaymentFinality for crystallisation as its terminal state.

KoreNow carries a production burst architecture. The
`KoreNowRepeat30Parallel15Service` workers sustain corridor
surge by dispatching up to 15 parallel workers across 30
repeat cycles while the posting pipeline maintains deterministic
ordering on each UETR. The `KoreNowSwiftUniversalSettlementService`
extends the same discipline to SWIFT universal settlement,
composing pacs.008 / pacs.009 payloads inside the sovereign
posting window and handing them to RTGSConnector for central-
bank dispatch. No value leaves KoreNow without an anchored
posting, a sentinel concurrence and a PaymentFinality handover;
there is no fire-and-forget path, and there is no retry that
short-circuits the anchor step.

KoreNow is paired with KoreLedger (posting), RTGSConnector
(central-bank rails), RailSync (UV plane handover),
PaymentFinality (crystallisation), Sentinel (incident
escalation), KorePulse (signal bus), KoreS2SIBAN (SWIFT IBAN
validation and dispatch) and Stablecoin (digital-asset leg
where paired with on-chain settlement). It operates under the
Kore Society Sovereign DAO Cooperative's real-time mandate,
with the Sovereign Operator accountable for submit-to-final
discipline, anchor-before-release and triple-chain attestation.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreNow inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreNow operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreNow carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Real-Time Finality | Customer submit to settlement crystallisation inside one window |
| Universal Rail Coverage | Domestic instant rails plus SWIFT universal settlement |
| Deterministic Posting | Posting composed before dispatch, anchored before release |
| UETR-First | UETR allocated at admission and immutable through finality |
| Parallel Dispatch | Repeat-30 / parallel-15 burst workers sustain corridor surge |
| Triple-Chain Anchoring | Every settled leg anchored on KoreChain + BTC + ETH |

## 3. Scope & Positioning

**KoreNow is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Real-Time Finality, Universal Rail Coverage, Deterministic Posting, UETR-First, Parallel Dispatch, Triple-Chain Anchoring |
| Primary flow | Admit → Classify → Post → Settle → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, CorridorManagement, KoreOracle, Sentinel, LICK |
| Downstream consumers (authoritative sinks) | KoreLedger, RTGSConnector, RailSync, PaymentFinality, KoreChain, OmniView |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8, CPMI-IOSCO PFMI Principle 9, SWIFT ISO 20022 pacs / camt |

**KoreNow is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreNow is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreNowService

**Role.** Real-time admission surface.

Admits a real-time payment request, allocates the UETR, composes the posting and hands the leg to the parallel-dispatch fabric. Lives in `KoreNow.Module/Services/KoreNowService.cs`.

### 4.2 KoreNowGrpcService

**Role.** gRPC-surfaced submission endpoint.

Exposes the `KoreNow` gRPC surface under mutual-TLS 1.3 with KoreID-bound caller identity; rate-limited by KEDA on request depth.

### 4.3 KoreNowRepeat30Parallel15Service

**Role.** Parallel-burst dispatch engine.

Drives the 15-parallel / 30-repeat burst worker topology to sustain corridor surge while preserving per-UETR posting order. Lives in `KoreNow.Module/Services/KoreNowRepeat30Parallel15Service.cs`.

### 4.4 KoreNowSwiftUniversalSettlementService

**Role.** SWIFT universal settlement bridge.

Composes pacs.008 / pacs.009 payloads against the sovereign header and hands them to RTGSConnector for central-bank dispatch. Lives in `KoreNow.Module/Services/KoreNowSwiftUniversalSettlementService.cs`.

### 4.5 KoreNowGenesisOrchestrationService

**Role.** Sovereign genesis orchestration.

Co-ordinates the KoreNet genesis ladder for fresh corridors: liquidity primer, rail prime and real-time admission toggle. Lives in `KoreNow.Module/Services/KoreNowGenesisOrchestrationService.cs`.

### 4.6 PostingComposer

**Role.** KoreLedger posting composer.

Composes the dual-entry posting against the sovereign chart-of-accounts before any rail dispatch; the posting carries the UETR and hashes into the module's hash chain.

### 4.7 TripleAnchorGate

**Role.** KoreChain + BTC + ETH anchor gate.

Anchors every settled leg on all three chains; a leg cannot transition to SPENDABLE until the triple anchor is present.

### 4.8 SentinelGate

**Role.** Dual-review posture check.

Consults Sentinel posture for the corridor, the participants and the rail; any posture incident holds the leg and does not release value.

### 4.9 KoreNowUetrSearchService

**Role.** UETR-indexed real-time lookup.

Exposes the authoritative UETR-indexed search over real-time legs; the primary handle for OmniView and RegulatoryGateway. Lives in `KoreNow.Module/Services/KoreNowUetrSearchService.cs`.

### 4.10 EvidenceVault

**Role.** Per-leg evidence envelope.

Retains the posting hash, the Sentinel concurrence, the anchor triple, the rail receipt and the PaymentFinality handoff under the regulatory retention class; LICK-sealed before close.

### 4.99 Operational Flow

The canonical operational flow of KoreNow is:

**Admit → Classify → Post → Settle → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreNow exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Submit a real-time payment (gRPC)

```proto
rpc SubmitNow(NowRequest) returns (NowReceipt);

message NowRequest {
  string uetr = 1;
  string corridor = 2;                   // kn-zar-za | kn-usd-us | kn-eur-eu
  string originator_kid = 3;
  string beneficiary_kid = 4;
  Money amount = 5;
  RailKind rail = 6;                     // DOMESTIC_INSTANT | SWIFT_UNIVERSAL
  string purpose = 7;
}

message NowReceipt {
  string uetr = 1;
  NowState state = 2;                    // ADMITTED | POSTED | ANCHORED | FINAL
  string posting_hash = 3;
  repeated string anchor_triple = 4;     // KoreChain | BTC | ETH blocks
  google.protobuf.Timestamp final_at = 5;
}
```

### 5.2 Parallel-burst dispatch (JSON)

```json
POST /v1/korenow/burst
Authorization: Bearer <korenow-operator-token>

{
  "corridor": "kn-zar-za",
  "legs": [
    {"uetr": "c82d1e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d", "amount": 1000000},
    {"uetr": "d93e2f50617283d9ea0f1a2b3c4d5e6f7a8b9c0e", "amount": 2500000},
    {"uetr": "e0415061728394fa0b1c2d3e4f506172839405f1", "amount": 750000}
  ],
  "workers": 15,
  "repeats": 30
}
```

### 5.3 SWIFT universal settlement (CLI)

```bash
korenow swift-universal \
    --uetr f1526172839405a1b2c3d4e5f6a7b8c9d0e1f2a3 \
    --pacs pacs.008 \
    --corridor kn-eur-eu \
    --await-anchor \
    --report /var/evidence/korenow/swift-universal.json
```

## 6. Security & Compliance

Security in KoreNow is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on the real-time rail surface | Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreNow admission gate and logged with the attempted identity. |
| Tampering | Altered real-time leg payload in flight | Every real-time leg carries a canonical SHA-256 hash; the KoreNow gate refuses payloads whose hash does not match the signed envelope. |
| Repudiation | Counterparty denies a completed real-time leg | Every real-time leg is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist. |
| Information Disclosure | Leak of real-time leg evidence | KoreNow envelopes are sealed by LICK HMAC-SHA256 and scoped to the corridor's retention lens; KoreVault enforces scope and every access is logged. |
| Denial of Service | Flood against the real-time rail surface | The KoreNow admission gate is KEDA-scaled on queue depth; per-corridor and per-caller rate envelopes hold requests past ceiling and escalate to Sentinel on sustained surge. |
| Elevation of Privilege | Attempt to act outside the authorised instant-settlement corridor scope | Corridor, runbook and envelope scope is quorum-provisioned through CorridorManagement and RegulatoryGateway; out-of-scope requests fail pre-flight at the KoreNow gate. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seal on every real-time leg envelope
- KoreID-bound mutual-TLS 1.3 between the module and every caller, callee and rail endpoint
- SHA-256 canonical hash on every payload, anchored on KoreChain + BTC + ETH
- Ed25519 signer identities across the quorum signer set (RFC 8032)
- BLS threshold signatures on quorum-released envelopes (IETF RFC 9380)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 | Settlement finality |
| CPMI-IOSCO PFMI Principle 9 | Money settlements |
| SWIFT ISO 20022 pacs / camt | Universal settlement message definitions |
| SARB Directive NPS 1 / 2 | Domestic and cross-border payment integrity |
| ISO 27001 Annex A.12 / A.14 | Operations and secure development |

### 6.4 Fail-Closed Posture

KoreNow is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreNow is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Submit-to-final p95 | ≤ 15 s | customer submit → SPENDABLE on receiver ledger |
| Parallel-burst throughput | ≥ 450 tps | sustained across 15 parallel workers |
| Anchor-before-release | 100% | no value released without triple-chain anchor |
| UETR immutability | 100% | no UETR rewritten post-admission |
| KoreNow evidence-seal rate | 100% | every terminal state LICK-sealed before close |
| KoreNow anchor-before-release | 100% | no value released without the triple-chain anchor |

### 7.2 Runbook Triggers

- **KoreNow dispatch slot stall.** A dispatch slot fails to advance within its SLO; the KoreNow gate holds the real-time leg, emits a `now.stall` KorePulse signal and pages the responding operator; the stall is classified and either retried, compensated or escalated.
- **KoreNow sovereign-incident hold.** Sentinel raises a posture incident on the corridor or participant; the KoreNow gate holds admission, the real-time leg is frozen with evidence intact, and governance clears the posture before resumption.
- **KoreNow triple-chain anchor lag.** The KoreChain + BTC + ETH anchor backlog exceeds its SLO; the KoreNow anchor gate blocks release, the anchor pipeline is replayed from the fill journal, and Sentinel opens a ticket if the backlog persists beyond two windows.
- **KoreNow evidence-seal failure.** The LICK sealer fails to seal a real-time leg at close; the real-time leg is held open, the LICK secret rotation is checked, and the seal is replayed under a governance-signed override if the root cause is a transient transport fault.

### 7.3 Observability Surface

- KorePulse signals: `now.admitted`, `now.advanced`, `now.held`, `now.released`, `now.anchored`, `now.closed`.
- Metrics: `now_admit_latency_ms`, `now_advance_latency_ms`, `now_anchor_latency_ms`, `now_hold_count`, `now_close_count`.
- Traces: admit → classify → advance → anchor → close, with the real-time leg UETR as the span key.
- Dashboards: KoreNow Funnel, KoreNow Corridor Posture, KoreNow Anchor Health, KoreNow Evidence Integrity.
- Per-real-time leg UETR in structured logs across admission, advance, anchor and close.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-real-time leg envelope hash | Canonical SHA-256 retained on close |
| Per-real-time leg LICK seal | HMAC-SHA256 seal keyed on the corridor |
| Per-real-time leg anchor triple | KoreChain + BTC + ETH block heights |
| Per-real-time leg Sentinel concurrence | Posture snapshot at terminal state |

## 8. Deployment Footprint

The production footprint of KoreNow is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korenow namespace |
| Namespace | korenow-prod |
| Runtime | .NET 10 (`KoreNow.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/korenow:v1.0.0-gf26830c324b0 |
| Replica topology | 10 admit / 15 parallel-worker / 6 anchor / 4 swift-universal / 2 uetr-search |
| Resource footprint (per replica) | 4 vCPU / 8Gi per parallel-worker; HPA on request depth and anchor backlog |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreNow holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Originator + beneficiary identity |
| CorridorManagement | Corridor window + policy |
| KoreOracle | Reference data on composition |
| Sentinel | Posture concurrence on every admission |
| LICK | Envelope sealing on anchored legs |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Real-time posting |
| RTGSConnector | SWIFT universal dispatch |
| RailSync | UV plane handover |
| PaymentFinality | Crystallisation handoff |
| KoreChain | Triple-chain anchor (KoreChain leg) |
| OmniView | Real-time rail dashboards |
| RegulatoryGateway | Regulator disclosure lens |
| Sentinel | Rail-incident escalation |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreNow. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Real-Time Finality | A standing sovereign commitment of KoreNow — customer submit to settlement crystallisation inside one window. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Universal Rail Coverage | A standing sovereign commitment of KoreNow — domestic instant rails plus swift universal settlement. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Posting | A standing sovereign commitment of KoreNow — posting composed before dispatch, anchored before release. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-First | A standing sovereign commitment of KoreNow — uetr allocated at admission and immutable through finality. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Parallel Dispatch | A standing sovereign commitment of KoreNow — repeat-30 / parallel-15 burst workers sustain corridor surge. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Triple-Chain Anchoring | A standing sovereign commitment of KoreNow — every settled leg anchored on korechain + btc + eth. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of KoreNow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Classify | A declared step in the canonical operational flow of KoreNow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Post | A declared step in the canonical operational flow of KoreNow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of KoreNow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreNow. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreNow. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to rtgsconnector | A versioned, signed, policy-bound interface with rtgsconnector. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to paymentfinality | A versioned, signed, policy-bound interface with paymentfinality. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreNow falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreNow is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreNow is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreNow operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreNow produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korenow' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreNow in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on the real-time rail surface

**Adversary intent.** An actor attempts the following against KoreNow: fabricated caller identity on the real-time rail surface. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreNow admission gate and logged with the attempted identity.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenow.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered real-time leg payload in flight

**Adversary intent.** An actor attempts the following against KoreNow: altered real-time leg payload in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every real-time leg carries a canonical SHA-256 hash; the KoreNow gate refuses payloads whose hash does not match the signed envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenow.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a completed real-time leg

**Adversary intent.** An actor attempts the following against KoreNow: counterparty denies a completed real-time leg. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every real-time leg is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenow.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreNow from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreNow. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreNow over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

KoreNow performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Classify.**

KoreNow performs the `classify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Post.**

KoreNow performs the `post` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Settle.**

KoreNow performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

KoreNow performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreNow are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KNW-01 | Value released before triple-chain anchor | Catastrophic | TripleAnchorGate blocks SPENDABLE transition until KoreChain + BTC + ETH anchor is present; residual Low. |
| RR-KNW-02 | Parallel burst breaks per-UETR posting order | High | Parallel-15 workers partitioned by UETR prefix so that per-UETR ordering is preserved; posting composer serialises on UETR; residual Low. |
| RR-KNW-03 | SWIFT universal payload rejected by correspondent | High | KoreNowSwiftUniversalSettlementService retries under RTGSConnector handoff with pacs.002 monitoring; unrecoverable rejections escalate to Sentinel; residual Medium. |
| RR-KNW-04 | Rail-side surge exceeds corridor window | High | Corridor window guard refuses admission past window close; overflow routed to KoreNext forward window; residual Low. |
| RR-KNW-05 | Real-time genesis misconfiguration on fresh corridor | Medium | KoreNowGenesisOrchestrationService applies the liquidity-prime + rail-prime ladder under governance quorum; admission toggle refuses until ladder complete; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Submit-to-final p95 | ≤ 15 s | customer submit → SPENDABLE on receiver ledger |
| Parallel-burst throughput | ≥ 450 tps | sustained across 15 parallel workers |
| Anchor-before-release | 100% | no value released without triple-chain anchor |
| UETR immutability | 100% | no UETR rewritten post-admission |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- CPMI-IOSCO PFMI Principle 9 — Money settlements
- SWIFT ISO 20022 pacs / camt message definitions
- SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity
- ECB TIPS operating guidelines — Instant settlement
- ISO 27001 Annex A.12 / A.14 — Operations and secure development
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreNow.Module/Services/KoreNowService.cs`
- KoreNet internal: `KoreNow.Module/Services/KoreNowRepeat30Parallel15Service.cs`
- KoreNet internal: `KoreNow.Module/Services/KoreNowSwiftUniversalSettlementService.cs`
- KoreNet internal: `KoreNow.Module/Services/KoreNowGenesisOrchestrationService.cs`
- KoreNet internal: `RTGSConnector.Module` — central-bank rail dispatch

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-072.*
