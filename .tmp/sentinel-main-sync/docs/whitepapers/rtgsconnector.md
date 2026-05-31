# RTGSConnector — Sovereign real-time gross-settlement connector to central-bank systems

**Publication.** KN-WP-044 · Core Platform · Rail Connector
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

RTGSConnector is the Kore Nation's sovereign connector to
central-bank real-time gross-settlement systems. It is the single
channel through which the platform delivers and accepts central-
bank-operated settlement messages across the sovereign corridor
set: SAMOS (South African Reserve Bank), FedWire (U.S. Federal
Reserve), TARGET2 (European Central Bank), CHAPS (Bank of
England), BI-RTGS (Bank Indonesia) and the other RTGS operators
the corridor lattice admits. No module other than RTGSConnector
may originate or terminate an RTGS leg — every submission is
authored against an ISO 20022 pacs.009 / pacs.002 / camt envelope
and timed to the central bank's cut-off clock.

Gross settlement means each leg is final on its own terms: there
is no netting, no deferred settlement, no intraday offsetting.
That discipline is reflected in the module's architecture — a
liquidity envelope is checked per corridor before submission, the
submission is scheduled against the central bank's window, the
confirmation is captured when returned, the leg is reconciled
against the posting on KoreLedger, and the corridor posture is
updated for OmniView and RegulatoryGateway. An RTGS leg that is
accepted by the central bank but cannot be reconciled on the
platform is treated as a sovereign incident and is escalated
through Sentinel.

RTGSConnector is paired with KoreISO20022 (payload composition),
KoreLedger (posting), RailSync (UV plane visibility),
CorridorManagement (posture), NostroManagement (counterparty
accounts), Sentinel (incident escalation), OmniView (operator
view) and RegulatoryGateway (central-bank disclosure). It
operates under the Kore Society Sovereign DAO Cooperative's
payments mandate, with the Sovereign Operator accountable for
cut-off adherence, liquidity envelope discipline and reconciled
finality.

This white paper defines, in sovereign institutional terms, the constitutional role of RTGSConnector inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *RTGSConnector operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

RTGSConnector carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Central-Bank Channels | SAMOS · FedWire · TARGET2 · CHAPS · BI-RTGS |
| Gross Settlement | No netting — every message final per leg |
| ISO 20022 Native | pacs.009 / pacs.002 / camt on every corridor |
| Liquidity Governance | Position envelope per central-bank window |
| Timed Windows | Cut-off clocks aligned to each RTGS schedule |
| Sovereign Posture | Per-central-bank posture surfaced live |

## 3. Scope & Positioning

**RTGSConnector is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Central-Bank Channels, Gross Settlement, ISO 20022 Native, Liquidity Governance, Timed Windows, Sovereign Posture |
| Primary flow | Prepare → Submit → Confirm → Anchor → Reconcile |
| Upstream dependencies (authoritative sources) | KoreISO20022, KoreLedger, KoreTreasury, CorridorManagement, NostroManagement |
| Downstream consumers (authoritative sinks) | RailSync, KoreLedger, OmniView, RegulatoryGateway, Sentinel |
| Regulatory classification | CPMI-IOSCO PFMI Principle 8 / 9, SWIFT ISO 20022 pacs / camt, SARB SAMOS / Federal Reserve FedWire / ECB TARGET2 operational guidelines |

**RTGSConnector is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

RTGSConnector is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ChannelCatalogue

**Role.** Sovereign RTGS channel registry.

Authoritative catalogue of central-bank RTGS channels — SAMOS, FedWire, TARGET2, CHAPS, BI-RTGS and the other sovereign corridors the platform admits. Each channel carries schedule, payload dialect, cut-off clock and authorised signer set.

### 4.2 LiquidityEnvelope

**Role.** Per-corridor liquidity governor.

Maintains the position envelope per RTGS corridor and holds any submission that would breach the envelope before it reaches the central-bank endpoint. Envelope state is anchored on KoreChain at each window close.

### 4.3 PayloadComposer

**Role.** ISO 20022 payload composer.

Composes pacs.009 / pacs.002 / camt payloads against the channel's dialect, deriving fields from the posting on KoreLedger and the UETR index on RailSync. Composition is deterministic and re-runnable from the source posting.

### 4.4 ScheduleDispatcher

**Role.** Window-bound submission dispatcher.

Submits each payload at the correct point in the central-bank cut-off clock and holds any submission that arrives late for the current window until the next window opens; no post-window submissions are permitted.

### 4.5 ConfirmationHandler

**Role.** pacs.002 confirmation ingest.

Ingests pacs.002 status confirmations, reconciles each confirmation to its UETR on the outbound payload and updates the finality surface for the corresponding posting on KoreLedger and RailSync.

### 4.6 NostroCoupler

**Role.** NostroManagement account binding.

Binds each RTGS submission to the counterparty nostro account, updates the account's drift envelope and surfaces posture changes to NostroManagement and RegulatoryGateway.

### 4.7 ReconciliationSweeper

**Role.** Per-window reconciliation scheduler.

At window close runs a per-corridor reconciliation sweep against the central bank's statement feed, opens a break workflow for any unmatched confirmation and escalates through Sentinel.

### 4.8 PostureBroadcaster

**Role.** Corridor posture publisher.

Publishes per-corridor posture — RTGS availability, submission rate, confirmation latency, break count — to OmniView and CorridorManagement continuously.

### 4.99 Operational Flow

The canonical operational flow of RTGSConnector is:

**Prepare → Submit → Confirm → Anchor → Reconcile**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

RTGSConnector exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Submit pacs.009 to a central-bank rail (gRPC)

```proto
rpc SubmitPacs009(Pacs009Request) returns (SubmitReceipt);

message Pacs009Request {
  string uetr = 1;
  string channel = 2;              // SAMOS | FEDWIRE | TARGET2 | CHAPS | BI-RTGS
  string settlement_date = 3;      // ISO-8601 date
  bytes pacs009_envelope = 4;      // signed ISO 20022 payload
  string nostro_account = 5;
  Money amount = 6;
}

message SubmitReceipt {
  string uetr = 1;
  string channel = 2;
  string window_id = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp submitted_at = 5;
}
```

### 5.2 Channel provisioning (JSON)

```json
POST /v1/rtgs/channel
Authorization: Bearer <koreid-governance-token>

{
  "channel": "SAMOS",
  "endpoint": "https://samos.resbank.co.za/intake",
  "certificate_fingerprint": "sha256:4d9c8e2a1f5b3c67d89e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d",
  "schedule": {"open_utc": "07:00", "close_utc": "15:30", "grace_min": 5},
  "dialect": "SWIFT-ISO20022-PACS",
  "quorum_signers": ["kid:rtgs_a", "kid:rtgs_b", "kid:rtgs_c"]
}
```

### 5.3 Reconciliation sweep (CLI)

```bash
rtgsconnector reconcile \
    --channel SAMOS \
    --window 2026-04-19 \
    --await-statement \
    --report /var/evidence/rtgs/samos-2026-04-19.json
```

## 6. Security & Compliance

Security in RTGSConnector is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Forged pacs.002 confirmation | Confirmations are validated against the central bank's quorum-provisioned keying material on the ChannelCatalogue before ingestion. |
| Tampering | Altered pacs.009 in flight | Payloads are signed under mutual-TLS to the central-bank endpoint; the signed payload hash is reproducible from KoreLedger. |
| Information Disclosure | Leak of liquidity envelope state | Envelope state is sealed at rest and visible only through the CorridorManagement lens entitled for treasury review. |
| Repudiation | Central bank denies receipt | Every submission carries a timestamped envelope hash anchored on KoreChain; confirmation envelopes are retained alongside and independently verifiable. |
| Elevation of Privilege | Submission outside cut-off window | ScheduleDispatcher refuses any submission outside the channel's active window; late submissions roll to the next window. |
| Denial of Service | Saturation of pacs.002 confirmation handler | ConfirmationHandler is KEDA-scaled on ingest depth; overflow is persisted and replayed post-surge without confirmation loss. |

### 6.2 Cryptographic Primitives

- Mutual-TLS 1.3 with central-bank-issued certificates on every RTGS endpoint
- SHA-256 canonical hash on every pacs.009 submission anchored on KoreChain
- BLS threshold signatures on ChannelCatalogue channel-provisioning envelopes
- HMAC-SHA256 LICK seals on corridor posture broadcasts

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 8 / 9 | Settlement finality and money settlements |
| SWIFT ISO 20022 pacs / camt | Payload integrity requirements |
| SARB SAMOS / Federal Reserve FedWire / ECB TARGET2 operational guidelines | Per-corridor operational compliance |
| SOC 2 Type II | Channel-integrity and confidentiality |
| ISO 27001 A.13 | Communications security |

### 6.4 Fail-Closed Posture

RTGSConnector is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

RTGSConnector is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Submit latency p99 | ≤ 400 ms | payload-ready to rail accept |
| RTGS accept rate | ≥ 99.95% | first-attempt central-bank accept |
| Cut-off adherence | 100% | no post-window submissions |
| Reconciliation break rate | ≤ 0.05% | of submissions unmatched at window close |
| Confirmation latency p95 | ≤ 15 s | submit to pacs.002 |

### 7.2 Runbook Triggers

- **Central-bank endpoint degraded.** Mutual-TLS or response latency degraded; LiquidityEnvelope throttles submission rate; Sentinel alert opens; operator pages central-bank liaison.
- **Cut-off miss.** Submission ready after window close; ScheduleDispatcher rolls submission to the next window; originator notified; corridor posture updated.
- **pacs.002 missing.** No confirmation after the channel's confirmation SLA; ConfirmationHandler escalates; reconciliation engine requests central-bank statement feed.
- **Liquidity breach.** Submission would breach corridor liquidity envelope; held pending liquidity refresh from KoreTreasury; operator escalation after hold grace window.

### 7.3 Observability Surface

- KorePulse signals: `rtgs.prepared`, `rtgs.submitted`, `rtgs.confirmed`, `rtgs.rejected`, `rtgs.reconciled`, `rtgs.liquidity.breach`.
- Metrics: `submit_latency_ms`, `confirm_latency_s`, `liquidity_utilisation_pct`, `break_count_per_window`, `cutoff_adherence_pct`.
- Traces: prepare → submit → confirm → reconcile → anchor.
- Dashboards: RTGS Corridor Health, Liquidity Utilisation, Cut-off Adherence, Reconciliation Break Backlog.
- Per-submission UETR + corridor + window-id in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-submission payload hash | Canonical pacs.009 record |
| Per-confirmation envelope | pacs.002 ingested with central-bank signature |
| Per-window reconciliation pack | Break-closure attestation |
| Per-channel provisioning envelope | Sovereign-quorum channel anchor |

## 8. Deployment Footprint

The production footprint of RTGSConnector is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — rtgsconnector namespace |
| Namespace | rtgsconnector-prod |
| Runtime | .NET 10 (`RTGSConnector.Module.csproj`) + ISO 20022 adapters |
| Container image | kmsacr.azurecr.io/rtgsconnector:v1.0.0-gae9c2169f981 |
| Replica topology | per-corridor (SAMOS / FEDWIRE / TARGET2 / CHAPS / BI-RTGS): 2 submit / 2 confirm / 1 reconcile |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per central-bank endpoint |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

RTGSConnector holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreISO20022 | pacs.009 / pacs.002 / camt payload composition |
| KoreLedger | Source posting + UETR anchor |
| KoreTreasury | Liquidity envelope funding |
| CorridorManagement | Corridor schedule + posture |
| NostroManagement | Counterparty nostro coverage |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| RailSync | UV plane handover on submission / confirmation |
| KoreLedger | Finality posting on confirmation |
| OmniView | RTGS corridor badges |
| RegulatoryGateway | Central-bank disclosure lens |
| Sentinel | Incident escalation on cut-off / break / liquidity |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of RTGSConnector. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Central-Bank Channels | A standing sovereign commitment of RTGSConnector — samos · fedwire · target2 · chaps · bi-rtgs. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Gross Settlement | A standing sovereign commitment of RTGSConnector — no netting — every message final per leg. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| ISO 20022 Native | A standing sovereign commitment of RTGSConnector — pacs.009 / pacs.002 / camt on every corridor. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Liquidity Governance | A standing sovereign commitment of RTGSConnector — position envelope per central-bank window. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Timed Windows | A standing sovereign commitment of RTGSConnector — cut-off clocks aligned to each rtgs schedule. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Posture | A standing sovereign commitment of RTGSConnector — per-central-bank posture surfaced live. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Prepare | A declared step in the canonical operational flow of RTGSConnector. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Submit | A declared step in the canonical operational flow of RTGSConnector. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Confirm | A declared step in the canonical operational flow of RTGSConnector. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of RTGSConnector. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Reconcile | A declared step in the canonical operational flow of RTGSConnector. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within RTGSConnector. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreiso20022 | A versioned, signed, policy-bound interface with koreiso20022. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to corridormanagement | A versioned, signed, policy-bound interface with corridormanagement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by RTGSConnector falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in RTGSConnector is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

RTGSConnector is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

RTGSConnector operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by RTGSConnector produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'rtgsconnector' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by RTGSConnector in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Forged pacs.002 confirmation

**Adversary intent.** An actor attempts the following against RTGSConnector: forged pacs.002 confirmation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Confirmations are validated against the central bank's quorum-provisioned keying material on the ChannelCatalogue before ingestion.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.rtgsconnector.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered pacs.009 in flight

**Adversary intent.** An actor attempts the following against RTGSConnector: altered pacs.009 in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Payloads are signed under mutual-TLS to the central-bank endpoint; the signed payload hash is reproducible from KoreLedger.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.rtgsconnector.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Leak of liquidity envelope state

**Adversary intent.** An actor attempts the following against RTGSConnector: leak of liquidity envelope state. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Envelope state is sealed at rest and visible only through the CorridorManagement lens entitled for treasury review.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.rtgsconnector.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing RTGSConnector from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in RTGSConnector. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to RTGSConnector over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Prepare.**

RTGSConnector performs the `prepare` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Submit.**

RTGSConnector performs the `submit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Confirm.**

RTGSConnector performs the `confirm` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Anchor.**

RTGSConnector performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Reconcile.**

RTGSConnector performs the `reconcile` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for RTGSConnector are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-RTG-01 | Central-bank endpoint breach | Catastrophic | Mutual-TLS 1.3 + per-endpoint certificate rotation + Sentinel posture; residual Low. |
| RR-RTG-02 | Liquidity envelope under-fund | High | KoreTreasury top-up workflow + LiquidityEnvelope hard-stop + governance escalation; residual Medium. |
| RR-RTG-03 | Post-window submission attempt | High | ScheduleDispatcher refuses post-window + automatic roll to next window; residual Low. |
| RR-RTG-04 | pacs.002 loss leading to unreconciled leg | High | Reconciliation sweep + central-bank statement feed + Sentinel escalation; residual Medium. |
| RR-RTG-05 | Channel provisioning error | Medium | Quorum-signed ChannelCatalogue + anchored rotation envelopes; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Submit latency p99 | ≤ 400 ms | payload-ready to rail accept |
| RTGS accept rate | ≥ 99.95% | first-attempt accept by central bank |
| Cut-off adherence | 100% | no post-window submissions |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 8 / 9 — Settlement finality and money settlements
- SWIFT ISO 20022 pacs / camt message definitions
- SARB SAMOS operating guidelines
- Federal Reserve FedWire operating guidelines
- ECB TARGET2 operating guidelines
- Bank of England CHAPS operating guidelines
- Bank Indonesia BI-RTGS operating guidelines
- SOC 2 Type II — Channel integrity and confidentiality
- ISO 27001 Annex A.13 — Communications security
- KoreNet internal: `RTGSConnector.Module` — central-bank RTGS connector

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-044.*
