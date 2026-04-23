# PaymentFinality — Sovereign payment-finality doctrine with booking classification, posting discipline and parallel sentinel review

**Publication.** KN-WP-049 · Core Platform · Finality
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

PaymentFinality is the sovereign finality doctrine of the Kore
Nation. It is the module that decides when a payment stops being
a payment-in-flight and starts being a crystallised obligation
on the sovereign ledger. Every finality state transition on the
platform — accept, classify, post, reconcile, crystallise —
passes through PaymentFinality's discipline; no other module
may declare a payment final on its own terms.

Finality is a booking-classified, dual-reviewed, reconciled
operation. Every payment admitted to the module is first
classified against the sovereign booking taxonomy
(`BookingClassificationService`), then processed in parallel
through the finality pipeline (`ParallelFinalityProcessorService`)
which couples posting, posting-sentinel review, settlement,
settlement-sentinel review and layer-by-layer reconciliation
(`ReconciliationEngineService`). The two sentinels —
`PostingSentinelService` and `SettlementSentinelService` — are
mandatory dual-reviewers: a posting without posting-sentinel
concurrence does not advance, and a settlement without settlement-
sentinel concurrence does not crystallise. UETR search
(`PaymentFinalityUetrSearchService`) is the authoritative cross-
module surface for any party asking where a specific payment
sits in the finality lifecycle.

PaymentFinality is paired with KoreLedger (posting),
KoreReconcile (finality reconciliation), RailSync (UV plane
handover), Sentinel (incident escalation beyond sentinel-review),
KoreOrchestrator (workflow choreography), KoreAudit (finality
evidence retention), SovereignEscrow (contingent-release coupling)
and SettlementClearing (window-close crystallisation). It
operates under the Kore Society Sovereign DAO Cooperative's
finality mandate, with the Sovereign Operator accountable for
classification integrity, sentinel concurrence and
crystallisation discipline.

This white paper defines, in sovereign institutional terms, the constitutional role of PaymentFinality inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *PaymentFinality operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

PaymentFinality carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Booking Classification | Every posting typed against sovereign classes |
| Parallel Finality Processing | Concurrent booking + attestation |
| Posting Sentinel | Dual-review on posting before crystallisation |
| Settlement Sentinel | Dual-review on settlement before finality |
| Reconciliation Engine | Layer-by-layer finality reconciliation |
| UETR Search | Any finality state lookup by UETR |

## 3. Scope & Positioning

**PaymentFinality is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Booking Classification, Parallel Finality Processing, Posting Sentinel, Settlement Sentinel, Reconciliation Engine, UETR Search |
| Primary flow | Accept → Classify → Post → Reconcile → Crystallise |
| Upstream dependencies (authoritative sources) | KoreLedger, KoreReconcile, RailSync, KoreID, LICK |
| Downstream consumers (authoritative sinks) | KoreAudit, KoreChain, SovereignEscrow, SettlementClearing, OmniView, RegulatoryGateway |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8, SWIFT CSP + GPI, BCBS 239 |

**PaymentFinality is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

PaymentFinality is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 PaymentFinalityService

**Role.** Authoritative finality orchestrator.

Admits payments to the finality pipeline, drives the pipeline state machine and publishes the crystallised-payment record. Lives in `PaymentFinality.Module/Services/PaymentFinalityService.cs`.

### 4.2 BookingClassificationService

**Role.** Sovereign booking taxonomy classifier.

Classifies each admitted payment against the sovereign booking taxonomy (`BookingClassificationService.cs`); a payment whose booking class is ambiguous is held, never posted on a guess.

### 4.3 ParallelFinalityProcessorService

**Role.** Concurrent finality stage driver.

Drives posting, posting-sentinel review, settlement, settlement-sentinel review and reconciliation concurrently per payment (`ParallelFinalityProcessorService.cs`); crystallisation only on every stage returning clean.

### 4.4 PostingSentinelService

**Role.** Posting dual-review surface.

Independent review of every posting before crystallisation (`PostingSentinelService.cs`); a posting without posting-sentinel concurrence cannot advance to settlement.

### 4.5 SettlementSentinelService

**Role.** Settlement dual-review surface.

Independent review of every settlement before finality (`SettlementSentinelService.cs`); a settlement without settlement-sentinel concurrence cannot crystallise.

### 4.6 ReconciliationEngineService

**Role.** Layer-by-layer finality reconciliation.

Runs a layered reconciliation on every payment — core, Kore, chain, mirror, UV — (`ReconciliationEngineService.cs`); any non-zero drift opens a break before crystallisation.

### 4.7 PaymentFinalityUetrSearchService

**Role.** UETR-indexed finality lookup.

Cross-module authoritative lookup for finality state by UETR (`PaymentFinalityUetrSearchService.cs`); primary handle for OmniView, regulator review and operator audit.

### 4.8 CrystallisationAnchor

**Role.** KoreChain crystallisation anchor.

Anchors the crystallised-payment record on KoreChain within the anchor window; once anchored, the payment is not subject to reversal under any normal control path.

### 4.9 FinalityHistorian

**Role.** Crystallised-payment archive.

Retains the crystallised record, its booking class, its sentinel concurrences and its reconciliation evidence under the finality retention class, available to RegulatoryGateway and to KoreAudit.

### 4.99 Operational Flow

The canonical operational flow of PaymentFinality is:

**Accept → Classify → Post → Reconcile → Crystallise**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

PaymentFinality exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Admit a payment to the finality pipeline (gRPC)

```proto
rpc AdmitPayment(PaymentRequest) returns (AdmissionReceipt);
rpc GetCrystallisedRecord(UetrRequest) returns (CrystallisedRecord);

message PaymentRequest {
  string uetr = 1;
  string originator_kid = 2;
  string beneficiary_kid = 3;
  Money amount = 4;
  string booking_hint = 5;         // optional — classifier makes the final call
  repeated string scope = 6;       // corridor / rail / cycle hints
}

message CrystallisedRecord {
  string uetr = 1;
  string booking_class = 2;
  string posting_sentinel_attest = 3;
  string settlement_sentinel_attest = 4;
  string reconciliation_hash = 5;
  string anchor_block = 6;
  google.protobuf.Timestamp crystallised_at = 7;
}
```

### 5.2 Posting-sentinel concurrence (JSON)

```json
POST /v1/finality/sentinel/posting
Authorization: Bearer <posting-sentinel-token>

{
  "uetr": "2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a",
  "posting_hash": "0x9a4e7c1b2d8f3a5c6e0b9d4a7f1c3e5b8d0a2f4e6c1b9d3f5a7e0c2b4d6f8a1e",
  "reviewer_kid": "kid:posting_sentinel_a",
  "decision": "CONCUR",
  "evidence_ref": "ledger://korenet/posting/2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a",
  "signature": "bls:0x4b1c..."
}
```

### 5.3 Crystallised-record lookup (CLI)

```bash
paymentfinality search-uetr \
    --uetr 2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a \
    --include-sentinel \
    --include-reconciliation \
    --report /var/evidence/finality/record.json
```

## 6. Security & Compliance

Security in PaymentFinality is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered booking class after classification | Booking classes are immutable once classified; reclassification requires a quorum-signed re-admission envelope and opens a new finality record. |
| Repudiation | Counterparty denies a crystallised payment | Crystallised record carries booking class, both sentinel concurrences, reconciliation evidence and the KoreChain anchor; repudiation is mechanically impossible under the anchored record. |
| Spoofing | Sentinel-concurrence forgery | PostingSentinelService and SettlementSentinelService run under quorum-signed sentinel keys; unbound concurrences fail the review check. |
| Information Disclosure | Leak of intermediate finality state | Intermediate state is lens-scoped to payment parties and sovereign oversight; public consumers see only the crystallised record. |
| Elevation of Privilege | Attempt to crystallise without dual-review | ParallelFinalityProcessorService hard-fails if either sentinel concurrence is absent or negative; no crystallisation without both. |
| Denial of Service | Finality-pipeline saturation | Pipeline is bulkheaded per booking class; saturation in one class does not block others. Saturated class escalates through Sentinel. |

### 6.2 Cryptographic Primitives

- BLS threshold signatures on sentinel-review envelopes
- SHA-256 canonical hash on every crystallised payment anchored on KoreChain
- HMAC-SHA256 LICK seals on booking-classification decisions
- TLS 1.3 mutual authentication on every sentinel service endpoint

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 | Settlement finality |
| SWIFT CSP + GPI | End-to-end payment transparency and security |
| BCBS 239 | Risk-data aggregation and reporting |
| SOC 2 Type II | Finality-pipeline integrity |
| ISO 27001 A.12 / A.14 | Operations and secure development |

### 6.4 Fail-Closed Posture

PaymentFinality is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

PaymentFinality is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Crystallisation latency p99 | ≤ 800 ms | accept to crystallise |
| Sentinel concurrence | 100% | dual-review on every posting |
| Finality reversal | 0 | crystallised payments never reversed |
| Reconciliation break closure | ≤ 30 min p95 | break open to resolve |
| Classification accuracy | ≥ 99.99% | automatic vs sovereign-verified |

### 7.2 Runbook Triggers

- **Classification hold.** BookingClassificationService returns ambiguous; payment held; governance review opens; downstream stages do not start until class is confirmed.
- **Sentinel concurrence missing.** PostingSentinel or SettlementSentinel returns negative or absent; finality pipeline fails-closed; remediation — rollback, re-post or cancellation — follows the pipeline's recovery plan.
- **Reconciliation break.** Layer reconciliation reports non-zero drift; crystallisation held; KoreReconcile break workflow opens; finality resumes on break closure.
- **UETR-search miss.** PaymentFinalityUetrSearchService cannot resolve a queried UETR; indexing lag investigated; crystallised-record replay engaged if persistent.

### 7.3 Observability Surface

- KorePulse signals: `pf.admitted`, `pf.classified`, `pf.posted`, `pf.posting.sentinel`, `pf.settled`, `pf.settlement.sentinel`, `pf.reconciled`, `pf.crystallised`.
- Metrics: `crystallisation_latency_ms`, `sentinel_concurrence_rate`, `reconciliation_break_count`, `classification_accuracy_pct`, `uetr_search_p95_ms`.
- Traces: accept → classify → post + post-sentinel → settle + settlement-sentinel → reconcile → crystallise → anchor.
- Dashboards: Finality Funnel, Sentinel Concurrence, Reconciliation Break Backlog, Crystallisation SLA.
- Per-payment UETR + booking class + sentinel attestations in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-payment classification record | Booking-taxonomy decision |
| Per-payment dual-sentinel record | Posting + settlement concurrence |
| Per-payment reconciliation record | Layer-by-layer closure |
| Per-payment crystallisation anchor | KoreChain finality anchor |

## 8. Deployment Footprint

The production footprint of PaymentFinality is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — paymentfinality namespace |
| Namespace | paymentfinality-prod |
| Runtime | .NET 10 (`PaymentFinality.Module.csproj`) + parallel finality pipeline |
| Container image | kmsacr.azurecr.io/paymentfinality:v1.0.0-g1e066f07be29 |
| Replica topology | 8 admit / 8 classify / 12 parallel-processor / 6 posting-sentinel / 6 settlement-sentinel / 6 reconcile / 2 uetr-search |
| Resource footprint (per replica) | 4 vCPU / 8Gi per processor replica; NVMe-backed PV for finality index |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

PaymentFinality holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreLedger | Posting substrate |
| KoreReconcile | Layer-by-layer reconciliation |
| RailSync | UV plane input |
| KoreID | Sentinel-reviewer identity |
| LICK | Sentinel envelope sealing |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreAudit | Crystallisation evidence retention |
| KoreChain | Crystallised-record anchor |
| SovereignEscrow | Contingent-release crystallisation |
| SettlementClearing | Cycle-close crystallisation |
| OmniView | Finality badges |
| RegulatoryGateway | Finality-disclosure lens |
| Sentinel | Breach-of-concurrence incident |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of PaymentFinality. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Booking Classification | A standing sovereign commitment of PaymentFinality — every posting typed against sovereign classes. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Parallel Finality Processing | A standing sovereign commitment of PaymentFinality — concurrent booking + attestation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Posting Sentinel | A standing sovereign commitment of PaymentFinality — dual-review on posting before crystallisation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Settlement Sentinel | A standing sovereign commitment of PaymentFinality — dual-review on settlement before finality. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Reconciliation Engine | A standing sovereign commitment of PaymentFinality — layer-by-layer finality reconciliation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Search | A standing sovereign commitment of PaymentFinality — any finality state lookup by uetr. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Accept | A declared step in the canonical operational flow of PaymentFinality. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Classify | A declared step in the canonical operational flow of PaymentFinality. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Post | A declared step in the canonical operational flow of PaymentFinality. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Reconcile | A declared step in the canonical operational flow of PaymentFinality. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Crystallise | A declared step in the canonical operational flow of PaymentFinality. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within PaymentFinality. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korereconcile | A versioned, signed, policy-bound interface with korereconcile. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by PaymentFinality falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in PaymentFinality is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

PaymentFinality is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

PaymentFinality operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by PaymentFinality produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'paymentfinality' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by PaymentFinality in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered booking class after classification

**Adversary intent.** An actor attempts the following against PaymentFinality: altered booking class after classification. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Booking classes are immutable once classified; reclassification requires a quorum-signed re-admission envelope and opens a new finality record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paymentfinality.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Counterparty denies a crystallised payment

**Adversary intent.** An actor attempts the following against PaymentFinality: counterparty denies a crystallised payment. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Crystallised record carries booking class, both sentinel concurrences, reconciliation evidence and the KoreChain anchor; repudiation is mechanically impossible under the anchored record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paymentfinality.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Spoofing: Sentinel-concurrence forgery

**Adversary intent.** An actor attempts the following against PaymentFinality: sentinel-concurrence forgery. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** PostingSentinelService and SettlementSentinelService run under quorum-signed sentinel keys; unbound concurrences fail the review check.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.paymentfinality.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing PaymentFinality from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in PaymentFinality. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to PaymentFinality over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Accept.**

PaymentFinality performs the `accept` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Classify.**

PaymentFinality performs the `classify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Post.**

PaymentFinality performs the `post` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Reconcile.**

PaymentFinality performs the `reconcile` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Crystallise.**

PaymentFinality performs the `crystallise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for PaymentFinality are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-PF-01 | Finality without sentinel concurrence | Catastrophic | Parallel finality processor hard-fails on missing concurrence; residual Low. |
| RR-PF-02 | Ambiguous booking classification | High | Classifier confidence floor + governance review on ambiguous; residual Low. |
| RR-PF-03 | Reconciliation break blocking crystallisation | Medium | KoreReconcile break workflow + break-MTTR SLO + incident escalation; residual Low. |
| RR-PF-04 | Sentinel-key compromise | High | Sentinel key rotation + quorum-signed key-material envelope + Sentinel posture; residual Low. |
| RR-PF-05 | UETR index lag beyond SLO | Medium | Index replay + search-fleet scaling + monitoring; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Crystallisation latency p99 | ≤ 800 ms | accept-to-crystallise |
| Sentinel concurrence | 100% | dual-review on every posting |
| Finality reversal | 0 | crystallised payments never reversed |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- SWIFT CSP + GPI — End-to-end payment transparency and security
- BCBS 239 — Risk-data aggregation and reporting
- SOC 2 Type II — Finality-pipeline integrity
- ISO 27001 Annex A.12 / A.14 — Operations and secure development
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `PaymentFinality.Module/Services/*` (PaymentFinalityService, BookingClassificationService, ParallelFinalityProcessorService, PostingSentinelService, SettlementSentinelService, ReconciliationEngineService, PaymentFinalityUetrSearchService)
- KoreNet internal: `KoreLedger.Module` / `KoreReconcile.Module` — posting + reconciliation substrates

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-049.*
