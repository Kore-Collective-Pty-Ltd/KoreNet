# UMA — Sovereign unified-mesh account substrate coupling KMA nodes to a single attested holder view

**Publication.** KN-WP-095 · Core Platform · Account Substrate
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

UMA is the unified-mesh account substrate of the Kore Nation. It
is the module that is allowed to publish, on behalf of the mesh,
a single unified view of a given holder across every mesh node
that holds a posting against that holder's principal. No
downstream consumer — regulator, operator, counterparty or
internal service — is allowed to assemble its own unified holder
view from direct reads of the mesh nodes. The UMA view, and only
the UMA view, is sovereign.

UMA is coupled, at the substrate level, to KMA. A UMA snapshot is
not emitted unless the paired KMA mesh is coherent: nodes are
healthy, inter-node divergence is inside the envelope, and the
classification surface is stable. Classification changes
(sovereign, corridor-resident, sanctions-review, quarantine) are
not made inside UMA — they are proposed through the
UMAGovernanceBroker, carried to a sovereign quorum, sealed with
LICK, and anchored on KoreChain before UMA accepts the new
classification as authoritative.

UMA is paired with KMA (mesh-node posting source), KoreLedger
(posting substrate), KoreID (principal and persona identity),
CorridorManagement (corridor scope), LICK (quorum-envelope
sealing), KoreOrchestrator (downstream composition),
SettlementClearing (participant admission), PaymentFinality
(unified-holder finality lens), RegulatoryGateway (regulator
lens) and Sentinel (mesh-drift escalation). It operates under
the Kore Society Sovereign DAO Cooperative's account-substrate
mandate, with the Sovereign Operator accountable for unification
integrity, entitlement discipline and classification governance.

This white paper defines, in sovereign institutional terms, the constitutional role of UMA inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *UMA operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

UMA carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Unified Holder View | One sovereign view across every mesh node holding the same principal |
| Deterministic Aggregation | Per-holder balances aggregate the same whichever node is asked |
| Mesh Coupling | UMA and KMA settle together or not at all |
| Entitled Visibility | Per-persona entitlement on every holder query |
| Sovereign Governance | Account-classification changes require quorum sign-off |
| Anchored Snapshot | Every UMA snapshot anchored on KoreChain |

## 3. Scope & Positioning

**UMA is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Unified Holder View, Deterministic Aggregation, Mesh Coupling, Entitled Visibility, Sovereign Governance, Anchored Snapshot |
| Primary flow | Admit → Resolve → Aggregate → Publish → Anchor |
| Upstream dependencies (authoritative sources) | KMA, KoreLedger, KoreID, CorridorManagement, LICK |
| Downstream consumers (authoritative sinks) | KoreOrchestrator, SettlementClearing, PaymentFinality, RegulatoryGateway, OmniView, Sentinel |
| Regulatory classification | FATF Recommendation 10 / 24 / 25, POPIA / GDPR Article 5 / 6, CPMI-IOSCO PFMI Principle 17 |

**UMA is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

UMA is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 UMAService

**Role.** Authoritative UMA orchestrator.

Accepts holder-resolution requests, orchestrates the mesh walk across the configured KMA node set, and emits the unified holder view under a sovereign quorum envelope. Lives in `UMA.Module/Services/UMAService.cs`.

### 4.2 HolderResolver

**Role.** Mesh-walk resolver.

Walks the configured KMA mesh in parallel with a deterministic ordering, de-duplicates postings keyed by UETR, and produces a reproducible holder surface for any `(principal_kid, corridor, as_of)` tuple.

### 4.3 MeshCouplingGate

**Role.** KMA / UMA coupling guard.

Refuses to publish a UMA snapshot when the paired KMA mesh reports divergence, an unhealthy node, or a classification mismatch; couples the two substrates into one sovereign state.

### 4.4 AccountClassifier

**Role.** Classification engine.

Maps the aggregated holder surface to the sovereign account taxonomy (sovereign, corridor-resident, sanctions-review, quarantine) and demands quorum re-classification on any boundary crossing.

### 4.5 EntitlementLens

**Role.** Per-persona visibility engine.

Applies the persona's KoreID entitlement to the unified view and strips any attribute the persona is not entitled to observe, including beneficial-owner detail and inter-bank nostro markers.

### 4.6 SnapshotPublisher

**Role.** Quorum-signed snapshot plane.

Publishes the unified snapshot under a BLS-threshold quorum signature, submits it to KoreChain for anchoring, and records the anchor hash in the UMA evidence store.

### 4.7 DivergenceDetector

**Role.** Drift guard.

Continuously compares the aggregated UMA view against the KMA nodes' local views; any drift above the envelope is emitted as a KorePulse `uma.mesh.drift` incident and blocks the corridor.

### 4.8 UMAGrpcService

**Role.** gRPC surface.

Publishes `ResolveHolder`, `Subscribe`, `RequestSnapshot` with mutual-TLS 1.3 and LICK-signed envelopes; callers are KoreID-bound and entitlement-scoped on every request.

### 4.9 UMAGovernanceBroker

**Role.** Quorum intake.

Accepts account-classification change proposals, assembles the governance quorum (5-of-7 sovereign signer policy), and publishes the classification-change envelope under a LICK seal anchored on KoreChain.

### 4.99 Operational Flow

The canonical operational flow of UMA is:

**Admit → Resolve → Aggregate → Publish → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

UMA exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Resolve unified holder view (gRPC)

```proto
rpc ResolveHolder(HolderRequest) returns (HolderResponse);

message HolderRequest {
  string principal_kid = 1;
  string corridor = 2;           // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  string persona_kid = 3;
  string lens = 4;               // FULL | OPERATOR | REGULATOR_LENS
  google.protobuf.Timestamp as_of = 5;
}

message HolderResponse {
  string principal_kid = 1;
  string corridor = 2;
  repeated PoolBalance pool_balances = 3;
  string classification = 4;     // sovereign | corridor_resident | sanctions_review | quarantine
  string mesh_coherence_hash = 5;
  string anchor_block = 6;
}
```

### 5.2 Propose a classification change (JSON)

```json
POST /v1/uma/classification/propose
Authorization: Bearer <koreid-governance-token>

{
  "principal_kid": "kid:principal_9f3a2c1d",
  "current_classification": "corridor_resident",
  "proposed_classification": "sovereign",
  "evidence_pack": "ref://koreid/case/2026/04/19/0x7c1d4a9f",
  "quorum_policy": "5-of-7",
  "quorum_signers": [
    "kid:uma_gov_a", "kid:uma_gov_b", "kid:uma_gov_c",
    "kid:uma_gov_d", "kid:uma_gov_e", "kid:uma_gov_f", "kid:uma_gov_g"
  ]
}
```

### 5.3 Take an anchored snapshot (CLI)

```bash
uma snapshot \
    --corridor kn-eur-eu \
    --persona kid:operator_a \
    --await-anchor \
    --report /var/evidence/uma/snapshot.json
```

## 6. Security & Compliance

Security in UMA is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Caller impersonates an authorised UMA client | Every caller is bound to a KoreID persona certificate; Unified Mesh Account refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The UMA.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning. |
| Tampering | Tampering with a UMA envelope in transit or at rest | Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains. |
| Repudiation | Counterparty denies consuming or producing a UMA envelope | Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor. |
| Information Disclosure | Unentitled consumer receives a UMA surface beyond its lens | LensEntitlementService scopes every surface to the consumer's declared lens; entitlement is quorum-signed on provisioning and audited on every call. The UMA.Module service refuses delivery on any entitlement mismatch. |
| Elevation of Privilege | Attempt to operate UMA outside its policy binding | Every operation is bound to a LICK-sealed policy binding; the binding is indexed by corridor + rail + amount band and is refreshed under quorum. A missing or stale binding is a blocking condition — never a silent override path. |
| Denial of Service | Flood on the UMA ingress surface | Ingress bulkheads apply per-persona and per-corridor rate-limit buckets; over-bucket traffic is shed to a demotion lane and escalated through Sentinel while the primary lane stays alive on the remaining healthy tenants. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every envelope crossing the trust boundary
- SHA-256 canonical content hash anchored on KoreChain (plus BTC + ETH triple anchor)
- BLS threshold signatures on every quorum-signed decision
- TLS 1.3 mutual authentication on every service-to-service channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF Recommendation 10 / 24 / 25 | Beneficial ownership and CDD |
| POPIA / GDPR Article 5 / 6 | Lawfulness and minimisation |
| CPMI-IOSCO PFMI Principle 17 | Operational risk |
| SOC 2 Type II | Classification integrity |
| ISO 27001 Annex A.9 / A.18 | Access control and compliance |

### 6.4 Fail-Closed Posture

UMA is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

UMA is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Holder resolve p99 | ≤ 180 ms | query submit → unified holder view |
| Mesh coupling integrity | 100% | no UMA advance on a KMA divergence |
| Snapshot anchor rate | 100% | every published snapshot anchored |
| Anchor cadence adherence | 100% | every UMA envelope anchored within the declared window |
| Policy-binding freshness | ≤ 60 s | UMA refuses any operation whose LICK binding is older than the freshness envelope |

### 7.2 Runbook Triggers

- **UMA ingress saturation.** Scale the UMA.Module ingress StatefulSet; drain demoted lane; confirm Sentinel ingest backlog drops.
- **UMA anchor backlog.** Scale the anchor-dispatcher ReplicaSet; verify KoreChain + BTC + ETH chain heights; replay unsealed envelopes from the durable buffer.
- **UMA policy-binding gap.** Refresh LICK binding via the governance quorum console; confirm freshness envelope; re-run any refused operation under the refreshed binding.
- **UMA quorum member offline.** Activate the hot-standby signer; re-run the failed quorum; anchor the replacement envelope and record the rotation in KoreAudit.
- **UMA drift incident.** Invoke the drift-audit ceremony; compare layers under the sovereign reconciliation suite; hold the corridor until drift closes; publish the drift pack to RegulatoryGateway.

### 7.3 Observability Surface

- `uma_ingress_latency_seconds` — histogram of ingress processing time (Prometheus, tenant-scoped)
- `uma_envelopes_sealed_total` — counter of LICK-sealed envelopes (Prometheus, corridor-scoped)
- `uma_quorum_signatures_total` — counter of quorum-signed decisions (Prometheus, action-scoped)
- `uma_anchor_latency_seconds` — histogram of envelope → KoreChain anchor latency (Prometheus)
- `uma_drift_events_total` — counter of drift incidents escalated to Sentinel (Prometheus, cause-scoped)
- Grafana board `UMA — Sovereign Operations` with corridor, rail, persona and jurisdiction drill-downs
- KorePulse topic `korenet.uma.events` with envelopes keyed by UETR where applicable

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| UMA envelope ledger | SHA-256 content hash anchored on KoreChain + BTC + ETH triple anchor |
| UMA quorum-decision tape | BLS threshold signature + KoreChain anchor per tape window |
| UMA drift-audit pack | Multi-layer reconciliation bundle + LICK seal + KoreAudit retention |
| UMA regulator-lens bundle | Per-regulator lens + cover sheet quorum signature + KoreChain anchor |
| UMA runbook execution log | Per-runbook action log + operator persona signature + KoreAudit retention |

## 8. Deployment Footprint

The production footprint of UMA is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — uma namespace |
| Namespace | uma-prod |
| Runtime | .NET 10 (`UMA.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/uma:v1.0.0-ge811eb783024 |
| Replica topology | 4 ingress / 4 quorum-signer / 4 anchor / 2 drift-detector / 2 uma-grpc |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for quorum signing; NVMe-backed persistent volume for the envelope tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

UMA holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KMA | Mesh-node posting source |
| KoreLedger | Posting stream |
| KoreID | Principal + persona identity |
| CorridorManagement | Corridor scope |
| LICK | Quorum envelope sealing |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Unified holder consumer |
| SettlementClearing | Participant admission lens |
| PaymentFinality | Unified-holder finality lens |
| RegulatoryGateway | Regulator disclosure lens |
| OmniView | Holder view dashboards |
| Sentinel | Mesh-drift escalation |
| KoreChain | Snapshot anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of UMA. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Unified Holder View | A standing sovereign commitment of UMA — one sovereign view across every mesh node holding the same principal. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Aggregation | A standing sovereign commitment of UMA — per-holder balances aggregate the same whichever node is asked. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Mesh Coupling | A standing sovereign commitment of UMA — uma and kma settle together or not at all. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Entitled Visibility | A standing sovereign commitment of UMA — per-persona entitlement on every holder query. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Governance | A standing sovereign commitment of UMA — account-classification changes require quorum sign-off. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Anchored Snapshot | A standing sovereign commitment of UMA — every uma snapshot anchored on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of UMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Resolve | A declared step in the canonical operational flow of UMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Aggregate | A declared step in the canonical operational flow of UMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Publish | A declared step in the canonical operational flow of UMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of UMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within UMA. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to kma | A versioned, signed, policy-bound interface with kma. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreorchestrator | A versioned, signed, policy-bound interface with koreorchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by UMA falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in UMA is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

UMA is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

UMA operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by UMA produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'uma' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by UMA in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Caller impersonates an authorised UMA client

**Adversary intent.** An actor attempts the following against UMA: caller impersonates an authorised uma client. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID persona certificate; Unified Mesh Account refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The UMA.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.uma.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Tampering with a UMA envelope in transit or at rest

**Adversary intent.** An actor attempts the following against UMA: tampering with a uma envelope in transit or at rest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.uma.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies consuming or producing a UMA envelope

**Adversary intent.** An actor attempts the following against UMA: counterparty denies consuming or producing a uma envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.uma.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing UMA from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in UMA. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to UMA over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

UMA performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Resolve.**

UMA performs the `resolve` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Aggregate.**

UMA performs the `aggregate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Publish.**

UMA performs the `publish` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

UMA performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for UMA are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-UMA-01 | Mesh divergence across KMA nodes | Catastrophic | DivergenceDetector + MeshCouplingGate + cycle-hold + Sentinel; residual Low. |
| RR-UMA-02 | Unauthorised classification change | High | Quorum-signed envelope + KoreChain anchor + UMAGovernanceBroker audit; residual Low. |
| RR-UMA-03 | Entitlement leak on holder view | High | EntitlementLens per-persona scoping + KoreID bind + lens audit; residual Low. |
| RR-UMA-04 | Snapshot anchor-window overrun | Medium | Anchor-dispatch fleet scaling + Sentinel escalation on backlog; residual Low. |
| RR-UMA-05 | Stale mesh node polluting aggregate | Medium | Per-node freshness gate + HolderResolver health floor + demotion; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Holder resolve p99 | ≤ 180 ms | query submit → unified holder view |
| Mesh coupling integrity | 100% | no UMA advance on a KMA divergence |
| Snapshot anchor rate | 100% | every published snapshot anchored |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendation 10 / 24 / 25 — Beneficial ownership and CDD
- POPIA / GDPR Article 5 / 6 — Lawfulness and minimisation
- CPMI-IOSCO PFMI Principle 17 — Operational risk
- SOC 2 Type II — Classification integrity
- ISO 27001 Annex A.9 / A.18 — Access control and compliance
- IETF RFC 9562 — UUID v4 (UETR derivative used across KoreNet)
- IETF RFC 9380 — BLS threshold signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- ISO 27001 Annex A.9 / A.12 / A.14 — Access, operations and secure development
- KoreNet internal: `UMA.Module/Services/UMAService.cs` — canonical UMA orchestrator
- KoreNet internal: `KMA.Module` — mesh-node posting source
- KoreNet internal: `KoreID.Module` — principal + persona identity

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-095.*
