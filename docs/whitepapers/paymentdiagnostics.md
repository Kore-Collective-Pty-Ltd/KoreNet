# PaymentDiagnostics — Sovereign payment-flow diagnostics fabric with UETR-indexed trace reconstruction, rail-break triage and anomaly classification

**Publication.** KN-WP-112 · Core Platform · Diagnostics
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

PaymentDiagnostics is the sovereign diagnostics fabric of the
Kore Nation's payment estate. It is the read-only surface
through which an operator, an auditor, a regulator or an agent
in the QU.E.S.T. command console reconstructs the lifecycle of
any payment from its UETR alone: the posting on KoreLedger, the
rail submission on Rails, the adapter hand-off on
MessagingRailAdapters, the nostro movement on NostroManagement,
the reconciliation layers on PaymentReconciliation, and the
finality crystallisation on PaymentFinality are all stitched
into a single deterministic trace.

Diagnostics in this module is explicitly non-mutative. The
module does not issue postings, does not alter rail submissions,
does not change reconciliation state — any such attempt is
refused at the edge by policy, and attempts are themselves
recorded as sovereign-severity events. The module also
classifies anomalies against a published sovereign taxonomy so
that an operator's triage decision is comparable across
corridors and across time; unclassifiable anomalies are routed
to Sentinel for sovereign-quorum review rather than silently
dropped into an `OTHER` bucket.

PaymentDiagnostics is paired with KoreLedger, RailSync,
PaymentReconciliation, PaymentFinality, Sentinel, KoreAudit,
OmniView and the MessagingRailAdapters fleet. It operates under
the Kore Society Sovereign DAO Cooperative's diagnostics
mandate, with the Sovereign Operator accountable for read-only
discipline, classification fidelity and evidence retention.

This white paper defines, in sovereign institutional terms, the constitutional role of PaymentDiagnostics inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *PaymentDiagnostics operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

PaymentDiagnostics carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| UETR-Indexed Trace | Every payment observable by its immutable 36-char UETR |
| Cross-Rail Reconstruction | Posting + rail + nostro + sentinel layers stitched into one view |
| Anomaly Classification | Breaks typed against a sovereign taxonomy |
| Sentinel-Bound Triage | Every high-severity anomaly opens a Sentinel incident |
| Non-Mutative Inspection | Diagnostics is read-only; never issues a posting |
| Sovereign Retention | Trace envelopes retained under the sovereign retention class |

## 3. Scope & Positioning

**PaymentDiagnostics is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | UETR-Indexed Trace, Cross-Rail Reconstruction, Anomaly Classification, Sentinel-Bound Triage, Non-Mutative Inspection, Sovereign Retention |
| Primary flow | Capture → Stitch → Classify → Triage → Disclose |
| Upstream dependencies (authoritative sources) | KoreLedger, RailSync, NostroManagement, PaymentReconciliation, PaymentFinality, KoreID |
| Downstream consumers (authoritative sinks) | Sentinel, KoreAudit, KoreChain, RegulatoryGateway, OmniView |
| Regulatory classification | CPMI-IOSCO PFMI Principle 23, POPIA / GDPR Article 5, ISO 27001 Annex A.12 / A.16 |

**PaymentDiagnostics is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

PaymentDiagnostics is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 UetrResolver

**Role.** UETR ingress point

Resolves any presented UETR against the platform's authoritative UETR index and returns the set of evidence sources that must be consulted to stitch the trace; unknown UETRs are refused with a typed `UNKNOWN_UETR` response rather than a silent empty trace.

### 4.2 PostingInspector

**Role.** KoreLedger read-only probe

Reads the posting record for the UETR from KoreLedger, validates the posting hash against the anchored hash, and emits a structured posting-layer fragment for the stitcher.

### 4.3 RailInspector

**Role.** RailSync read-only probe

Reads the rail-layer observations for the UETR from RailSync, including adapter dispatch time, confirmation receipt and posture at the window, and emits a structured rail-layer fragment.

### 4.4 NostroInspector

**Role.** Nostro / correspondent probe

Reads the corresponding nostro movement from NostroManagement, matches the rail confirmation to the statement, and emits a structured nostro-layer fragment.

### 4.5 TraceStitcher

**Role.** Multi-layer fragment merger

Merges posting, rail, nostro, reconciliation and finality fragments into a single UETR-keyed trace with monotonic ordering, deterministic hashing and explicit gap markers for any missing fragment.

### 4.6 AnomalyClassifier

**Role.** Taxonomy-driven classifier

Evaluates the stitched trace against the sovereign anomaly taxonomy, returning a classification code plus a confidence score; unclassifiable traces are routed to Sentinel rather than assigned a catch-all code.

### 4.7 TriageBinder

**Role.** Sentinel incident binder

Opens a Sentinel incident for any high-severity classification, binds the incident to the UETR and the classification receipt, and tracks the incident through to close.

### 4.8 DisclosureComposer

**Role.** Regulator / auditor pack composer

Composes a regulator-ready disclosure pack containing the stitched trace, the classification receipt, the anchors and the redaction profile appropriate to the consumer.

### 4.9 ReadOnlyGuard

**Role.** Mutation-refusal barrier

Refuses every mutation attempt at the module boundary and records the attempt as a sovereign-severity event; the module has no posting authority by construction.

### 4.10 ChainAnchorRelay

**Role.** Classification-anchor dispatcher

Anchors every classification receipt and disclosure pack hash on KoreChain within the declared anchor window, with BLS-threshold quorum on the anchor batch.

### 4.99 Operational Flow

The canonical operational flow of PaymentDiagnostics is:

**Capture → Stitch → Classify → Triage → Disclose**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

PaymentDiagnostics exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Stitch a UETR trace (gRPC)

```proto
rpc StitchTrace(UetrRequest) returns (StitchedTrace);
rpc ClassifyTrace(StitchedTrace) returns (ClassificationReceipt);

message UetrRequest {
  string uetr = 1;                  // 36-char alphanumeric, no hyphens
  repeated string layers = 2;       // POSTING | RAIL | NOSTRO | RECONCILE | FINALITY
}

message StitchedTrace {
  string uetr = 1;
  repeated LayerFragment fragments = 2;
  string stitch_hash = 3;
  repeated string gap_markers = 4;  // explicit per-layer absence markers
}

message ClassificationReceipt {
  string uetr = 1;
  string code = 2;                  // e.g. RAIL_BREAK | FINALITY_STUCK | CLEAN
  double confidence = 3;
  string reviewer_kid = 4;
  bytes lick_seal = 5;
  string anchor_block = 6;
}
```

### 5.2 Regulator-disclosure pack request (JSON)

```json
POST /v1/pdg/disclosure/pack
Authorization: Bearer <regulatory-gateway-token>

{
  "uetr": "5a1c9f2b4d7e08a3c6b5d2e8f1c3a7b9d4e6",
  "consumer": "sarb.npsd",
  "redaction_profile": "sarb.npsd.v2",
  "window_id": "kn-zar-za.2026-04-21.rtgs",
  "quorum_signatures": [
    {"signer_kid": "kid:pdg_gov_a", "sig": "bls:0x3c8a4e1b"},
    {"signer_kid": "kid:pdg_gov_b", "sig": "bls:0x9e7a2f6d"}
  ]
}
```

### 5.3 Diagnostics UETR lookup (CLI)

```bash
paymentdiagnostics search-uetr \
    --uetr 7d4e8c1b3a92e5f0d6c4a1b8e3f7d2c9a4b6 \
    --stitch-layers POSTING,RAIL,NOSTRO,RECONCILE,FINALITY \
    --include-classification \
    --report /var/evidence/pdg/trace-report.json
```

## 6. Security & Compliance

Security in PaymentDiagnostics is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered trace fragment in transit | Fragments carry per-source LICK seals and source-hash commitments; stitched trace hash fails to anchor if any fragment hash drifts. |
| Information Disclosure | Regulator pack leaks PII across jurisdictions | DisclosureComposer applies a jurisdiction-scoped redaction profile; lens-scoped read enforced at the edge. |
| Spoofing | Forged disclosure consumer | Disclosure packs delivered via RegulatoryGateway provisioned channel; un-provisioned destinations refused pre-flight. |
| Repudiation | Operator denies having issued a classification | Classification receipts are KoreID-signed by the classifying agent and LICK-sealed; anchored on KoreChain. |
| Elevation of Privilege | Mutation attempt via admin override | ReadOnlyGuard refuses at the boundary; admin override path structurally absent; attempts logged as sovereign-severity events. |
| Denial of Service | Trace-storm across corridors | Per-UETR and per-initiator rate-limits; durable-stream backpressure; classification backlog surfaced to operators. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seals on per-source trace fragments and stitched traces
- BLS threshold signatures on classification receipts and disclosure-pack hashes
- SHA-256 canonical hash on the stitched trace, anchored on KoreChain
- TLS 1.3 mutual authentication on every evidence-source read channel and disclosure egress
- HMAC-SHA256 over the redaction profile applied to each disclosure consumer

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 23 | Disclosure of rules, key procedures and market data |
| POPIA / GDPR Article 5 | Data minimisation in diagnostic surfaces |
| ISO 27001 Annex A.12 / A.16 | Operations security and incident management |
| SOC 2 Type II | Incident-response and diagnostic-pipeline controls |
| FATF R.16 | Wire-transfer transparency for cross-border diagnostics |
| NYDFS Part 500.09 | Risk assessment and audit trail |

### 6.4 Fail-Closed Posture

PaymentDiagnostics is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

PaymentDiagnostics is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Trace stitch p95 | ≤ 2 s | UETR lookup to stitched trace |
| Classification agreement | ≥ 99.7% | triage-agent vs sovereign rubric |
| Incident MTTR assist | ≥ 35% | reduction vs manual triage baseline |
| Read-only compliance | 100% | no posting issued by diagnostics |
| Disclosure-pack build p99 | ≤ 5 s | stitch to signed pack |

### 7.2 Runbook Triggers

- **Trace stitch timeout.** Per-UETR stitch exceeds SLO due to a slow source; TraceStitcher emits a partial trace with explicit gap markers; operator paged; no classification issued on partial.
- **Classification divergence.** AnomalyClassifier confidence below the sovereign floor; trace routed to Sentinel for quorum review; no auto-close.
- **Mutation attempt from an authorised persona.** ReadOnlyGuard refuses; sovereign-severity event opened; persona's policy binding reviewed for scope creep.
- **Evidence-source regression.** A source (RailSync / NostroManagement / etc) reports corrupt fragments; inspector flags the source; stitch blocked for affected UETRs until source is declared healthy.
- **Disclosure-channel outage.** RegulatoryGateway channel degraded; packs queued on durable storage; consumer notified; delivery resumes on channel restore.

### 7.3 Observability Surface

- KorePulse signals: `diag.trace.requested`, `diag.trace.stitched`, `diag.classified`, `diag.triage.opened`, `diag.disclosure.issued`, `diag.mutation.refused`.
- Metrics: `stitch_latency_ms`, `classification_confidence`, `triage_mttr_assist_pct`, `mutation_refusal_count`, `disclosure_build_ms`.
- Traces: resolve → posting → rail → nostro → reconcile → finality → stitch → classify → (triage?) → disclose.
- Dashboards: UETR Trace Health, Classification Accuracy, Triage Incident Queue, Read-Only Integrity.
- Per-UETR + classification code + initiator KoreID in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-trace stitched envelope | Multi-source trace with hash |
| Per-classification receipt | KoreID-signed classification |
| Per-incident binding envelope | Sentinel incident cross-ref |
| Per-disclosure pack hash | Consumer-scoped disclosure anchor |

## 8. Deployment Footprint

The production footprint of PaymentDiagnostics is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — paymentdiagnostics namespace |
| Namespace | paymentdiagnostics-prod |
| Runtime | .NET 10 (`PaymentDiagnostics.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/paymentdiagnostics:v1.0.0-g8472c545b803 |
| Replica topology | 4 resolver / 6 inspector / 4 stitcher / 4 classifier / 2 disclosure |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; elevated memory for stitcher and classifier |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

PaymentDiagnostics holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreLedger | Posting layer read |
| RailSync | Rail layer read |
| NostroManagement | Nostro layer read |
| PaymentReconciliation | Reconciliation layer read |
| PaymentFinality | Finality layer read |
| KoreID | Reviewer identity |
| LICK | Classification-receipt sealing |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| Sentinel | Triage incident binding |
| KoreAudit | Classification evidence retention |
| KoreChain | Classification + disclosure anchor |
| RegulatoryGateway | Regulator-disclosure channel |
| OmniView | Diagnostics dashboards |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of PaymentDiagnostics. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| UETR-Indexed Trace | A standing sovereign commitment of PaymentDiagnostics — every payment observable by its immutable 36-char uetr. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cross-Rail Reconstruction | A standing sovereign commitment of PaymentDiagnostics — posting + rail + nostro + sentinel layers stitched into one view. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Anomaly Classification | A standing sovereign commitment of PaymentDiagnostics — breaks typed against a sovereign taxonomy. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sentinel-Bound Triage | A standing sovereign commitment of PaymentDiagnostics — every high-severity anomaly opens a sentinel incident. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Non-Mutative Inspection | A standing sovereign commitment of PaymentDiagnostics — diagnostics is read-only; never issues a posting. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Retention | A standing sovereign commitment of PaymentDiagnostics — trace envelopes retained under the sovereign retention class. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Capture | A declared step in the canonical operational flow of PaymentDiagnostics. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Stitch | A declared step in the canonical operational flow of PaymentDiagnostics. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Classify | A declared step in the canonical operational flow of PaymentDiagnostics. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Triage | A declared step in the canonical operational flow of PaymentDiagnostics. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Disclose | A declared step in the canonical operational flow of PaymentDiagnostics. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within PaymentDiagnostics. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korereconcile | A versioned, signed, policy-bound interface with korereconcile. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by PaymentDiagnostics falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in PaymentDiagnostics is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

PaymentDiagnostics is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

PaymentDiagnostics operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by PaymentDiagnostics produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'paymentdiagnostics' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by PaymentDiagnostics in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered trace fragment in transit

**Adversary intent.** An actor attempts the following against PaymentDiagnostics: altered trace fragment in transit. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Fragments carry per-source LICK seals and source-hash commitments; stitched trace hash fails to anchor if any fragment hash drifts.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paymentdiagnostics.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Information Disclosure: Regulator pack leaks PII across jurisdictions

**Adversary intent.** An actor attempts the following against PaymentDiagnostics: regulator pack leaks pii across jurisdictions. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** DisclosureComposer applies a jurisdiction-scoped redaction profile; lens-scoped read enforced at the edge.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paymentdiagnostics.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Spoofing: Forged disclosure consumer

**Adversary intent.** An actor attempts the following against PaymentDiagnostics: forged disclosure consumer. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Disclosure packs delivered via RegulatoryGateway provisioned channel; un-provisioned destinations refused pre-flight.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paymentdiagnostics.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing PaymentDiagnostics from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in PaymentDiagnostics. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to PaymentDiagnostics over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Capture.**

PaymentDiagnostics performs the `capture` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Stitch.**

PaymentDiagnostics performs the `stitch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Classify.**

PaymentDiagnostics performs the `classify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Triage.**

PaymentDiagnostics performs the `triage` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Disclose.**

PaymentDiagnostics performs the `disclose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for PaymentDiagnostics are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-PDG-01 | Unauthorised mutation via the diagnostics surface | Catastrophic | ReadOnlyGuard at module boundary + structural absence of posting authority; residual Low. |
| RR-PDG-02 | Classification drift across model refresh | High | Per-refresh A/B shadow + agreement floor + quorum-approved rollout; residual Low. |
| RR-PDG-03 | Evidence-source regression undetected | High | Per-source health probe + stitch block on degraded source; residual Low. |
| RR-PDG-04 | Redaction profile mis-applied for a consumer | High | Consumer-scoped profile + post-build redaction hash check + quorum-signed profile rotation; residual Low. |
| RR-PDG-05 | Trace-storm degrading platform | Medium | Per-UETR and per-initiator rate limits + durable backpressure; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Trace stitch p95 | ≤ 2 s | UETR lookup to full trace |
| Classification agreement | ≥ 99.7% | triage-agent vs sovereign rubric |
| Incident MTTR assist | ≥ 35% | reduction vs manual triage |
| Read-only compliance | 100% | no posting issued by diagnostics |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 23 — Disclosure of rules, key procedures and market data
- POPIA / GDPR Article 5 — Minimisation and purpose limitation
- ISO 27001 Annex A.12 / A.16 — Operations security and incident management
- SOC 2 Type II — Incident-response controls
- FATF Recommendation 16 — Wire-transfer transparency
- NYDFS 23 NYCRR Part 500.09 — Risk assessment and audit trail
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `PaymentDiagnostics.Module/Controllers/DiagnosticsController.cs`
- KoreNet internal: `RailSync.Module` / `KoreReconcile.Module` — diagnostic evidence sources

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-112.*
