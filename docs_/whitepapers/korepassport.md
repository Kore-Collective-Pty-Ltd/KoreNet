# KorePassport — Sovereign cross-jurisdiction identity passport with KoreID-bound persona attestations and validation-pipeline gating

**Publication.** KN-WP-065 · Core Platform · Identity Passport
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KorePassport is the sovereign cross-jurisdiction identity-passport organ of the Kore Nation. It carries the constitutional responsibility for issuing and maintaining the persona-attestation packets that allow institutional and sovereign personas to operate across jurisdictions under a single, KoreID-bound identity. A KorePassport passport is not a credential — it is an attested, revocable envelope of persona claims bound to the persona's KoreID signing certificate and composed against the GlobalContextService.

Issuance is driven by the ValidationPipelineService in Common.Fabric. Every application passes through a pipeline of pluggable validators — document authenticity, sanctions screening, counterparty cross-check, jurisdiction conformance, prior-passport disambiguation — and a pass-through produces a LICK-sealed passport whose jurisdiction-envelope table enumerates the jurisdictions under which the persona may act. A failing validator produces a hard rejection with a signed evidence packet that is retained in KoreVault for the governance-review window.

Revocation is immediate and propagating. When KoreID revokes the underlying persona certificate, or when a downstream jurisdiction signals a revocation event, KorePassport emits a revocation envelope within the finality window and all passport-verifying surfaces across the Kore Nation refuse further use of the passport. Verification surfaces receive an entitlement statement, not the underlying persona data — KorePassport is designed on the principle of minimum disclosure.

Under sovereign doctrine the passport is replayable and auditable but never speculative. A passport whose chain of anchored evidence is incomplete cannot be verified; a passport whose jurisdiction envelope is expired or whose policy binding is stale cannot operate; a passport whose underlying KoreID persona is revoked cannot authenticate. In each case the verifying surface receives a sovereign refusal and an anchored evidence reference, not an error.

This white paper defines, in sovereign institutional terms, the constitutional role of KorePassport inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KorePassport operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KorePassport carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| KoreID Binding | Every passport rooted in a persistent, revocable KoreID persona |
| Jurisdiction Envelope | Per-jurisdiction attestation set composed from accredited issuers |
| Validation-Pipeline Gating | Every issuance driven by the ValidationPipelineService in Common.Fabric |
| Global Context Awareness | Passport decisions composed against the GlobalContextService |
| Revocation Immediacy | Any revocation propagated to all consumers within the finality window |
| Audit Replay | Full passport lifecycle replayable from anchored evidence |
| No Surveillance Leakage | Verification yields entitlement, not personal data — minimum disclosure by design |

## 3. Scope & Positioning

**KorePassport is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | KoreID Binding, Jurisdiction Envelope, Validation-Pipeline Gating, Global Context Awareness, Revocation Immediacy, Audit Replay, No Surveillance Leakage |
| Primary flow | Apply → Validate → Attest → Issue → Maintain |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, Sentinel, RegulatoryGateway, KoreOracle |
| Downstream consumers (authoritative sinks) | KoreLedger, KoreChain, OmniView, KoreNet.API, KoreOrchestrator |
| Regulatory classification | POPIA / GDPR Article 5, eIDAS 2.0, FATF Recommendation 10 |

**KorePassport is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

<div class="page-break"></div>

## 4. Architectural Foundations

KorePassport is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KorePassportService

**Role.** Authoritative passport orchestrator.

Admits applications, drives the validator pipeline, composes the issuance envelope and handles revocation propagation. Lives in `KorePassport.Module/Services/KorePassportService.cs` with gRPC surface in `KorePassport.Module/Services/KorePassportGrpcService.cs`.

### 4.2 ValidationPipelineService

**Role.** Pluggable validator pipeline.

`Common.Fabric.Services.IValidationPipelineService` — document authenticity, sanctions screening, counterparty cross-check, jurisdiction conformance, prior-passport disambiguation; every validator produces a signed receipt.

### 4.3 GlobalContextService

**Role.** Sovereign-context aggregator.

`Common.Fabric.Services.IGlobalContextService` — supplies jurisdictional posture, corridor context and cross-border conflict detection to the pipeline.

### 4.4 IssuanceComposer

**Role.** LICK-sealed envelope composer.

Composes the passport envelope once the pipeline passes, binds it to the applicant's KoreID persona and registers it with the RevocationBroadcaster.

### 4.5 RevocationBroadcaster

**Role.** Revocation propagation service.

Publishes revocation envelopes to verifier lenses across the Kore Nation; the broadcaster fails closed on propagation lag beyond the sovereign envelope.

### 4.6 JurisdictionPosture

**Role.** Per-jurisdiction posture cache.

Mirrors the sovereign posture for each jurisdiction — accredited issuers, revocation streams, conflict events — and gates issuance on posture freshness.

### 4.7 EntitlementCatalogue

**Role.** Entitlement definition store.

Defines the entitlements a passport can express; every entitlement is quorum-provisioned and anchored on KoreChain.

### 4.8 VerifierLens

**Role.** Minimum-disclosure verification surface.

Returns entitlement statements only; persona data is never exposed at the verifier; all verifications are audit-logged.

### 4.9 KorePassportUetrSearchService

**Role.** UETR-indexed passport search.

Authoritative lookup implemented in `KorePassport.Module/Services/KorePassportUetrSearchService.cs`; reconstructs lifecycle from application → issuance → verification → revocation.

### 4.10 PassportEvidenceArchiver

**Role.** Passport-evidence retention.

Retains applications, pipeline receipts, issuance envelopes, revocation envelopes and verification trails under the identity retention class.

### 4.99 Operational Flow

The canonical operational flow of KorePassport is:

**Apply → Validate → Attest → Issue → Maintain**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

<div class="page-break"></div>

## 5. Public Interfaces & Data Contracts

KorePassport exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Issue a sovereign passport (gRPC)

```proto
rpc IssuePassport(PassportApplication) returns (PassportEnvelope);

message PassportApplication {
  string uetr = 1;
  string applicant_kid = 2;               // KoreID persona
  repeated string jurisdictions = 3;      // psp.za | psp.eu | psp.uk | psp.us | psp.ae
  string validator_bundle_ref = 4;        // ValidationPipelineService bundle
  map<string, string> attested_claims = 5;
  string regulatory_lens = 6;             // POPIA | GDPR | eIDAS2 | FATF
}

message PassportEnvelope {
  string uetr = 1;
  string passport_id = 2;
  PassportState state = 3;                // APPLIED | VALIDATING | ISSUED | REVOKED | EXPIRED
  repeated string entitlements = 4;
  string envelope_hash = 5;
  string anchor_block = 6;
  google.protobuf.Timestamp issued_at = 7;
}
```

### 5.2 Minimum-disclosure verification (JSON)

```json
POST /v1/korepassport/verify
Authorization: Bearer <koreid-verifier-token>

{
  "passport_id": "kp_2026q2_za_inst_8c1e4b7a",
  "requested_entitlements": ["corridor.access.kn-zar-za", "payment.execute.retail"],
  "verifier_kid": "kid:za_acquirer_1",
  "evidence_reference_only": true
}
```

### 5.3 Revocation broadcast (CLI)

```bash
korepassport revoke \
    --passport kp_2026q2_za_inst_8c1e4b7a \
    --reason koreid.persona.revoked \
    --anchor-on-chain \
    --report /var/evidence/korepassport/revocation.json
```

<div class="page-break"></div>

## 6. Security & Compliance

Security in KorePassport is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated persona on a passport application | Every application bound to a KoreID certificate + Common.Fabric GlobalContextService cross-check; unbound applications fail validation. |
| Tampering | Altered jurisdiction envelope post-issuance | Passport envelope LICK-sealed and anchored; any alteration invalidates the signature on next verification. |
| Repudiation | Persona denies an issued passport | Issuance envelope and validation trail anchored on KoreChain; KorePassportUetrSearchService reconstructs the full lifecycle. |
| Information Disclosure | Leak of persona data on verification | Minimum-disclosure by design — verifier receives entitlement statement only; persona data sealed in KoreVault. |
| Denial of Service | Flood of applications on an issuing jurisdiction | Per-jurisdiction intake envelope + Sentinel escalation + HPA on pipeline. |
| Elevation of Privilege | Attempted issuance bypassing the validator pipeline | Issuance gated by ValidationPipelineService; bypass attempts fail closed and emit `passport.integrity.breach`. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seal on every passport envelope
- SHA-256 canonical hash of passport + jurisdiction envelope anchored on KoreChain
- KoreID-bound persona signature on every issuance and revocation
- TLS 1.3 with mutual authentication on every accredited-issuer channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| POPIA / GDPR Article 5 | Lawfulness, fairness, minimisation of processing |
| eIDAS 2.0 | European Digital Identity attribute attestation |
| FATF Recommendation 10 | Customer due diligence on persona onboarding |
| NIST SP 800-63-3 | Digital identity assurance levels |
| SOC 2 Type II | Controls on identity-attestation issuance |

### 6.4 Fail-Closed Posture

KorePassport is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

<div class="page-break"></div>

## 7. Operations & Observability

KorePassport is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Issuance p95 | ≤ 10 s | validated application → signed passport |
| Revocation propagation p99 | ≤ 1 s | revoke event → all consumers updated |
| Pipeline coverage | 100% | no issuance outside pipeline |
| Minimum-disclosure conformance | 100% | verifier receives entitlement only |
| Replay determinism | 100% | anchored evidence reconstructs lifecycle byte-identical |

### 7.2 Runbook Triggers

- **Validator failure.** A validator in the pipeline fails hard; pipeline halts; pending applications held; incident opened with the failing validator owner; no fallback evaluation.
- **Revocation broadcast.** KoreID revokes the underlying persona; KorePassport composes a revocation envelope; revocation propagates to all verifier lenses inside the finality window.
- **Jurisdiction withdrawal.** A jurisdiction withdraws its attestation surface; passports bound to that jurisdiction are held; governance-review queue engaged for re-attestation.
- **Replay-evidence gap.** Anchored evidence for a historical passport cannot be retrieved; passport demoted to `INVESTIGATION`; OmniView exception opened.

### 7.3 Observability Surface

- KorePulse signals: `passport.applied`, `passport.validating`, `passport.issued`, `passport.verified`, `passport.revoked`, `passport.integrity.breach`.
- Metrics: `issuance_latency_s`, `revocation_propagation_ms`, `pipeline_coverage_pct`, `disclosure_violations`, `replay_integrity_pct`.
- Traces: apply → intake → validator-pipeline → issuance → verify → revoke.
- Dashboards: Issuance Funnel, Revocation Propagation, Jurisdiction Posture, Disclosure Compliance.
- Per-passport UETR in structured logs across the pipeline.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Application envelope | KoreVault retained; hash-anchored |
| Pipeline-validator receipts | Per-validator signed receipt |
| Issuance envelope | LICK-sealed passport envelope, anchored |
| Revocation envelope | Signed revocation with propagation receipt |
| Verification trail | Per-verifier entitlement-only receipt |

<div class="page-break"></div>

## 8. Deployment Footprint

The production footprint of KorePassport is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — passport surface |
| Namespace | korepassport-prod |
| Runtime | .NET 10 (`KorePassport.Module.csproj`) + gRPC + REST controller surface + Common.Fabric.Services.IKorePassportService |
| Container image | kmsacr.azurecr.io/korepassport:v1.0.0-g453b8d4f03d3 |
| Replica topology | 6 intake / 6 validator-pipeline / 4 issuance / 4 revocation / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per pipeline replica; HPA on validator-pipeline backlog |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

<div class="page-break"></div>

## 9. Integration Points

KorePassport holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Persona certificate + revocation stream |
| KoreVault | Persona-data sealing + validator-key custody |
| Sentinel | Sanctions and incident signals |
| RegulatoryGateway | Accredited issuer and jurisdiction attestation |
| KoreOracle | Jurisdiction-list freshness feed |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Passport-event postings |
| KoreChain | Passport-envelope anchoring |
| OmniView | Passport lifecycle lens |
| KoreNet.API | Passport-bound request admission |
| KoreOrchestrator | Passport-gated orchestration |

<div class="page-break"></div>

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KorePassport. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| KoreID Binding | A standing sovereign commitment of KorePassport — every passport rooted in a persistent, revocable koreid persona. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Jurisdiction Envelope | A standing sovereign commitment of KorePassport — per-jurisdiction attestation set composed from accredited issuers. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Validation-Pipeline Gating | A standing sovereign commitment of KorePassport — every issuance driven by the validationpipelineservice in common.fabric. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Global Context Awareness | A standing sovereign commitment of KorePassport — passport decisions composed against the globalcontextservice. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Revocation Immediacy | A standing sovereign commitment of KorePassport — any revocation propagated to all consumers within the finality window. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Audit Replay | A standing sovereign commitment of KorePassport — full passport lifecycle replayable from anchored evidence. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| No Surveillance Leakage | A standing sovereign commitment of KorePassport — verification yields entitlement, not personal data — minimum disclosure by design. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Apply | A declared step in the canonical operational flow of KorePassport. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Validate | A declared step in the canonical operational flow of KorePassport. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KorePassport. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Issue | A declared step in the canonical operational flow of KorePassport. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Maintain | A declared step in the canonical operational flow of KorePassport. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KorePassport. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to regulatorygateway | A versioned, signed, policy-bound interface with regulatorygateway. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

<div class="page-break"></div>

## 9b. Data & Persistence

Data held by KorePassport falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KorePassport is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

<div class="page-break"></div>

## 9c. Governance & Change Control

KorePassport is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KorePassport operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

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

Every externally-observable transition performed by KorePassport produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korepassport' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KorePassport in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated persona on a passport application

**Adversary intent.** An actor attempts the following against KorePassport: fabricated persona on a passport application. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every application bound to a KoreID certificate + Common.Fabric GlobalContextService cross-check; unbound applications fail validation.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepassport.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered jurisdiction envelope post-issuance

**Adversary intent.** An actor attempts the following against KorePassport: altered jurisdiction envelope post-issuance. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Passport envelope LICK-sealed and anchored; any alteration invalidates the signature on next verification.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepassport.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Persona denies an issued passport

**Adversary intent.** An actor attempts the following against KorePassport: persona denies an issued passport. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Issuance envelope and validation trail anchored on KoreChain; KorePassportUetrSearchService reconstructs the full lifecycle.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepassport.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

<div class="page-break"></div>

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KorePassport from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KorePassport. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KorePassport over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Apply.**

KorePassport performs the `apply` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Validate.**

KorePassport performs the `validate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Attest.**

KorePassport performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Issue.**

KorePassport performs the `issue` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Maintain.**

KorePassport performs the `maintain` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

<div class="page-break"></div>

## 10. Risk Register

Inherent and residual risk ratings for KorePassport are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KP-01 | Persona-data leakage on verification | Catastrophic | Minimum-disclosure envelopes + lens-scoped reads + KorePulse monitoring; residual Low. |
| RR-KP-02 | Silent revocation propagation failure | High | Revocation-delivery SLO + Sentinel `revocation.lag.breach` + forced re-validation; residual Low. |
| RR-KP-03 | Validator-pipeline bypass attempt | High | Pipeline-enforced issuance + integrity-breach runbook + Sentinel escalation; residual Low. |
| RR-KP-04 | Jurisdiction-posture drift | Medium | Per-jurisdiction posture gating + governance-review queue; residual Medium. |
| RR-KP-05 | Replay-evidence gap | Medium | Double-anchor + RegulatoryGateway disclosure on gap; residual Low. |

<div class="page-break"></div>

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Passport issuance p95 | ≤ 10 s | validated application → signed passport |
| Revocation propagation p99 | ≤ 1 s | revoke event → all consumers updated |
| Validation-pipeline coverage | 100% | no issuance outside the pipeline |
| Minimum-disclosure conformance | 100% | verifier receives entitlement only |
| Replay determinism | 100% | anchored evidence reconstructs lifecycle byte-identical |

<div class="page-break"></div>

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- POPIA / GDPR Article 5 — Lawfulness, fairness and minimisation
- eIDAS 2.0 — European Digital Identity attribute attestation
- FATF Recommendation 10 — Customer due diligence
- NIST SP 800-63-3 — Digital identity assurance levels
- ISO 27001 Annex A.9 — Access control
- SOC 2 Type II — Operational controls
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KorePassport.Module/Services/KorePassportService.cs`
- KoreNet internal: `Common.Fabric.Services.IKorePassportService` + `IValidationPipelineService`
- KoreNet internal: `KorePassport.Module/Services/KorePassportUetrSearchService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-065.*
