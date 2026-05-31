# KorePayX — Sovereign high-velocity payment execution lane for instant and high-frequency rails with deterministic UETR search

**Publication.** KN-WP-067 · Core Platform · Payments Express
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KorePayX is the sovereign high-velocity payment execution lane of the Kore Nation. It is the module that carries instant, request-to-pay and high-frequency payment traffic on corridors where rail finality is measured in single-digit seconds and operator response must be sub-millisecond. KorePayX is paired with KorePay — it is not a parallel universe; it is a fast lane that shares the same UETR space, the same compliance envelope, the same FabricData-backed ledger and the same sovereign evidence class.

The distinctive surface of KorePayX is deterministic UETR search. The KorePayXUetrSearchService exposes a sub-millisecond index across the active window and a bounded-latency archive across the historical window; an operator or a counterparty that presents a UETR receives the complete express-payment record, whether the UETR was executed minutes ago on an instant rail or years ago on a retired one. The hot / cold split is invisible to the caller and is governed by a sovereign retention policy.

Rate-limit discipline in KorePayX is envelope-based, not drop-based. Every corridor carries a per-corridor, per-counterparty and per-hour envelope, and a leg that would breach the envelope is held — never dropped. The held leg is governance-reviewable inside a sovereign window, and the corridor owner has a defined runbook to either lift the envelope for the counterparty or to refuse the leg with an anchored explanation. The customer's instruction is preserved in either outcome.

Under sovereign doctrine KorePayX remains fail-closed on every gate that KorePay enforces — compliance envelope, corridor posture, rail admissibility, reconciliation alignment — and additionally on the velocity gate. An instant rail whose finality latency exceeds the sovereign instant-rail envelope is not an instant rail; traffic against it is demoted to the KorePay slow lane, preserving velocity integrity on the express surface.

This white paper defines, in sovereign institutional terms, the constitutional role of KorePayX inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KorePayX operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KorePayX carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| High-Velocity Rails | Instant and request-to-pay lanes first-class; micro-batching where rails demand |
| Deterministic UETR Search | Sub-millisecond lookup across active and historical express payments |
| Sovereign Rate-Limit Envelope | Per-corridor, per-counterparty, per-hour envelope — breach = hold |
| Request-to-Pay Compatibility | Native R2P envelope surfaces (creditor / debtor initiation) |
| Hot / Cold Split | Active payments served from hot shard, historical from cold archive — same UETR |
| Fail-Closed Rate Limiter | Envelope breach holds the leg; no silent drop of a customer instruction |
| Express-Lane Evidence | Each express payment carries a reduced but complete evidence envelope |

## 3. Scope & Positioning

**KorePayX is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | High-Velocity Rails, Deterministic UETR Search, Sovereign Rate-Limit Envelope, Request-to-Pay Compatibility, Hot / Cold Split, Fail-Closed Rate Limiter, Express-Lane Evidence |
| Primary flow | Admit → Rate-Check → Execute → Index → Attest |
| Upstream dependencies (authoritative sources) | KorePay, KoreID, Sentinel, CorridorManagement, KoreOracle |
| Downstream consumers (authoritative sinks) | RailSync, KoreLedger, PaymentFinality, OmniView, KoreChain |
| Regulatory classification | EBA Guidelines on SEPA Instant, SARB PayShap framework, Federal Reserve FedNow Operating Circular |

**KorePayX is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

<div class="page-break"></div>

## 4. Architectural Foundations

KorePayX is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ExpressAdmitService

**Role.** Authoritative express-lane admit service.

Admits `SubmitExpressPayment` instructions, validates persona binding and instant-rail admissibility, and passes the leg to the rate-check envelope. Surfaced via `KorePayX.Module/Services/KorePayXExpressGrpcService.cs` and shared with KorePay compliance.

### 4.2 RateEnvelopeGovernor

**Role.** Per-corridor, per-counterparty envelope governor.

Maintains hourly, daily and monthly envelopes; hold-on-breach runbook engaged; envelopes quorum-provisioned and anchored on KoreChain.

### 4.3 InstantRailExecutor

**Role.** Instant-rail executor.

Drives the instant-rail dispatch (SEPA Instant, PayShap, RTP, FedNow, FPS), handles sub-second finality callbacks and reports rail-side receipts under the UETR.

### 4.4 R2PSurface

**Role.** Request-to-Pay surface.

Composes and tracks R2P envelopes — creditor-initiated requests, debtor confirmations, cancel paths — and ties them to the underlying express-payment execution.

### 4.5 HotShardIndex

**Role.** Hot UETR index.

Serves sub-millisecond UETR lookups for the active retention window; replicated across at least two sovereign regions; NVMe-backed; failure engages the cold-archive fallback.

### 4.6 ColdArchiveIndex

**Role.** Cold UETR index.

Serves bounded-latency lookups for historical records; LICK-sealed records; retention aligned to sovereign policy; cold-archive replay composes the full record.

### 4.7 KorePayXUetrSearchService

**Role.** UETR-indexed authoritative search.

`KorePayX.Module/Services/KorePayXUetrSearchService.cs` — the single callable surface for UETR lookup, hides the hot/cold split behind a uniform contract.

### 4.8 SlowLaneCoupler

**Role.** KorePay demotion coupler.

Demotes a leg that no longer meets the instant-rail envelope to KorePay, preserving the UETR; demotion is anchored for audit.

### 4.9 ExpressEvidenceArchiver

**Role.** Express-evidence retention.

Retains admissions, rate-check snapshots, execution receipts and cold-archive entries under the sovereign retention class.

### 4.10 ExpressComplianceBridge

**Role.** Sentinel + KorePay bridge.

Brings the full KorePay compliance envelope into the express lane — screening, corridor posture, travel-rule — without sacrificing the velocity envelope.

### 4.99 Operational Flow

The canonical operational flow of KorePayX is:

**Admit → Rate-Check → Execute → Index → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

<div class="page-break"></div>

## 5. Public Interfaces & Data Contracts

KorePayX exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Submit an express payment (gRPC)

```proto
rpc SubmitExpressPayment(ExpressPaymentInstruction) returns (ExpressPaymentReceipt);

message ExpressPaymentInstruction {
  string uetr = 1;
  string corridor = 2;                    // inst.eu.sepa-inst | inst.za.payshap | inst.us.rtp | inst.us.fednow | inst.uk.fps
  string originator_kid = 3;
  string beneficiary_kid = 4;
  Money amount = 5;
  string instant_rail = 6;                // SEPA_INST | PAYSHAP | RTP | FEDNOW | FPS
  string r2p_reference = 7;               // optional — Request-to-Pay reference
}

message ExpressPaymentReceipt {
  string uetr = 1;
  ExpressPaymentState state = 2;          // ADMITTED | RATE_CHECKED | EXECUTED | INDEXED | ATTESTED | HELD
  string rail_receipt_ref = 3;
  string hot_index_handle = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp final_at = 6;
}
```

### 5.2 Hot-shard lookup (JSON)

```json
GET /v1/korepayx/lookup/4e0a9c8b2d6f1a7e3b5c9d0e4f8a1b2c6d3f
Authorization: Bearer <koreid-service-token>
Accept: application/json

{
  "uetr": "4e0a9c8b2d6f1a7e3b5c9d0e4f8a1b2c6d3f",
  "state": "ATTESTED",
  "rail": "SEPA_INST",
  "final_at": "2026-04-19T11:47:02.813Z",
  "hot_index": "payx-hot-shard-07",
  "archive_handle": null
}
```

### 5.3 Cold-archive replay (CLI)

```bash
korepayx archive-replay \
    --uetr a8c3b1e7f0d9c4b2a5e8d3f6c1b4a9e0d7c2 \
    --include-envelope \
    --include-rail-receipt \
    --report /var/evidence/korepayx/archive-replay.json
```

<div class="page-break"></div>

## 6. Security & Compliance

Security in KorePayX is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Impersonated counterparty on an instant rail | KoreID persona bind on every submission; instant rail accepts only persona-attested requests. |
| Tampering | Altered amount between admit and execute | Amount sealed in admission envelope; execution verifies the seal; mismatch fails closed and escalates. |
| Repudiation | Counterparty denies an executed express payment | Every execution produces a LICK-sealed receipt indexed in the UETR register; hot + cold shards hold the same record. |
| Information Disclosure | Leak of corridor-envelope headroom | Envelope metrics lens-scoped to corridor owner; counterparty-specific headroom gated by entitlement. |
| Denial of Service | Sustained flood against the R2P surface | R2P rate envelope + Sentinel escalation + HPA on admit pool; excess returns signed refusal. |
| Elevation of Privilege | Attempted execution outside the instant-rail envelope | Admit-side corridor check refuses non-instant requests on the instant surface; out-of-surface traffic demoted to KorePay. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seal on every express-payment envelope
- SHA-256 canonical hash of express-payment record anchored on KoreChain
- KoreID-bound signatures on originator, beneficiary and R2P initiator
- TLS 1.3 with mutual authentication on every instant-rail channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| EBA Guidelines on SEPA Instant | Euro instant-payment posture |
| SARB PayShap framework | South African instant-payment posture |
| Federal Reserve FedNow Operating Circular | US instant-rail integrity |
| UK Faster Payments Service rulebook | GBP instant-rail integrity |
| CPMI-IOSCO PFMI Principle 8 | Finality on express lanes |

### 6.4 Fail-Closed Posture

KorePayX is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

<div class="page-break"></div>

## 7. Operations & Observability

KorePayX is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| UETR lookup p99 | ≤ 5 ms | UETR → express record |
| Instant-rail finality p99 | ≤ 1.5 s | submit → confirmed on instant corridor |
| Envelope-breach hold coverage | 100% | no silent drop on breach |
| Hot-shard hit rate | ≥ 99.5% | active-window lookups |
| R2P round-trip p95 | ≤ 4 s | R2P request → creditor reply |

### 7.2 Runbook Triggers

- **Instant-rail latency breach.** Rail latency exceeds the sovereign instant envelope; corridor demoted from instant to slow; traffic routed via KorePay; rail-side incident opened.
- **Envelope exhaustion.** Per-counterparty envelope exhausted; further legs held; corridor-owner runbook decides envelope lift or formal refusal; customer never silently dropped.
- **Hot/cold split failure.** Hot shard unavailable; lookups served from cold (with latency SLO downgrade) until hot restored; Sentinel incident opened.
- **R2P initiator revocation.** R2P initiator revokes request mid-flow; creditor notified; executed leg (if any) held pending creditor confirmation.

### 7.3 Observability Surface

- KorePulse signals: `payx.admitted`, `payx.rate_checked`, `payx.executed`, `payx.indexed`, `payx.attested`, `payx.held`.
- Metrics: `lookup_latency_us`, `instant_finality_ms`, `envelope_hold_count`, `hot_hit_pct`, `r2p_round_trip_ms`.
- Traces: admit → rate-check → execute → index (hot / cold) → attest.
- Dashboards: Instant Corridor Headroom, Hot/Cold Split Health, R2P Funnel, Finality Latency.
- Per-leg UETR in structured logs across admit, execute and index.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Admission envelope | Hash-anchored admit record |
| Rate-check envelope | Envelope usage snapshot |
| Execution receipt | Instant-rail confirmation receipt |
| Hot-shard index entry | UETR → record handle |
| Cold archive entry | Long-retention record + anchor |

<div class="page-break"></div>

## 8. Deployment Footprint

The production footprint of KorePayX is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — express payment surface |
| Namespace | korepayx-prod |
| Runtime | .NET 10 (`KorePayX.Module.csproj`) + gRPC + shared FabricData lane with KorePay |
| Container image | kmsacr.azurecr.io/korepayx:v1.0.0-gfeb0c0155188 |
| Replica topology | 12 admit / 8 rate-check / 12 execute / 8 index (hot) / 4 index (cold) / 2 r2p |
| Resource footprint (per replica) | 4 vCPU / 8Gi per execute replica; NVMe-backed PV for hot UETR index |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

<div class="page-break"></div>

## 9. Integration Points

KorePayX holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KorePay | Shared compliance envelope and slow-lane coupling |
| KoreID | Persona bind on every instruction |
| Sentinel | Live sanctions and compliance posture |
| CorridorManagement | Instant-rail admissibility |
| KoreOracle | Instant-rail latency envelope feed |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| RailSync | Instant-rail UV plane |
| KoreLedger | Express-lane posting via shared FabricData |
| PaymentFinality | Finality-crystallisation coupling |
| OmniView | Instant-lane health and headroom |
| KoreChain | Execution-envelope anchoring |

<div class="page-break"></div>

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KorePayX. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| High-Velocity Rails | A standing sovereign commitment of KorePayX — instant and request-to-pay lanes first-class; micro-batching where rails demand. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic UETR Search | A standing sovereign commitment of KorePayX — sub-millisecond lookup across active and historical express payments. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Rate-Limit Envelope | A standing sovereign commitment of KorePayX — per-corridor, per-counterparty, per-hour envelope — breach = hold. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Request-to-Pay Compatibility | A standing sovereign commitment of KorePayX — native r2p envelope surfaces (creditor / debtor initiation). Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Hot / Cold Split | A standing sovereign commitment of KorePayX — active payments served from hot shard, historical from cold archive — same uetr. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Rate Limiter | A standing sovereign commitment of KorePayX — envelope breach holds the leg; no silent drop of a customer instruction. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Express-Lane Evidence | A standing sovereign commitment of KorePayX — each express payment carries a reduced but complete evidence envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Admit | A declared step in the canonical operational flow of KorePayX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Rate-Check | A declared step in the canonical operational flow of KorePayX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Execute | A declared step in the canonical operational flow of KorePayX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Index | A declared step in the canonical operational flow of KorePayX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KorePayX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KorePayX. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korepay | A versioned, signed, policy-bound interface with korepay. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to railsync | A versioned, signed, policy-bound interface with railsync. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

<div class="page-break"></div>

## 9b. Data & Persistence

Data held by KorePayX falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KorePayX is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

<div class="page-break"></div>

## 9c. Governance & Change Control

KorePayX is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KorePayX operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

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

Every externally-observable transition performed by KorePayX produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korepayx' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KorePayX in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Impersonated counterparty on an instant rail

**Adversary intent.** An actor attempts the following against KorePayX: impersonated counterparty on an instant rail. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** KoreID persona bind on every submission; instant rail accepts only persona-attested requests.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepayx.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered amount between admit and execute

**Adversary intent.** An actor attempts the following against KorePayX: altered amount between admit and execute. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Amount sealed in admission envelope; execution verifies the seal; mismatch fails closed and escalates.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepayx.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies an executed express payment

**Adversary intent.** An actor attempts the following against KorePayX: counterparty denies an executed express payment. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every execution produces a LICK-sealed receipt indexed in the UETR register; hot + cold shards hold the same record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepayx.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

<div class="page-break"></div>

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KorePayX from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KorePayX. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KorePayX over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Admit.**

KorePayX performs the `admit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Rate-Check.**

KorePayX performs the `rate-check` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Execute.**

KorePayX performs the `execute` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Index.**

KorePayX performs the `index` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

KorePayX performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

<div class="page-break"></div>

## 10. Risk Register

Inherent and residual risk ratings for KorePayX are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-PX-01 | Instant-rail latency breach silent propagation | High | Latency envelope + corridor demotion + Sentinel escalation; residual Low. |
| RR-PX-02 | Hot-shard data loss | High | Replicated hot shard + cold-archive replay + anchored state reconstruction; residual Low. |
| RR-PX-03 | R2P initiator fraud | Medium | Persona bind + creditor confirmation + executed-leg hold; residual Low. |
| RR-PX-04 | Envelope mis-configuration | Medium | Quorum-provisioned envelopes + corridor-owner ratification + governance review; residual Medium. |
| RR-PX-05 | Cold-archive retention gap | Medium | Sovereign retention SLO + RegulatoryGateway disclosure on gap; residual Low. |

<div class="page-break"></div>

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| UETR lookup p99 | ≤ 5 ms | UETR → express payment record |
| Instant-rail finality p99 | ≤ 1.5 s | submit → rail-confirmed on instant corridor |
| Rate-envelope hold coverage | 100% | no drop on breach — hold-or-execute |
| Hot-shard hit rate | ≥ 99.5% | active-window lookups served from hot shard |
| R2P round-trip p95 | ≤ 4 s | R2P request → creditor reply |

<div class="page-break"></div>

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- EBA Guidelines on SEPA Instant — Euro instant payments
- SARB PayShap framework — South African instant payments
- Federal Reserve FedNow Operating Circular
- UK Faster Payments Service rulebook
- CPMI-IOSCO PFMI Principle 8 — Settlement finality
- ISO 20022 pacs.008 / pain.013 — Instant payment shapes
- NIST FIPS 180-4 — SHA-256
- ISO 27001 Annex A.12 / A.14 — Operations and secure development
- KoreNet internal: `KorePayX.Module/Services/KorePayXUetrSearchService.cs`
- KoreNet internal: `KorePay.Module` — slow-lane coupler and compliance surface

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-067.*
