# ALIE — Sovereign autonomous liquidity intelligence engine with deterministic routing, rail scoring and policy-governed execution authorisation

**Publication.** KN-WP-100 · Core Platform · Liquidity Intelligence
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

ALIE is the autonomous liquidity intelligence engine of the Kore
Nation, governed by the formal master specification
`ALIE-SPEC-2026-001` and its paired default policy
(`alie_policy.default.yaml`). It is the module that ingests
signals from the platform, scores every rail (SWIFT, Fedwire,
SEPA, TARGET2, ACH, RTGS, EVM, non-EVM), selects the optimal
rail for a given envelope, proposes interventions when the
corridor posture drifts, executes accepted interventions under
an explicit rollback plan, and produces confidence-bounded
forecasts for every asset + rail combination.

ALIE is deterministic, policy-bound and fail-closed. The routing
function is pure: given an envelope + a rail-score surface + a
LICK-sealed policy binding, the optimal rail is a deterministic,
replayable output. The policy enforcement point is always on
(`pep.enabled: true`, `bypass_allowed: false`) and no component
on the platform is permitted to bypass it. Every intervention
carries an atomic rollback pointer anchored on KoreChain, and
every forecast carries a confidence bound below which the engine
falls back to rule-based routing rather than model-based
routing.

ALIE is paired with KoreLedger (posting stream), FX (rate
stream), KoreOracle (rail benchmarks), RTGSConnector / SEPAGateway
/ ACH (rail telemetry), KorePulse (signal bus), KoreOrchestrator
(routing consumer), KoreTreasury (intervention target), Sentinel
(intervention escalation), RegulatoryGateway (autonomy-posture
lens), OmniView (rail-score dashboards) and KoreChain (decision
and rollback anchor). It operates under the Kore Society
Sovereign DAO Cooperative's liquidity-intelligence mandate,
with the Sovereign Operator accountable for deterministic
routing, policy-binding coverage and rollback discipline.

This white paper defines, in sovereign institutional terms, the constitutional role of ALIE inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *ALIE operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

ALIE carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Deterministic Routing | Given an envelope, the optimal rail is a deterministic function |
| Policy-Bound Execution | Every execution authorisation bound to a LICK policy binding |
| Rail Scoring | Every rail scored on latency, cost, throughput and reliability |
| Autonomous Intervention | Interventions proposed, executed and rollback-ready |
| Signal Ingest | Signals ingested with strict ordering and replay discipline |
| Forecast Discipline | Forecasts attested with confidence bounds |

## 3. Scope & Positioning

**ALIE is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Deterministic Routing, Policy-Bound Execution, Rail Scoring, Autonomous Intervention, Signal Ingest, Forecast Discipline |
| Primary flow | Ingest → Score → Route → Intervene → Attest |
| Upstream dependencies (authoritative sources) | KoreLedger, FX, KoreOracle, RTGSConnector, sepagateway, ach |
| Downstream consumers (authoritative sinks) | KoreOrchestrator, KoreTreasury, Sentinel, RegulatoryGateway, OmniView, KoreChain |
| Regulatory classification | EU AI Act — High-Risk System Requirements, Basel Committee — Principles for Operational Resilience, CPMI-IOSCO PFMI Principle 17 |

**ALIE is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

ALIE is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ALIEEngine

**Role.** Authoritative intelligence orchestrator.

Accepts signals and envelopes, runs the scoring model, and emits signed routing and intervention decisions under the sovereign policy. Lives in `ALIE.Module/Services/ALIEEngine.cs` and follows the formal specification `ALIE-SPEC-2026-001`.

### 4.2 SignalIngestor

**Role.** Strict-order intake.

Ingests signals from KorePulse, KoreLedger, FX, KoreOracle and the rail connectors under CloudEvents envelopes defined in `cloudevents.envelope.schema.json`; enforces idempotence and ordered replay.

### 4.3 RailScorer

**Role.** Per-rail scoring.

Scores every rail (SWIFT, Fedwire, SEPA, TARGET2, ACH, RTGS, EVM, non-EVM) on latency, cost, throughput and reliability, and publishes the score as a signed envelope to KorePulse.

### 4.4 RoutingOptimiser

**Role.** Deterministic routing.

Given an envelope + rail-score surface + policy binding, produces a deterministic rail selection; the function is pure and replayable from the archived signal stream.

### 4.5 InterventionProposer

**Role.** Autonomous intervention.

Proposes interventions (inject, reroute, throttle, treasury review) under a LICK-sealed policy binding; proposals are queued for execution under the governance quorum policy.

### 4.6 InterventionExecutor

**Role.** Signed executor.

Executes accepted interventions, emits signed execution envelopes, and exposes an atomic rollback action; every execution carries an anchored rollback pointer.

### 4.7 ForecastEngine

**Role.** Confidence-bounded forecasts.

Produces 24h / 72h / 7d forecasts for every asset + rail combination with attested confidence bounds; forecasts are published under a quorum-signed envelope.

### 4.8 ALIEGrpcService

**Role.** gRPC surface.

Exposes `IngestSignal`, `GetRailScore`, `ProposeIntervention`, `ExecuteIntervention`, `GetForecast` with mutual-TLS 1.3 and LICK-signed envelopes.

### 4.9 PolicyEnforcementPoint

**Role.** PEP / PDP bridge.

Integrates with the ALIE policy decision point (`pep.enabled: true`, `bypass_allowed: false`) defined in `alie_policy.default.yaml`; refuses any decision that bypasses the PEP.

### 4.99 Operational Flow

The canonical operational flow of ALIE is:

**Ingest → Score → Route → Intervene → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

ALIE exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Select optimal rail (gRPC)

```proto
rpc SelectRail(RailRequest) returns (RailSelection);

message RailRequest {
  string uetr = 1;               // 36-char alphanumeric, no hyphens
  string corridor = 2;           // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  Money amount = 3;
  string counterparty_kid = 4;
  repeated string candidate_rails = 5;   // SWIFT | FEDWIRE | SEPA | TARGET2 | ACH | RTGS | EVM | NONEVM
  string persona_kid = 6;
}

message RailSelection {
  string uetr = 1;
  string selected_rail = 2;
  double score = 3;
  string policy_binding = 4;     // LICK binding handle
  string quorum_signature = 5;
  google.protobuf.Timestamp decided_at = 6;
}
```

### 5.2 Propose an intervention (JSON)

```json
POST /api/ALIE/interventions/propose
Authorization: Bearer <alie-operator-token>

{
  "proposal_id": "int-20260419-8f2c4d6a1e3b5c7d9e0f1a2b3c4d5e6f",
  "action": "REROUTE",
  "corridor": "kn-eur-eu",
  "from_rail": "SWIFT",
  "to_rail": "TARGET2",
  "rationale": "Latency excursion on SWIFT corridor beyond envelope; rail score parity at TARGET2 inside envelope.",
  "policy_binding": "lick://alie/routing/reroute/v1.4.2",
  "rollback_plan": "restore SWIFT selection on envelope re-entry",
  "quorum": ["kid:alie_gov_a", "kid:alie_gov_b", "kid:alie_gov_c"]
}
```

### 5.3 Run an analysis cycle (CLI)

```bash
alie analyse \
    --corridor kn-eur-eu \
    --window 2026-04-19T13:00:00Z/2026-04-19T15:00:00Z \
    --include-forecasts \
    --report /var/evidence/alie/analysis.json
```

## 6. Security & Compliance

Security in ALIE is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Caller impersonates an authorised ALIE client | Every caller is bound to a KoreID persona certificate; Autonomous Liquidity Intelligence Engine refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The ALIE.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning. |
| Tampering | Tampering with a ALIE envelope in transit or at rest | Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains. |
| Repudiation | Counterparty denies consuming or producing a ALIE envelope | Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor. |
| Information Disclosure | Unentitled consumer receives a ALIE surface beyond its lens | LensEntitlementService scopes every surface to the consumer's declared lens; entitlement is quorum-signed on provisioning and audited on every call. The ALIE.Module service refuses delivery on any entitlement mismatch. |
| Elevation of Privilege | Attempt to operate ALIE outside its policy binding | Every operation is bound to a LICK-sealed policy binding; the binding is indexed by corridor + rail + amount band and is refreshed under quorum. A missing or stale binding is a blocking condition — never a silent override path. |
| Denial of Service | Flood on the ALIE ingress surface | Ingress bulkheads apply per-persona and per-corridor rate-limit buckets; over-bucket traffic is shed to a demotion lane and escalated through Sentinel while the primary lane stays alive on the remaining healthy tenants. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every envelope crossing the trust boundary
- SHA-256 canonical content hash anchored on KoreChain (plus BTC + ETH triple anchor)
- BLS threshold signatures on every quorum-signed decision
- TLS 1.3 mutual authentication on every service-to-service channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| EU AI Act — High-Risk System Requirements | Governance and human oversight of autonomous decisions |
| Basel Committee — Principles for Operational Resilience | Operational resilience |
| CPMI-IOSCO PFMI Principle 17 | Operational risk |
| SOC 2 Type II | Decision integrity and availability |
| ISO 27001 Annex A.12 / A.14 | Operations and secure development |

### 6.4 Fail-Closed Posture

ALIE is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

ALIE is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Route decision latency p99 | ≤ 40 ms | envelope → decision |
| Intervention rollback coverage | 100% | every intervention rollback-signed |
| Forecast accuracy (72 h rolling) | ≥ 92% | attested against realised flow |
| Anchor cadence adherence | 100% | every ALIE envelope anchored within the declared window |
| Policy-binding freshness | ≤ 60 s | ALIE refuses any operation whose LICK binding is older than the freshness envelope |

### 7.2 Runbook Triggers

- **ALIE ingress saturation.** Scale the ALIE.Module ingress StatefulSet; drain demoted lane; confirm Sentinel ingest backlog drops.
- **ALIE anchor backlog.** Scale the anchor-dispatcher ReplicaSet; verify KoreChain + BTC + ETH chain heights; replay unsealed envelopes from the durable buffer.
- **ALIE policy-binding gap.** Refresh LICK binding via the governance quorum console; confirm freshness envelope; re-run any refused operation under the refreshed binding.
- **ALIE quorum member offline.** Activate the hot-standby signer; re-run the failed quorum; anchor the replacement envelope and record the rotation in KoreAudit.
- **ALIE drift incident.** Invoke the drift-audit ceremony; compare layers under the sovereign reconciliation suite; hold the corridor until drift closes; publish the drift pack to RegulatoryGateway.

### 7.3 Observability Surface

- `alie_ingress_latency_seconds` — histogram of ingress processing time (Prometheus, tenant-scoped)
- `alie_envelopes_sealed_total` — counter of LICK-sealed envelopes (Prometheus, corridor-scoped)
- `alie_quorum_signatures_total` — counter of quorum-signed decisions (Prometheus, action-scoped)
- `alie_anchor_latency_seconds` — histogram of envelope → KoreChain anchor latency (Prometheus)
- `alie_drift_events_total` — counter of drift incidents escalated to Sentinel (Prometheus, cause-scoped)
- Grafana board `ALIE — Sovereign Operations` with corridor, rail, persona and jurisdiction drill-downs
- KorePulse topic `korenet.alie.events` with envelopes keyed by UETR where applicable

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| ALIE envelope ledger | SHA-256 content hash anchored on KoreChain + BTC + ETH triple anchor |
| ALIE quorum-decision tape | BLS threshold signature + KoreChain anchor per tape window |
| ALIE drift-audit pack | Multi-layer reconciliation bundle + LICK seal + KoreAudit retention |
| ALIE regulator-lens bundle | Per-regulator lens + cover sheet quorum signature + KoreChain anchor |
| ALIE runbook execution log | Per-runbook action log + operator persona signature + KoreAudit retention |

## 8. Deployment Footprint

The production footprint of ALIE is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — alie namespace |
| Namespace | alie-prod |
| Runtime | .NET 10 (`ALIE.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/alie:v1.0.0-g053a6fd2d5e0 |
| Replica topology | 4 ingress / 4 quorum-signer / 4 anchor / 2 drift-detector / 2 alie-grpc |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for quorum signing; NVMe-backed persistent volume for the envelope tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

ALIE holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreLedger | Posting stream |
| FX | Rate stream |
| KoreOracle | Rail benchmark feed |
| RTGSConnector | RTGS rail telemetry |
| sepagateway | SEPA rail telemetry |
| ach | ACH rail telemetry |
| KorePulse | Signal bus |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Routing consumer |
| KoreTreasury | Intervention target |
| Sentinel | Intervention escalation |
| RegulatoryGateway | Autonomy-posture lens |
| OmniView | Rail-score dashboards |
| KoreChain | Decision + rollback anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of ALIE. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Deterministic Routing | A standing sovereign commitment of ALIE — given an envelope, the optimal rail is a deterministic function. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Policy-Bound Execution | A standing sovereign commitment of ALIE — every execution authorisation bound to a lick policy binding. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Rail Scoring | A standing sovereign commitment of ALIE — every rail scored on latency, cost, throughput and reliability. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Autonomous Intervention | A standing sovereign commitment of ALIE — interventions proposed, executed and rollback-ready. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Signal Ingest | A standing sovereign commitment of ALIE — signals ingested with strict ordering and replay discipline. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Forecast Discipline | A standing sovereign commitment of ALIE — forecasts attested with confidence bounds. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Ingest | A declared step in the canonical operational flow of ALIE. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Score | A declared step in the canonical operational flow of ALIE. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Route | A declared step in the canonical operational flow of ALIE. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Intervene | A declared step in the canonical operational flow of ALIE. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of ALIE. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within ALIE. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to fx | A versioned, signed, policy-bound interface with fx. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to rtgsconnector | A versioned, signed, policy-bound interface with rtgsconnector. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to ach | A versioned, signed, policy-bound interface with ach. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by ALIE falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in ALIE is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

ALIE is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

ALIE operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by ALIE produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'alie' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by ALIE in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Caller impersonates an authorised ALIE client

**Adversary intent.** An actor attempts the following against ALIE: caller impersonates an authorised alie client. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID persona certificate; Autonomous Liquidity Intelligence Engine refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The ALIE.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.alie.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Tampering with a ALIE envelope in transit or at rest

**Adversary intent.** An actor attempts the following against ALIE: tampering with a alie envelope in transit or at rest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.alie.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies consuming or producing a ALIE envelope

**Adversary intent.** An actor attempts the following against ALIE: counterparty denies consuming or producing a alie envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.alie.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing ALIE from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in ALIE. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to ALIE over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Ingest.**

ALIE performs the `ingest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Score.**

ALIE performs the `score` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Route.**

ALIE performs the `route` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Intervene.**

ALIE performs the `intervene` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

ALIE performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for ALIE are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-ALI-01 | PEP bypass attempt | Catastrophic | PolicyEnforcementPoint fail-closed + bypass-disable configuration + Sentinel alarm; residual Low. |
| RR-ALI-02 | Intervention without rollback pointer | High | InterventionExecutor refusal + rollback-anchor requirement; residual Low. |
| RR-ALI-03 | Forecast confidence collapse | High | ForecastEngine confidence floor + fallback to rule-based routing + governance review; residual Medium. |
| RR-ALI-04 | Rail score starvation on a corridor | Medium | RailScorer timeout + feed-health demotion + Sentinel; residual Low. |
| RR-ALI-05 | Signal replay attack | Medium | CloudEvents idempotence + SignalIngestor de-dup + LICK envelope; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Route decision latency p99 | ≤ 40 ms | envelope → decision |
| Intervention rollback coverage | 100% | every intervention rollback-signed |
| Forecast accuracy (72 h rolling) | ≥ 92% | attested against realised flow |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- EU AI Act — High-Risk System Requirements — Governance and human oversight of autonomous decisions
- Basel Committee — Principles for Operational Resilience — Operational resilience
- CPMI-IOSCO PFMI Principle 17 — Operational risk
- SOC 2 Type II — Decision integrity and availability
- ISO 27001 Annex A.12 / A.14 — Operations and secure development
- IETF RFC 9562 — UUID v4 (UETR derivative used across KoreNet)
- IETF RFC 9380 — BLS threshold signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- ISO 27001 Annex A.9 / A.12 / A.14 — Access, operations and secure development
- KoreNet internal: `ALIE.Module/Services/ALIEEngine.cs` — intelligence orchestrator
- KoreNet internal: `Common.Fabric/ALIE/alie-spec/openapi/alie.openapi.v1.yaml` — formal API spec
- KoreNet internal: `Common.Fabric/ALIE/alie-spec/config/alie_policy.default.yaml` — default PEP policy
- KoreNet doc: `docs/specifications/ALIE_FORMAL_MASTER_SPECIFICATION.md` — formal master spec (ALIE-SPEC-2026-001)

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-100.*
