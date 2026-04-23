# KoreSwiftNet — Sovereign SWIFT Alliance corridor connector with MT and CBPR+ translation

**Publication.** KN-WP-031 · Core Platform · SWIFT Gateway
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreSwiftNet is the Kore Nation's sovereign attachment to the SWIFT
network. It operates the platform's Alliance Lite2 connectivity,
maintains its RMA relationships with correspondent counterparties, and
provides the canonical MT ⇄ MX translation surface for inbound and
outbound messages. The module holds the platform's Local Authentication
Unit (LAU) signing discipline and ensures that every outbound message
leaves with a valid LAU signature, a sovereign UETR, and a correspondent
RMA authorisation on record. Inbound messages are LAU-verified and
UETR-normalised before the rest of the platform sees them.

The doctrinal posture of KoreSwiftNet is *SWIFT is a transit plane, not
a truth plane*. Business state arriving on an `MT103`, an `MT202COV` or
a `pacs.008` is lifted immediately into KoreNet's canonical
representation (driven by `KoreISO20022` and RailSync) and written into
KoreOrchestrator sagas from there. Conversely, outbound dispatch is
composed entirely from KoreNet's canonical state and rendered through
the CBPR+ pipeline before KoreSwiftNet signs and transmits. No module
downstream of the SWIFT surface ever reads raw SWIFT messages as
authority.

KoreSwiftNet is operationally paired with KoreISO20022 (wire-format
core), KoreOrchestrator (saga orchestration),
KoreSettlement (finality declaration) and GBCC (correspondent
relationship management). Its availability is the availability of the
SWIFT corridor for the platform: during a KoreSwiftNet outage,
KoreOrchestrator is architected to route alternate corridors
(KoreBridge, BankServ, card rails) where the commercial envelope
permits, and to hold-and-retry where it does not. The module never
falls back from MX to MT, or from MT to a legacy format, without a
signed equivalence attestation emitted by `KoreISO20022`'s
`MxMtEquivalenceAttestor`.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreSwiftNet inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreSwiftNet operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreSwiftNet carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Alliance Lite2 Channel | Sovereign SWIFTNet attachment |
| MT ⇄ MX Translation | ISO 20022 CBPR+ canonical shapes |
| LAU Enforcement | Local Authentication Unit signatures |
| UETR Propagation | Canonical identifier on every message |
| RMA Gate | Counterparty authorisation verified |
| Universal Orchestration | Pairs with KoreOrchestrator sagas |

## 3. Scope & Positioning

**KoreSwiftNet is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Alliance Lite2 Channel, MT ⇄ MX Translation, LAU Enforcement, UETR Propagation, RMA Gate, Universal Orchestration |
| Primary flow | Accept → Translate → Sign (LAU) → Transmit → Evidence |
| Upstream dependencies (authoritative sources) | KoreOrchestrator, KoreISO20022, GBCC, Sentinel, LICK |
| Downstream consumers (authoritative sinks) | KoreOrchestrator, KoreSettlement, RailSync, KoreAudit, Stablecoin |
| Regulatory classification | SWIFT CSP / CSCF 2025, ISO 20022 CBPR+, Wolfsberg Correspondent Banking Principles |

**KoreSwiftNet is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreSwiftNet is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 SwiftNetGatewayService

**Role.** Alliance Lite2 connectivity surface.

Maintains the platform's SWIFTNet attachment, the session lifecycle, the reconnect discipline and the per-counterparty RMA state. Every outbound message leaves through this gateway; every inbound message is captured here before KoreISO20022 normalisation.

### 4.2 SwiftAllianceLite2Service

**Role.** Alliance Lite2 client orchestration.

Drives the Alliance Lite2 runtime — LAU signing session, HSM key usage, IPsec tunnel health — and exposes a well-typed .NET surface to the rest of the module. Isolates the rest of KoreNet from Alliance Lite2 version drift.

### 4.3 UniversalOrchestrationService

**Role.** Saga bridge to KoreOrchestrator.

Translates inbound SWIFT events into saga steps that KoreOrchestrator can advance, and composes outbound saga decisions into MX / MT dispatches. Runs with the corridor's purpose code and regulatory posture in scope.

### 4.4 StablecoinInteractionService

**Role.** SWIFT ⇄ Stablecoin corridor bridge.

Couples SWIFT-rail finality events with Stablecoin mint / burn actions when a corridor's settlement envelope requires it (e.g. tokenised deposit corridor into a regulated counterparty). Preserves the SWIFT-side UETR through to the on-chain action.

### 4.5 KoreSwiftNetUetrSearchService

**Role.** SWIFT-message UETR index.

UETR-keyed index over every SWIFT message the platform has processed, with inbound and outbound pointers into KoreOrchestrator saga ids. Used by regulator handover packs and by KoreReconcile for SWIFT-leg provenance.

### 4.6 MtMxTranslator

**Role.** Lossless MT ⇄ MX translation.

Executes bidirectional translation between MT (MT103, MT202, MT202COV, MT900/910, MT940/950) and the CBPR+ MX envelopes, using KoreISO20022's canonical schemas. Round-trip equivalence is attested and anchored.

### 4.7 LauSigner

**Role.** Local Authentication Unit signer.

Signs every outbound message with the platform's LAU key held in Azure Dedicated HSM and verifies every inbound message's LAU signature. A verification failure halts processing at ingress.

### 4.8 RmaGate

**Role.** Correspondent authorisation gate.

Verifies the active RMA relationship with each counterparty BIC before dispatch and on every inbound message. Inserts into a sovereign-governed RMA register anchored on KoreChain.

### 4.9 CbprPlusValidator

**Role.** ISO 20022 CBPR+ schema gate.

Validates outbound MX envelopes against CBPR+ schema and business-rule constraints through KoreISO20022 before SwiftNetGatewayService will dispatch. No validation bypass path exists.

### 4.99 Operational Flow

The canonical operational flow of KoreSwiftNet is:

**Accept → Translate → Sign (LAU) → Transmit → Evidence**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreSwiftNet exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Outbound MT103 dispatch (internal)

```json
POST /v1/swift/dispatch
Authorization: Bearer <koreid-token>

{
  "uetr": "97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11",
  "corridor_id": "ZA-USD-CBPR",
  "format": "MT103",
  "sender_bic": "KOREZAJJXXX",
  "receiver_bic": "CHASUS33XXX",
  "amount": {"currency": "USD", "minor_units": "5000000000"},
  "value_date": "2026-04-19",
  "purpose_code": "SUPP",
  "cbpr_equivalence_attestation_id": "att_01HQY...",
  "beneficiary": {
    "account": "GB82WEST12345698765432",
    "name": "Counterparty A"
  }
}
```

### 5.2 Inbound pacs.008 handoff (CBPR+)

```xml
<FIToFICstmrCdtTrf>
  <GrpHdr>
    <MsgId>PACS008-97ddef1a57b54a3d9e2b9b0c4f8b7a11</MsgId>
    <CreDtTm>2026-04-19T08:00:12Z</CreDtTm>
    <NbOfTxs>1</NbOfTxs>
    <SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf>
  </GrpHdr>
  <CdtTrfTxInf>
    <PmtId>
      <UETR>97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11</UETR>
      <InstrId>INST-ZA-0419-0001</InstrId>
    </PmtId>
    <IntrBkSttlmAmt Ccy="USD">50000.00</IntrBkSttlmAmt>
    <IntrBkSttlmDt>2026-04-19</IntrBkSttlmDt>
  </CdtTrfTxInf>
</FIToFICstmrCdtTrf>
```

### 5.3 LAU verification failure (KorePulse)

```yaml
event: swift.lau.failure
emitted_at: 2026-04-19T08:01:42Z
message_id: PACS008-97ddef1a57b54a3d9e2b9b0c4f8b7a11
direction: inbound
reason: signature_invalid
lau_certificate_thumbprint: 0x7f12...9a
sender_bic: CHASUS33XXX
```

## 6. Security & Compliance

Security in KoreSwiftNet is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Inbound message without valid LAU signature | LauSigner rejects inbound messages with invalid or missing LAU signatures; rejection is logged and escalated to Sentinel. |
| Tampering | In-transit message modification | LAU signatures cover the canonical message body; tampering invalidates the signature and halts processing. |
| Repudiation | Counterparty denies sending an inbound message | SWIFT's own attestation + LAU verification + KoreChain-anchored inbound record prevents repudiation. |
| Elevation of Privilege | Dispatch without CBPR+ validation | CbprPlusValidator sits architecturally between composition and transmission; no dispatch path bypasses validation. |
| Denial of Service | SWIFTNet attachment flooding | Per-session backpressure + reconnect discipline + alternate-corridor routing through KoreOrchestrator when feasible. |
| Information Disclosure | Message content leakage in operator tooling | Operator consoles redact PII and amount above sovereign thresholds; full content requires entitlement + LICK-signed access request. |
| Spoofing | Fake RMA authorisation claim | RmaGate maintains the authoritative RMA register anchored on KoreChain; unregistered counterparties are rejected regardless of claim. |

### 6.2 Cryptographic Primitives

- LAU signatures on every inbound and outbound message (SWIFT-native)
- HMAC-SHA256 LICK envelopes within KoreNet
- IPsec tunnels between KoreSwiftNet and the Alliance Lite2 runtime
- HSM-backed key material for LAU signing (Azure Dedicated HSM)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| SWIFT CSP / CSCF 2025 | Customer Security Controls Framework |
| ISO 20022 CBPR+ | pacs / pain / camt canonical shapes |
| Wolfsberg Correspondent Banking Principles | Correspondent governance |
| FATF Rec. 16 | Wire transfer accompanying information |

### 6.4 Fail-Closed Posture

KoreSwiftNet is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreSwiftNet is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Inbound LAU verify p99 | ≤ 50 ms | per message |
| Outbound LAU sign p99 | ≤ 80 ms | per message |
| Translation round-trip p99 | ≤ 120 ms | MT/MX per message |
| Corridor availability | ≥ 99.95% | per SWIFTNet attachment |
| UETR outbound propagation | 100% | per dispatch |

### 7.2 Runbook Triggers

- **SWIFTNet attachment outage.** Reconnect via Alliance Lite2 failover session; hold outbound queue; alert GBCC to inform correspondents; evaluate alternate corridor.
- **LAU verify failure.** Reject inbound; escalate to Sentinel; contact counterparty bank for re-send with corrected LAU.
- **CBPR+ validation failure.** Return diagnostic to KoreOrchestrator saga; do not dispatch; surface to corridor operations if pattern.
- **MX→MT fallback request.** Verify MxMtEquivalenceAttestor clearance; refuse without; anchor refusal.
- **RMA register update.** Require governance quorum; anchor the register change on KoreChain; propagate to RmaGate.

### 7.3 Observability Surface

- KorePulse signals: `swift.inbound.received`, `swift.outbound.dispatched`, `swift.lau.failure`, `swift.cbpr.validation.failure`.
- Metrics: `lau_verify_latency_ms`, `lau_sign_latency_ms`, `translation_latency_ms`, `corridor_availability`.
- Per-message UETR, LAU status, translation attestation, dispatch id in structured logs.
- Traces: ingress-to-dispatch spans.
- Dashboards: SWIFT Corridor Health, LAU Status, CBPR+ Validation.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-message LAU signature record | Persisted with message body hash |
| Per-message MT/MX equivalence attestation | Where applicable, KoreChain-anchored |
| Per-corridor RMA register | Anchor history on KoreChain |
| Regulator handover packs | Composed from message store on request |

## 8. Deployment Footprint

The production footprint of KoreSwiftNet is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreswiftnet namespace |
| Namespace | koreswiftnet-prod |
| Runtime | .NET 10 + Alliance Lite2 client + HSM-backed LAU |
| Container image | kmsacr.azurecr.io/koreswiftnet:v1.0.0-g4add0191cc42 |
| Replica topology | 6 gateway / 4 translator / 2 LAU / 2 RMA |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated IPsec tunnel |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreSwiftNet holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Saga dispatch of outbound instructions |
| KoreISO20022 | CBPR+ canonical composition |
| GBCC | Correspondent RMA and counterparty state |
| Sentinel | Pre-dispatch clearance |
| LICK | LAU key material + LICK envelope binding |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Inbound-to-saga translation |
| KoreSettlement | Finality-evidence hand-off |
| RailSync | APO observations from SWIFT status reports |
| KoreAudit | Per-message evidence envelope |
| Stablecoin | SWIFT ⇄ stablecoin corridor bridge |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreSwiftNet. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Alliance Lite2 Channel | A standing sovereign commitment of KoreSwiftNet — sovereign swiftnet attachment. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| MT ⇄ MX Translation | A standing sovereign commitment of KoreSwiftNet — iso 20022 cbpr+ canonical shapes. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LAU Enforcement | A standing sovereign commitment of KoreSwiftNet — local authentication unit signatures. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Propagation | A standing sovereign commitment of KoreSwiftNet — canonical identifier on every message. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| RMA Gate | A standing sovereign commitment of KoreSwiftNet — counterparty authorisation verified. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Universal Orchestration | A standing sovereign commitment of KoreSwiftNet — pairs with koreorchestrator sagas. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Accept | A declared step in the canonical operational flow of KoreSwiftNet. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Translate | A declared step in the canonical operational flow of KoreSwiftNet. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Sign (LAU) | A declared step in the canonical operational flow of KoreSwiftNet. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Transmit | A declared step in the canonical operational flow of KoreSwiftNet. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Evidence | A declared step in the canonical operational flow of KoreSwiftNet. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreSwiftNet. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreorchestrator | A versioned, signed, policy-bound interface with koreorchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koresettlement | A versioned, signed, policy-bound interface with koresettlement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to stablecoin | A versioned, signed, policy-bound interface with stablecoin. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to gbcc | A versioned, signed, policy-bound interface with gbcc. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreSwiftNet falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreSwiftNet is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreSwiftNet is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreSwiftNet operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreSwiftNet produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreswiftnet' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreSwiftNet in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Inbound message without valid LAU signature

**Adversary intent.** An actor attempts the following against KoreSwiftNet: inbound message without valid lau signature. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** LauSigner rejects inbound messages with invalid or missing LAU signatures; rejection is logged and escalated to Sentinel.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreswiftnet.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: In-transit message modification

**Adversary intent.** An actor attempts the following against KoreSwiftNet: in-transit message modification. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** LAU signatures cover the canonical message body; tampering invalidates the signature and halts processing.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreswiftnet.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies sending an inbound message

**Adversary intent.** An actor attempts the following against KoreSwiftNet: counterparty denies sending an inbound message. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** SWIFT's own attestation + LAU verification + KoreChain-anchored inbound record prevents repudiation.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreswiftnet.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreSwiftNet from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreSwiftNet. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreSwiftNet over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Accept.**

KoreSwiftNet performs the `accept` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Translate.**

KoreSwiftNet performs the `translate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Sign (LAU).**

KoreSwiftNet performs the `sign (lau)` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Transmit.**

KoreSwiftNet performs the `transmit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Evidence.**

KoreSwiftNet performs the `evidence` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreSwiftNet are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-SNET-01 | LAU signature failure on outbound | Catastrophic | LauSigner required before transmit; HSM session affinity; residual Low. |
| RR-SNET-02 | RMA gap with counterparty | High | RmaGate + register anchor; corridor-level alerting; residual Low. |
| RR-SNET-03 | CBPR+ validation bypass | Catastrophic | CbprPlusValidator architectural; no bypass path; residual Low. |
| RR-SNET-04 | Fallback to MT without attestation | High | MxMtEquivalenceAttestor gates fallback; residual Low. |
| RR-SNET-05 | Alliance Lite2 outage | High | Reconnect discipline + alternate corridor evaluation; residual Medium. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| MT/MX fidelity | 100% | round-trip lossless |
| LAU verify | 100% | inbound and outbound |
| Corridor availability | 99.95% | per SWIFTNet attachment |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- SWIFT Customer Security Programme (CSP) CSCF 2025
- ISO 20022 CBPR+ migration plan (2025–2026)
- Wolfsberg Group — Correspondent Banking Principles
- FATF Recommendation 16 — Wire transfer accompanying information
- SWIFT Alliance Lite2 Security Guidance
- FIPS 140-3 Level 3 — HSM requirements
- KoreNet internal: `KoreSwiftNet.Module/Services/SwiftNetGatewayService.cs`, `UniversalOrchestrationService.cs`, `StablecoinInteractionService.cs`, `SwiftAllianceLite2Service.cs`, `KoreSwiftNetUetrSearchService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-031.*
