# KoreValues — Sovereign tier-policy and values-governance engine expressing the constitutional pricing and entitlement posture of the Kore Nation

**Publication.** KN-WP-068 · Core Platform · Policy & Tiering
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreValues is the sovereign tier-policy and values-governance engine of the Kore Nation. It is the module that expresses, attests and enforces the constitutional pricing and entitlement posture applied to every persona that operates on the platform. In the Kore Nation pricing is never ad-hoc and tiering is never inferred — both are composed against a quorum-signed policy bundle that is anchored on KoreChain and retrieved by the TierPolicyService on every evaluation.

The TierPolicyService is the authoritative source of the persona → tier mapping, the tier → entitlement mapping and the entitlement → pricing mapping. A persona carried by KoreID is resolved to a tier; the tier to an envelope of capabilities and limits; the envelope to a priced surface. The mapping is LICK-signed at the bundle level and verified at the evaluation level, so a tampered or stale bundle fails closed before it can influence a pricing decision.

Changes to the tier mapping, to the entitlement envelope or to the pricing surface are treated as constitutional amendments. They require a sovereign operator quorum, they are anchored on KoreChain before they are promoted, they shadow-run for a declared window before they enforce, and they are reversible by the same quorum that promoted them. An off-list pricing exception is a quorum-signed envelope anchored and disclosed to RegulatoryGateway — never a silent override.

KoreValues is hardened under the MilitaryGradeSecurity surface in Common.Fabric — every mutation path traverses LICK signing and the IntrusionDetectionSystem, every tier-change request is rate-gated against a sovereign envelope, and every mutation attempt outside the quorum envelope fails closed and emits a `values.breach` KorePulse signal with a Sentinel escalation.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreValues inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreValues operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreValues carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Constitutional Tiering | Every persona carries a sovereign tier — never ad-hoc, never inferred |
| Policy-Driven Pricing | Pricing derived from an attested policy bundle, not operator discretion |
| Entitlement Envelope | Tier → entitlement mapping is a single, quorum-provisioned table |
| Quorum-Provisioned Tier Changes | No tier escalation or demotion without quorum sign-off |
| Military-Grade Hardening | LICK signing plus IntrusionDetectionSystem on every mutation path |
| Audit-Replayable Tier History | Every tier change anchored on KoreChain and replayable |
| No Hidden Rebates | All off-list pricing is a quorum-signed exception, anchored and disclosed |

## 3. Scope & Positioning

**KoreValues is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Constitutional Tiering, Policy-Driven Pricing, Entitlement Envelope, Quorum-Provisioned Tier Changes, Military-Grade Hardening, Audit-Replayable Tier History, No Hidden Rebates |
| Primary flow | Admit → Classify → Price → Attest → Enforce |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, LICK, Sentinel, RegulatoryGateway |
| Downstream consumers (authoritative sinks) | KorePay, KorePayX, KoreOrchestrator, OmniView, KoreChain |
| Regulatory classification | CPMI-IOSCO PFMI Principle 17, SOC 2 Type II, ISO 27001 Annex A.9 / A.12 |

**KoreValues is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

<div class="page-break"></div>

## 4. Architectural Foundations

KoreValues is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreValuesService

**Role.** Authoritative values-governance orchestrator.

Admits `EvaluateTier` requests, drives classification, pricing and enforcement. Lives in `KoreValues.Module/Services/KoreValuesService.cs` with gRPC surface in `KoreValues.Module/Services/KoreValuesGrpcService.cs`.

### 4.2 TierPolicyService

**Role.** Authoritative tier / entitlement / pricing mapping.

Holds the quorum-signed bundle of persona → tier, tier → entitlement and entitlement → pricing mappings. Implemented in `KoreValues.Module/Services/TierPolicyService.cs`.

### 4.3 LickSigner

**Role.** LICK signing surface.

HMAC-SHA256 signer for every evaluation envelope; keyed by the sovereign LICK key held in KoreVault under FIPS 140-3 Level 3 sealing.

### 4.4 MilitaryGradeSecurity

**Role.** Hardened security surface.

`Common.Fabric.Security.IMilitaryGradeSecurity` — hardens every mutation path with fail-closed posture, tamper detection and audit emission.

### 4.5 IntrusionDetectionSystem

**Role.** IDS surface on mutation paths.

`Common.Fabric.Security.IIntrusionDetectionSystem` — flags anomalous evaluation patterns, mutation attempts and rate-limit breaches; Sentinel-correlated.

### 4.6 BundlePromoter

**Role.** Quorum-gated bundle promoter.

Promotes new policy bundles through shadow-run → ratification → enforce; legacy bundles retained for replay; every promotion anchored on KoreChain.

### 4.7 ExceptionComposer

**Role.** Off-list pricing composer.

Composes quorum-signed exception envelopes; every exception is RegulatoryGateway-disclosable and anchored before enforcement.

### 4.8 EnforcementBus

**Role.** Tier / pricing enforcement publisher.

Publishes tier and pricing outcomes to dependent modules (KorePay, KorePayX, KoreOrchestrator); enforcement receipts are anchored.

### 4.9 KoreValuesUetrSearchService

**Role.** UETR-indexed evaluation search.

Authoritative lookup implemented in `KoreValues.Module/Services/KoreValuesUetrSearchService.cs`; reconstructs the evaluation trail for any UETR.

### 4.10 ValuesEvidenceArchiver

**Role.** Values-evidence retention.

Retains admissions, classifications, pricing envelopes, exception envelopes and enforcement receipts under the values retention class.

### 4.99 Operational Flow

The canonical operational flow of KoreValues is:

**Admit → Classify → Price → Attest → Enforce**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

<div class="page-break"></div>

## 5. Public Interfaces & Data Contracts

KoreValues exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Evaluate a persona's tier (gRPC)

```proto
rpc EvaluateTier(TierEvaluationRequest) returns (TierEvaluationReceipt);

message TierEvaluationRequest {
  string uetr = 1;
  string persona_kid = 2;                 // KoreID persona
  string corridor = 3;                    // optional — corridor context
  string policy_bundle_ref = 4;           // quorum-signed bundle
  repeated string requested_capabilities = 5;
}

message TierEvaluationReceipt {
  string uetr = 1;
  string tier = 2;                        // tier.institutional | tier.sovereign | tier.corporate | tier.retail-prime | tier.retail-standard
  repeated Entitlement entitlements = 3;
  PricingSurface pricing = 4;
  string bundle_hash = 5;
  string anchor_block = 6;
  google.protobuf.Timestamp evaluated_at = 7;
}
```

### 5.2 Exception-pricing envelope (JSON)

```json
POST /v1/korevalues/exception
Authorization: Bearer <koreid-quorum-token>

{
  "persona_kid": "kid:za_inst_a8c1e2b7",
  "corridor": "kn-zar-za",
  "capability": "payment.execute.instant",
  "off_list_pricing": {"fee_bps": 2.5, "min_fee": "1.50 ZAR"},
  "justification": "strategic.partnership.2026q2",
  "quorum_signers": [
    "kid:finance_chair",
    "kid:operations_chair",
    "kid:compliance_chair"
  ],
  "regulatorygateway_disclosure": true
}
```

### 5.3 Tier-history replay (CLI)

```bash
korevalues history \
    --persona kid:za_inst_a8c1e2b7 \
    --from 2024-01-01 \
    --to 2026-04-19 \
    --include-exceptions \
    --include-anchors \
    --report /var/evidence/korevalues/tier-history.json
```

<div class="page-break"></div>

## 6. Security & Compliance

Security in KoreValues is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Forged persona at tier evaluation | KoreID binding verified on every request; unbound personas refuse evaluation. |
| Tampering | Altered pricing policy bundle | Bundle is LICK-signed and anchored; tampered bundles fail verification and the classifier refuses to evaluate. |
| Repudiation | Persona denies an enforced tier | Tier evaluations are UETR-indexed and anchored; KoreValuesUetrSearchService reconstructs the authoritative trail. |
| Information Disclosure | Leak of persona-tier through price quotes | Tier-category disclosed only to authorised consumers; pricing envelopes redact tier-class on public surfaces. |
| Denial of Service | Flood of evaluation requests | Per-caller rate envelope + IntrusionDetectionSystem signalling + HPA on classify pool. |
| Elevation of Privilege | Attempt to mutate tier outside quorum envelope | Mutation paths gated by LickSigner + quorum envelope; unauthorised attempts fail closed and emit `values.breach`. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seal on every tier-evaluation envelope
- LickSigner on every pricing-policy bundle plus FIPS 140-3 Level 3 HSM-backed signer custody
- SHA-256 canonical hash of tier + entitlement + pricing surface anchored on KoreChain
- TLS 1.3 with mutual authentication on every consumer channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 17 | Operational risk on policy engines |
| SOC 2 Type II | Operational controls on values-governance |
| ISO 27001 Annex A.9 / A.12 | Access control and operations security |
| FSCA Conduct Standard 3 | Fair pricing and disclosure posture |
| POPIA / GDPR Article 5 | Minimisation on persona-tier processing |

### 6.4 Fail-Closed Posture

KoreValues is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

<div class="page-break"></div>

## 7. Operations & Observability

KoreValues is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Tier-evaluation p99 | ≤ 20 ms | persona → tier decision |
| Unauthorised tier-change rate | 0 | every change quorum-attested |
| Entitlement-envelope coverage | 100% | no persona outside envelope |
| Bundle attestation freshness | ≤ 24 h | active bundle anchored within 24 hours |
| Exception-disclosure coverage | 100% | off-list pricing surfaced to RegulatoryGateway |

### 7.2 Runbook Triggers

- **Bundle rotation.** Quorum promotes a new policy bundle; shadow-run for 72 hours; enforcement switch requires ratification; legacy bundle retained for replay.
- **Exception pricing.** Operator requests off-list pricing; quorum signs the exception envelope; RegulatoryGateway pre-disclosure composed; anchored before enforcement.
- **Intrusion-signal alert.** IntrusionDetectionSystem raises an alert on a mutation path; mutation path suspended; Sentinel escalation; KoreVault key rotation as defence-in-depth.
- **Tier-downgrade dispute.** Persona disputes a downgrade; dispute workflow engages; evidence replay run; quorum decision either ratifies or reverts.

### 7.3 Observability Surface

- KorePulse signals: `values.admitted`, `values.classified`, `values.priced`, `values.attested`, `values.enforced`, `values.breach`, `values.exception`.
- Metrics: `evaluation_latency_ms`, `unauthorised_attempts`, `bundle_freshness_h`, `exception_count`, `intrusion_alert_count`.
- Traces: admit → classify → price → attest → enforce.
- Dashboards: Bundle Freshness, Tier Churn, Exception Disclosure, Intrusion Signals.
- Per-evaluation UETR in structured logs across the stack.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Admission envelope | Signed evaluation request |
| Classification receipt | Tier decision with bundle reference |
| Pricing attestation | Pricing surface snapshot |
| Exception envelope | Quorum-signed off-list pricing record |
| Enforcement receipt | Enforcement event with anchor |

<div class="page-break"></div>

## 8. Deployment Footprint

The production footprint of KoreValues is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — tier evaluation surface |
| Namespace | korevalues-prod |
| Runtime | .NET 10 (`KoreValues.Module.csproj`) + gRPC + LickSigner + Common.Fabric.Security MilitaryGradeSecurity + IntrusionDetectionSystem |
| Container image | kmsacr.azurecr.io/korevalues:v1.0.0-g8f593b7f62d1 |
| Replica topology | 6 admit / 6 classify / 6 price / 4 enforce / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per classify replica; HPA on evaluator depth |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

<div class="page-break"></div>

## 9. Integration Points

KoreValues holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Persona binding |
| KoreVault | LICK key + HSM custody |
| LICK | Bundle + envelope signing |
| Sentinel | Intrusion-signal correlation + incident escalation |
| RegulatoryGateway | Jurisdictional and conduct posture |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KorePay | Tier and pricing enforcement on payments |
| KorePayX | Envelope + pricing on express lane |
| KoreOrchestrator | Persona-tier gating on orchestrated flows |
| OmniView | Tier churn + exception lens |
| KoreChain | Bundle + exception anchoring |

<div class="page-break"></div>

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreValues. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Constitutional Tiering | A standing sovereign commitment of KoreValues — every persona carries a sovereign tier — never ad-hoc, never inferred. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Policy-Driven Pricing | A standing sovereign commitment of KoreValues — pricing derived from an attested policy bundle, not operator discretion. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Entitlement Envelope | A standing sovereign commitment of KoreValues — tier → entitlement mapping is a single, quorum-provisioned table. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum-Provisioned Tier Changes | A standing sovereign commitment of KoreValues — no tier escalation or demotion without quorum sign-off. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Military-Grade Hardening | A standing sovereign commitment of KoreValues — lick signing plus intrusiondetectionsystem on every mutation path. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Audit-Replayable Tier History | A standing sovereign commitment of KoreValues — every tier change anchored on korechain and replayable. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| No Hidden Rebates | A standing sovereign commitment of KoreValues — all off-list pricing is a quorum-signed exception, anchored and disclosed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of KoreValues. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Classify | A declared step in the canonical operational flow of KoreValues. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Price | A declared step in the canonical operational flow of KoreValues. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreValues. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Enforce | A declared step in the canonical operational flow of KoreValues. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreValues. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

<div class="page-break"></div>

## 9b. Data & Persistence

Data held by KoreValues falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreValues is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

<div class="page-break"></div>

## 9c. Governance & Change Control

KoreValues is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreValues operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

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

Every externally-observable transition performed by KoreValues produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korevalues' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreValues in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Forged persona at tier evaluation

**Adversary intent.** An actor attempts the following against KoreValues: forged persona at tier evaluation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** KoreID binding verified on every request; unbound personas refuse evaluation.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevalues.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered pricing policy bundle

**Adversary intent.** An actor attempts the following against KoreValues: altered pricing policy bundle. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Bundle is LICK-signed and anchored; tampered bundles fail verification and the classifier refuses to evaluate.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevalues.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Persona denies an enforced tier

**Adversary intent.** An actor attempts the following against KoreValues: persona denies an enforced tier. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Tier evaluations are UETR-indexed and anchored; KoreValuesUetrSearchService reconstructs the authoritative trail.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korevalues.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

<div class="page-break"></div>

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreValues from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreValues. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreValues over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

KoreValues performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Classify.**

KoreValues performs the `classify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Price.**

KoreValues performs the `price` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Attest.**

KoreValues performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Enforce.**

KoreValues performs the `enforce` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

<div class="page-break"></div>

## 10. Risk Register

Inherent and residual risk ratings for KoreValues are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KV-01 | Bundle tamper without attestation | High | LickSigner + quorum provisioning + anchor verification; residual Low. |
| RR-KV-02 | Silent exception pricing | High | Exception envelope + RegulatoryGateway disclosure + anchored exception; residual Low. |
| RR-KV-03 | Persona data disclosure on pricing | Medium | Lens-scoped responses + minimum-disclosure pricing; residual Low. |
| RR-KV-04 | IntrusionDetectionSystem false-positive wave | Medium | Alert-tuning policy + Sentinel correlation + governance review; residual Medium. |
| RR-KV-05 | Bundle-promotion race | Medium | Shadow-run window + ratification envelope + legacy retention; residual Low. |

<div class="page-break"></div>

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Tier-evaluation p99 | ≤ 20 ms | persona → tier decision |
| Unauthorised tier-change rate | 0 | every change quorum-attested |
| Entitlement-envelope coverage | 100% | no persona operates outside the envelope |
| Pricing-policy attestation freshness | ≤ 24 h | active bundle anchored within 24-hour window |
| Exception-disclosure coverage | 100% | off-list pricing surfaced to RegulatoryGateway |

<div class="page-break"></div>

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 17 — Operational risk
- SOC 2 Type II — Operational controls
- ISO 27001 Annex A.9 / A.12 — Access control and operations security
- FSCA Conduct Standard 3 — Fair pricing and disclosure
- POPIA / GDPR Article 5 — Minimisation
- NIST FIPS 140-3 — HSM key management
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreValues.Module/Services/KoreValuesService.cs`
- KoreNet internal: `KoreValues.Module/Services/TierPolicyService.cs`
- KoreNet internal: `Common.Fabric.Security.MilitaryGradeSecurity` + `IntrusionDetectionSystem`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-068.*
