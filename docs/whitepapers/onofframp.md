# OnOffRamp — Sovereign fiat ↔ digital-asset ramp with source-of-funds gating and finality guarantees

**Publication.** KN-WP-042 · Core Platform · Ramp
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

OnOffRamp is the sovereign boundary between fiat and digital
value inside the Kore Nation. It is the single module authorised
to initiate a posting that either issues a digital-asset
obligation against an incoming fiat leg or redeems a digital-asset
obligation against an outgoing fiat leg. No other module in the
platform may cross that boundary in either direction — every ramp
leg carries a deterministic UETR that indexes both the fiat
movement and the digital movement, and every leg is evidenced,
screened, quota-gated and KoreChain-anchored before value is
released to the counterparty.

Ramp operations are scoped by sovereign corridor. A ramp request
is admitted only when the counterparty carries a KoreID-bound
identity, the source-of-funds envelope is satisfied, the Sentinel
AML/sanctions screen returns clear, the corridor's daily and
monthly quota envelopes are intact, and the FX leg (when one is
required) has been priced inside the sovereign rate envelope
published by KoreOracle. A ramp that fails any of those gates
does not proceed silently — it is held, escalated and, where
appropriate, disclosed to RegulatoryGateway for regulator review.

OnOffRamp is paired with KoreID (identity + KYC), KoreVault (key
custody for source-of-funds proofs), Sentinel (screening and
escalation), RailSync (fiat-leg visibility), KoreLedger (posting),
Stablecoin (digital-leg issuance/redemption), FX (rate quotation)
and CorridorManagement (quota envelopes). It operates under the
Kore Society Sovereign DAO Cooperative's ramp-operations mandate,
with the Sovereign Operator accountable for screening integrity,
finality discipline and regulator disclosure.

This white paper defines, in sovereign institutional terms, the constitutional role of OnOffRamp inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *OnOffRamp operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

OnOffRamp carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Source-of-Funds Gating | Every ramp leg evidence-backed |
| KYC / AML Envelope | KoreID-bound identity + Sentinel screening |
| Atomic Ramp | Fiat and digital legs settle together or not at all |
| UETR-Indexed | End-to-end reference across both legs |
| Sovereign Quota | Per-corridor daily / monthly quota envelopes |
| Finality Guarantee | KoreChain anchor before value release |

## 3. Scope & Positioning

**OnOffRamp is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Source-of-Funds Gating, KYC / AML Envelope, Atomic Ramp, UETR-Indexed, Sovereign Quota, Finality Guarantee |
| Primary flow | Intake → Screen → Quote → Settle → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, Sentinel, KoreOracle, FX, Stablecoin |
| Downstream consumers (authoritative sinks) | KoreLedger, RailSync, KoreAudit, KoreChain, RegulatoryGateway |
| Regulatory classification | FATF R.10, R.16, POPIA / GDPR Art. 5, CPMI-IOSCO PFMI Principle 10 |

**OnOffRamp is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

OnOffRamp is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 OnOffRampService

**Role.** Authoritative ramp orchestrator.

Accepts fiat-in / fiat-out / digital-in / digital-out ramp requests, holds each leg under a deterministic UETR and advances the leg through the sovereign gate chain. Lives in `OnOffRamp.Module/Services/OnOffRampService.cs` and exposes its grpc surface through `OnOffRampGrpcService`.

### 4.2 SourceOfFundsGate

**Role.** Evidence-backed admission gate.

Validates the source-of-funds envelope on every in-leg and the destination-of-funds envelope on every out-leg against KoreVault-retained evidence. A leg whose envelope is incomplete is held, never queued against the rail.

### 4.3 SanctionsScreen

**Role.** Sentinel-bound screening surface.

Submits the counterparty identity, originator bank, beneficiary bank and corridor context to Sentinel's AML / sanctions screening; screens re-run on any refreshed sanctions list published by KoreOracle.

### 4.4 QuotaLimiter

**Role.** Corridor-scoped ramp-quota envelope.

Maintains per-customer, per-corridor, per-day and per-month quota ledgers; ramp requests that would breach a live envelope are held and, where a grace ledger is defined, placed under a governance-review queue.

### 4.5 RampQuoter

**Role.** FX-aware ramp quotation engine.

Composes a ramp quote by combining the KoreOracle mid, the corridor's sovereign rate envelope, any customer-tier rebate, and the Stablecoin peg oracle on digital-asset legs. Quotes carry a fixed validity window.

### 4.6 RampPoster

**Role.** KoreLedger posting composer.

Composes the dual-entry posting for the ramp leg against the sovereign chart-of-accounts, hash-links the leg into the module's hash chain and submits the posting to KoreLedger under the UETR index.

### 4.7 StablecoinCoupler

**Role.** Digital-asset issuance / redemption link.

On a digital-in ramp, triggers a Stablecoin redemption burn under the corridor's issuance ledger; on a digital-out ramp, triggers a Stablecoin mint against the corresponding fiat lock. Couplings are atomic with the ramp posting.

### 4.8 RailHandler

**Role.** RailSync fiat-leg handover.

Hands the fiat leg to RailSync for UV plane management through its dependency staircase and receives finality signals when the rail surfaces settlement; finality propagates back to the ramp record.

### 4.9 OnOffRampUetrSearchService

**Role.** UETR-indexed ramp lookup.

Exposes the authoritative UETR-indexed search surface implemented in `OnOffRamp.Module/Services/OnOffRampUetrSearchService.cs`; is the primary handle for OmniView and RegulatoryGateway when reviewing a historical ramp.

### 4.10 EvidenceRegistry

**Role.** Finality evidence retention.

Retains the per-leg evidence envelope — source-of-funds pack, screening result, quota usage snapshot, quote, posting hash, rail-side receipt — for the retention class mandated by RegulatoryGateway, anchored on KoreChain.

### 4.99 Operational Flow

The canonical operational flow of OnOffRamp is:

**Intake → Screen → Quote → Settle → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

OnOffRamp exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Submit a ramp leg (gRPC)

```proto
rpc SubmitRampLeg(RampRequest) returns (RampReceipt);

message RampRequest {
  string uetr = 1;                  // 36-char alphanumeric
  RampLegKind kind = 2;             // FIAT_IN | FIAT_OUT | DIGITAL_IN | DIGITAL_OUT
  string corridor = 3;              // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  string customer_kid = 4;          // KoreID of the counterparty
  Money amount = 5;
  string source_of_funds_ref = 6;   // KoreVault evidence handle
  string quote_id = 7;
}

message RampReceipt {
  string uetr = 1;
  RampLegState state = 2;           // ADMITTED | SCREENING | QUOTED | POSTING | FINAL | REVERSED
  string anchor_block = 3;
  google.protobuf.Timestamp final_at = 4;
}
```

### 5.2 Source-of-funds envelope (JSON)

```json
POST /v1/onofframp/envelope
Authorization: Bearer <koreid-counterparty-token>

{
  "counterparty_kid": "kid:za_ret_a0f31c8b9d4a",
  "corridor": "kn-zar-za",
  "evidence_class": "PAYSLIP+BANK_STATEMENT_90D",
  "vault_handle": "kv://korevault/za/ret/a0f31c8b9d4a/sof/2026q1",
  "attestor_kid": "kid:za_compliance_officer_1",
  "retention_class": "REGULATORY_7Y"
}
```

### 5.3 Ramp lookup by UETR (CLI)

```bash
onofframp search-uetr \
    --uetr 6f0b4a9b8c2d1e4f5a6b7c8d9e0f1a2b3c4d \
    --include-evidence \
    --report /var/evidence/onofframp/ramp-lookup.json
```

## 6. Security & Compliance

Security in OnOffRamp is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated counterparty identity on a ramp-in | Every counterparty is bound to a KoreID signer; the source-of-funds envelope is verified against KoreVault-retained proofs before admission. |
| Tampering | Altered ramp quote in flight | Quotes carry a canonical hash signed by the RampQuoter; mismatch at acceptance voids the leg. |
| Repudiation | Customer denies an executed ramp leg | Every leg carries a UETR, an evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist. |
| Information Disclosure | Leak of source-of-funds evidence | Evidence is sealed by LICK HMAC-SHA256 and scoped to the ramp's retention class; access is lens-controlled and logged. |
| Denial of Service | Flood of ramp-quote requests | Quote engine is scaled by KEDA on request depth; quota limiter holds requests over per-customer per-minute ceiling. |
| Elevation of Privilege | Attempt to ramp outside a registered corridor | Ramp corridor set is quorum-provisioned through CorridorManagement; out-of-corridor requests fail pre-flight. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on ramp evidence packs
- KoreID-bound originator and beneficiary signatures on every leg
- SHA-256 canonical hash on the ramp leg anchored on KoreChain
- TLS 1.3 with mutual authentication between OnOffRamp and every external ramp provider

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF R.10, R.16 | Customer due diligence and wire-transfer transparency |
| POPIA / GDPR Art. 5 | Lawfulness, fairness, minimisation of processing |
| CPMI-IOSCO PFMI Principle 10 | Physical and settlement integrity |
| SARB Directive NPS 1 / 2 | Domestic and cross-border payment integrity |
| ISO 27001 A.9 / A.13 | Access control and communications security |

### 6.4 Fail-Closed Posture

OnOffRamp is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

OnOffRamp is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Ramp finality p95 | ≤ 90 s | customer submit → value available |
| Source-of-funds hit-rate | 100% | every leg gated |
| Reversal rate | ≤ 0.02% | post-finality reversals |
| Screening latency p95 | ≤ 2 s | sanctions round-trip |
| Quota-breach hold-rate | 100% | envelope-breach requests held |

### 7.2 Runbook Triggers

- **Sanctions hit.** Sentinel screen returns a match; ramp leg is held; compliance review opens; regulator disclosure composed through RegulatoryGateway if match is confirmed; leg resumed or cancelled by compliance decision.
- **Quote stale.** Quote window lapses before acceptance; leg re-quotes against the refreshed KoreOracle tick; any rate movement outside the customer's tolerance voids the leg.
- **Rail-side rejection.** Fiat leg is rejected by the rail; ramp record held; counterparty notified; RailSync reversal path engaged; digital-leg Stablecoin mint not issued.
- **Quota near ceiling.** Corridor daily / monthly envelope hits 90% utilisation; KorePulse alert fires; governance review opens to decide between envelope hold, lift or corridor split.

### 7.3 Observability Surface

- KorePulse signals: `ramp.leg.admitted`, `ramp.leg.screened`, `ramp.leg.quoted`, `ramp.leg.posted`, `ramp.leg.final`, `ramp.leg.reversed`.
- Metrics: `finality_latency_ms`, `screen_latency_ms`, `quote_refresh_count`, `quota_utilisation_pct`, `reversal_rate`.
- Traces: intake → screen → quote → post → stablecoin-couple → rail-handover → final.
- Dashboards: Ramp Funnel, Corridor Quota Utilisation, Screening Health, Finality Latency.
- Per-leg UETR in structured logs across intake, screen, post, rail, final.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-leg source-of-funds pack | KoreVault-retained proof envelope |
| Per-leg screening result | Sentinel screening envelope |
| Per-leg quote hash | Canonical quote record |
| Per-leg posting hash | KoreChain anchor |

## 8. Deployment Footprint

The production footprint of OnOffRamp is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — onofframp namespace |
| Namespace | onofframp-prod |
| Runtime | .NET 10 (`OnOffRamp.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/onofframp:v1.0.0-ge337fa30a5a4 |
| Replica topology | 6 intake / 4 screen / 4 quote / 4 post / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; elevated memory for quote engine |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

OnOffRamp holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Counterparty identity + KYC bind |
| KoreVault | Source-of-funds evidence retention |
| Sentinel | AML / sanctions screening |
| KoreOracle | Sanctions list + FX mid feed |
| FX | Cross-currency ramp quote |
| Stablecoin | Digital-asset issuance / redemption leg |
| CorridorManagement | Corridor quota + posture |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Ramp posting |
| RailSync | Fiat-leg UV plane |
| KoreAudit | Ramp evidence retention |
| KoreChain | Leg anchor |
| RegulatoryGateway | Sanctions-confirmed disclosure |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of OnOffRamp. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Source-of-Funds Gating | A standing sovereign commitment of OnOffRamp — every ramp leg evidence-backed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KYC / AML Envelope | A standing sovereign commitment of OnOffRamp — koreid-bound identity + sentinel screening. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Atomic Ramp | A standing sovereign commitment of OnOffRamp — fiat and digital legs settle together or not at all. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Indexed | A standing sovereign commitment of OnOffRamp — end-to-end reference across both legs. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Quota | A standing sovereign commitment of OnOffRamp — per-corridor daily / monthly quota envelopes. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Finality Guarantee | A standing sovereign commitment of OnOffRamp — korechain anchor before value release. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Intake | A declared step in the canonical operational flow of OnOffRamp. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Screen | A declared step in the canonical operational flow of OnOffRamp. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Quote | A declared step in the canonical operational flow of OnOffRamp. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of OnOffRamp. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of OnOffRamp. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within OnOffRamp. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by OnOffRamp falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in OnOffRamp is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

OnOffRamp is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

OnOffRamp operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by OnOffRamp produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'onofframp' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by OnOffRamp in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated counterparty identity on a ramp-in

**Adversary intent.** An actor attempts the following against OnOffRamp: fabricated counterparty identity on a ramp-in. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every counterparty is bound to a KoreID signer; the source-of-funds envelope is verified against KoreVault-retained proofs before admission.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.onofframp.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered ramp quote in flight

**Adversary intent.** An actor attempts the following against OnOffRamp: altered ramp quote in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Quotes carry a canonical hash signed by the RampQuoter; mismatch at acceptance voids the leg.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.onofframp.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Customer denies an executed ramp leg

**Adversary intent.** An actor attempts the following against OnOffRamp: customer denies an executed ramp leg. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every leg carries a UETR, an evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.onofframp.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing OnOffRamp from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in OnOffRamp. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to OnOffRamp over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Intake.**

OnOffRamp performs the `intake` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Screen.**

OnOffRamp performs the `screen` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Quote.**

OnOffRamp performs the `quote` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Settle.**

OnOffRamp performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

OnOffRamp performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for OnOffRamp are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-OOR-01 | Counterparty sanctions breach on a ramp-in | Catastrophic | KoreID identity + Sentinel screening + regulator disclosure path; residual Low. |
| RR-OOR-02 | Source-of-funds fabrication | High | KoreVault-backed evidence + attestor KoreID bind + independent audit replay; residual Low. |
| RR-OOR-03 | Quota ceiling breach during surge | High | QuotaLimiter hard-stop + governance-review queue for lift; residual Medium. |
| RR-OOR-04 | Rail rejection after customer notification | Medium | RailSync reversal path + Stablecoin mint gating on rail-side finality; residual Low. |
| RR-OOR-05 | FX-leg stale-quote risk | Medium | RampQuoter validity window + re-quote on stale + customer-tolerance gate; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Ramp finality p95 | ≤ 90 s | customer submit → value available |
| Source-of-funds hit-rate | 100% | every leg gated |
| Reversal rate | ≤ 0.02% | post-finality reversals |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendations 10, 16 — Customer due diligence and wire-transfer transparency
- POPIA / GDPR Article 5 — Lawfulness, fairness and minimisation of processing
- CPMI-IOSCO PFMI Principle 10 — Physical settlement integrity
- SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity
- ISO 27001 Annex A.9 / A.13 — Access control and communications security
- SOC 2 Type II — Operational controls
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `OnOffRamp.Module/Services/*` (OnOffRampService, OnOffRampGrpcService, OnOffRampUetrSearchService)
- KoreNet internal: `CorridorManagement.Module` — corridor quota envelopes

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-042.*
