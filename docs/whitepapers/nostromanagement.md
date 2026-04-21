# NostroManagement — Sovereign nostro / vostro governance with drift tolerance and quorum funding

**Publication.** KN-WP-038 · Core Platform · Treasury Ops
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

NostroManagement is the sovereign nostro and vostro governance module
of the Kore Nation. For every correspondent relationship the platform
maintains — every nostro (our account with them), every vostro (their
account with us) — NostroManagement holds the per-pair ledger slice,
the drift envelope that that pair is expected to remain within, the
quorum-signed authority required to fund or sweep the slice, and the
intraday liquidity forecast that drives the funding schedule. It is
the module that translates the platform's corridor-level liquidity
doctrine into per-correspondent operational actions, and it is the
module against which every MT-900, MT-910 and camt.054 notification
from a correspondent is reconciled.

No nostro slice can be funded or swept by a unilateral operator
action. Funding envelopes are quorum-signed, they carry a canonical
UETR that will appear both on the outbound payment instruction and on
the corresponding posting in KoreLedger, and they are subject to the
same Sentinel clearance gate that any other platform-outbound payment
must pass. The forecast engine projects the next 24 hours of required
liquidity per currency per correspondent from the orchestrator's
commitment book, the reconciliation engine's break-linked compensations
and the corridor's expected inbound credits, and that projection is
what the funding envelope authorises against — there is no ad-hoc
funding path.

NostroManagement is paired with KoreLedger (authoritative slice),
KoreSwiftNet (MT-900/910 ingest), KoreVault (APO posture on nostro
slices), RailSync (UV-layer parity between correspondent statements
and ledger), Sentinel (funding-gate clearance) and KoreReconcile
(break workflow on drift-envelope breaches). Its operational SLOs are
keyed to drift tolerance, forecast accuracy and match rate — the
three metrics a correspondent relationship is judged on.

This white paper defines, in sovereign institutional terms, the constitutional role of NostroManagement inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *NostroManagement operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

NostroManagement carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Per-Correspondent Ledger | One slice per nostro / vostro pair |
| Drift Envelope | Tolerance bands per corridor and currency |
| Quorum Funding | No unilateral top-up or sweep |
| MT-900/910 Reconciliation | Deterministic match against SWIFT |
| Forecast Engine | Intraday liquidity projection |
| KoreChain Anchored | Every funding event anchored |

## 3. Scope & Positioning

**NostroManagement is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Per-Correspondent Ledger, Drift Envelope, Quorum Funding, MT-900/910 Reconciliation, Forecast Engine, KoreChain Anchored |
| Primary flow | Observe → Forecast → Authorise → Fund → Reconcile |
| Upstream dependencies (authoritative sources) | KoreLedger, KoreSwiftNet, KoreISO20022, KoreOrchestrator, KoreID, KoreNet.API |
| Downstream consumers (authoritative sinks) | KoreReconcile, Sentinel, RailSync, RegulatoryGateway, KoreAudit |
| Regulatory classification | Basel III LCR, Basel III NSFR, CPMI-IOSCO PFMI Principle 7 |

**NostroManagement is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

NostroManagement is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 NostroSliceCatalog

**Role.** Per-correspondent slice catalogue.

Holds one KoreLedger slice per nostro/vostro pair, one per currency, with the correspondent's BIC/LEI, the drift envelope, the contractual floor/ceiling and the rebalancing preference. The catalogue is the authoritative surface for every correspondent relationship.

### 4.2 DriftMonitor

**Role.** Continuous drift-against-envelope monitor.

Computes drift against the envelope on every posting and every MT-900/910/camt.054 ingest. A breach opens a structured break in KoreReconcile and drives a Sentinel posture escalation bound to the corridor the slice serves.

### 4.3 FundingEnvelopeOrchestrator

**Role.** Quorum-signed funding / sweep authority.

Composes the funding or sweep instruction, collects the quorum envelope, binds the UETR that will ride both the outbound payment instruction and the ledger posting, and dispatches through KoreOrchestrator under Sentinel clearance.

### 4.4 ForecastEngine

**Role.** Intraday liquidity forecaster.

Projects the next 24 hours of required liquidity per correspondent per currency from the orchestrator's commitment book, reconciliation compensations and the corridor's expected inbound credits. Forecasts are refreshed every 15 minutes and per funding-envelope dispatch.

### 4.5 StatementReconciler

**Role.** MT-900/910/camt.054 ingest and match.

Receives per-correspondent notifications, deterministically matches against the slice's posting stream and escalates breaks — missing notification, unexpected notification, amount or value-date mismatch — to the break workflow.

### 4.6 AnchorPublisher

**Role.** Per-slice daily attestation anchor.

Anchors a signed digest of each slice's daily state on KoreChain so that the correspondent and any authorised observer can independently verify the platform's view of the relationship from an external root.

### 4.99 Operational Flow

The canonical operational flow of NostroManagement is:

**Observe → Forecast → Authorise → Fund → Reconcile**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

NostroManagement exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Funding envelope dispatch (gRPC)

```proto
rpc DispatchFundingEnvelope(FundingEnvelope) returns (FundingReceipt);

message FundingEnvelope {
  string uetr = 1;
  string slice_id = 2;          // nostro/vostro slice
  string correspondent_bic = 3;
  string currency = 4;
  string amount = 5;            // ISO 20022 decimal
  string direction = 6;         // FUND | SWEEP
  repeated Signer signers = 7;  // quorum signers
  bytes  lick_envelope = 8;
}
```

### 5.2 Statement ingest (camt.054 over AS2)

```json
{
  "ingest_channel": "camt.054",
  "sender_bic": "DEUTDEFFXXX",
  "receiver_bic": "KOREZAJJXXX",
  "slice_id": "slice_nostro_DEUT_EUR",
  "statement_ref": "S2026041912345",
  "entries": [
    {"booking_dt": "2026-04-19", "amount": "250000.00", "ccy": "EUR",
     "debit_credit": "CRDT", "uetr": "4d7f1c8b3e5a4f9db2c68a1e4f7d3b5ca9f2", "remittance": "VOL ZAR funding"}
  ]
}
```

### 5.3 Drift report (CLI)

```bash
nostromgmt drift-report \
    --slice slice_nostro_DEUT_EUR \
    --window 24h \
    --out /var/evidence/nostro/drift-20260419.json
```

## 6. Security & Compliance

Security in NostroManagement is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Unauthorised funding or sweep | Funding envelopes are quorum-signed, UETR-bound and Sentinel-cleared; no unilateral actor path exists. |
| Information Disclosure | Leakage of correspondent balance detail | Per-correspondent entitlement at read; counterparty redaction applied by lens; regulator lens composed only via RegulatoryGateway. |
| Spoofing | Forged MT-900/910 notification | StatementReconciler validates SWIFT RMA/MRA relationships and BIC-origin before match; unexpected origins open a structured break. |
| Denial of Service | Forecast engine overload during intraday stress | Forecast is computed on a dedicated scale-set with per-corridor partitioning; degradation falls back to the last committed forecast rather than rejection. |
| Repudiation | Operator denies approving a funding envelope | LICK envelopes preserve every signer's KoreID, cert hash and canonical body hash; quorum replay is anchored on KoreChain. |
| Tampering | Drift-envelope tolerance alteration | Drift envelopes are governance-signed fields on the slice; changes require quorum, themselves hash-chained and anchored. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on funding, sweep and drift-envelope changes
- SHA-256 hash chain on the per-slice posting stream
- BLS threshold signatures on quorum-signed sovereign funding decisions
- TLS 1.3 with mutual authentication on the correspondent reconciliation channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| Basel III LCR | Liquidity coverage ratio and HQLA posture |
| Basel III NSFR | Net stable funding ratio |
| CPMI-IOSCO PFMI Principle 7 | Liquidity risk in payment systems |
| FATF R.16 | Wire-transfer originator and beneficiary information |
| ISO 20022 camt.054 | Bank-to-customer debit/credit notification |

### 6.4 Fail-Closed Posture

NostroManagement is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

NostroManagement is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Funding dispatch p99 | ≤ 5 min | envelope-to-rail |
| Statement match rate | ≥ 99.5% | MT-900/910/camt.054 auto-match |
| Drift breach detection p99 | ≤ 30 s | breach-to-break |
| Forecast refresh cadence | ≤ 15 min | intraday projection |
| Slice availability | 99.95% | correspondent-hour window |

### 7.2 Runbook Triggers

- **Drift-envelope breach.** DriftMonitor opens a break in KoreReconcile, Sentinel posture on the corridor steps up, FundingEnvelopeOrchestrator drafts a corrective envelope for quorum approval.
- **Missing correspondent notification.** StatementReconciler flags the gap after the expected-arrival window lapses; corridor operator is paged; fallback is MT-199 enquiry to the correspondent.
- **Forecast divergence.** Divergence above the configured threshold pauses auto-funding and escalates to governance; manual envelope composition remains available under quorum.
- **Nostro anchor failure.** Per-slice daily anchor failure escalates to KoreChain operations; slice continues under extended audit scrutiny until anchor recovers.

### 7.3 Observability Surface

- KorePulse signals: `nostro.funding.dispatched`, `nostro.statement.matched`, `nostro.drift.breached`, `nostro.forecast.refreshed`.
- Metrics: `funding_latency_ms`, `statement_match_rate`, `drift_bps`, `forecast_err_bps`.
- Per-slice BIC + LEI + currency + corridor in structured logs.
- Traces: envelope → Sentinel → rail → statement → reconcile.
- Dashboards: Nostro Health, Drift Posture, Forecast Accuracy, Statement Match.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-funding quorum envelope | Signers + UETR + Sentinel clearance |
| Per-slice daily anchor | KoreChain-anchored state digest |
| Per-break resolution | KoreReconcile compensation posting |
| Per-corridor drift report | Regulatory delivery via RegulatoryGateway |

## 8. Deployment Footprint

The production footprint of NostroManagement is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — nostromanagement namespace |
| Namespace | nostromgmt-prod |
| Runtime | .NET 10 (`KoreNet.NostroManagement.Module.csproj`) |
| Container image | kmsacr.azurecr.io/nostromanagement:v1.0.0-gfea3605df55a |
| Replica topology | 4 orchestrator / 4 drift / 4 forecast / 4 reconciler / 2 anchor |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated scale-set for forecast engine |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

NostroManagement holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreLedger | Authoritative per-slice balance |
| KoreSwiftNet | MT-900/910 ingest |
| KoreISO20022 | camt.054 ingest |
| KoreOrchestrator | Commitment book for forecast input |
| KoreID | Quorum signer attestation |
| KoreNet.API | Operator entry surface |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreReconcile | Drift-breach break workflow |
| Sentinel | Corridor-bound posture escalation |
| RailSync | UV-parity of correspondent statements |
| RegulatoryGateway | Nostro-exposure regulator disclosure |
| KoreAudit | Funding and drift evidence |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of NostroManagement. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Per-Correspondent Ledger | A standing sovereign commitment of NostroManagement — one slice per nostro / vostro pair. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Drift Envelope | A standing sovereign commitment of NostroManagement — tolerance bands per corridor and currency. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum Funding | A standing sovereign commitment of NostroManagement — no unilateral top-up or sweep. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| MT-900/910 Reconciliation | A standing sovereign commitment of NostroManagement — deterministic match against swift. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Forecast Engine | A standing sovereign commitment of NostroManagement — intraday liquidity projection. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Anchored | A standing sovereign commitment of NostroManagement — every funding event anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Observe | A declared step in the canonical operational flow of NostroManagement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Forecast | A declared step in the canonical operational flow of NostroManagement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Authorise | A declared step in the canonical operational flow of NostroManagement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Fund | A declared step in the canonical operational flow of NostroManagement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Reconcile | A declared step in the canonical operational flow of NostroManagement. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within NostroManagement. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreswiftnet | A versioned, signed, policy-bound interface with koreswiftnet. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by NostroManagement falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in NostroManagement is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

NostroManagement is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

NostroManagement operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by NostroManagement produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'nostromanagement' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by NostroManagement in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Unauthorised funding or sweep

**Adversary intent.** An actor attempts the following against NostroManagement: unauthorised funding or sweep. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Funding envelopes are quorum-signed, UETR-bound and Sentinel-cleared; no unilateral actor path exists.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.nostromanagement.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Information Disclosure: Leakage of correspondent balance detail

**Adversary intent.** An actor attempts the following against NostroManagement: leakage of correspondent balance detail. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Per-correspondent entitlement at read; counterparty redaction applied by lens; regulator lens composed only via RegulatoryGateway.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.nostromanagement.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Spoofing: Forged MT-900/910 notification

**Adversary intent.** An actor attempts the following against NostroManagement: forged mt-900/910 notification. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** StatementReconciler validates SWIFT RMA/MRA relationships and BIC-origin before match; unexpected origins open a structured break.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.nostromanagement.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing NostroManagement from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in NostroManagement. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to NostroManagement over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Observe.**

NostroManagement performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Forecast.**

NostroManagement performs the `forecast` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Authorise.**

NostroManagement performs the `authorise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Fund.**

NostroManagement performs the `fund` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Reconcile.**

NostroManagement performs the `reconcile` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for NostroManagement are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-NST-01 | Unauthorised funding or sweep | Catastrophic | Quorum-envelope + UETR binding + Sentinel clearance; residual Low. |
| RR-NST-02 | Drift-envelope silent drift | High | Continuous DriftMonitor + KoreReconcile break on breach; residual Low. |
| RR-NST-03 | Missing MT-900/910 reconciliation | High | Expected-arrival window + MT-199 enquiry fallback; residual Medium. |
| RR-NST-04 | Intraday forecast divergence | Medium | Auto-pause on threshold + governance escalation; residual Low. |
| RR-NST-05 | Nostro daily-anchor failure | Medium | Escalation to KoreChain operations + extended audit posture; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Drift tolerance | ≤ 0.25% | per currency / corridor |
| Forecast accuracy | ≥ 97% | 24-hour horizon |
| Reconciliation match | ≥ 99.9% | MT-900/910 vs ledger |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- Basel III — Liquidity Coverage Ratio
- Basel III — Net Stable Funding Ratio
- CPMI-IOSCO PFMI Principle 7 — Liquidity risk
- FATF Recommendation 16 — Wire transfers
- ISO 20022 camt.053.001.10 — Account statement
- ISO 20022 camt.054.001.10 — Bank-to-customer debit/credit notification
- SWIFT MT-900 — Debit confirmation
- SWIFT MT-910 — Credit confirmation
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreNet.NostroManagement.Module/*` (orchestrator, drift-monitor, forecast, reconciler, anchor)

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-038.*
