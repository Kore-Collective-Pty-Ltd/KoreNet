# MessagingRailAdapters — Sovereign rail-adapter fleet with canonical message abstraction, signed payload envelopes and per-rail dialect enforcement

**Publication.** KN-WP-114 · Core Platform · Rail Adapters
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

MessagingRailAdapters is the sovereign rail-adapter fleet of the
Kore Nation. It presents a single canonical internal message
shape to the rest of the platform and crystallises that message
into the dialect of each admitted rail — the NACHA file for ACH,
the ISO 20022 pacs.008 / pacs.009 for RTGS, the FIX 4.4 / 5.0 SP2
session for capital-markets trades, the FpML envelope for
derivative confirmations, the ISO 8583 message for
card-settlement, the PASA file for the South African ACH /
wholesale corridor. There is one canonical message upstream and
one rail-specific payload downstream; no drift is allowed between
the two.

Every outbound payload is schema-validated against the admitted
rail's published dialect, LICK-sealed, bound to the payment's
UETR and anchored on KoreChain as part of the submission
envelope. Dispatch is idempotent on UETR: retries produce the
same final effect, and a retry whose UETR has already
crystallised on the rail is treated as a confirmation lookup
rather than a double submission. No adapter goes live without a
quorum-signed provisioning envelope that names its dialect,
schedule, mutual-TLS certificate fingerprints and sovereign
escalation path.

MessagingRailAdapters is paired with Rails (dispatch
orchestrator), KoreLedger (posting substrate), RailSync (UV
plane), NostroManagement (account binding), PaymentFinality
(finality coupling), PaymentReconciliation (layer feed), Sentinel
(escalation), CorridorManagement (corridor scope) and
KoreISO20022 (ISO library). It operates under the Kore Society
Sovereign DAO Cooperative's rail-adapter mandate.

This white paper defines, in sovereign institutional terms, the constitutional role of MessagingRailAdapters inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *MessagingRailAdapters operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

MessagingRailAdapters carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Canonical Message | Single internal message crystallised to each rail's dialect |
| Adapter-per-Rail | ACH · RTGS · FIX · FpML · CardSettlement · PASA |
| Dialect Enforcement | Payload schema-validated against the rail's published dialect |
| Signed Envelope | Every outbound payload LICK-sealed and KoreChain-anchored |
| Idempotent Dispatch | UETR-keyed dispatch; retries are safe |
| Sovereign Admission | No adapter live without quorum-signed provisioning envelope |

## 3. Scope & Positioning

**MessagingRailAdapters is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Canonical Message, Adapter-per-Rail, Dialect Enforcement, Signed Envelope, Idempotent Dispatch, Sovereign Admission |
| Primary flow | Normalise → Adapt → Dispatch → Confirm → Reconcile |
| Upstream dependencies (authoritative sources) | Rails, KoreLedger, KoreISO20022, KoreID, LICK, CorridorManagement |
| Downstream consumers (authoritative sinks) | RailSync, NostroManagement, PaymentFinality, PaymentReconciliation, Sentinel, KoreChain |
| Regulatory classification | SWIFT ISO 20022 pacs / camt, NACHA Operating Rules, FIX Protocol Ltd FIX 4.4 / 5.0 SP2 |

**MessagingRailAdapters is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

MessagingRailAdapters is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 CanonicalMessageFacade

**Role.** Single internal message surface

Presents a single canonical internal message shape to the rest of the platform, schema-versioned and LICK-sealed, so the adapter fleet is the only surface that deals with rail-specific dialects.

### 4.2 ACHAdapter

**Role.** NACHA / domestic ACH adapter

Crystallises the canonical message into the NACHA file format for domestic ACH, manages batch cut-offs, returns acknowledgement / non-acknowledgement per file and maintains the per-corridor posture.

### 4.3 RTGSAdapter

**Role.** ISO 20022 pacs / camt adapter

Crystallises the canonical message into pacs.008 / pacs.009 / pacs.002 / camt messages for RTGS corridors (SAMOS / FedWire / TARGET2 / CHAPS / BI-RTGS) and handles the per-corridor cut-off clock.

### 4.4 FIXAdapter

**Role.** FIX 4.4 / 5.0 SP2 adapter

Maintains the FIX session with the capital-markets counterparty, translates canonical messages into NewOrderSingle / ExecutionReport / OrderCancelRequest and re-establishes the session on drop per FIX session-layer rules.

### 4.5 FpMLAdapter

**Role.** FpML derivative-confirmation adapter

Translates canonical messages into FpML confirmation envelopes for derivative trades, signs the envelope under the derivative-confirmation key and routes via the agreed FpML transport.

### 4.6 CardSettlementAdapter

**Role.** ISO 8583 card-settlement adapter

Crystallises the canonical message into ISO 8583 card-settlement records, interacts with the card-network settlement endpoint and reconciles settlement totals per cycle.

### 4.7 PASAAdapter

**Role.** South-African PASA adapter

Crystallises the canonical message into the PASA-compliant ACH / wholesale file, manages the PASA cut-off and returns PASA acknowledgements on the agreed timetable.

### 4.8 EnvelopeSigner

**Role.** Outbound payload sealer

LICK-seals every outbound payload, binds the payload to its UETR, signs the envelope under the adapter's KoreID service identity and writes the submission envelope to the anchor queue.

### 4.9 ConfirmationHandler

**Role.** Inbound confirmation ingest

Ingests per-rail confirmations (pacs.002 / ACH-ACK / FIX-Exec / FpML-Ack / ISO 8583 response / PASA-ACK), reconciles each to its UETR and updates the finality surface for the corresponding posting.

### 4.10 ChannelCatalogue

**Role.** Provisioned-channel registry

Holds the quorum-signed provisioning envelope for every live adapter channel, including dialect, schedule, mutual-TLS fingerprints and sovereign escalation path; un-provisioned channels never dispatch.

### 4.99 Operational Flow

The canonical operational flow of MessagingRailAdapters is:

**Normalise → Adapt → Dispatch → Confirm → Reconcile**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

MessagingRailAdapters exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Dispatch a canonical message (gRPC)

```proto
rpc Dispatch(CanonicalMessage) returns (DispatchReceipt);
rpc IngestConfirmation(RailConfirmation) returns (IngestReceipt);

message CanonicalMessage {
  string uetr = 1;                  // 36-char alphanumeric
  string corridor = 2;
  string target_rail = 3;           // ACH | RTGS | FIX | FPML | ISO8583 | PASA
  Money amount = 4;
  Party debtor = 5;
  Party creditor = 6;
  google.protobuf.Struct details = 7;
  bytes lick_seal = 8;
}

message DispatchReceipt {
  string uetr = 1;
  string dialect_payload_hash = 2;  // rail-specific payload hash
  string adapter_id = 3;
  string session_id = 4;             // FIX / FpML session binding (optional)
  string anchor_block = 5;
  google.protobuf.Timestamp dispatched_at = 6;
}
```

### 5.2 Provision a new adapter channel (JSON, quorum-signed)

```json
POST /v1/mra/channel/provision
Authorization: Bearer <governance-quorum-token>

{
  "adapter_id": "rtgs.samos.za.prod",
  "rail": "RTGS",
  "dialect": "iso20022.pacs.v11",
  "schedule": "SAMOS:08:00-17:00SAST",
  "mtls_fingerprint_sha256": "4f3c2a1b9d8e7f6a5c4b3d2e1f0a9b8c7d6e5f4a3b2c1d0e9f8a7b6c5d4e3f2a",
  "escalation": "sentinel://kn/rails/rtgs-samos",
  "effective_from": "2026-04-21T06:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:mra_gov_a", "sig": "bls:0x8a4e3c7d"},
    {"signer_kid": "kid:mra_gov_b", "sig": "bls:0x3f6c9d2e"},
    {"signer_kid": "kid:mra_gov_c", "sig": "bls:0x5b7a2e8f"}
  ]
}
```

### 5.3 Adapter UETR lookup (CLI)

```bash
messagingrail-adapters search-uetr \
    --uetr 4b6c2a9e1d3f70a5c8b4d6e9f2a1c3e5b7d9 \
    --include-dialect-payload \
    --include-confirmations \
    --report /var/evidence/mra/adapter-trace.json
```

## 6. Security & Compliance

Security in MessagingRailAdapters is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered canonical-to-dialect translation | Per-adapter translation is schema-validated against the rail's published dialect; failures fail closed; adapter image is LICK-sealed and KoreChain-anchored. |
| Spoofing | Forged confirmation from a spoofed source | Confirmation channels are mutual-TLS authenticated and per-source signature-verified; un-authenticated confirmations refused pre-match. |
| Information Disclosure | Leak of payment payload across corridors | Corridor-scoped keys + per-adapter namespace isolation; cross-corridor read requires a quorum-signed lens. |
| Elevation of Privilege | Un-provisioned adapter brought live | ChannelCatalogue refuses dispatch without a quorum-signed provisioning envelope; structurally absent path. |
| Repudiation | Counterparty denies a dispatched payload | Submission envelopes carry the adapter KoreID attestation + LICK seal + KoreChain anchor; denial requires forging all three. |
| Denial of Service | Upstream canonical-message flood | CanonicalMessageFacade rate-limits per corridor and per originator; excess shifts onto durable stream storage; PostureBroadcaster flags backlog. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seals on every outbound submission envelope
- BLS threshold signatures on channel-provisioning envelopes
- SHA-256 canonical hash on every canonical message and every rail-specific payload, anchored on KoreChain
- TLS 1.3 mutual authentication on every adapter egress and ingress channel
- Per-adapter signing keys for rail-specific payloads (e.g. PKI for FIX session, dedicated key for FpML confirmations)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| SWIFT ISO 20022 pacs / camt | Dialect for RTGS and cross-border corridors |
| NACHA Operating Rules | Domestic ACH batch and file integrity |
| FIX Protocol Ltd FIX 4.4 / 5.0 SP2 | Capital-markets session rules |
| FpML 5.x | Derivative-confirmation envelopes |
| ISO 8583 | Card-settlement message format |
| PASA Code of Practice | South-African ACH / wholesale corridor |
| SOC 2 Type II | Adapter pipeline integrity controls |
| ISO 27001 Annex A.13 / A.14 | Communications and development security |

### 6.4 Fail-Closed Posture

MessagingRailAdapters is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

MessagingRailAdapters is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Adapter dispatch p99 | ≤ 200 ms | canonical to wire |
| Schema-validation hit-rate | 100% | no payload leaves unvalidated |
| Idempotent retry safety | 100% | same UETR same final effect |
| Un-provisioned adapter live | 0 | quorum-signed admission only |
| Confirmation stitch p95 | ≤ 10 s | rail-confirmation to finality-coupled |

### 7.2 Runbook Triggers

- **Adapter egress degraded.** Per-rail egress latency breaches SLO; EnvelopeSigner queues submissions; Sentinel alert opens; corridor-liaison paged.
- **Schema-validation failure.** Canonical-to-dialect translation fails the rail's published schema; dispatch refused; sovereign incident opens; root-cause required before retry.
- **Missing confirmation.** No confirmation after the rail's confirmation SLA; ConfirmationHandler escalates; reconciliation engine requests the statement feed for the window.
- **Un-provisioned adapter dispatch attempt.** ChannelCatalogue refuses; attempt logged; originator persona reviewed for scope creep.
- **Per-adapter key rotation.** Per-adapter key rotation executed by quorum-signed envelope; zero-downtime overlap; prior key retained for signature verification for the declared overlap window.

### 7.3 Observability Surface

- KorePulse signals: `adapter.dispatched`, `adapter.confirmed`, `adapter.failed`, `adapter.schema.violation`, `adapter.provisioning.refused`, `adapter.session.reset`.
- Metrics: `dispatch_latency_ms`, `schema_violation_count` (must be 0), `confirmation_latency_s`, `session_reset_count`, `un_provisioned_attempt_count`.
- Traces: canonical → adapt → sign → dispatch → confirm → reconcile → anchor.
- Dashboards: Adapter Fleet Health, Per-Rail Posture, Schema-Validation Integrity, Confirmation Queue.
- Per-adapter id + rail + corridor + UETR + session-id in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-submission payload hash | Canonical + dialect record |
| Per-confirmation envelope | Rail-signed confirmation |
| Per-channel provisioning envelope | Quorum-signed admission anchor |
| Per-key rotation envelope | Quorum-signed rotation anchor |

## 8. Deployment Footprint

The production footprint of MessagingRailAdapters is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — messagingrail-adapters namespace |
| Namespace | messagingrail-adapters-prod |
| Runtime | .NET 10 (`MessagingRail.Adapters.Module.csproj`) + per-rail dialect libraries |
| Container image | kmsacr.azurecr.io/messagingrail-adapters:v1.0.0-gb9929211071c |
| Replica topology | per-rail (ACH / RTGS / FIX / FpML / CardSettlement / PASA): 2 dispatch / 2 confirm / 1 session-manager |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per rail endpoint |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

MessagingRailAdapters holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| Rails | Dispatch orchestrator |
| KoreLedger | Canonical message derivation |
| KoreISO20022 | ISO dialect library |
| KoreID | Adapter service identity |
| LICK | Submission-envelope sealing |
| CorridorManagement | Corridor scope |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| RailSync | Rail-layer UV plane |
| NostroManagement | Nostro binding on settlement |
| PaymentFinality | Rail-confirmation finality coupling |
| PaymentReconciliation | Per-layer tape contribution |
| Sentinel | Adapter-incident escalation |
| KoreChain | Submission-envelope anchor |
| OmniView | Per-rail posture dashboards |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of MessagingRailAdapters. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Canonical Message | A standing sovereign commitment of MessagingRailAdapters — single internal message crystallised to each rail's dialect. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Adapter-per-Rail | A standing sovereign commitment of MessagingRailAdapters — ach · rtgs · fix · fpml · cardsettlement · pasa. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Dialect Enforcement | A standing sovereign commitment of MessagingRailAdapters — payload schema-validated against the rail's published dialect. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Signed Envelope | A standing sovereign commitment of MessagingRailAdapters — every outbound payload lick-sealed and korechain-anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Idempotent Dispatch | A standing sovereign commitment of MessagingRailAdapters — uetr-keyed dispatch; retries are safe. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Admission | A standing sovereign commitment of MessagingRailAdapters — no adapter live without quorum-signed provisioning envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Normalise | A declared step in the canonical operational flow of MessagingRailAdapters. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Adapt | A declared step in the canonical operational flow of MessagingRailAdapters. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of MessagingRailAdapters. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Confirm | A declared step in the canonical operational flow of MessagingRailAdapters. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Reconcile | A declared step in the canonical operational flow of MessagingRailAdapters. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within MessagingRailAdapters. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to rails | A versioned, signed, policy-bound interface with rails. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to nostromanagement | A versioned, signed, policy-bound interface with nostromanagement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by MessagingRailAdapters falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in MessagingRailAdapters is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

MessagingRailAdapters is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

MessagingRailAdapters operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by MessagingRailAdapters produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'messagingrail-adapters' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by MessagingRailAdapters in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered canonical-to-dialect translation

**Adversary intent.** An actor attempts the following against MessagingRailAdapters: altered canonical-to-dialect translation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Per-adapter translation is schema-validated against the rail's published dialect; failures fail closed; adapter image is LICK-sealed and KoreChain-anchored.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.messagingrail-adapters.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged confirmation from a spoofed source

**Adversary intent.** An actor attempts the following against MessagingRailAdapters: forged confirmation from a spoofed source. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Confirmation channels are mutual-TLS authenticated and per-source signature-verified; un-authenticated confirmations refused pre-match.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.messagingrail-adapters.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Leak of payment payload across corridors

**Adversary intent.** An actor attempts the following against MessagingRailAdapters: leak of payment payload across corridors. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Corridor-scoped keys + per-adapter namespace isolation; cross-corridor read requires a quorum-signed lens.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.messagingrail-adapters.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing MessagingRailAdapters from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in MessagingRailAdapters. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to MessagingRailAdapters over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Normalise.**

MessagingRailAdapters performs the `normalise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Adapt.**

MessagingRailAdapters performs the `adapt` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Dispatch.**

MessagingRailAdapters performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Confirm.**

MessagingRailAdapters performs the `confirm` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Reconcile.**

MessagingRailAdapters performs the `reconcile` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for MessagingRailAdapters are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-MRA-01 | Un-provisioned adapter brought live | Catastrophic | ChannelCatalogue hard-refuses + quorum-signed admission only; structurally absent path; residual Low. |
| RR-MRA-02 | Dialect-schema drift after rail upgrade | High | Per-refresh shadow + schema-validation integrity metric + quorum-approved promotion; residual Low. |
| RR-MRA-03 | Idempotency breach on retry | High | UETR-keyed idempotency + rail-side confirmation lookup; residual Low. |
| RR-MRA-04 | Per-adapter key compromise | High | Quorum-signed rotation + overlap retention + Sentinel posture; residual Low. |
| RR-MRA-05 | Cross-rail data leak via shared storage | Medium | Corridor-scoped keys + per-adapter namespace isolation; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Adapter dispatch p99 | ≤ 200 ms | canonical to wire |
| Schema-validation hit-rate | 100% | no payload leaves unvalidated |
| Idempotent retry safety | 100% | same UETR same final effect |
| Unprovisioned adapter live | 0 | quorum-signed admission only |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- SWIFT ISO 20022 pacs / camt message definitions
- NACHA Operating Rules
- FIX Protocol Ltd FIX 4.4 / 5.0 SP2 specifications
- FpML 5.x specifications
- ISO 8583 — Financial transaction card originated messages
- PASA Code of Practice — South African ACH / wholesale
- SOC 2 Type II — Adapter-pipeline integrity controls
- ISO 27001 Annex A.13 / A.14 — Communications and development security
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `MessagingRail.Adapters.Module/Adapters/*`
- KoreNet internal: `Rails.Module` — dispatch orchestrator

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-114.*
