# KorePay — Sovereign institutional payment execution module with FabricData-backed posting and UETR-indexed lifecycle

**Publication.** KN-WP-066 · Core Platform · Payments
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KorePay is the sovereign institutional payment execution module of the Kore Nation. It is the module through which payment instructions that have been admitted into the platform — by KoreNet.API, by KoreOrchestrator, by a corridor-native collector — are validated, posted against the FabricData-backed ledger, dispatched to the corridor-declared rail, and reconciled back to finality. Payment execution in the Kore Nation is not a best-effort act; every hand-off is audit-logged before it fires, and the complete lifecycle of every payment is observable by its UETR through the KorePayUetrSearchService.

The pillar of KorePay is FabricData-backed posting. A payment leg is not considered posted until the Fabric.Data gRPC persistence layer has accepted the dual-entry against the sovereign chart-of-accounts, produced its canonical hash, and returned the UETR-indexed reference. The posting step is idempotent — resubmission of a leg under an existing UETR short-circuits to the prior attestation. Dispatch to the rail follows posting, never precedes it, so a rail that accepts a leg for which the ledger has not yet accepted the posting is not a possible state.

The compliance envelope is enforced at admission and re-validated at dispatch. The counterparty identity is bound to a KoreID persona; the corridor posture is live per CorridorManagement; the sanctions screen is live per Sentinel; the source-of-funds envelope is verified for corridors that demand it. Any leg that fails any gate is held, the hold reason is recorded in the audit trail, and the governance-review queue is engaged; a held leg is never silently cleared.

Under sovereign doctrine KorePay fails closed on any unresolved ambiguity. A pending leg whose rail-side confirmation is overdue is held, not timed out. A reconciliation break against KoreReconcile is held, not auto-resolved. A duplicate-UETR race is resolved by the idempotency register, not by ordering luck. The payment a customer entrusted to the Kore Nation is either executed in full, held under governance, or formally refused — there is no other outcome.

This white paper defines, in sovereign institutional terms, the constitutional role of KorePay inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KorePay operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KorePay carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| FabricData-Backed Posting | Every payment posts through the gRPC Fabric.Data persistence layer |
| UETR Lifecycle | State of every payment is keyed and observable by UETR, end to end |
| Sovereign Compliance Envelope | Every leg passes the Sentinel screen and the corridor posture |
| Idempotent Execution | Duplicate submissions short-circuit to the prior attestation — no double-post |
| Audit-First | Every hand-off produces an audit-trail entry before the transition fires |
| Fail-Closed Recovery | Pending payments are held and governance-reviewed — never silently reversed |
| Corridor-Native Dispatch | Each payment leg dispatched to the corridor-declared rail |

## 3. Scope & Positioning

**KorePay is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | FabricData-Backed Posting, UETR Lifecycle, Sovereign Compliance Envelope, Idempotent Execution, Audit-First, Fail-Closed Recovery, Corridor-Native Dispatch |
| Primary flow | Accept → Validate → Post → Dispatch → Reconcile |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, Sentinel, CorridorManagement, KoreOracle |
| Downstream consumers (authoritative sinks) | KoreLedger, RailSync, KoreAudit, KoreChain, KoreReconcile, OmniView |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8, FATF Recommendation 16, SARB Directive NPS 1 / 2 |

**KorePay is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

<div class="page-break"></div>

## 4. Architectural Foundations

KorePay is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KorePayService

**Role.** Authoritative payment orchestrator.

Admits `SubmitPayment` instructions, drives validation, posting and dispatch, and coordinates reconciliation. Lives in `KorePay.Module/Services/KorePayService.cs` with gRPC surface in `KorePay.Module/Services/KorePayGrpcService.cs`.

### 4.2 IdempotencyRegister

**Role.** Duplicate-UETR short-circuit.

Maintains the per-corridor idempotency register; duplicate submissions under an existing UETR short-circuit to the prior attestation; idempotency keys scoped to originator + UETR.

### 4.3 ComplianceEnvelope

**Role.** Sentinel-gated admission surface.

Evaluates counterparty identity, corridor posture, sanctions and travel-rule requirements on admission; fails closed on any unresolved ambiguity.

### 4.4 FabricDataPoster

**Role.** Fabric.Data posting composer.

Composes the dual-entry against the sovereign chart-of-accounts and submits it to the Fabric.Data gRPC persistence layer; posting hash and canonical record returned on success.

### 4.5 RailDispatcher

**Role.** Corridor-native dispatcher.

Hands posted legs to the corridor-declared rail via RailSync; records the dispatch receipt under the UETR index and tracks rail-side finality signals.

### 4.6 ReconciliationCoordinator

**Role.** KoreReconcile bridge.

Coordinates per-leg reconciliation with KoreReconcile; opens, tracks and closes breaks; enforces no-silent-clear discipline.

### 4.7 HoldController

**Role.** Hold-and-governance orchestrator.

Manages held payments — hold reason, next review, governance queue, release/refuse decision workflow — with anchored evidence for every state change.

### 4.8 AuditTrailWriter

**Role.** Pre-emission audit writer.

Every transition is written to `Common.Fabric.Audit.IAuditTrail` before the transition fires, so the audit trail is never lagging behind reality.

### 4.9 KorePayUetrSearchService

**Role.** UETR-indexed payment search.

Authoritative lookup implemented in `KorePay.Module/Services/KorePayUetrSearchService.cs`; reconstructs accept → post → dispatch → reconcile state for every UETR.

### 4.10 PaymentEvidenceArchiver

**Role.** Payment-evidence retention.

Retains instructions, posting receipts, dispatch receipts, reconciliation receipts and refusal envelopes under the payment retention class.

### 4.99 Operational Flow

The canonical operational flow of KorePay is:

**Accept → Validate → Post → Dispatch → Reconcile**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

<div class="page-break"></div>

## 5. Public Interfaces & Data Contracts

KorePay exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Submit a payment (gRPC)

```proto
rpc SubmitPayment(PaymentInstruction) returns (PaymentReceipt);

message PaymentInstruction {
  string uetr = 1;
  string corridor = 2;                    // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-sgd-sg
  string originator_kid = 3;
  string beneficiary_kid = 4;
  Money amount = 5;
  string rail_preference = 6;             // optional — must be corridor-admissible
  string idempotency_key = 7;
  string compliance_bundle_ref = 8;
}

message PaymentReceipt {
  string uetr = 1;
  PaymentState state = 2;                 // ACCEPTED | VALIDATED | POSTED | DISPATCHED | RECONCILED | HELD
  string posting_hash = 3;
  string rail_receipt_ref = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp final_at = 6;
}
```

### 5.2 Payment hold disclosure (JSON)

```json
POST /v1/korepay/hold/disclose
Authorization: Bearer <koreid-governance-token>

{
  "uetr": "9e3f1c8b4a0d7e2c5b9a4f6d1e7c3b8a5f0d",
  "hold_reason": "sentinel.sanctions.match.unresolved",
  "held_since": "2026-04-19T11:32:07Z",
  "next_review_at": "2026-04-20T11:32:07Z",
  "governance_queue": "kn-zar-za-compliance"
}
```

### 5.3 UETR-indexed payment replay (CLI)

```bash
korepay search-uetr \
    --uetr 9e3f1c8b4a0d7e2c5b9a4f6d1e7c3b8a5f0d \
    --include-posting \
    --include-rail \
    --include-reconcile \
    --report /var/evidence/korepay/payment-replay.json
```

<div class="page-break"></div>

## 6. Security & Compliance

Security in KorePay is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Counterparty-identity fabrication on submission | KoreID binding on every payment; Sentinel screening of counterparty on admission. |
| Tampering | Altered payment leg after posting, before dispatch | Posting hash sealed in FabricData; alteration detected on dispatch-side verification and fails closed. |
| Repudiation | Counterparty denies a reconciled payment | Lifecycle anchored on KoreChain; KorePayUetrSearchService serves the authoritative record. |
| Information Disclosure | Leak of counterparty identifiers through telemetry | Metadata-minimised envelopes; pulse redacts counterparty; persona-data sealed. |
| Denial of Service | Submission flood on a high-value corridor | Per-corridor envelope + rate-limit queue + HPA on accept pool + Sentinel escalation. |
| Elevation of Privilege | Posting bypass attempt | FabricData-gated posting + service-key attestation; bypass fails closed and raises `pay.posting.bypass`. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seal on every payment envelope
- SHA-256 canonical hash of payment + corridor context anchored on KoreChain
- KoreID-bound signer signature on originator and beneficiary records
- TLS 1.3 with mutual authentication between KorePay, Fabric.Data and RailSync

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 | Settlement finality on posted legs |
| FATF Recommendation 16 | Wire-transfer transparency |
| SARB Directive NPS 1 / 2 | Domestic and cross-border payment integrity |
| ISO 20022 pacs.008 / pacs.009 | Payment-message shapes honoured on dispatch |
| SOC 2 Type II | Operational controls over payment execution |

### 6.4 Fail-Closed Posture

KorePay is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

<div class="page-break"></div>

## 7. Operations & Observability

KorePay is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Payment p95 (domestic) | ≤ 5 s | submit → rail-confirmed |
| Idempotency uniqueness | 100% | duplicate submissions short-circuited |
| Audit-trail coverage | 100% | every transition recorded pre-emission |
| Silent-clear rate | 0 | no clear without governance review |
| UETR search p99 | ≤ 20 ms | UETR → full payment record |

### 7.2 Runbook Triggers

- **Rail-side rejection.** Rail rejects a dispatched leg; payment held; reconciliation opens a break; counterparty notified with anchored refusal envelope.
- **FabricData unavailability.** Fabric.Data gRPC persistence unreachable; accept stops gracefully; pending submissions held in-memory queue bounded by corridor envelope; recovery via replay.
- **Sentinel concurrence block.** Sentinel blocks a leg mid-flow; governance review opens; leg either resumed with signed clearance envelope or cancelled with signed refusal envelope.
- **Reconciliation break.** KoreReconcile reports a break against a posted leg; payment held; investigation engaged; silent clearance prohibited.

### 7.3 Observability Surface

- KorePulse signals: `pay.accepted`, `pay.validated`, `pay.posted`, `pay.dispatched`, `pay.reconciled`, `pay.held`, `pay.refused`.
- Metrics: `payment_latency_ms`, `idempotency_hit_rate`, `audit_trail_coverage_pct`, `silent_clear_count`, `search_latency_ms`.
- Traces: accept → validate → post (Fabric.Data) → dispatch (RailSync) → reconcile.
- Dashboards: Corridor Throughput, Payment Funnel, Posting Integrity, Reconciliation Break Rate.
- Per-leg UETR in structured logs across all stages.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Accepted-payment envelope | Hash-anchored accept record |
| FabricData posting receipt | gRPC receipt with canonical posting hash |
| Dispatch receipt | Rail-side receipt indexed by UETR |
| Reconciliation receipt | KoreReconcile break-or-match outcome |
| Refusal envelope | Signed refusal with Sentinel / rail / reconciliation reason |

<div class="page-break"></div>

## 8. Deployment Footprint

The production footprint of KorePay is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — payment surface |
| Namespace | korepay-prod |
| Runtime | .NET 10 (`KorePay.Module.csproj`) + gRPC + Fabric.Data persistence + FabricData HTTP client |
| Container image | kmsacr.azurecr.io/korepay:v1.0.0-g339699260aba |
| Replica topology | 8 accept / 6 validate / 8 post / 6 dispatch / 4 reconcile / 2 uetr-search |
| Resource footprint (per replica) | 4 vCPU / 8Gi per post replica; NVMe-backed PV for FabricData journal cache |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

<div class="page-break"></div>

## 9. Integration Points

KorePay holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Originator + beneficiary bind |
| KoreVault | Signer / corridor-key custody |
| Sentinel | Compliance envelope and held-leg escalation |
| CorridorManagement | Corridor posture + rail admissibility |
| KoreOracle | Reference-rate envelope for FX-gated legs |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | FabricData-backed posting |
| RailSync | Rail-side dispatch and confirmation |
| KoreAudit | Audit-trail retention and export |
| KoreChain | Payment-lifecycle anchoring |
| KoreReconcile | Break management |
| OmniView | Live payment lifecycle |

<div class="page-break"></div>

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KorePay. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| FabricData-Backed Posting | A standing sovereign commitment of KorePay — every payment posts through the grpc fabric.data persistence layer. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Lifecycle | A standing sovereign commitment of KorePay — state of every payment is keyed and observable by uetr, end to end. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Compliance Envelope | A standing sovereign commitment of KorePay — every leg passes the sentinel screen and the corridor posture. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Idempotent Execution | A standing sovereign commitment of KorePay — duplicate submissions short-circuit to the prior attestation — no double-post. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Audit-First | A standing sovereign commitment of KorePay — every hand-off produces an audit-trail entry before the transition fires. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Recovery | A standing sovereign commitment of KorePay — pending payments are held and governance-reviewed — never silently reversed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Corridor-Native Dispatch | A standing sovereign commitment of KorePay — each payment leg dispatched to the corridor-declared rail. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Accept | A declared step in the canonical operational flow of KorePay. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Validate | A declared step in the canonical operational flow of KorePay. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Post | A declared step in the canonical operational flow of KorePay. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of KorePay. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Reconcile | A declared step in the canonical operational flow of KorePay. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KorePay. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

<div class="page-break"></div>

## 9b. Data & Persistence

Data held by KorePay falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KorePay is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

<div class="page-break"></div>

## 9c. Governance & Change Control

KorePay is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KorePay operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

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

Every externally-observable transition performed by KorePay produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korepay' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KorePay in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Counterparty-identity fabrication on submission

**Adversary intent.** An actor attempts the following against KorePay: counterparty-identity fabrication on submission. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** KoreID binding on every payment; Sentinel screening of counterparty on admission.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepay.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered payment leg after posting, before dispatch

**Adversary intent.** An actor attempts the following against KorePay: altered payment leg after posting, before dispatch. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Posting hash sealed in FabricData; alteration detected on dispatch-side verification and fails closed.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepay.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a reconciled payment

**Adversary intent.** An actor attempts the following against KorePay: counterparty denies a reconciled payment. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Lifecycle anchored on KoreChain; KorePayUetrSearchService serves the authoritative record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepay.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

<div class="page-break"></div>

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KorePay from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KorePay. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KorePay over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Accept.**

KorePay performs the `accept` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Validate.**

KorePay performs the `validate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Post.**

KorePay performs the `post` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Dispatch.**

KorePay performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Reconcile.**

KorePay performs the `reconcile` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

<div class="page-break"></div>

## 10. Risk Register

Inherent and residual risk ratings for KorePay are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KY-01 | Posting bypass attempt | High | FabricData-gated posting + service-key attestation + Sentinel escalation; residual Low. |
| RR-KY-02 | Silent-clear attempt on held leg | Catastrophic | Governance-review gate + KorePulse surveillance + anchored hold record; residual Low. |
| RR-KY-03 | Duplicate-UETR race | High | Idempotency register + short-circuit to prior attestation; residual Low. |
| RR-KY-04 | Rail-side rejection propagation | Medium | Refusal envelope + reconciliation hold + counterparty notification; residual Low. |
| RR-KY-05 | Reconciliation-break mis-resolution | Medium | KoreReconcile break workflow + governance review + anchored resolution; residual Low. |

<div class="page-break"></div>

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Payment p95 end-to-end (domestic) | ≤ 5 s | submit → rail-confirmed |
| Idempotency-key uniqueness | 100% | duplicate submissions detected and short-circuited |
| Audit-trail coverage | 100% | every transition recorded pre-emission |
| Pending-payment silent-clear rate | 0 | no clear without governance review |
| UETR search p99 | ≤ 20 ms | UETR → full payment record |

<div class="page-break"></div>

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- FATF Recommendation 16 — Wire-transfer transparency
- SARB Directive NPS 1 / 2 — Payment integrity
- ISO 20022 pacs.008 / pacs.009 — Payment message shapes
- ISO 27001 Annex A.12 / A.14 — Operations and secure development
- SOC 2 Type II — Operational controls
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KorePay.Module/Services/KorePayService.cs`
- KoreNet internal: `KorePay.Module/Services/KorePayGrpcService.cs`
- KoreNet internal: `KorePay.Module/Services/KorePayUetrSearchService.cs`
- KoreNet internal: `Fabric.Data` — gRPC persistence layer

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-066.*
