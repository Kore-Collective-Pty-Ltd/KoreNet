# KoreRouter — Sovereign multi-rail payment routing engine with corridor-aware optimal-path selection and UETR-indexed hop attestation

**Publication.** KN-WP-062 · Core Platform · Routing
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreRouter is the sovereign routing organ of the Kore Nation. It is the module that converts a payment instruction into a named rail path, carrying the UETR of the instruction across every hop and producing a single LICK-sealed attestation that binds the selected path to the corridor posture, the sanctions envelope, the FX rate window and the liquidity position at the instant of selection. Routing in the Kore Nation is not heuristic — it is a constitutional act, because the choice of rail determines the jurisdictional surface a value-movement crosses.

KoreRouter operates an optimal-path engine that composes live RailSync posture, CorridorManagement admissibility, KoreOracle reference rates, Sentinel sanctions state and NostroManagement correspondent coverage into a deterministic cost / latency / reliability / compliance vector. A route is only admissible if every rail on the path is `OPEN`, every corridor is provisioned, every counterparty is unscreened by Sentinel, and every FX leg is quotable inside the sovereign envelope published by KoreOracle. Routes that cannot satisfy the vector are refused at source rather than dispatched into a degraded rail.

Every dispatched hop produces a signed hop-receipt that is indexed by the same UETR, so OmniView can reconstruct the full hop chain from the KoreRouterUetrSearchService without reconciling against the rail's own tracking. The LICK-sealed path is anchored on KoreChain at the moment of selection so that a rail that later corrupts or reorders a hop cannot rewrite the attested path; the anchored record is authoritative.

Under sovereign doctrine KoreRouter fails closed on any routing ambiguity. A corridor in the `DEGRADED` or `FROZEN` state is not routable. A rail whose RailSync posture is stale is not routable. A counterparty with an open Sentinel escalation is not routable. In every such case the module emits a `route.refused` KorePulse signal and returns a sovereign refusal to the upstream caller, with the evidence envelope attached.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreRouter inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreRouter operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreRouter carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Rail-Aware Routing | Every route selected against live rail posture and corridor schedule |
| Corridor Sovereignty | Corridors define the admissible rail set; out-of-corridor rails refused pre-flight |
| Optimal-Path Engine | Cost / latency / reliability / compliance matrix drives selection |
| UETR Hop Attestation | Every hop carries the same UETR and produces a signed receipt |
| Compliance-Gated Routing | Sanctions, travel-rule and jurisdiction baked into selection, not bolted on |
| Fail-Closed Fallback | Rail degradation triggers attested fail-over or a sovereign halt — never silent drop |
| LICK-Sealed Path | The complete path is LICK-sealed and anchored at the moment of selection |

## 3. Scope & Positioning

**KoreRouter is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Rail-Aware Routing, Corridor Sovereignty, Optimal-Path Engine, UETR Hop Attestation, Compliance-Gated Routing, Fail-Closed Fallback, LICK-Sealed Path |
| Primary flow | Request → Evaluate → Select → Attest → Dispatch |
| Upstream dependencies (authoritative sources) | KoreID, CorridorManagement, KoreOracle, Sentinel, NostroManagement, LICK |
| Downstream consumers (authoritative sinks) | KoreLedger, RailSync, KoreChain, OmniView, RegulatoryGateway |
| Regulatory classification | CPMI-IOSCO PFMI Principle 17, SARB Directive NPS 1 / 2, FATF Recommendation 16 |

**KoreRouter is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

<div class="page-break"></div>

## 4. Architectural Foundations

KoreRouter is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreRouterService

**Role.** Authoritative routing orchestrator.

Accepts `SelectRoute` requests from KoreNet.API and internal dispatchers, coordinates evaluation against RailSync and CorridorManagement, and emits the LICK-sealed path attestation. Lives in `KoreRouter.Module/Services/KoreRouterService.cs` and is surfaced via `KoreRouter.Module/Services/KoreRouterGrpcService.cs`.

### 4.2 OptimalRoutingService

**Role.** Cost / latency / reliability / compliance evaluator.

Composes the admissibility vector by combining RailSync posture, CorridorManagement admissibility, KoreOracle reference rates, Sentinel sanctions state and NostroManagement correspondent coverage. Lives in `KoreRouter.Module/Services/OptimalRoutingService.cs` and applies the policy bundle referenced by the request.

### 4.3 CorridorPostureClient

**Role.** Live corridor-admissibility client.

Subscribes to CorridorManagement posture streams and keeps a per-corridor freshness cache; evaluator reads are gated on a freshness SLA and fail closed when posture is stale.

### 4.4 RailSyncFeed

**Role.** Rail health and schedule feed.

Maintains the live view of the rail estate — `OPEN`, `DEGRADED`, `FROZEN`, `QUARANTINED`, `CUT-OFF-APPROACHING` — and feeds the evaluator with rail-side latency envelopes.

### 4.5 PathAttestor

**Role.** LICK-seal composer.

Computes the canonical hash over the selected hop set, seals the attestation with the service LICK key, and submits the attestation for KoreChain anchoring before dispatch proceeds.

### 4.6 Dispatcher

**Role.** Corridor-native rail hand-off.

Hands each hop to the corridor-declared rail adapter, records the dispatch receipt against the UETR index, and coordinates hop-by-hop finality propagation.

### 4.7 HopReceiptLedger

**Role.** Per-hop receipt registry.

Retains every signed hop-receipt keyed by `(uetr, hop_index)`; exposed to OmniView for live path reconstruction and to KoreRouterUetrSearchService for replay.

### 4.8 RecallController

**Role.** Mid-flight `route.recall` orchestrator.

Engages when Sentinel or RailSync signals a change that invalidates an in-flight path; coordinates rail-side recall calls, reconciliation holds and governance queueing.

### 4.9 KoreRouterUetrSearchService

**Role.** UETR-indexed path-replay surface.

Authoritative lookup implemented in `KoreRouter.Module/Services/KoreRouterUetrSearchService.cs`; serves OmniView, RegulatoryGateway and operator replays.

### 4.10 EvidenceArchiver

**Role.** Routing-evidence retention.

Retains attested path envelopes, hop receipts, refusal envelopes, recall records and policy-bundle snapshots under the routing retention class mandated by RegulatoryGateway.

### 4.99 Operational Flow

The canonical operational flow of KoreRouter is:

**Request → Evaluate → Select → Attest → Dispatch**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

<div class="page-break"></div>

## 5. Public Interfaces & Data Contracts

KoreRouter exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Select an optimal route (gRPC)

```proto
rpc SelectRoute(RouteSelectionRequest) returns (RouteAttestation);

message RouteSelectionRequest {
  string uetr = 1;                        // 36-char alphanumeric
  string corridor = 2;                    // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae
  string originator_kid = 3;              // KoreID of the originator
  string beneficiary_kid = 4;             // KoreID of the beneficiary
  Money amount = 5;
  repeated string allowed_rails = 6;      // optional — subset of corridor-admissible rails
  string compliance_bundle_ref = 7;       // Sentinel bundle reference
}

message RouteAttestation {
  string uetr = 1;
  repeated Hop hops = 2;                  // ordered hops
  string attested_path_hash = 3;          // SHA-256 of canonical path
  string anchor_block = 4;                // KoreChain anchor block
  google.protobuf.Timestamp attested_at = 5;
  RouteState state = 6;                   // EVALUATED | SELECTED | DISPATCHED | CONFIRMED | REVERTED
}

message Hop {
  string rail = 1;                        // swift.mt103 | sadc-rtgs | target2 | fedwire | rtp.usd
  string nostro_account = 2;              // KoreTreasury handle
  Money leg_amount = 3;
  google.protobuf.Duration expected_latency = 4;
}
```

### 5.2 Evaluate-only preview (JSON over REST)

```json
POST /v1/korerouter/evaluate
Authorization: Bearer <koreid-service-token>

{
  "uetr": "c7e2a94f1b08d3c6a5e9b1f0d7c4a3b2f5e8",
  "corridor": "kn-eur-eu",
  "originator_kid": "kid:eu_inst_b4c1e29f",
  "beneficiary_kid": "kid:za_inst_9d3c84ef",
  "amount": {"value": "5000000.00", "currency": "EUR"},
  "policy_bundle": "korerouter://bundle/2026q2-r3",
  "evaluate_only": true
}
```

### 5.3 UETR-indexed path lookup (CLI)

```bash
korerouter search-uetr \
    --uetr c7e2a94f1b08d3c6a5e9b1f0d7c4a3b2f5e8 \
    --include-hops \
    --include-anchor \
    --report /var/evidence/korerouter/path-replay.json
```

<div class="page-break"></div>

## 6. Security & Compliance

Security in KoreRouter is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated corridor posture on the admissibility check | CorridorManagement posture is LICK-signed and verified on every evaluation; unsigned posture fails closed. |
| Tampering | Altered path after attestation, before dispatch | The attested path is hash-sealed and anchored on KoreChain; any alteration between attest and dispatch fails the edge verifier. |
| Repudiation | Counterparty denies the route their payment took | Every hop emits a LICK-signed receipt indexed by UETR; KoreRouterUetrSearchService reconstructs the authoritative chain. |
| Information Disclosure | Leak of rail-cost intelligence through the evaluator | Evaluator inputs are lens-scoped per corridor owner; cross-lens reads require quorum authorisation. |
| Denial of Service | Flood of selection requests saturating the evaluator | Per-caller and per-corridor rate envelopes with Sentinel-backed escalation; HPA on evaluator backlog. |
| Elevation of Privilege | Submission on an unprovisioned corridor | Corridor set is quorum-provisioned through CorridorManagement; unprovisioned corridor requests refused pre-flight. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seal on every attested path envelope
- SHA-256 canonical hash of path + corridor + rail set anchored on KoreChain
- KoreID-bound signer certificate on every hop receipt
- TLS 1.3 with mutual authentication on every evaluator → rail dispatcher channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 17 | Operational risk in path selection |
| SARB Directive NPS 1 / 2 | Domestic and cross-border payment integrity |
| FATF Recommendation 16 | Wire-transfer transparency preserved across hops |
| ISO 27001 Annex A.13 | Communications security on inter-rail channels |
| SOC 2 Type II | Operational controls on the routing engine |

### 6.4 Fail-Closed Posture

KoreRouter is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

<div class="page-break"></div>

## 7. Operations & Observability

KoreRouter is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Route-selection p99 | ≤ 40 ms | evaluator arrival → path emitted |
| Fail-over latency p95 | ≤ 500 ms | degradation signal → alternate attested |
| Path-attestation coverage | 100% | every dispatched leg |
| Out-of-corridor refusal | 100% | no dispatch on unprovisioned rail |
| Audit-trail completeness | 100% | every evaluator decision logged pre-dispatch |

### 7.2 Runbook Triggers

- **Rail degradation.** RailSync posture for the selected rail moves to `DEGRADED`; live routes against the rail are drained; KoreRouter re-evaluates and emits an alternate path; undispatchable legs are held under governance.
- **Sanctions signal mid-flight.** Sentinel posts a live sanctions signal on a counterparty already on a dispatched path; KoreRouter emits a `route.recall` signal; RailSync engages the rail-side recall path; counterparty is held pending RegulatoryGateway review.
- **Corridor freeze.** CorridorManagement freezes a corridor; all in-flight routes on the corridor are held; new requests are refused with an attested refusal envelope.
- **Optimal-path deviation alarm.** OmniView detects a persistent deviation between selected and post-hoc optimal paths; a governance-review ticket is opened against the evaluator policy bundle.

### 7.3 Observability Surface

- KorePulse signals: `route.evaluated`, `route.selected`, `route.attested`, `route.dispatched`, `route.refused`, `route.recall`.
- Metrics: `selection_latency_ms`, `failover_latency_ms`, `attestation_coverage_pct`, `out_of_corridor_refusals`, `path_deviation_bps`.
- Traces: request → evaluator → selector → attestor → dispatcher → hop-receipt chain.
- Dashboards: Corridor Posture, Optimal-Path Deviation, Fail-over Latency, Refusal Heatmap.
- Per-leg UETR in structured logs across evaluator, selector and dispatcher.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-leg attested path envelope | KoreChain anchor + KoreVault retained evidence |
| Per-hop signed receipt | LICK-sealed receipt, UETR-indexed |
| Corridor-posture snapshot | CorridorManagement snapshot at selection instant |
| Evaluator-policy bundle | Quorum-signed bundle with activation timestamp |
| Refusal envelope | Signed refusal with corridor / sanctions / rail reason |

<div class="page-break"></div>

## 8. Deployment Footprint

The production footprint of KoreRouter is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — route surface |
| Namespace | korerouter-prod |
| Runtime | .NET 10 (`KoreRouter.Module.csproj`) + gRPC + REST controller surface |
| Container image | kmsacr.azurecr.io/korerouter:v1.0.0-gde38b1d61973 |
| Replica topology | 6 evaluator / 6 selector / 4 dispatcher / 2 uetr-search / 2 audit |
| Resource footprint (per replica) | 4 vCPU / 8Gi per selector replica; HPA on corridor-request depth |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

<div class="page-break"></div>

## 9. Integration Points

KoreRouter holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Originator / beneficiary persona bind |
| CorridorManagement | Corridor admissibility and posture |
| KoreOracle | Reference-rate envelope for FX-gated evaluations |
| Sentinel | Sanctions / AML posture on counterparties |
| NostroManagement | Correspondent coverage per leg |
| LICK | Path-attestation seal |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Per-hop posting on finality |
| RailSync | Hop-by-hop UV plane |
| KoreChain | Attested-path anchor |
| OmniView | Live path-reconstruction lens |
| RegulatoryGateway | Recall / refusal disclosure lens |

<div class="page-break"></div>

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreRouter. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Rail-Aware Routing | A standing sovereign commitment of KoreRouter — every route selected against live rail posture and corridor schedule. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Corridor Sovereignty | A standing sovereign commitment of KoreRouter — corridors define the admissible rail set; out-of-corridor rails refused pre-flight. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Optimal-Path Engine | A standing sovereign commitment of KoreRouter — cost / latency / reliability / compliance matrix drives selection. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Hop Attestation | A standing sovereign commitment of KoreRouter — every hop carries the same uetr and produces a signed receipt. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Compliance-Gated Routing | A standing sovereign commitment of KoreRouter — sanctions, travel-rule and jurisdiction baked into selection, not bolted on. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Fallback | A standing sovereign commitment of KoreRouter — rail degradation triggers attested fail-over or a sovereign halt — never silent drop. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LICK-Sealed Path | A standing sovereign commitment of KoreRouter — the complete path is lick-sealed and anchored at the moment of selection. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Request | A declared step in the canonical operational flow of KoreRouter. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evaluate | A declared step in the canonical operational flow of KoreRouter. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Select | A declared step in the canonical operational flow of KoreRouter. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreRouter. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of KoreRouter. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreRouter. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to corridormanagement | A versioned, signed, policy-bound interface with corridormanagement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreoracle | A versioned, signed, policy-bound interface with koreoracle. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

<div class="page-break"></div>

## 9b. Data & Persistence

Data held by KoreRouter falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreRouter is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

<div class="page-break"></div>

## 9c. Governance & Change Control

KoreRouter is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

| Change class | Authority required | Posture |
|---|---|---|
| Control-plane configuration change | Operator quorum (m-of-n, m ≥ 3) | LICK-signed; anchored on KoreChain; dry-run replay mandatory |
| Cryptographic material rotation | Operator quorum + HSM attestation | FIPS 140-3 Level 3 HSM; zero downtime; overlap retention 30d |
| Policy bundle promotion | Operator quorum + corridor owner | Shadow-mode 72h before enforcement; reversible by quorum |
| Emergency freeze | Any two sovereign operators | Immediate effect; automatic KoreChain anchor; 24h quorum review |
| Capacity / scale change | Operator quorum (advisory) | Auto-scaling bounded by pre-declared envelope |
| Schema evolution | Operator quorum + codebase PR review | Backward-compatible by contract; legacy readers retained |

No change escapes this matrix. There is no operator shortcut, no deployment fast-path, no break-glass that bypasses the LICK signature, KoreID attestation, and KoreChain anchoring of the change itself. Emergency actions exist but are *louder* than normal actions — they automatically raise the alert level, notify the full operator quorum, and require post-hoc ratification within 24 hours or the action is rolled back.

<div class="page-break"></div>

## 9d. Jurisdictional Reach

KoreRouter operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

<div class="page-break"></div>

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreRouter produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korerouter' — originating module identifier |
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

<div class="page-break"></div>

## 9f. Adversarial Scenarios

The following scenarios walk through concrete adversarial conditions faced by KoreRouter in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated corridor posture on the admissibility check

**Adversary intent.** An actor attempts the following against KoreRouter: fabricated corridor posture on the admissibility check. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** CorridorManagement posture is LICK-signed and verified on every evaluation; unsigned posture fails closed.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korerouter.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered path after attestation, before dispatch

**Adversary intent.** An actor attempts the following against KoreRouter: altered path after attestation, before dispatch. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** The attested path is hash-sealed and anchored on KoreChain; any alteration between attest and dispatch fails the edge verifier.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korerouter.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies the route their payment took

**Adversary intent.** An actor attempts the following against KoreRouter: counterparty denies the route their payment took. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every hop emits a LICK-signed receipt indexed by UETR; KoreRouterUetrSearchService reconstructs the authoritative chain.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korerouter.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

<div class="page-break"></div>

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreRouter from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreRouter. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreRouter over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Request.**

KoreRouter performs the `request` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Evaluate.**

KoreRouter performs the `evaluate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Select.**

KoreRouter performs the `select` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Attest.**

KoreRouter performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Dispatch.**

KoreRouter performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

<div class="page-break"></div>

## 10. Risk Register

Inherent and residual risk ratings for KoreRouter are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KR-01 | Corridor-posture staleness at selection | High | Posture freshness gate + fail-closed on stale read + KorePulse alerting; residual Low. |
| RR-KR-02 | Evaluator policy-bundle tamper | High | Quorum-signed bundle + LICK verification on every evaluation + KoreChain anchor; residual Low. |
| RR-KR-03 | Rail mid-flight degradation | Medium | RailSync live posture + `route.recall` runbook + held-leg governance review; residual Low. |
| RR-KR-04 | Unprovisioned-rail dispatch attempt | High | CorridorManagement pre-flight refusal + signed refusal envelope; residual Low. |
| RR-KR-05 | Optimal-path deviation beyond sovereign envelope | Medium | OmniView deviation monitoring + policy-bundle review workflow; residual Medium. |

<div class="page-break"></div>

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Route-selection p99 | ≤ 40 ms | request arrival → selected path emitted |
| Rail-degraded fail-over p95 | ≤ 500 ms | degradation signal → alternate path attested |
| Path-attestation coverage | 100% | every dispatched leg carries a LICK-sealed path |
| Out-of-corridor refusal | 100% | no dispatch on unprovisioned rail |
| Cost-optimality deviation | ≤ 3% | vs. post-hoc optimal path measured by OmniView |

<div class="page-break"></div>

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 17 — Operational risk
- SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity
- FATF Recommendation 16 — Wire-transfer transparency
- ISO 20022 Business Justification BJ-2007-00096 — Routing message extensions
- ISO 27001 Annex A.13 — Communications security
- NIST FIPS 180-4 — SHA-256
- IETF RFC 8446 — TLS 1.3
- KoreNet internal: `KoreRouter.Module/Services/*` (KoreRouterService, KoreRouterGrpcService, OptimalRoutingService, KoreRouterUetrSearchService)
- KoreNet internal: `CorridorManagement.Module` — corridor admissibility and posture
- KoreNet internal: `RailSync.Module` — live rail posture

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-062.*
