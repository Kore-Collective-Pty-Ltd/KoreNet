# InternationalReceptors — Sovereign inbound and outbound international fund receptors — port-managed admission and compliance-gated delivery across cross-border corridors

**Publication.** KN-WP-061 · Core Platform · Cross-Border Receptors
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

InternationalReceptors is the sovereign inbound and outbound fund
receptor of the Kore Nation. It is the module that owns the port-
managed admission of international funds into the Kore Nation and
the debited delivery of international funds out of the Kore Nation
across the sovereign cross-border corridor set. Every inbound leg
and every outbound leg of an international corridor is admitted,
screened, credited, debited and delivered through this module under
the sovereign compliance gate — no international corridor flow
reaches the sovereign ledger without traversing the receptor, and no
outbound delivery issues until the corresponding debit has been
confirmed against the corridor's counterparty account.

Receptor ports are the sovereign-governed admission surface. A port
is provisioned under a quorum-signed envelope against a specific
corridor and a specific counterparty; ports outside the
quorum-provisioned set are refused at pre-flight. The port's posture
is surfaced to KorePulse continuously — admission rate, compliance
hit-rate, delivery latency, reversal rate — and the port's evidence
retention class is dictated by RegulatoryGateway. A port that
crosses its posture envelope is demoted automatically and the
demotion is escalated through Sentinel; a port that is compromised
on the bank side is frozen pending sovereign operator review. The
receptor is the single point at which a cross-border corridor breaks
the sovereign boundary, and the discipline of that boundary is
absolute.

InternationalReceptors is paired with KoreID (counterparty
identity), KoreVault (evidence custody), Sentinel (screening and
escalation), RailSync (corridor UV plane), KoreLedger (posting),
CorridorManagement (corridor envelopes), RegulatoryGateway
(disclosure) and PaymentFinality (crystallisation of the corridor
leg). It consumes OnOffRamp only where the counterparty requires a
ramp leg; it consumes FX only where the corridor leg requires a
rate-envelope quote. It operates under the Kore Society Sovereign
DAO Cooperative's cross-border receptor mandate, with the Sovereign
Operator accountable for port integrity, compliance-gate discipline
and debited-delivery continuity.

This white paper defines, in sovereign institutional terms, the constitutional role of InternationalReceptors inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *InternationalReceptors operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

InternationalReceptors carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Port-Managed Admission | Receptor ports quorum-provisioned and posture-aware |
| Compliance Gate | Every inbound leg passes the sovereign compliance gate |
| Debited Delivery | Outbound leg settles only once the debit is confirmed |
| Corridor-Bound | Receptor scope is corridor + counterparty, never global |
| Evidence Envelope | Per-leg sanctions / source / destination evidence retained |
| APO Gated Release | Inbound value released only at APO SPENDABLE |
| KoreChain Anchor | Every receptor leg anchored on KoreChain before delivery |

## 3. Scope & Positioning

**InternationalReceptors is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Port-Managed Admission, Compliance Gate, Debited Delivery, Corridor-Bound, Evidence Envelope, APO Gated Release, KoreChain Anchor |
| Primary flow | Admit → Screen → Credit → Debit → Deliver → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, Sentinel, KoreOracle, CorridorManagement, FX |
| Downstream consumers (authoritative sinks) | KoreLedger, RailSync, KoreChain, KoreAudit, RegulatoryGateway, PaymentFinality |
| Regulatory classification | FATF Recommendations 10, 11, 16, CPMI-IOSCO PFMI Principle 10, SWIFT CSP + GPI |

**InternationalReceptors is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

InternationalReceptors is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ReceptorPortManagerService

**Role.** Sovereign receptor-port surface.

Owns the provisioning, posture-tracking and demotion of every receptor port under the quorum-signed port envelope. Lives in `InternationalReceptors.Module/Services/ReceptorPortManagerService.cs` and refuses any port outside the quorum-provisioned set.

### 4.2 InboundFundReceptorService

**Role.** Sovereign inbound receptor.

Admits inbound international funds, drives the compliance gate, credits the sovereign counterparty account and composes the inbound evidence envelope. Lives in `InternationalReceptors.Module/Services/InboundFundReceptorService.cs`.

### 4.3 OutboundFundReceptorService

**Role.** Sovereign outbound receptor.

Admits outbound international funds, confirms the debit against the corridor counterparty account, drives the cross-border rail leg and delivers the funds under the debited-delivery doctrine. Lives in `InternationalReceptors.Module/Services/OutboundFundReceptorService.cs`.

### 4.4 ComplianceGateService

**Role.** Sovereign compliance-gate surface.

Screens every inbound leg against the sovereign sanctions list, the KYC matrix and the corridor's regulatory classification. Holds a leg on a compliance hit and opens a Cases.SA record; compliance clear advances to credit.

### 4.5 DebitedDeliveryService

**Role.** Outbound-leg debit governor.

Confirms the debit against the corridor counterparty account before any outbound delivery issues; a debit that cannot be confirmed holds the leg and escalates through Sentinel. The outbound leg is never delivered before debit confirmation.

### 4.6 CorridorPostureBinder

**Role.** Corridor-posture enforcement.

Binds every receptor leg against the corridor's live posture, admission quota, compliance-hit envelope and delivery-latency envelope. A leg that crosses any envelope holds and is surfaced to KorePulse continuously.

### 4.7 ReceptorUetrBinder

**Role.** UETR-indexed leg lookup.

Exposes the authoritative UETR-indexed lookup surface across every inbound and outbound leg. Is the primary handle for OmniView and RegulatoryGateway when reviewing a historical international receptor leg.

### 4.8 EvidenceEnvelopeComposer

**Role.** Per-leg evidence envelope composer.

Composes the per-leg evidence envelope — sanctions screen, source-of-funds proof for inbound, destination-of-funds proof for outbound, debit-confirmation for outbound, KoreChain anchor — under the sovereign retention class dictated by RegulatoryGateway.

### 4.9 ReceptorAnchorService

**Role.** KoreChain per-leg anchor.

Anchors every inbound and outbound leg on KoreChain within the sovereign anchor window; the anchor hash is the consumer-facing evidence handle, the finality boundary and the replay key for audit.

### 4.10 DeliveryRailDispatcher

**Role.** Cross-border rail binder.

Dispatches the outbound leg to the corridor's cross-border rail — ISO 20022 / SWIFT gpi / correspondent-bank path — and binds the dispatch to the leg's UETR and to the corridor's rail schedule. Couples to RailSync's UV plane for visibility.

### 4.99 Operational Flow

The canonical operational flow of InternationalReceptors is:

**Admit → Screen → Credit → Debit → Deliver → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

InternationalReceptors exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Admit inbound and dispatch outbound (gRPC)

```proto
rpc AdmitInboundLeg(InboundRequest) returns (InboundReceipt);
rpc DispatchOutboundLeg(OutboundRequest) returns (OutboundReceipt);
rpc GetReceptorLeg(UetrRequest) returns (ReceptorLeg);

message InboundRequest {
  string uetr = 1;                                 // 36-char alphanumeric
  string receptor_port = 2;                        // provisioned port identifier
  string counterparty_kid = 3;
  string originator_bic = 4;                       // 8-char SWIFT BIC
  Money amount = 5;
  string source_of_funds_ref = 6;                  // KoreVault evidence handle
  string corridor = 7;                             // kn-usd-us | kn-eur-eu | kn-gbp-uk
}

message InboundReceipt {
  string uetr = 1;
  InboundState state = 2;                          // ADMITTED | SCREENING | CREDITED | HELD
  string compliance_screen_hash = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp credited_at = 5;
}

message OutboundRequest {
  string uetr = 1;
  string receptor_port = 2;
  string counterparty_kid = 3;
  string beneficiary_bic = 4;
  Money amount = 5;
  string destination_of_funds_ref = 6;
  string corridor = 7;
  string debit_account = 8;
}

message OutboundReceipt {
  string uetr = 1;
  OutboundState state = 2;                         // ADMITTED | SCREENING | DEBITED | DELIVERED | HELD
  string debit_confirmation_hash = 3;
  string rail_dispatch_hash = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp delivered_at = 6;
}
```

### 5.2 Receptor port provisioning (JSON)

```json
POST /v1/receptors/port
Authorization: Bearer <sovereign-operator-quorum-token>

{
  "receptor_port": "port_us_cb_swift_gpi_prod",
  "corridor": "kn-usd-us",
  "counterparty_kid": "kid:bank_us_citi_citius33",
  "rail_type": "SWIFT_GPI",
  "endpoint": "https://gpi.citi.com/kore/receptor",
  "certificate_fingerprint": "sha256:7a0b2d4f6e8a1c3b5d7f9a0c2e4b6d8a0c2e4b6d8f0a2c4e6b8d0f3a5c7e9b1c",
  "admission_envelope": {
    "daily_count_ceiling": 5000,
    "daily_amount_ceiling_usd": 2500000000,
    "compliance_hit_ceiling_pct": 1
  },
  "evidence_retention_class": "REGULATORY_7Y",
  "quorum_signatures": [
    {"signer_kid": "kid:receptor_ops_a", "sig": "bls:0x4b1c8e2a7f5d9b3c6e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e"},
    {"signer_kid": "kid:receptor_ops_b", "sig": "bls:0xd4a27e94c49b1c8e2a7f5d9b3c6e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f"}
  ]
}
```

### 5.3 Receptor leg lookup by UETR (CLI)

```bash
receptors search-uetr \
    --uetr 5d7f9a0c2e4b6d8a0c2e4b6d8f0a2c4e6b8d \
    --direction inbound \
    --include-evidence \
    --include-anchor \
    --report /var/evidence/receptors/leg_lookup.json
```

## 6. Security & Compliance

Security in InternationalReceptors is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated counterparty on an inbound leg | Every counterparty is bound to a KoreID signer and every inbound leg is validated against the counterparty's corridor-scoped identity; unbound counterparties fail the admission check at the receptor port. |
| Tampering | Altered compliance envelope in flight | The compliance envelope is canonical-hashed at admission by the ComplianceGateService and re-hashed by the DebitedDeliveryService on outbound; any alteration produces a different hash and fails the leg. |
| Repudiation | Counterparty denies an executed outbound leg | Every outbound leg carries the UETR, the debit-confirmation hash, the KoreChain anchor and the rail-side dispatch receipt; repudiation requires producing an alternative anchored record, which does not exist. |
| Information Disclosure | Leak of corridor-specific sanctions evidence | Sanctions evidence is lens-scoped to the sovereign compliance quorum and to RegulatoryGateway; other lenses see only the clearance attestation, not the underlying evidence. |
| Elevation of Privilege | Attempt to deliver before debit confirmation | DebitedDeliveryService fail-closes on any outbound leg whose debit has not been confirmed by the corridor counterparty account; delivery is mechanically impossible without the debit confirmation. |
| Denial of Service | Port flood on the inbound surface | Receptor ports are bulkheaded per corridor and per counterparty with KEDA-driven scaling; sustained flood escalates through Sentinel and the port is demoted automatically if it crosses its admission envelope. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seals on every receptor leg envelope
- BLS threshold signatures on quorum-provisioned receptor ports
- SHA-256 canonical hash on every inbound and outbound leg anchored on KoreChain
- TLS 1.3 mutual authentication on every corridor rail and every bank-side receptor endpoint
- KoreID-bound counterparty signatures on every admission envelope

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FATF Recommendations 10, 11, 16 | Customer due diligence, record-keeping and wire-transfer transparency |
| CPMI-IOSCO PFMI Principle 10 | Physical settlement integrity |
| SWIFT CSP + GPI | Cross-border payment transparency and control |
| POPIA / GDPR Article 5 / 6 | Lawfulness and minimisation of processing |
| SARB Regulation 22 / Excon | Cross-border exchange-control discipline |
| ISO 27001 Annex A.9 / A.13 / A.18 | Access control, communications and compliance |
| SOC 2 Type II | Cross-border receptor integrity controls |
| OFAC / EU / UN Sanctions Lists | Sovereign sanctions-list coverage |

### 6.4 Fail-Closed Posture

InternationalReceptors is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

InternationalReceptors is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Inbound admission p95 | ≤ 1.5 s | intake → compliance-gate clearance |
| Outbound delivery p99 | ≤ 6 s | debit confirmation → beneficiary delivery |
| Compliance hit-rate | 100% | every leg gated, no silent admission |
| Reversal rate | ≤ 0.01% | post-delivery reversals |
| Anchor continuity | 100% | every leg anchored on KoreChain |

### 7.2 Runbook Triggers

- **Compliance hit on inbound leg.** ComplianceGateService returns a match; the inbound leg is held; Cases.SA opens a case; the sovereign compliance quorum reviews; RegulatoryGateway composes a regulator disclosure on confirmed matches; the leg is credited or cancelled under the compliance decision.
- **Debit confirmation lag on outbound leg.** DebitedDeliveryService cannot confirm the debit within the outbound window; the outbound leg is held; the corridor counterparty account is re-polled; the sovereign operator quorum reviews if the lag persists; the outbound leg is never delivered without debit confirmation.
- **Receptor port posture breach.** ReceptorPortManagerService detects a port crossing its admission or compliance-hit envelope; the port is demoted automatically; Sentinel opens an incident; the sovereign operator quorum reviews and re-provisions the port under a fresh quorum-signed envelope or retires the port.
- **Corridor rail failure on dispatch.** DeliveryRailDispatcher cannot dispatch the outbound leg to the corridor rail; the leg is held; RailSync surfaces the rail posture; an alternate rail is selected under the corridor's rail-failover envelope or the leg is unwound under a signed unwind envelope.
- **Sanctions-list refresh.** KoreOracle publishes a refreshed sanctions list; every held inbound leg is re-screened against the refreshed list; additional hits open Cases.SA records; clear legs resume admission under the refreshed envelope.

### 7.3 Observability Surface

- KorePulse signals: `receptor.inbound.admitted`, `receptor.inbound.screened`, `receptor.inbound.credited`, `receptor.outbound.debited`, `receptor.outbound.delivered`, `receptor.leg.held`, `receptor.port.demoted`.
- Metrics: `inbound_admission_latency_ms`, `outbound_delivery_latency_ms`, `compliance_hit_rate`, `reversal_rate`, `port_demotion_count`, `anchor_continuity_pct`.
- Traces: admit → screen → credit → debit → deliver → attest.
- Dashboards: Receptor Port Health, Compliance Funnel, Outbound Delivery Timeline, Reversal Rate Board, Cross-Border Corridor Posture.
- Per-leg UETR and corridor identifier in structured logs across admission, screening, credit, debit and delivery.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-leg sanctions screen | Compliance-gate evidence record |
| Source-of-funds proof on inbound leg | KoreVault-retained evidence envelope |
| Debit-confirmation record on outbound leg | Corridor counterparty account evidence |
| KoreChain anchor per leg | Finality attestation on every receptor leg |

## 8. Deployment Footprint

The production footprint of InternationalReceptors is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — internationalreceptors namespace |
| Namespace | internationalreceptors-prod |
| Runtime | .NET 10 (`InternationalReceptors.Module.csproj`) |
| Container image | kmsacr.azurecr.io/internationalreceptors:v1.0.0-g95bd46a78e6a |
| Replica topology | 6 port-manager / 8 inbound-receptor / 8 outbound-receptor / 6 compliance-gate / 4 debited-delivery / 4 rail-dispatcher / 2 uetr-binder |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per corridor rail endpoint |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

InternationalReceptors holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Counterparty identity on inbound and outbound legs |
| KoreVault | Source-of-funds / destination-of-funds evidence custody |
| Sentinel | Sanctions / KYC screening surface |
| KoreOracle | Refreshed sanctions list + FX mid feed |
| CorridorManagement | Corridor posture + admission quota |
| FX | Rate quotation on corridor legs |
| OnOffRamp | Counterparty ramp leg coupling |
| LICK | Leg envelope sealing |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Inbound credit + outbound debit posting |
| RailSync | Corridor rail UV plane |
| KoreChain | Per-leg anchor |
| KoreAudit | Per-leg evidence retention |
| RegulatoryGateway | Sanctions-confirmed regulator disclosure |
| PaymentFinality | Crystallisation on corridor legs |
| OmniView | Corridor leg visibility surface |
| Sentinel | Port demotion + leg escalation sink |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of InternationalReceptors. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Port-Managed Admission | A standing sovereign commitment of InternationalReceptors — receptor ports quorum-provisioned and posture-aware. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Compliance Gate | A standing sovereign commitment of InternationalReceptors — every inbound leg passes the sovereign compliance gate. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Debited Delivery | A standing sovereign commitment of InternationalReceptors — outbound leg settles only once the debit is confirmed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Corridor-Bound | A standing sovereign commitment of InternationalReceptors — receptor scope is corridor + counterparty, never global. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Envelope | A standing sovereign commitment of InternationalReceptors — per-leg sanctions / source / destination evidence retained. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| APO Gated Release | A standing sovereign commitment of InternationalReceptors — inbound value released only at apo spendable. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Anchor | A standing sovereign commitment of InternationalReceptors — every receptor leg anchored on korechain before delivery. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of InternationalReceptors. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Screen | A declared step in the canonical operational flow of InternationalReceptors. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Credit | A declared step in the canonical operational flow of InternationalReceptors. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Debit | A declared step in the canonical operational flow of InternationalReceptors. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Deliver | A declared step in the canonical operational flow of InternationalReceptors. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of InternationalReceptors. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within InternationalReceptors. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by InternationalReceptors falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in InternationalReceptors is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

InternationalReceptors is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

InternationalReceptors operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by InternationalReceptors produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'internationalreceptors' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by InternationalReceptors in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated counterparty on an inbound leg

**Adversary intent.** An actor attempts the following against InternationalReceptors: fabricated counterparty on an inbound leg. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every counterparty is bound to a KoreID signer and every inbound leg is validated against the counterparty's corridor-scoped identity; unbound counterparties fail the admission check at the receptor port.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.internationalreceptors.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered compliance envelope in flight

**Adversary intent.** An actor attempts the following against InternationalReceptors: altered compliance envelope in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** The compliance envelope is canonical-hashed at admission by the ComplianceGateService and re-hashed by the DebitedDeliveryService on outbound; any alteration produces a different hash and fails the leg.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.internationalreceptors.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies an executed outbound leg

**Adversary intent.** An actor attempts the following against InternationalReceptors: counterparty denies an executed outbound leg. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every outbound leg carries the UETR, the debit-confirmation hash, the KoreChain anchor and the rail-side dispatch receipt; repudiation requires producing an alternative anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.internationalreceptors.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing InternationalReceptors from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in InternationalReceptors. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to InternationalReceptors over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

InternationalReceptors performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Screen.**

InternationalReceptors performs the `screen` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Credit.**

InternationalReceptors performs the `credit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Debit.**

InternationalReceptors performs the `debit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Deliver.**

InternationalReceptors performs the `deliver` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**6. Attest.**

InternationalReceptors performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for InternationalReceptors are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-IR-01 | Outbound delivery before debit confirmation | Catastrophic | DebitedDeliveryService refuses delivery without a signed debit-confirmation hash; delivery is mechanically impossible without it; residual Low. |
| RR-IR-02 | Sanctions-list refresh lag admits a hit | High | KoreOracle pushes refreshed sanctions lists and ComplianceGateService re-screens every held leg; clear legs resume admission, hits open Cases.SA records; residual Low. |
| RR-IR-03 | Port admission-envelope breach | Medium | ReceptorPortManagerService demotes the port on envelope breach; demotion is surfaced to Sentinel and to KorePulse; residual Low. |
| RR-IR-04 | Counterparty impersonation on inbound leg | High | KoreID-bound admission + channel-scoped keying + mutual-TLS on the bank rail; unbound admissions are refused; residual Low. |
| RR-IR-05 | Corridor rail failure during outbound dispatch | Medium | DeliveryRailDispatcher couples to RailSync's rail posture; rail-failover envelope covers alternate rails; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Inbound admission p95 | ≤ 1.5 s | intake → compliance-gate clearance |
| Outbound delivery p99 | ≤ 6 s | debit confirmation → beneficiary delivery |
| Compliance hit-rate | 100% | every leg gated, no silent admission |
| Reversal rate | ≤ 0.01% | post-delivery reversals |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FATF Recommendations 10, 11, 16 — Customer due diligence, record-keeping and wire-transfer transparency
- CPMI-IOSCO PFMI Principle 10 — Physical settlement integrity
- SWIFT CSP + GPI — Cross-border payment transparency
- POPIA / GDPR Article 5 / 6 — Lawfulness and minimisation of processing
- SARB Regulation 22 / Excon — Cross-border exchange-control discipline
- ISO 27001 Annex A.9 / A.13 / A.18 — Access control, communications and compliance
- SOC 2 Type II — Cross-border receptor integrity controls
- OFAC / EU / UN Sanctions Lists — Sovereign sanctions-list coverage
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `InternationalReceptors.Module/Services/ReceptorPortManagerService.cs`
- KoreNet internal: `InternationalReceptors.Module/Services/InboundFundReceptorService.cs`
- KoreNet internal: `InternationalReceptors.Module/Services/OutboundFundReceptorService.cs`
- KoreNet internal: `InternationalReceptors.Module/Services/ComplianceGateService.cs`
- KoreNet internal: `InternationalReceptors.Module/Services/DebitedDeliveryService.cs`
- KoreNet internal: `InternationalReceptors.Module/Models/InternationalReceptorModels.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-061.*
