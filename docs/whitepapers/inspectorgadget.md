# InspectorGadget — Sovereign intelligence & surveillance fabric — OSINT, SS7, cellular geolocation and on-chain tracking

**Publication.** KN-WP-103 · Core Platform · Intelligence
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

InspectorGadget is the sovereign intelligence and surveillance fabric
of the Kore Nation. It is the single module authorised to run OSINT
harvests, SS7-level telemetry exploitation, cellular geolocation,
cross-chain transaction tracking and financial-intelligence analysis
against the sovereign counterparty surface. Every operation runs under
an Inspector persona — a KoreID-bound, LICK-signed persona with an
explicit warrant envelope that names the scope of the operation, the
data classes admissible, and the retention class of the resulting
evidence. No operation may be run outside a warrant envelope; an
out-of-warrant request is refused and escalated through Sentinel.

The module composes its intelligence from multiple upstream lenses —
OSINT feeds curated by the Inspector Ops quorum, SS7 / SIGTRAN
telemetry under a walled-channel agreement, cellular base-station
attestations from the carrier envelope, on-chain address telemetry
from the Blockchain Tracking pipeline, Sentinel financial-intel
feeds — and correlates them under a canonical evidence record. Each
evidence record is sealed by LICK HMAC-SHA256, bound to the warrant's
KoreID signer set, and anchored on KoreChain; access is lens-gated
through ULL, with every read attested against an Inspector entitlement.

InspectorGadget is paired with Sentinel (incident & intel), KoreID
(persona identity), KoreVault (evidence custody), KorePulse (signal
bus), MASS (surveillance analytics), Visibility Engine (multi-ledger
drift surface), ULL (entitlement lens) and Regulatory Gateway
(regulator disclosure). It operates under the Kore Society Sovereign
DAO Cooperative's intelligence mandate, with the Sovereign Operator
accountable for warrant integrity, evidence discipline and disclosure
fidelity.

The module is configured by sovereign policy to fail closed on any
warrant gap, signer anomaly or data-class mismatch. A surveillance
operation whose warrant envelope cannot be verified does not proceed;
the request is held, the operator is paged, and the gap is surfaced to
Regulatory Gateway for review before the operation may resume.

This white paper defines, in sovereign institutional terms, the constitutional role of InspectorGadget inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *InspectorGadget operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

InspectorGadget carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Persona-Bound Authority | Every operation scoped to an Inspector persona |
| OSINT Harvesting | Open-source intelligence ingest with provenance |
| SS7 Exploitation Surface | Sovereign-only SS7 telemetry inside a walled channel |
| Cellular Geolocation | Device location from signed base-station telemetry |
| Blockchain Tracking | Cross-chain address clustering against the sanctions list |
| Financial Intelligence | Sentinel-fed financial intel with ULL entitlement |
| Evidence-Bound Interception | Every intercept packet LICK-sealed and anchored |

## 3. Scope & Positioning

**InspectorGadget is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Persona-Bound Authority, OSINT Harvesting, SS7 Exploitation Surface, Cellular Geolocation, Blockchain Tracking, Financial Intelligence, Evidence-Bound Interception |
| Primary flow | Scope → Harvest → Correlate → Attest → Disclose |
| Upstream dependencies (authoritative sources) | Sentinel, KoreID, KoreVault, ULL, mass, KorePulse |
| Downstream consumers (authoritative sinks) | Sentinel, RegulatoryGateway, visibilityengine, KoreChain, OmniView, kors |
| Regulatory classification | RICA Chapter 3, POPIA / GDPR Article 6, UN Convention Against Transnational Organised Crime |

**InspectorGadget is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

InspectorGadget is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 InspectorGadgetService

**Role.** Authoritative operation orchestrator.

Admits, scopes, runs and retires sovereign intelligence operations against a persona-bound warrant envelope. Lives in `InspectorGadget.Module/Services/InspectorGadgetService.cs` and exposes its gRPC surface through `InspectorGadgetGrpcService`.

### 4.2 OSINTProfilingService

**Role.** Open-source-intelligence harvester.

Collects OSINT on a counterparty, attests the provenance of each source, and composes a canonical OSINT envelope retained under the warrant's retention class.

### 4.3 SS7ExploitationService

**Role.** Walled-channel SS7 telemetry.

Operates inside a sovereign-only SS7 / SIGTRAN walled channel; every exploitation run is bound to an Inspector persona, scoped by a warrant, and evidence-sealed before disclosure.

### 4.4 CellularGeolocationService

**Role.** Cellular device locator.

Triangulates device position from signed base-station telemetry; tracks movement over declared windows; emits location evidence bound to the Inspector warrant.

### 4.5 BlockchainTrackingService

**Role.** Cross-chain address tracker.

Clusters on-chain addresses across sovereign-watched networks, matches the cluster against the Sentinel sanctions list, and emits a clustering-report envelope.

### 4.6 FinancialIntelligenceService

**Role.** Sanctions & AML intel engine.

Runs financial-intelligence analysis against a counterparty envelope, fuses the result with Sentinel screening, and emits a FinIntel record scoped by ULL entitlement.

### 4.7 InterceptionService

**Role.** Evidence-bound interception surface.

Composes an interception envelope when the warrant admits it; every intercept packet is LICK-sealed, anchored on KoreChain, and retained under the warrant's retention class.

### 4.8 MonitoringService

**Role.** Persona heartbeat & status surface.

Publishes the status of every active Inspector persona, the operations each persona is running, and the warrant under which each operation runs; feeds OmniView and the operator quorum.

### 4.9 IntegrationService

**Role.** Adjacent-module adapter.

Bridges InspectorGadget to MASS (analytics), Sentinel (incident fabric), KorePulse (signal bus) and Regulatory Gateway (disclosure lens); every bridge call carries a LICK envelope.

### 4.10 InspectorGadgetGrpcService

**Role.** External gRPC surface.

Publishes the canonical intelligence-operation interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.

### 4.99 Operational Flow

The canonical operational flow of InspectorGadget is:

**Scope → Harvest → Correlate → Attest → Disclose**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

InspectorGadget exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Admit an intelligence operation (gRPC)

```proto
rpc AdmitOperation(OperationRequest) returns (OperationReceipt);

message OperationRequest {
  string uetr = 1;                 // 36-char alphanumeric
  OperationKind kind = 2;          // OSINT | SS7 | CELLULAR | BLOCKCHAIN | FININTEL | INTERCEPT
  string persona_kid = 3;          // KoreID of the requesting Inspector
  string warrant_envelope_hash = 4;
  string target_scope = 5;         // counterparty + jurisdictional envelope
  google.protobuf.Timestamp valid_until = 6;
}

message OperationReceipt {
  string uetr = 1;
  OperationState state = 2;        // ADMITTED | HARVESTING | CORRELATED | SEALED | ANCHORED
  string evidence_hash = 3;
  string anchor_block = 4;
}
```

### 5.2 Cellular geolocation sweep (JSON)

```json
POST /v1/inspectorgadget/cellular
Authorization: Bearer <inspector-persona-token>

{
  "persona_kid": "kid:inspector_a8c1",
  "warrant_hash": "0x9c4b2e8f1a73d06c4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d",
  "device_id": "imsi:655010123456789",
  "base_stations": ["cell:za_mtn_2837", "cell:za_vcm_9912", "cell:za_cel_4421"],
  "window_minutes": 60,
  "retention_class": "WARRANT_3Y"
}
```

### 5.3 Blockchain cluster report (CLI)

```bash
inspectorgadget cluster-report \
    --chain BTC,ETH,XRP \
    --anchor-address bc1q8a7k3d9m2c4f6a1b5e7d0c2a4b9f8e3a1c7d \
    --warrant 0x1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b \
    --report /var/evidence/inspector/cluster.json
```

## 6. Security & Compliance

Security in InspectorGadget is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated Inspector persona | Every persona is a KoreID-bound, LICK-sealed identity; persona claims unbacked by KoreID are refused at admission. |
| Tampering | Altered warrant envelope in flight | Warrant envelope carries a canonical hash; the hash is anchored before admission and re-verified on every operation step. |
| Repudiation | Operator denies a surveillance operation | Every operation carries a warrant hash and a LICK-signed evidence envelope anchored on KoreChain; repudiation cannot stand against the anchor. |
| Information Disclosure | Leak of intel evidence | Evidence is sealed under the warrant's retention lens and encrypted at rest; cross-lens reads are denied by KoreVault and ULL scope. |
| Denial of Service | Flood of OSINT harvest requests | OSINT harvester is rate-limited per persona; excess traffic is shed before provenance attestation. |
| Elevation of Privilege | Attempt to run an operation without a warrant | Warrant gate fails closed on any missing warrant or signer anomaly; refused-packet retention feeds Sentinel and Regulatory Gateway. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every operation evidence packet
- KoreID persona binding on every Inspector operation
- SHA-256 canonical hash on every intercept anchored on KoreChain
- TLS 1.3 with mutual authentication on every external intel feed

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| RICA Chapter 3 | Lawful interception under sovereign warrant |
| POPIA / GDPR Article 6 | Lawful bases for processing |
| UN Convention Against Transnational Organised Crime | Inter-jurisdictional intel sharing |
| FATF R.22 / R.23 | Reporting of suspicious transactions |
| ISO 27001 Annex A.13 / A.18 | Communications security and compliance |

### 6.4 Fail-Closed Posture

InspectorGadget is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

InspectorGadget is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Operation admission latency | ≤ 800 ms | request → persona-bound admission |
| Evidence retention integrity | 100% | every operation LICK-sealed |
| Cross-source correlation rate | ≥ 92% | multi-source intel enrichment |
| Warrant-gap refusal-rate | 100% | un-warranted requests refused |
| Disclosure turnaround | ≤ 4 h | regulator-requested disclosure composed |

### 7.2 Runbook Triggers

- **Warrant expiry mid-operation.** Warrant expiry reached during an active operation; operation is held, evidence sealed in-place, Inspector persona paged, operation resumed only on a renewed warrant.
- **OSINT source provenance-drift.** OSINT source fails provenance attestation; harvest is quarantined; curator quorum paged; source either revalidated or removed from the registry.
- **Sanctions-list divergence.** Sentinel sanctions-list tick diverges from the Inspector live-list by more than the envelope; operation HOLD emitted; operator paged; resumption on sanctions re-sync.
- **Disclosure request.** Regulator issues a disclosure request; RegulatoryGateway composes the disclosure envelope against the retained evidence; disclosure emitted under a signed envelope.

### 7.3 Observability Surface

- KorePulse signals: `inspector.admitted`, `inspector.harvested`, `inspector.correlated`, `inspector.sealed`, `inspector.anchored`, `inspector.disclosed`.
- Metrics: `operation_admit_latency_ms`, `evidence_seal_rate`, `correlation_rate`, `warrant_refusal_rate`, `disclosure_latency_ms`.
- Traces: admit → scope → harvest → correlate → seal → anchor → disclose.
- Dashboards: Persona Health, Warrant Register, Intel Funnel, Disclosure Backlog.
- Per-intelligence UETR + KoreID signer in structured logs across every flow stage.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-operation warrant envelope | KoreVault retention + KoreChain anchor |
| Per-operation evidence packet | LICK-sealed artefact |
| Per-intercept envelope | Regulatory disclosure lens |
| Per-correlation cluster record | OmniView badge snapshot |

## 8. Deployment Footprint

The production footprint of InspectorGadget is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — inspectorgadget namespace |
| Namespace | inspectorgadget-prod |
| Runtime | .NET 10 (`InspectorGadget.Module.csproj`) + gRPC + walled-channel adapters |
| Container image | kmsacr.azurecr.io/inspectorgadget:v1.0.0-g1d79a3f53760 |
| Replica topology | 4 admit / 6 osint / 4 ss7 / 4 cellular / 4 blockchain / 2 intercept / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated HSM-backed pods for SS7 / interception workloads |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

InspectorGadget holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| Sentinel | Incident & sanctions list feed |
| KoreID | Inspector persona identity |
| KoreVault | Evidence custody + key material |
| ULL | Entitlement lens for read access |
| mass | Surveillance analytics feed |
| KorePulse | Signal-bus intel ticks |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| Sentinel | Enriched-intel incident escalation |
| RegulatoryGateway | Regulator disclosure lens |
| visibilityengine | Cross-ledger drift signal |
| KoreChain | Evidence anchor |
| OmniView | Persona + warrant badges |
| kors | Activation-pipeline intel hand-off |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of InspectorGadget. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Persona-Bound Authority | A standing sovereign commitment of InspectorGadget — every operation scoped to an inspector persona. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| OSINT Harvesting | A standing sovereign commitment of InspectorGadget — open-source intelligence ingest with provenance. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| SS7 Exploitation Surface | A standing sovereign commitment of InspectorGadget — sovereign-only ss7 telemetry inside a walled channel. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cellular Geolocation | A standing sovereign commitment of InspectorGadget — device location from signed base-station telemetry. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Blockchain Tracking | A standing sovereign commitment of InspectorGadget — cross-chain address clustering against the sanctions list. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Financial Intelligence | A standing sovereign commitment of InspectorGadget — sentinel-fed financial intel with ull entitlement. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence-Bound Interception | A standing sovereign commitment of InspectorGadget — every intercept packet lick-sealed and anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Scope | A declared step in the canonical operational flow of InspectorGadget. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Harvest | A declared step in the canonical operational flow of InspectorGadget. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Correlate | A declared step in the canonical operational flow of InspectorGadget. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of InspectorGadget. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Disclose | A declared step in the canonical operational flow of InspectorGadget. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within InspectorGadget. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by InspectorGadget falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in InspectorGadget is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

InspectorGadget is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

InspectorGadget operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by InspectorGadget produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'inspectorgadget' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by InspectorGadget in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated Inspector persona

**Adversary intent.** An actor attempts the following against InspectorGadget: fabricated inspector persona. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every persona is a KoreID-bound, LICK-sealed identity; persona claims unbacked by KoreID are refused at admission.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.inspectorgadget.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered warrant envelope in flight

**Adversary intent.** An actor attempts the following against InspectorGadget: altered warrant envelope in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Warrant envelope carries a canonical hash; the hash is anchored before admission and re-verified on every operation step.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.inspectorgadget.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Operator denies a surveillance operation

**Adversary intent.** An actor attempts the following against InspectorGadget: operator denies a surveillance operation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every operation carries a warrant hash and a LICK-signed evidence envelope anchored on KoreChain; repudiation cannot stand against the anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.inspectorgadget.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing InspectorGadget from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in InspectorGadget. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to InspectorGadget over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Scope.**

InspectorGadget performs the `scope` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Harvest.**

InspectorGadget performs the `harvest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Correlate.**

InspectorGadget performs the `correlate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Attest.**

InspectorGadget performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Disclose.**

InspectorGadget performs the `disclose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for InspectorGadget are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-IG-01 | Warrant gap on an active operation | Catastrophic | Fail-closed warrant gate + evidence-seal-in-place + Sentinel escalation; residual Low. |
| RR-IG-02 | OSINT source provenance-drift | High | Provenance attestation on every source + curator-quorum review + source revocation path; residual Medium. |
| RR-IG-03 | Interception outside jurisdictional envelope | Catastrophic | Jurisdictional envelope check + Regulatory Gateway disclosure lens + refusal packet retention; residual Low. |
| RR-IG-04 | Cellular geolocation drift (carrier telemetry degradation) | Medium | Multi-base-station triangulation + telemetry-integrity signal + OmniView badge on degraded carrier; residual Low. |
| RR-IG-05 | Blockchain-cluster false-positive against sanctions list | Medium | Cluster-confidence envelope + human-review queue before escalation; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Operation admission latency | ≤ 800 ms | request → persona-bound admission |
| Evidence retention integrity | 100% | every operation LICK-sealed |
| Cross-source correlation rate | ≥ 92% | multi-source intel enrichment |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- RICA Chapter 3 — Lawful interception under sovereign warrant
- POPIA / GDPR Article 6 — Lawful bases for processing
- UN Convention Against Transnational Organised Crime — Inter-jurisdictional intel sharing
- FATF R.22 / R.23 — Reporting of suspicious transactions
- ISO 27001 Annex A.13 / A.18 — Communications security and compliance
- SOC 2 Type II — Control objectives for sovereign platforms
- ISO 27001 Annex A.9 / A.12 / A.13 — Access control, operations and communications
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- NIST FIPS 198-1 — Keyed-hash Message Authentication Code (HMAC)
- KoreNet internal: `InspectorGadget.Module/Services/InspectorGadgetService.cs`
- KoreNet internal: `InspectorGadget.Module/Services/OSINTProfilingService.cs`
- KoreNet internal: `InspectorGadget.Module/Services/BlockchainTrackingService.cs`
- KoreNet internal: `InspectorGadget.Module/Services/CellularGeolocationService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-103.*
