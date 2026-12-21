# SovereignActivationServices — Sovereign Activation suite — eleven co-ordinated services that carry the Kore Nation from admission to settlement under a single sovereign envelope

**Publication.** KN-WP-059 · Core Platform · Sovereign Suite
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

SovereignActivationServices is the composite sovereign suite of the
Kore Nation. It is the eleven-service envelope — Approvals.SA,
Bankserv.SA, Cases.SA, Channel.SA, Clearing.SA, Compliance.SA,
GLControl.SA, Payments.SA, Sentinel.SA, Treasury.SA and
VisibilityEngine.SA — that carries a sovereign transaction from
channel admission through approval, screening, settlement, clearing,
posting, treasury coverage, general-ledger control and on-chain
visibility in a single LICK-sealed envelope. Every sovereign
transaction inside the Kore Nation traverses this suite, and no
sovereign transaction settles against the sovereign ledger unless
every one of the eleven services has issued a concurrence on its own
slice of the envelope.

The suite's doctrine is layered quorum. Channel.SA admits the
transaction against a corridor and a counterparty; Approvals.SA
composes the m-of-n approval quorum against the transaction class;
Compliance.SA screens the envelope against the sovereign sanctions,
KYC and regulatory matrix; Sentinel.SA arms the envelope for the
pipeline window and is the single authority that can halt any service
in the suite; Bankserv.SA dispatches to the bank-side rails;
Clearing.SA nets the obligation against the sovereign clearing set;
Payments.SA crystallises the payment-finality record; Treasury.SA
tests nostro coverage and drives corridor liquidity; GLControl.SA
posts the dual-entry record against the sovereign chart of accounts;
VisibilityEngine.SA composes the per-consumer lens; Cases.SA retains
the full evidence pack under the sovereign retention class. The
sovereign operator quorum of the Kore Society Sovereign DAO
Cooperative is accountable for every envelope; Sentinel.SA is armed
for the full pipeline window and logs any concurrence that does not
issue.

The suite is not a replacement for the lower-level Kore Nation
modules; it is the sovereign composition of those modules into one
envelope. Channel.SA consumes KoreID for counterparty binding,
KoreVault for evidence custody and CorridorManagement for corridor
envelopes; Payments.SA consumes PaymentFinality's crystallisation
primitive; Clearing.SA consumes SettlementClearing's netting surface;
GLControl.SA consumes KoreLedger's posting engine. What the suite
adds is the single-envelope discipline — one UETR across all eleven
services, one LICK envelope, one KoreChain anchor on the finality
record, one sovereign posture surfaced to KorePulse — so that a
sovereign transaction of the Kore Nation cannot cross any of the
eleven services without the envelope intact.

This white paper defines, in sovereign institutional terms, the constitutional role of SovereignActivationServices inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *SovereignActivationServices operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

SovereignActivationServices carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Single Sovereign Envelope | One LICK-sealed envelope across all eleven services |
| Layered Quorum | Approvals + Compliance + Sentinel dual-review at every step |
| End-to-End UETR | One UETR from Channel admission to GLControl finality |
| Sentinel-Armed | Sentinel.SA is ARMED for the full pipeline window |
| Evidence-Backed | Cases.SA retains the evidence pack per transaction |
| VisibilityEngine Lens | Per-consumer lens across every state transition |
| Sovereign Finality | Payments.SA → Clearing.SA → GLControl.SA crystallisation chain |

## 3. Scope & Positioning

**SovereignActivationServices is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Single Sovereign Envelope, Layered Quorum, End-to-End UETR, Sentinel-Armed, Evidence-Backed, VisibilityEngine Lens, Sovereign Finality |
| Primary flow | Admit → Approve → Screen → Settle → Post → Visible → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, CorridorManagement, KoreOracle, KoreOrchestrator, LICK |
| Downstream consumers (authoritative sinks) | KoreLedger, KoreReconcile, KoreChain, KoreAudit, RailSync, RegulatoryGateway |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8, CPMI-IOSCO PFMI Principle 9, SWIFT CSP + GPI |

**SovereignActivationServices is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

SovereignActivationServices is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 Channel.SA

**Role.** Sovereign channel admission.

Admits a sovereign transaction from the bank / corporate / retail channel into the suite envelope. Enforces corridor scope, counterparty binding and admission quota against CorridorManagement. Lives in `src/modules/KoreNet.Channel.SA`.

### 4.2 Approvals.SA

**Role.** Sovereign m-of-n approval engine.

Composes the approval quorum against the transaction class and the sovereign approval matrix. Holds the envelope until every required signer has signed; unsigned approvals fail the envelope. Lives in `src/modules/KoreNet.Approvals` with SA integration through the suite host.

### 4.3 Compliance.SA

**Role.** Sovereign compliance gate.

Screens the envelope against the sovereign sanctions list, the KYC matrix and the regulatory classification of the corridor. A compliance hit holds the envelope and opens a Cases.SA record; compliance clear advances to settlement. Lives in `src/modules/KoreNet.Compliance.SA`.

### 4.4 Sentinel.SA

**Role.** Sovereign suite sentinel.

Armed for the full pipeline window. Concurs every service's advance, dual-reviews any envelope that crosses a posture boundary and is the single authority that can halt any service in the suite. Lives in `src/modules/KoreNet.Sentinel.SA`.

### 4.5 Bankserv.SA

**Role.** Sovereign bank-rail dispatcher.

Dispatches the transaction to the bank-side rail under the sovereign envelope — ISO 20022 on the cross-border rails, Bankserv SAMOS on the domestic rail, RTGS on the high-value rail. Lives in `src/modules/KoreNet.Bankserv.SA`.

### 4.6 Clearing.SA

**Role.** Sovereign clearing-engine slice.

Nets the obligation against the sovereign clearing set — bilateral and multilateral — and surfaces the participant's running exposure envelope. Couples to SettlementClearing's clearing primitive. Lives in `src/modules/KoreNet.Clearing.SA`.

### 4.7 Payments.SA

**Role.** Sovereign payment-finality slice.

Crystallises the payment-finality record under the sovereign envelope. Couples to the PaymentFinality primitive and binds the crystallisation record to the suite's envelope hash. Lives in `src/modules/KoreNet.Payments.SA`.

### 4.8 Treasury.SA

**Role.** Sovereign treasury slice.

Tests nostro coverage against the corridor's counterparty account, reserves corridor liquidity and holds the envelope if coverage is insufficient. Couples to NostroManagement's coverage surface. Lives in `src/modules/KoreNet.Treasury.SA`.

### 4.9 GLControl.SA

**Role.** Sovereign general-ledger-control slice.

Posts the dual-entry record against the sovereign chart of accounts under the envelope's UETR. Couples to KoreLedger's posting engine; a posting that cannot balance holds the envelope and opens a Cases.SA record. Lives in `src/modules/KoreNet.GLControl.SA`.

### 4.10 VisibilityEngine.SA

**Role.** Sovereign per-consumer lens.

Composes the per-consumer lens on the envelope — corridor-scoped for the counterparty, participant-scoped for the peer bank, regulator-scoped for RegulatoryGateway, sovereign-scoped for KoreAudit. Lives in `src/modules/KoreNet.VisibilityEngine.SA`.

### 4.11 Cases.SA

**Role.** Sovereign case and evidence archive.

Retains the full evidence pack — channel-admission envelope, approvals quorum, compliance screen, Sentinel concurrence, payment-finality record, GLControl posting, VisibilityEngine lens, Treasury coverage — under the sovereign retention class. Lives in `src/modules/KoreNet.Cases`.

### 4.99 Operational Flow

The canonical operational flow of SovereignActivationServices is:

**Admit → Approve → Screen → Settle → Post → Visible → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

SovereignActivationServices exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Admit a sovereign transaction through the suite (gRPC)

```proto
rpc AdmitToSuite(SuiteAdmission) returns (SuiteReceipt);
rpc GetSuiteEnvelope(UetrRequest) returns (SuiteEnvelope);

message SuiteAdmission {
  string uetr = 1;                                 // 36-char alphanumeric, no hyphens
  string channel = 2;                              // CHANNEL_CORP | CHANNEL_RETAIL | CHANNEL_BANK
  string corridor = 3;                             // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk
  string counterparty_kid = 4;                    // KoreID of the counterparty
  Money amount = 5;
  string approval_class = 6;                       // SA_CLASS_A | SA_CLASS_B | SA_CLASS_C
  string corridor_envelope_ref = 7;                // CorridorManagement envelope handle
}

message SuiteReceipt {
  string uetr = 1;
  SuiteState state = 2;                            // ADMITTED | APPROVING | SCREENING | SETTLING | POSTING | CRYSTALLISED
  string envelope_hash = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp crystallised_at = 5;
}

message SuiteEnvelope {
  string uetr = 1;
  string channel_record_hash = 2;
  string approvals_quorum_hash = 3;
  string compliance_screen_hash = 4;
  string sentinel_concurrence_hash = 5;
  string bankserv_dispatch_hash = 6;
  string clearing_netting_hash = 7;
  string payments_crystallisation_hash = 8;
  string treasury_coverage_hash = 9;
  string glcontrol_posting_hash = 10;
  string visibility_lens_hash = 11;
  string cases_retention_hash = 12;
  string korechain_anchor = 13;
}
```

### 5.2 Compose an approval quorum envelope (JSON)

```json
POST /v1/sa/approvals/quorum
Authorization: Bearer <approvals-sa-token>

{
  "uetr": "7b0e2c5a8f3d1b4e6a9c0f2d5b7e1a3c4d6f",
  "approval_class": "SA_CLASS_A",
  "required_signers": 3,
  "total_signers": 5,
  "signers": [
    {"signer_kid": "kid:sa_ops_a", "sig": "bls:0x2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a8c0e2b4d6f0a2c4e6b8d0f3a5c7e"},
    {"signer_kid": "kid:sa_ops_b", "sig": "bls:0x9e0a2c4b6d8f1e3c5a7b9d0f2c4e6a8b0c2d4f6e8a0c2b4d6f8a0c2e4b6d8f0a"},
    {"signer_kid": "kid:sa_treasury_a", "sig": "bls:0x4b8c1e3a5f7b9d0c2e4a6b8d0f2e4a6c8b0d2f4a6c8e0b2d4f6a8c0e2b4d6f8a"}
  ],
  "lick_seal": "hmacsha256:0xb9a40c2d4f6e8a1c3b5d7f9a0c2e4b6d8a0c2e4b6d8f0a2c4e6b8d0f3a5c7e9b"
}
```

### 5.3 SA envelope lookup by UETR (CLI)

```bash
sa-suite search-uetr \
    --uetr 7b0e2c5a8f3d1b4e6a9c0f2d5b7e1a3c4d6f \
    --include-approvals \
    --include-sentinel \
    --include-cases \
    --include-anchor \
    --report /var/evidence/sa/envelope_lookup.json
```

## 6. Security & Compliance

Security in SovereignActivationServices is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered suite envelope between services | The suite envelope is hashed at Channel.SA admission and rehashed at every service transition; any alteration produces a different hash and fails the next service's admission check. |
| Spoofing | Forged service concurrence | Each service signs its concurrence with a service-scoped BLS key bound to the sovereign operator quorum; unbound concurrences fail Sentinel.SA's dual-review surface. |
| Repudiation | Counterparty denies a settled envelope | Every envelope carries the suite's UETR, each of the eleven service concurrences and the KoreChain anchor; repudiation requires breaking eleven independent BLS signatures and the KoreChain anchor. |
| Information Disclosure | Leak of intra-envelope state to wrong lens | VisibilityEngine.SA is the single authority for envelope lens composition; cross-lens reads are denied by KoreVault scope and by Cases.SA retention-class policy. |
| Elevation of Privilege | Attempt to crystallise without dual-review | Payments.SA refuses to crystallise unless Sentinel.SA has issued its concurrence, Compliance.SA has cleared the envelope and Approvals.SA's quorum is complete; the crystallisation is mechanically impossible otherwise. |
| Denial of Service | Suite-pipeline saturation | Pipeline is bulkheaded per service with KEDA-driven scaling; saturation in one service does not block others and is escalated through Sentinel.SA for operator attention. |

### 6.2 Cryptographic Primitives

- BLS threshold signatures on every service concurrence
- HMAC-SHA256 LICK seals on the suite envelope at every service transition
- SHA-256 canonical hash on every crystallised envelope anchored on KoreChain
- TLS 1.3 mutual authentication on every service endpoint in the suite
- KoreID-bound counterparty signatures on Channel.SA admission envelopes

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 | Settlement finality |
| CPMI-IOSCO PFMI Principle 9 | Money settlements |
| SWIFT CSP + GPI | End-to-end payment transparency and security |
| FATF Recommendation 16 | Wire transfer originator and beneficiary information |
| POPIA / GDPR Article 5 | Lawfulness, fairness and minimisation of processing |
| SARB Directive NPS 1 / 2 | Domestic and cross-border payment integrity |
| SOC 2 Type II | Operational controls across the activation suite |
| ISO 27001 Annex A.12 / A.13 / A.14 | Operations, communications and secure development |

### 6.4 Fail-Closed Posture

SovereignActivationServices is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

SovereignActivationServices is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| End-to-end envelope latency p99 | ≤ 2.4 s | Channel admit → GLControl finality |
| Approvals dual-review | 100% | every action carries m-of-n quorum |
| Sentinel concurrence | 100% | Sentinel.SA concurs before crystallisation |
| Envelope integrity | 100% | single LICK envelope across all 11 services |
| Cases retention integrity | 100% | every envelope retained in Cases.SA |

### 7.2 Runbook Triggers

- **Compliance hit on the envelope.** Compliance.SA screen returns a sanctions / KYC / regulatory match; the envelope is held at Compliance.SA; Cases.SA opens a case record; the sovereign compliance quorum reviews; RegulatoryGateway composes a regulator disclosure if the match is confirmed; the envelope is resumed or cancelled by the compliance decision.
- **Approvals quorum lapse.** Approvals.SA cannot complete the m-of-n quorum within the envelope's quorum window; the envelope is held; Cases.SA opens a case; the sovereign operator quorum reconvenes; the quorum refreshes or the envelope is cancelled under a cancellation attestation.
- **Sentinel concurrence refused.** Sentinel.SA refuses concurrence at any point in the pipeline; the envelope is halted by Sentinel.SA's authority; the refusal is LICK-sealed and a Cases.SA record opens; remediation runs under a quorum-signed remediation envelope; Sentinel.SA re-evaluates and either concurs or the envelope remains halted.
- **Treasury coverage shortfall.** Treasury.SA detects nostro-coverage shortfall against the corridor counterparty account; the envelope is held; NostroManagement composes a coverage top-up; the envelope is resumed once coverage is restored under the sovereign coverage envelope.
- **GLControl posting imbalance.** GLControl.SA detects a dual-entry posting that does not balance; the envelope is held; Cases.SA opens a case; KoreLedger's balance is re-walked; the imbalance is remediated under a signed remediation envelope; the posting re-executes to signed balance.

### 7.3 Observability Surface

- KorePulse signals: `sa.channel.admitted`, `sa.approvals.composed`, `sa.compliance.cleared`, `sa.sentinel.concurred`, `sa.bankserv.dispatched`, `sa.clearing.netted`, `sa.payments.crystallised`, `sa.treasury.covered`, `sa.glcontrol.posted`, `sa.visibility.lensed`, `sa.cases.retained`.
- Metrics: `envelope_latency_ms`, `approvals_quorum_completion_pct`, `compliance_clear_rate`, `sentinel_concurrence_rate`, `glcontrol_posting_balance_pct`, `cases_retention_rate`.
- Traces: channel → approvals → compliance → sentinel → bankserv → clearing → payments → treasury → glcontrol → visibility → cases.
- Dashboards: SA Envelope Funnel, Sentinel Concurrence Board, Cases Retention Coverage, Approvals Quorum Health, Envelope Integrity Status.
- Per-envelope UETR in structured logs across every one of the eleven services.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Channel admission envelope | Corridor-bound admission record |
| Approvals quorum envelope | m-of-n BLS-signed approval record |
| Compliance clearance | Sanctions / KYC / regulatory screen record |
| Sentinel concurrence | Sentinel.SA BLS concurrence on envelope |
| Payments crystallisation | Payment-finality crystallised record |
| GLControl posting hash | Dual-entry posting anchored on KoreChain |
| Cases evidence pack | Full evidence retention per envelope |

## 8. Deployment Footprint

The production footprint of SovereignActivationServices is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — sa-suite namespace |
| Namespace | sa-suite-prod |
| Runtime | .NET 10 (`KoreNet.Channel.SA.Host`, `KoreNet.Approvals.Host`, `KoreNet.Compliance.SA.Host`, `KoreNet.Sentinel.SA.Host`, `KoreNet.Bankserv.SA.Host`, `KoreNet.Clearing.SA.Host`, `KoreNet.Payments.SA.Host`, `KoreNet.Treasury.SA.Host`, `KoreNet.GLControl.SA.Host`, `KoreNet.VisibilityEngine.SA.Host`, `KoreNet.Cases.Host`) |
| Container image | kmsacr.azurecr.io/sa-suite:v1.0.0-gd41a27e94c49 |
| Replica topology | 6 channel / 4 approvals / 6 compliance / 4 sentinel / 6 bankserv / 4 clearing / 8 payments / 4 treasury / 6 glcontrol / 4 visibility / 4 cases |
| Resource footprint (per replica) | 4 vCPU / 8Gi per SA service; HSM-backed pod for Sentinel.SA and Approvals.SA quorum signing |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

SovereignActivationServices holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Counterparty + signer identity |
| KoreVault | Evidence and key custody |
| CorridorManagement | Corridor envelope at Channel.SA admission |
| KoreOracle | Sanctions and reference data for Compliance.SA |
| KoreOrchestrator | Bank connector discovery at Bankserv.SA |
| LICK | Envelope sealing across all 11 services |
| PaymentFinality | Crystallisation primitive for Payments.SA |
| SovereignEscrow | Contingent-release coupling for Payments.SA |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | GLControl.SA posting |
| KoreReconcile | Clearing.SA reconciliation input |
| KoreChain | Envelope anchor at crystallisation |
| KoreAudit | Cases.SA long-term retention |
| RailSync | Bankserv.SA rail UV plane |
| RegulatoryGateway | VisibilityEngine.SA regulator lens |
| OmniView | Envelope visibility surface |
| Sentinel | Sentinel.SA couples to parent Sentinel surface |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of SovereignActivationServices. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Single Sovereign Envelope | A standing sovereign commitment of SovereignActivationServices — one lick-sealed envelope across all eleven services. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Layered Quorum | A standing sovereign commitment of SovereignActivationServices — approvals + compliance + sentinel dual-review at every step. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| End-to-End UETR | A standing sovereign commitment of SovereignActivationServices — one uetr from channel admission to glcontrol finality. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sentinel-Armed | A standing sovereign commitment of SovereignActivationServices — sentinel.sa is armed for the full pipeline window. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence-Backed | A standing sovereign commitment of SovereignActivationServices — cases.sa retains the evidence pack per transaction. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| VisibilityEngine Lens | A standing sovereign commitment of SovereignActivationServices — per-consumer lens across every state transition. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Finality | A standing sovereign commitment of SovereignActivationServices — payments.sa → clearing.sa → glcontrol.sa crystallisation chain. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of SovereignActivationServices. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Approve | A declared step in the canonical operational flow of SovereignActivationServices. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Screen | A declared step in the canonical operational flow of SovereignActivationServices. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of SovereignActivationServices. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Post | A declared step in the canonical operational flow of SovereignActivationServices. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Visible | A declared step in the canonical operational flow of SovereignActivationServices. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of SovereignActivationServices. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within SovereignActivationServices. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreorchestrator | A versioned, signed, policy-bound interface with koreorchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by SovereignActivationServices falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in SovereignActivationServices is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

SovereignActivationServices is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

SovereignActivationServices operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by SovereignActivationServices produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'sovereign-activation-services' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by SovereignActivationServices in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered suite envelope between services

**Adversary intent.** An actor attempts the following against SovereignActivationServices: altered suite envelope between services. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** The suite envelope is hashed at Channel.SA admission and rehashed at every service transition; any alteration produces a different hash and fails the next service's admission check.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sovereign-activation-services.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged service concurrence

**Adversary intent.** An actor attempts the following against SovereignActivationServices: forged service concurrence. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Each service signs its concurrence with a service-scoped BLS key bound to the sovereign operator quorum; unbound concurrences fail Sentinel.SA's dual-review surface.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sovereign-activation-services.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a settled envelope

**Adversary intent.** An actor attempts the following against SovereignActivationServices: counterparty denies a settled envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every envelope carries the suite's UETR, each of the eleven service concurrences and the KoreChain anchor; repudiation requires breaking eleven independent BLS signatures and the KoreChain anchor.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.sovereign-activation-services.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing SovereignActivationServices from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in SovereignActivationServices. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to SovereignActivationServices over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

SovereignActivationServices performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Approve.**

SovereignActivationServices performs the `approve` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Screen.**

SovereignActivationServices performs the `screen` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Settle.**

SovereignActivationServices performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Post.**

SovereignActivationServices performs the `post` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**6. Visible.**

SovereignActivationServices performs the `visible` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**7. Attest.**

SovereignActivationServices performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for SovereignActivationServices are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-SA-01 | Envelope crosses a service boundary with altered payload | Catastrophic | Envelope is canonical-hashed at every service transition; mismatch fails the next service's admission; residual Low. |
| RR-SA-02 | Sentinel.SA concurrence forgery | Catastrophic | Sentinel.SA signs with a service-scoped BLS key under the sovereign quorum-rotation policy; unbound concurrences fail dual-review; residual Low. |
| RR-SA-03 | Approvals.SA quorum starvation | High | Approvals quorum window + sovereign quorum-refresh policy + Cases.SA case record; residual Medium. |
| RR-SA-04 | Compliance.SA screen bypass attempt | Catastrophic | Payments.SA refuses to crystallise without a signed compliance clearance hash; residual Low. |
| RR-SA-05 | Cases.SA retention gap | High | Cases.SA retention is anchored on KoreChain and surfaced to KoreAudit; retention gaps open a Sentinel incident and are repaired under a signed remediation envelope; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| End-to-end envelope latency p99 | ≤ 2.4 s | Channel admit → GLControl finality |
| Approvals dual-review | 100% | every action carries m-of-n quorum |
| Sentinel concurrence | 100% | Sentinel.SA concurs before crystallisation |
| Envelope integrity | 100% | single LICK envelope across all 11 services |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- CPMI-IOSCO PFMI Principle 9 — Money settlements
- SWIFT CSP + GPI — End-to-end payment transparency and security
- FATF Recommendation 16 — Wire transfer originator and beneficiary information
- POPIA / GDPR Article 5 — Minimisation and lawfulness of processing
- SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity
- ISO 27001 Annex A.12 / A.13 / A.14 — Operations, communications and secure development
- SOC 2 Type II — Operational controls across the SA suite
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `src/modules/KoreNet.Channel.SA`
- KoreNet internal: `src/modules/KoreNet.Approvals`
- KoreNet internal: `src/modules/KoreNet.Compliance.SA`
- KoreNet internal: `src/modules/KoreNet.Sentinel.SA`
- KoreNet internal: `src/modules/KoreNet.Bankserv.SA`
- KoreNet internal: `src/modules/KoreNet.Clearing.SA`
- KoreNet internal: `src/modules/KoreNet.Payments.SA`
- KoreNet internal: `src/modules/KoreNet.Treasury.SA`
- KoreNet internal: `src/modules/KoreNet.GLControl.SA`
- KoreNet internal: `src/modules/KoreNet.VisibilityEngine.SA`
- KoreNet internal: `src/modules/KoreNet.Cases`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-059.*
