# KMA — Sovereign Kore Mesh Account substrate with node-local posting and quorum-coupled UMA settlement

**Publication.** KN-WP-097 · Core Platform · Account Mesh
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KMA is the Kore Mesh Account substrate of the Kore Nation. It is
the module that owns the per-jurisdiction mesh nodes, each of
which carries its own authoritative posting tape. The mesh is
coupled into a single settlement surface through a quorum policy:
every inter-node coupling envelope is assembled under the policy
(typically 3-of-5 or 5-of-7 depending on the corridor) and signed
with LICK before it is handed to UMA for holder unification.

KMA is sovereign-segregated by construction. The ZA mesh does
not touch the EU mesh, the EU mesh does not touch the US mesh,
and the US mesh does not touch the AE / SG / JP meshes —
cross-segregation flow is only possible under an explicit,
quorum-signed cross-segregation envelope, anchored on KoreChain.
This segregation is the operational expression of the sovereign
doctrine that jurisdiction is a first-class primitive: no
posting leaves its jurisdiction-of-origin silently.

KMA is paired with UMA (unified-mesh handoff), KoreLedger
(posting substrate), SettlementClearing (clearing-cycle input),
KoreID (node certificate + persona identity),
CorridorManagement (corridor scope), LICK (quorum-envelope
sealing), KoreOrchestrator (workflow choreography), KoreChain
(envelope anchor), Sentinel (node-drift escalation) and
OmniView (mesh dashboards). It operates under the Kore Society
Sovereign DAO Cooperative's mesh-substrate mandate, with the
Sovereign Operator accountable for node-local tape integrity,
quorum-coupling discipline and segregation enforcement.

This white paper defines, in sovereign institutional terms, the constitutional role of KMA inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KMA operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KMA carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Node-Local Posting | Each mesh node holds its own authoritative posting tape |
| Quorum Coupling | Mesh-wide settlement only on quorum of node acknowledgements |
| UMA Bridge | KMA state is the settlement input into UMA unification |
| Sovereign Segregation | Per-jurisdiction mesh segregation with attested boundaries |
| Anchored Envelopes | Every inter-node envelope anchored on KoreChain |
| Drift-Closed | Drift across nodes halts the mesh for the corridor |

## 3. Scope & Positioning

**KMA is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Node-Local Posting, Quorum Coupling, UMA Bridge, Sovereign Segregation, Anchored Envelopes, Drift-Closed |
| Primary flow | Admit → Post → Couple → Settle → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreLedger, CorridorManagement, LICK, KoreOrchestrator |
| Downstream consumers (authoritative sinks) | UMA, SettlementClearing, PaymentFinality, Sentinel, OmniView, RegulatoryGateway |
| Regulatory classification | CPMI-IOSCO PFMI Principle 4 / 7, CPMI-IOSCO PFMI Principle 17, FATF Recommendation 14 |

**KMA is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KMA is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KMAService

**Role.** Authoritative mesh orchestrator.

Accepts posting envelopes from the per-jurisdiction entry nodes, sequences them against the mesh quorum policy, and hands the coupled state to UMA. Lives in `KMA.Module/Services/KMAService.cs`.

### 4.2 MeshNodeRegistry

**Role.** Node catalogue.

Holds the quorum-signed catalogue of mesh nodes (jurisdiction, rail eligibility, quorum weight). Nodes are admitted only under a governance quorum envelope anchored on KoreChain.

### 4.3 NodeLocalTape

**Role.** Per-node posting tape.

Each node keeps a hash-chained posting tape for the postings it owns; the tape is the authoritative source for node-local reconciliation and the input to the inter-node coupling envelope.

### 4.4 CouplingEngine

**Role.** Quorum-coupling engine.

Composes the inter-node coupling envelope under the configured quorum policy (typically 3-of-5 or 5-of-7); a coupling envelope without full quorum does not leave the engine.

### 4.5 UMAHandoff

**Role.** Unified-mesh handoff.

Publishes the coupled KMA state to UMA for holder unification; coupling is atomic — UMA advance is refused on any node divergence detected by the DivergenceSentinel.

### 4.6 DivergenceSentinel

**Role.** Drift guard.

Continuously compares node-local tape hashes against the coupled envelope; any delta above the envelope is emitted as a KorePulse `kma.node.drift` incident and halts the corridor.

### 4.7 SegregationPolicyEngine

**Role.** Sovereign segregation.

Enforces per-jurisdiction segregation rules (no ZA mesh traffic touching EU-only corridors except under a quorum-signed cross-segregation envelope). Refuses unsealed cross-segregation flow.

### 4.8 KMAGrpcService

**Role.** gRPC surface.

Exposes `SubmitPosting`, `CoupleMesh`, `SubscribeCoupling` with mutual-TLS 1.3 and LICK-signed envelopes.

### 4.9 AnchorWriter

**Role.** Anchor plane.

Submits every coupling envelope and every segregation-policy revision to KoreChain within the declared cadence; failure of the anchor step places the corridor in hold-until-anchored state.

### 4.99 Operational Flow

The canonical operational flow of KMA is:

**Admit → Post → Couple → Settle → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KMA exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Submit a posting to a mesh node (gRPC)

```proto
rpc SubmitPosting(PostingEnvelope) returns (PostingReceipt);

message PostingEnvelope {
  string uetr = 1;               // 36-char alphanumeric, no hyphens
  string node_id = 2;            // ZA1 | ZA2 | EU1 | EU2 | US1 | US2 | UK1 | AE1 | SG1 | JP1
  string corridor = 3;
  Money amount = 4;
  string counterparty_kid = 5;
  bytes payload = 6;             // signed posting payload
}

message PostingReceipt {
  string uetr = 1;
  string node_id = 2;
  string tape_hash = 3;
  google.protobuf.Timestamp posted_at = 4;
}
```

### 5.2 Admit a mesh node (JSON)

```json
POST /v1/kma/node/admit
Authorization: Bearer <kma-governance-token>

{
  "node_id": "EU2",
  "jurisdiction": "EU",
  "rails": ["TARGET2", "SEPA", "ONCHAIN"],
  "quorum_weight": 2,
  "certificate_fingerprint": "sha256:b1f8e3c2d5a7640918e2d4c6b8a1f3e5d7c9b2a4e6f8091a3c5d7e9f1b3d5a7c",
  "admission_quorum": [
    "kid:kma_gov_a", "kid:kma_gov_b", "kid:kma_gov_c"
  ]
}
```

### 5.3 Couple a mesh window (CLI)

```bash
kma couple \
    --corridor kn-eur-eu \
    --window 2026-04-19T15:00:00Z \
    --quorum 5-of-7 \
    --report /var/evidence/kma/couple.json
```

## 6. Security & Compliance

Security in KMA is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Caller impersonates an authorised KMA client | Every caller is bound to a KoreID persona certificate; Kore Mesh Account refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The KMA.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning. |
| Tampering | Tampering with a KMA envelope in transit or at rest | Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains. |
| Repudiation | Counterparty denies consuming or producing a KMA envelope | Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor. |
| Information Disclosure | Unentitled consumer receives a KMA surface beyond its lens | LensEntitlementService scopes every surface to the consumer's declared lens; entitlement is quorum-signed on provisioning and audited on every call. The KMA.Module service refuses delivery on any entitlement mismatch. |
| Elevation of Privilege | Attempt to operate KMA outside its policy binding | Every operation is bound to a LICK-sealed policy binding; the binding is indexed by corridor + rail + amount band and is refreshed under quorum. A missing or stale binding is a blocking condition — never a silent override path. |
| Denial of Service | Flood on the KMA ingress surface | Ingress bulkheads apply per-persona and per-corridor rate-limit buckets; over-bucket traffic is shed to a demotion lane and escalated through Sentinel while the primary lane stays alive on the remaining healthy tenants. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every envelope crossing the trust boundary
- SHA-256 canonical content hash anchored on KoreChain (plus BTC + ETH triple anchor)
- BLS threshold signatures on every quorum-signed decision
- TLS 1.3 mutual authentication on every service-to-service channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 4 / 7 | Credit and liquidity risk |
| CPMI-IOSCO PFMI Principle 17 | Operational risk |
| FATF Recommendation 14 | Money or value transfer services |
| SOC 2 Type II | Mesh-coupling integrity |
| ISO 27001 Annex A.13 / A.14 | Communications and secure development |

### 6.4 Fail-Closed Posture

KMA is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KMA is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Node post latency p99 | ≤ 200 ms | intake to node-local tape |
| Quorum ack success | ≥ 99.97% | first-pass mesh quorum |
| Inter-node drift | 0 | no silent divergence between nodes |
| Anchor cadence adherence | 100% | every KMA envelope anchored within the declared window |
| Policy-binding freshness | ≤ 60 s | KMA refuses any operation whose LICK binding is older than the freshness envelope |

### 7.2 Runbook Triggers

- **KMA ingress saturation.** Scale the KMA.Module ingress StatefulSet; drain demoted lane; confirm Sentinel ingest backlog drops.
- **KMA anchor backlog.** Scale the anchor-dispatcher ReplicaSet; verify KoreChain + BTC + ETH chain heights; replay unsealed envelopes from the durable buffer.
- **KMA policy-binding gap.** Refresh LICK binding via the governance quorum console; confirm freshness envelope; re-run any refused operation under the refreshed binding.
- **KMA quorum member offline.** Activate the hot-standby signer; re-run the failed quorum; anchor the replacement envelope and record the rotation in KoreAudit.
- **KMA drift incident.** Invoke the drift-audit ceremony; compare layers under the sovereign reconciliation suite; hold the corridor until drift closes; publish the drift pack to RegulatoryGateway.

### 7.3 Observability Surface

- `kma_ingress_latency_seconds` — histogram of ingress processing time (Prometheus, tenant-scoped)
- `kma_envelopes_sealed_total` — counter of LICK-sealed envelopes (Prometheus, corridor-scoped)
- `kma_quorum_signatures_total` — counter of quorum-signed decisions (Prometheus, action-scoped)
- `kma_anchor_latency_seconds` — histogram of envelope → KoreChain anchor latency (Prometheus)
- `kma_drift_events_total` — counter of drift incidents escalated to Sentinel (Prometheus, cause-scoped)
- Grafana board `KMA — Sovereign Operations` with corridor, rail, persona and jurisdiction drill-downs
- KorePulse topic `korenet.kma.events` with envelopes keyed by UETR where applicable

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| KMA envelope ledger | SHA-256 content hash anchored on KoreChain + BTC + ETH triple anchor |
| KMA quorum-decision tape | BLS threshold signature + KoreChain anchor per tape window |
| KMA drift-audit pack | Multi-layer reconciliation bundle + LICK seal + KoreAudit retention |
| KMA regulator-lens bundle | Per-regulator lens + cover sheet quorum signature + KoreChain anchor |
| KMA runbook execution log | Per-runbook action log + operator persona signature + KoreAudit retention |

## 8. Deployment Footprint

The production footprint of KMA is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — kma namespace |
| Namespace | kma-prod |
| Runtime | .NET 10 (`KMA.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/kma:v1.0.0-g259577740d7a |
| Replica topology | 4 ingress / 4 quorum-signer / 4 anchor / 2 drift-detector / 2 kma-grpc |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed pod for quorum signing; NVMe-backed persistent volume for the envelope tape |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KMA holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Node certificate + persona identity |
| KoreLedger | Posting substrate |
| CorridorManagement | Corridor scope |
| LICK | Quorum envelope sealing |
| KoreOrchestrator | Workflow choreography |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| UMA | Unified-mesh handoff |
| SettlementClearing | Clearing-cycle input |
| PaymentFinality | Finality coupling |
| Sentinel | Node-drift escalation |
| OmniView | Mesh posture dashboards |
| RegulatoryGateway | Per-node disclosure lens |
| KoreChain | Envelope anchor |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KMA. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Node-Local Posting | A standing sovereign commitment of KMA — each mesh node holds its own authoritative posting tape. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum Coupling | A standing sovereign commitment of KMA — mesh-wide settlement only on quorum of node acknowledgements. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UMA Bridge | A standing sovereign commitment of KMA — kma state is the settlement input into uma unification. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Segregation | A standing sovereign commitment of KMA — per-jurisdiction mesh segregation with attested boundaries. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Anchored Envelopes | A standing sovereign commitment of KMA — every inter-node envelope anchored on korechain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Drift-Closed | A standing sovereign commitment of KMA — drift across nodes halts the mesh for the corridor. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of KMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Post | A declared step in the canonical operational flow of KMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Couple | A declared step in the canonical operational flow of KMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of KMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KMA. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KMA. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to uma | A versioned, signed, policy-bound interface with uma. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to settlementclearing | A versioned, signed, policy-bound interface with settlementclearing. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KMA falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KMA is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KMA is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KMA operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KMA produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'kma' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KMA in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Caller impersonates an authorised KMA client

**Adversary intent.** An actor attempts the following against KMA: caller impersonates an authorised kma client. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID persona certificate; Kore Mesh Account refuses any envelope whose certificate is absent, revoked, or outside its entitlement scope. The KMA.Module gRPC surface runs under mutual-TLS 1.3 with certificate pinning.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kma.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Tampering with a KMA envelope in transit or at rest

**Adversary intent.** An actor attempts the following against KMA: tampering with a kma envelope in transit or at rest. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering is detectable against any of three independent chains.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kma.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies consuming or producing a KMA envelope

**Adversary intent.** An actor attempts the following against KMA: counterparty denies consuming or producing a kma envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is anchored; repudiation requires forging both the KoreID signature and the chain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kma.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KMA from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KMA. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KMA over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

KMA performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Post.**

KMA performs the `post` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Couple.**

KMA performs the `couple` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Settle.**

KMA performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

KMA performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KMA are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KMA-01 | Node-local tape tampering | Catastrophic | Hash-chained tape + KoreChain anchor + DivergenceSentinel; residual Low. |
| RR-KMA-02 | Unauthorised node admission | High | Quorum-signed admission envelope + certificate pinning; residual Low. |
| RR-KMA-03 | Cross-segregation flow without seal | High | SegregationPolicyEngine hard-reject + Sentinel; residual Low. |
| RR-KMA-04 | Quorum failure on coupling | High | Couple-hold + retry under exponential backoff + governance escalation; residual Medium. |
| RR-KMA-05 | Anchor window overrun | Medium | AnchorWriter fleet scaling + corridor hold-until-anchored; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Node post latency p99 | ≤ 200 ms | intake to node-local tape |
| Quorum ack success | ≥ 99.97% | first-pass mesh quorum |
| Inter-node drift | 0 | no silent divergence between nodes |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 4 / 7 — Credit and liquidity risk
- CPMI-IOSCO PFMI Principle 17 — Operational risk
- FATF Recommendation 14 — Money or value transfer services
- SOC 2 Type II — Mesh-coupling integrity
- ISO 27001 Annex A.13 / A.14 — Communications and secure development
- IETF RFC 9562 — UUID v4 (UETR derivative used across KoreNet)
- IETF RFC 9380 — BLS threshold signatures
- NIST FIPS 180-4 — SHA-256
- NIST SP 800-57 — Key management
- ISO 27001 Annex A.9 / A.12 / A.14 — Access, operations and secure development
- KoreNet internal: `KMA.Module/Services/KMAService.cs` — canonical mesh orchestrator
- KoreNet internal: `UMA.Module` — unified-mesh handoff
- KoreNet internal: `SettlementClearing.Module` — clearing-cycle input

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-097.*
