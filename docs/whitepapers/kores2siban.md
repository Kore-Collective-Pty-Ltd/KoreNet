# KoreS2SIBAN — Sovereign SWIFT-to-SWIFT IBAN orchestrator with MT/MX composition, IBAN integrity and SLA attestation

**Publication.** KN-WP-076 · Core Platform · Correspondent Rail
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreS2SIBAN is the sovereign SWIFT-to-SWIFT IBAN orchestrator
of the Kore Nation. It is the single module that validates,
composes, signs, dispatches and confirms correspondent-rail
payment legs carried over SWIFT — in both the legacy MT
dialect (MT103 customer credit, MT202 financial institution
credit) and the ISO 20022 MX dialect (pacs.008, pacs.009,
pacs.002). Every leg carries an IBAN validated to MOD-97 plus
the correspondent country's BBAN format, a UETR threaded in
field 121 (MT) and `/MsgId/UETR` (MX), a corridor binding and
a quorum-signed dispatch envelope.

Sovereign onboarding of a correspondent is not a self-service
flow. `SovereignOnboardingService` binds every counterparty to
a KoreID participant, a quorum-signed diligence pack, a
per-corridor SLA and a corridor-scoped dispatch slot. Once
onboarded, `SwiftDispatchService` owns dispatch slotting,
`MT103BuilderService` composes the legacy payload against the
sovereign header and `SLAMonitoringService` watches the
corridor SLA envelope and escalates breaches to Sentinel. A
dispatch that fails IBAN validation, quorum seal or SLA check
does not leave the module.

KoreS2SIBAN is paired with KoreISO20022 (MX composition),
RTGSConnector (domestic rail handover on in-country legs),
CorridorManagement (corridor scope and SLA definitions),
Sentinel (incident escalation), RegulatoryGateway (FATF R.16
disclosure path), KoreLedger (posting), PaymentFinality
(crystallisation) and RailSync (UV plane handover). It
operates under the Kore Society Sovereign DAO Cooperative's
correspondent-rail mandate, with the Sovereign Operator
accountable for IBAN integrity, dispatch discipline and SLA
attestation.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreS2SIBAN inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreS2SIBAN operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreS2SIBAN carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| IBAN Integrity | MOD-97 plus BBAN country-format validation on every leg |
| MT and MX Composition | pacs.008 / pacs.009 and legacy MT103 / MT202 composed in parallel |
| SLA Attestation | Corridor SLA monitor surfaces latency and break posture |
| Sovereign Onboarding | Counterparty onboarding under quorum-signed diligence |
| SWIFT Dispatch Discipline | Every dispatch slot scheduled, signed and anchored |
| UETR Propagation | UETR field 121 / Tx:UETR threaded end-to-end |

## 3. Scope & Positioning

**KoreS2SIBAN is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | IBAN Integrity, MT and MX Composition, SLA Attestation, Sovereign Onboarding, SWIFT Dispatch Discipline, UETR Propagation |
| Primary flow | Validate → Compose → Sign → Dispatch → Confirm |
| Upstream dependencies (authoritative sources) | KoreID, KoreISO20022, CorridorManagement, Sentinel, LICK |
| Downstream consumers (authoritative sinks) | RTGSConnector, RailSync, KoreLedger, PaymentFinality, RegulatoryGateway, OmniView |
| Regulatory classification | FATF R.16, SWIFT CSP, ISO 13616 |

**KoreS2SIBAN is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreS2SIBAN is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 S2SIBANOrchestrationService

**Role.** Correspondent-leg orchestrator.

Admits a correspondent payment request, resolves the IBAN, binds the counterparty, composes the MT or MX payload and drives the leg through sign, dispatch and confirm. Lives in `KoreS2SIBAN.Module/Services/S2SIBANOrchestrationService.cs`.

### 4.2 IBANValidationService

**Role.** MOD-97 and BBAN validator.

Validates every IBAN with the MOD-97 check plus the counterparty country's BBAN format rule; IBANs that fail either check are refused pre-compose. Lives in `KoreS2SIBAN.Module/Services/IBANValidationService.cs`.

### 4.3 MT103BuilderService

**Role.** Legacy MT composition engine.

Composes MT103 customer credit and MT202 financial institution credit payloads against the sovereign header; threads the UETR into field 121 and signs the payload with the correspondent corridor key. Lives in `KoreS2SIBAN.Module/Services/MT103BuilderService.cs`.

### 4.4 MXComposer

**Role.** pacs.008 / pacs.009 composition.

Composes ISO 20022 pacs.008 (customer credit transfer) and pacs.009 (financial institution credit transfer) payloads in parallel to the MT payload and threads the UETR into `/MsgId/UETR`.

### 4.5 SwiftDispatchService

**Role.** SWIFT slot-scheduled dispatch.

Dispatches composed payloads into the SWIFT network under the corridor's dispatch slot policy, with mutual-TLS 1.3 to the SWIFT gateway and dispatch anchoring on KoreChain. Lives in `KoreS2SIBAN.Module/Services/SwiftDispatchService.cs`.

### 4.6 SLAMonitoringService

**Role.** Corridor SLA envelope monitor.

Tracks per-corridor latency, pacs.002 turnaround and break rate against the governance SLA envelope; breaches open a Sentinel incident. Lives in `KoreS2SIBAN.Module/Services/SLAMonitoringService.cs`.

### 4.7 SovereignOnboardingService

**Role.** Counterparty-onboarding surface.

Binds each counterparty to a KoreID participant, a quorum-signed diligence pack and a corridor-scoped SLA; counterparties without the onboarding envelope cannot originate a leg. Lives in `KoreS2SIBAN.Module/Services/SovereignOnboardingService.cs`.

### 4.8 DispatchAnchor

**Role.** Triple-chain dispatch anchor.

Anchors every dispatched leg on KoreChain, BTC and ETH before the confirmation handoff; the anchor triple is retained on the leg record.

### 4.9 SentinelGate

**Role.** Incident-aware dispatch gate.

Consults Sentinel posture for the corridor and the counterparty; a posture incident holds the leg pre-dispatch.

### 4.10 EvidenceVault

**Role.** Per-leg evidence envelope.

Retains the IBAN validation record, the MT and MX payloads, the dispatch slot, the anchor triple and the confirmation under the regulatory retention class.

### 4.99 Operational Flow

The canonical operational flow of KoreS2SIBAN is:

**Validate → Compose → Sign → Dispatch → Confirm**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreS2SIBAN exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Dispatch a correspondent credit (gRPC)

```proto
rpc DispatchCreditTransfer(CreditTransferRequest) returns (DispatchReceipt);

message CreditTransferRequest {
  string uetr = 1;                       // threaded into MT:121 and MX:/MsgId/UETR
  string originator_iban = 2;            // MOD-97 validated
  string beneficiary_iban = 3;           // MOD-97 validated
  Money amount = 4;
  string originator_bic = 5;
  string beneficiary_bic = 6;
  DispatchDialect dialect = 7;           // MT103 | MT202 | PACS008 | PACS009
  string purpose = 8;
}

message DispatchReceipt {
  string uetr = 1;
  string dispatch_slot_id = 2;
  string payload_hash = 3;
  repeated string anchor_triple = 4;
  DispatchState state = 5;               // VALIDATED | COMPOSED | SIGNED | DISPATCHED | CONFIRMED
  google.protobuf.Timestamp dispatched_at = 6;
}
```

### 5.2 IBAN validation (JSON)

```json
POST /v1/kores2siban/iban/validate
Authorization: Bearer <kores2siban-operator-token>

{
  "iban": "GB82WEST12345698765432",
  "expected_country": "GB",
  "expected_bank_code": "WEST",
  "check_mod97": true,
  "check_bban_format": true,
  "retention_class": "REGULATORY_7Y"
}
```

### 5.3 SLA break escalation (CLI)

```bash
kores2siban sla-break \
    --corridor kn-gbp-uk \
    --window 2026-04-19 \
    --sla-class BANK_TO_BANK_INSTANT \
    --open-sentinel-ticket \
    --report /var/evidence/kores2siban/sla-break-gbp-2026-04-19.json
```

## 6. Security & Compliance

Security in KoreS2SIBAN is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on the correspondent-rail surface | Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreS2SIBAN admission gate and logged with the attempted identity. |
| Tampering | Altered correspondent leg payload in flight | Every correspondent leg carries a canonical SHA-256 hash; the KoreS2SIBAN gate refuses payloads whose hash does not match the signed envelope. |
| Repudiation | Counterparty denies a completed correspondent leg | Every correspondent leg is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist. |
| Information Disclosure | Leak of correspondent leg evidence | KoreS2SIBAN envelopes are sealed by LICK HMAC-SHA256 and scoped to the corridor's retention lens; KoreVault enforces scope and every access is logged. |
| Denial of Service | Flood against the correspondent-rail surface | The KoreS2SIBAN admission gate is KEDA-scaled on queue depth; per-corridor and per-caller rate envelopes hold requests past ceiling and escalate to Sentinel on sustained surge. |
| Elevation of Privilege | Attempt to act outside the authorised SWIFT correspondent corridor scope | Corridor, runbook and envelope scope is quorum-provisioned through CorridorManagement and RegulatoryGateway; out-of-scope requests fail pre-flight at the KoreS2SIBAN gate. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seal on every correspondent leg envelope
- KoreID-bound mutual-TLS 1.3 between the module and every caller, callee and rail endpoint
- SHA-256 canonical hash on every payload, anchored on KoreChain + BTC + ETH
- Ed25519 signer identities across the quorum signer set (RFC 8032)
- BLS threshold signatures on quorum-released envelopes (IETF RFC 9380)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF R.16 | Wire-transfer transparency and originator / beneficiary disclosure |
| SWIFT CSP | Customer Security Programme baseline |
| ISO 13616 | IBAN — International Bank Account Number |
| ISO 20022 | Financial services universal message scheme |
| POPIA / GDPR Art. 5 | Data minimisation in payment messages |

### 6.4 Fail-Closed Posture

KoreS2SIBAN is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreS2SIBAN is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| IBAN validation rate | 100% | every leg validated pre-dispatch |
| Compose-to-dispatch p95 | ≤ 300 ms | payload ready → SWIFT slot |
| SLA-break detection | ≤ 30 s | corridor break → Sentinel escalation |
| UETR propagation | 100% | UETR retained across MT and MX payloads |
| KoreS2SIBAN evidence-seal rate | 100% | every terminal state LICK-sealed before close |
| KoreS2SIBAN anchor-before-release | 100% | no value released without the triple-chain anchor |

### 7.2 Runbook Triggers

- **KoreS2SIBAN SWIFT dispatch slot stall.** A SWIFT dispatch slot fails to advance within its SLO; the KoreS2SIBAN gate holds the correspondent leg, emits a `s2siban.stall` KorePulse signal and pages the responding operator; the stall is classified and either retried, compensated or escalated.
- **KoreS2SIBAN sovereign-incident hold.** Sentinel raises a posture incident on the corridor or participant; the KoreS2SIBAN gate holds admission, the correspondent leg is frozen with evidence intact, and governance clears the posture before resumption.
- **KoreS2SIBAN triple-chain anchor lag.** The KoreChain + BTC + ETH anchor backlog exceeds its SLO; the KoreS2SIBAN anchor gate blocks release, the anchor pipeline is replayed from the fill journal, and Sentinel opens a ticket if the backlog persists beyond two windows.
- **KoreS2SIBAN evidence-seal failure.** The LICK sealer fails to seal a correspondent leg at close; the correspondent leg is held open, the LICK secret rotation is checked, and the seal is replayed under a governance-signed override if the root cause is a transient transport fault.

### 7.3 Observability Surface

- KorePulse signals: `s2siban.admitted`, `s2siban.advanced`, `s2siban.held`, `s2siban.released`, `s2siban.anchored`, `s2siban.closed`.
- Metrics: `s2siban_admit_latency_ms`, `s2siban_advance_latency_ms`, `s2siban_anchor_latency_ms`, `s2siban_hold_count`, `s2siban_close_count`.
- Traces: admit → classify → advance → anchor → close, with the correspondent leg UETR as the span key.
- Dashboards: KoreS2SIBAN Funnel, KoreS2SIBAN Corridor Posture, KoreS2SIBAN Anchor Health, KoreS2SIBAN Evidence Integrity.
- Per-correspondent leg UETR in structured logs across admission, advance, anchor and close.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-correspondent leg envelope hash | Canonical SHA-256 retained on close |
| Per-correspondent leg LICK seal | HMAC-SHA256 seal keyed on the corridor |
| Per-correspondent leg anchor triple | KoreChain + BTC + ETH block heights |
| Per-correspondent leg Sentinel concurrence | Posture snapshot at terminal state |

## 8. Deployment Footprint

The production footprint of KoreS2SIBAN is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — kores2siban namespace |
| Namespace | kores2siban-prod |
| Runtime | .NET 10 (`KoreS2SIBAN.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/kores2siban:v1.0.0-g8f485f91a7ca |
| Replica topology | 4 validator / 6 composer / 4 dispatcher / 2 sla-monitor / 2 onboarding / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per SWIFT endpoint |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreS2SIBAN holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Counterparty + operator identity |
| KoreISO20022 | MX composition |
| CorridorManagement | Corridor + SLA definitions |
| Sentinel | Corridor-incident posture |
| LICK | Payload seal on dispatch |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| RTGSConnector | In-country rail handover on linked RTGS legs |
| RailSync | UV plane handover on confirmation |
| KoreLedger | Leg posting |
| PaymentFinality | Crystallisation handoff |
| RegulatoryGateway | FATF R.16 disclosure lens |
| OmniView | Correspondent-rail dashboards |
| KoreAudit | Leg-evidence retention |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreS2SIBAN. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| IBAN Integrity | A standing sovereign commitment of KoreS2SIBAN — mod-97 plus bban country-format validation on every leg. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| MT and MX Composition | A standing sovereign commitment of KoreS2SIBAN — pacs.008 / pacs.009 and legacy mt103 / mt202 composed in parallel. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| SLA Attestation | A standing sovereign commitment of KoreS2SIBAN — corridor sla monitor surfaces latency and break posture. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Onboarding | A standing sovereign commitment of KoreS2SIBAN — counterparty onboarding under quorum-signed diligence. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| SWIFT Dispatch Discipline | A standing sovereign commitment of KoreS2SIBAN — every dispatch slot scheduled, signed and anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Propagation | A standing sovereign commitment of KoreS2SIBAN — uetr field 121 / tx:uetr threaded end-to-end. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Validate | A declared step in the canonical operational flow of KoreS2SIBAN. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Compose | A declared step in the canonical operational flow of KoreS2SIBAN. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Sign | A declared step in the canonical operational flow of KoreS2SIBAN. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of KoreS2SIBAN. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Confirm | A declared step in the canonical operational flow of KoreS2SIBAN. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreS2SIBAN. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreiso20022 | A versioned, signed, policy-bound interface with koreiso20022. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to rtgsconnector | A versioned, signed, policy-bound interface with rtgsconnector. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to corridormanagement | A versioned, signed, policy-bound interface with corridormanagement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreS2SIBAN falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreS2SIBAN is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreS2SIBAN is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreS2SIBAN operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreS2SIBAN produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'kores2siban' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreS2SIBAN in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on the correspondent-rail surface

**Adversary intent.** An actor attempts the following against KoreS2SIBAN: fabricated caller identity on the correspondent-rail surface. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreS2SIBAN admission gate and logged with the attempted identity.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kores2siban.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered correspondent leg payload in flight

**Adversary intent.** An actor attempts the following against KoreS2SIBAN: altered correspondent leg payload in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every correspondent leg carries a canonical SHA-256 hash; the KoreS2SIBAN gate refuses payloads whose hash does not match the signed envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kores2siban.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a completed correspondent leg

**Adversary intent.** An actor attempts the following against KoreS2SIBAN: counterparty denies a completed correspondent leg. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every correspondent leg is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.kores2siban.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreS2SIBAN from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreS2SIBAN. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreS2SIBAN over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Validate.**

KoreS2SIBAN performs the `validate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Compose.**

KoreS2SIBAN performs the `compose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Sign.**

KoreS2SIBAN performs the `sign` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Dispatch.**

KoreS2SIBAN performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Confirm.**

KoreS2SIBAN performs the `confirm` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreS2SIBAN are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-S2S-01 | Invalid IBAN dispatched to SWIFT | Catastrophic | IBANValidationService applies MOD-97 and BBAN country format; invalid IBANs refused pre-compose; residual Low. |
| RR-S2S-02 | Counterparty onboarding diligence bypass | High | SovereignOnboardingService enforces quorum-signed diligence pack; counterparties without the pack cannot originate; residual Low. |
| RR-S2S-03 | UETR lost across MT and MX composition | High | MT103BuilderService threads UETR into field 121; MXComposer threads it into `/MsgId/UETR`; composer refuses payloads without UETR; residual Low. |
| RR-S2S-04 | SWIFT dispatch outside scheduled slot | High | SwiftDispatchService refuses dispatch outside the corridor slot; late dispatches roll to the next slot; residual Low. |
| RR-S2S-05 | SLA break undetected on thin traffic | Medium | SLAMonitoringService samples at corridor heartbeat cadence and opens a Sentinel ticket on threshold breach; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| IBAN validation rate | 100% | every leg validated pre-dispatch |
| Compose-to-dispatch p95 | ≤ 300 ms | payload ready → SWIFT slot |
| SLA-break detection | ≤ 30 s | corridor break → Sentinel escalation |
| UETR propagation | 100% | UETR retained across MT and MX payloads |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendation 16 — Wire transfer transparency
- SWIFT Customer Security Programme (CSP)
- ISO 13616 — IBAN standard
- ISO 20022 — Financial services universal message scheme
- SWIFT gpi tracker specification
- POPIA / GDPR Article 5 — Data minimisation
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreS2SIBAN.Module/Services/S2SIBANOrchestrationService.cs`
- KoreNet internal: `KoreS2SIBAN.Module/Services/IBANValidationService.cs`
- KoreNet internal: `KoreS2SIBAN.Module/Services/MT103BuilderService.cs`
- KoreNet internal: `KoreS2SIBAN.Module/Services/SwiftDispatchService.cs`
- KoreNet internal: `KoreS2SIBAN.Module/Services/SLAMonitoringService.cs`
- KoreNet internal: `KoreS2SIBAN.Module/Services/SovereignOnboardingService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-076.*
