# KoreExchange — Institutional internal exchange with quorum-governed price discovery

**Publication.** KN-WP-032 · Core Platform · Venue
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreExchange is the Kore Nation's institutional internal exchange — a
central limit order book venue for corridor-scoped books in which every
order is UETR-bound, every counterparty is KoreID-attested, and every
match clears through a sovereign quorum rather than a single-operator
clearing authority. Books are partitioned by corridor and currency
pair; a book only exists for a corridor once the corridor has been
admitted to the venue by signed governance and the underlying asset's
KoreVault reserve posture is in steady state.

The module's doctrinal posture is *price discovery is a sovereign act*.
Orders are admitted only from parties who carry a venue-valid KoreID
entitlement; every order carries a LICK envelope signing the intent to
trade, the price and the size; every match emits an evidence record
that is UETR-keyed on both legs and published to KoreLedger, KoreChain
and OmniView simultaneously. Market integrity is not an afterthought
but an architectural requirement: Sentinel subscribes live to the
match stream through `KrptEngine` and raises anomalies (layering,
spoofing, wash-trading, quote-stuffing) in real time; the venue can be
quorum-paused by the Sovereign Operator Kore Society Sovereign DAO
Cooperative without operator intervention.

Clearing is executed by KoreSettlement through KoreOrchestrator sagas.
On a match, KoreExchange emits a `match.confirmed` event that drives a
two-leg settlement — typically a delivery-versus-payment across
KoreVault slices on one side and KoreChain-attested tokenised value on
the other — with Sentinel clearance on each leg before KoreLedger
posts finality. No leg of a match is considered cleared until both legs
have been posted and the combined envelope has been anchored on
KoreChain within the finality window.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreExchange inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreExchange operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreExchange carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Central Limit Order Book | Institutional depth and governance |
| UETR-Bound Orders | Every order traceable end-to-end |
| Corridor-Scoped Books | One book per sovereign corridor |
| Quorum Clearing | Multi-party settlement authority |
| Surveillance Hook | Feeds Sentinel for market integrity |
| Omnivision Drift | Book state reconciled to ledger |

## 3. Scope & Positioning

**KoreExchange is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Central Limit Order Book, UETR-Bound Orders, Corridor-Scoped Books, Quorum Clearing, Surveillance Hook, Omnivision Drift |
| Primary flow | Enrol → Quote → Match → Clear → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, Sentinel, LICK, KoreNation |
| Downstream consumers (authoritative sinks) | KoreOrchestrator, KoreSettlement, KoreChain, Sentinel, OmniView, KoreAudit |
| Regulatory classification | MiFID II, EMIR, IOSCO Principles |

**KoreExchange is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreExchange is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 ExchangeService

**Role.** Order / book / match surface.

Accepts orders, maintains the central limit order book per corridor-currency pair, and runs the match engine. Every order is LICK-signed and KoreID-attested; every match emits a signed evidence record.

### 4.2 CorridorBook

**Role.** Per-corridor central limit order book.

In-memory order book sharded by corridor-currency pair with a persistent mirror to the sovereign event store. Holds bid / ask depth, last trade, cancelled orders and the rolling integrity surveillance state.

### 4.3 MatchEngine

**Role.** Deterministic price-time priority matcher.

Matches crossing orders on price-time priority with sub-5ms p99 latency. Deterministic replay is supported from the event store for post-hoc surveillance and regulator queries.

### 4.4 ClearingCoordinator

**Role.** KoreOrchestrator saga driver for settlement.

On a confirmed match, composes a two-leg saga and hands it to KoreOrchestrator. Both legs must be cleared — typically DvP across KoreVault slices on one leg and KoreChain-attested tokenised value on the other — before the match moves to final.

### 4.5 IntegritySurveillanceHook

**Role.** Sentinel live-feed for market abuse.

Streams order book events, order lifecycles and match outcomes to Sentinel's `KrptEngine` for layering, spoofing, wash-trading and quote-stuffing detection. Sentinel postures can pause the venue.

### 4.6 KoreExchangeUetrSearchService

**Role.** UETR-keyed trade lookup.

Resolves every order, cancel, amend and match by UETR or KoreID counterparty within sub-50ms across the platform history. Supports regulator queries and counterparty statements.

### 4.7 QuorumPauseGate

**Role.** Governance-level venue pause control.

Permits the Sovereign Operator Kore Society Sovereign DAO Cooperative to pause a book (or the entire venue) under quorum signature, halting further matches without operator intervention. Pause state is KoreChain-anchored.

### 4.8 OmniViewFeed

**Role.** Book-state drift publication.

Publishes the per-book position state to the UV plane on a rolling cadence so that OmniView can reconcile book state against KoreVault and KoreLedger without polling the match engine directly.

### 4.99 Operational Flow

The canonical operational flow of KoreExchange is:

**Enrol → Quote → Match → Clear → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreExchange exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Order submission (JSON)

```json
POST /v1/exchange/orders
Authorization: Bearer <koreid-token>
x-lick-signature: <hmac-sha256>

{
  "order_id": "ord_01HQY7AM...",
  "corridor_id": "KCS-USD/KCS-ZAR",
  "side": "BUY",
  "type": "LIMIT",
  "price": "18.4200",
  "size": "250000000",
  "time_in_force": "GTC",
  "koreid_counterparty": "kid:ctp_acme_capital_za"
}
```

### 5.2 Match confirmed (event)

```yaml
event: exchange.match.confirmed
emitted_at: 2026-04-19T09:04:18.221Z
match_id: mtc_01HQY7C8...
corridor_book: KCS-USD/KCS-ZAR
price: '18.4200'
size: '250000000'
buy_order: ord_01HQY7AM...
sell_order: ord_01HQY7AK...
clearing_saga_id: sag_01HQY7CA...
anchor_id: kcn_0x92af...e4
```

### 5.3 Venue pause (governance)

```json
POST /v1/exchange/venue/pause
Authorization: Bearer <koreid-governance-token>

{
  "scope": "book",
  "corridor_book": "KCS-USD/KCS-ZAR",
  "reason": "integrity_review_layering_pattern",
  "quorum_signers": ["kid:gov_a", "kid:gov_b", "kid:gov_c"],
  "sentinel_clearance_id": "sen_01HQY7CD..."
}
```

## 6. Security & Compliance

Security in KoreExchange is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Order-book manipulation (layering / spoofing) | IntegritySurveillanceHook streams live to Sentinel KrptEngine; detections raise postures up to venue pause. |
| Elevation of Privilege | Trade entry without KoreID entitlement | Order entry gate is KoreID-entitlement bound; unentitled parties cannot reach the book. |
| Denial of Service | Order flooding | Per-identity rate limits + fair-queueing + Sentinel anomaly escalation on burst rates outside envelope. |
| Tampering | Match-engine determinism breach | Match engine is deterministic-replayable from the event store; discrepancies between live and replay raise CRIT-2. |
| Repudiation | Counterparty denies an order | Every order carries a LICK envelope binding signer KoreID, price, size and intent; anchored on KoreChain. |
| Information Disclosure | Pre-trade order leakage | Order book visibility is entitlement-graded; L2/L3 depth is restricted by corridor policy. |
| Elevation of Privilege | Venue control operations outside governance | QuorumPauseGate requires a sovereign operator quorum; no single operator can pause or resume a book. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK signatures on every order and every match record
- BLS threshold signatures on venue-level pause / resume envelopes
- SHA-256 event-store hash chain
- mTLS between entry gates and the match engine

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| MiFID II | Market integrity, pre-and-post-trade transparency |
| EMIR | Trade reporting where applicable to corridor scope |
| IOSCO Principles | Fair and orderly markets discipline |
| ISO 27037 | Evidence chain of custody for surveillance |

### 6.4 Fail-Closed Posture

KoreExchange is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreExchange is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Match latency p99 | ≤ 5 ms | in-book |
| Clearing finality | ≤ 30 s | match-to-anchor |
| Order acceptance p99 | ≤ 20 ms | entry gate |
| Integrity-signal MTTR | ≤ 2 min | post-Sentinel surface |
| Availability | ≥ 99.99% | rolling 30-day |

### 7.2 Runbook Triggers

- **Abuse pattern detected.** Sentinel raises posture; QuorumPauseGate pauses book on governance quorum; composes incident pack.
- **Clearing leg fail.** Retry via KoreOrchestrator saga; on second fail escalate to operations; compose break if third fail.
- **Book-state drift on OmniView.** Reconcile against event store; if discrepancy, replay from last anchor.
- **Entry-gate entitlement mismatch.** Reject order; require KoreID refresh; escalate to counterparty if recurring.
- **Match-engine latency breach.** Scale matching shard; engage DR sibling if p99 remains breached for > 5 min.

### 7.3 Observability Surface

- KorePulse signals: `exchange.order.accepted`, `exchange.match.confirmed`, `exchange.venue.paused`, `exchange.integrity.alert`.
- Metrics: `match_latency_us`, `clearing_latency_seconds`, `integrity_alert_count`, `book_depth`.
- Per-order LICK signature + KoreID + anchor id in structured logs; per-match evidence envelope.
- Traces: match → saga → clearing → anchor.
- Dashboards: Venue Health, Match Latency, Integrity Alerts.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-order signed envelope | LICK envelope + KoreID + intent hash |
| Per-match signed evidence record | KoreChain anchored within finality window |
| Per-venue-pause governance envelope | Quorum signers + reason |
| Per-surveillance-alert incident pack | Anchored + entitlement-delivered |

## 8. Deployment Footprint

The production footprint of KoreExchange is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreexchange namespace |
| Namespace | koreexchange-prod |
| Runtime | .NET 10 + deterministic match engine + persistent event store |
| Container image | kmsacr.azurecr.io/koreexchange:v1.0.0-g298878391ca4 |
| Replica topology | 4 entry / 6 match-shard / 4 clearing / 2 surveillance-feeder |
| Resource footprint (per replica) | 4 vCPU / 8Gi per match-shard; elevated memory for book state |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreExchange holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Entitlement-attested order entry |
| KoreVault | Pre-trade collateral posture |
| Sentinel | Pre-trade risk clearance |
| LICK | Per-order LICK envelope |
| KoreNation | Corridor governance posture |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Two-leg clearing sagas |
| KoreSettlement | Leg-settlement dispatch |
| KoreChain | Match-evidence anchor |
| Sentinel | Live surveillance feed |
| OmniView | Book-state drift publication |
| KoreAudit | Order / match evidence |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreExchange. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Central Limit Order Book | A standing sovereign commitment of KoreExchange — institutional depth and governance. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Bound Orders | A standing sovereign commitment of KoreExchange — every order traceable end-to-end. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Corridor-Scoped Books | A standing sovereign commitment of KoreExchange — one book per sovereign corridor. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum Clearing | A standing sovereign commitment of KoreExchange — multi-party settlement authority. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Surveillance Hook | A standing sovereign commitment of KoreExchange — feeds sentinel for market integrity. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Omnivision Drift | A standing sovereign commitment of KoreExchange — book state reconciled to ledger. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Enrol | A declared step in the canonical operational flow of KoreExchange. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Quote | A declared step in the canonical operational flow of KoreExchange. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Match | A declared step in the canonical operational flow of KoreExchange. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Clear | A declared step in the canonical operational flow of KoreExchange. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreExchange. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreExchange. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koresettlement | A versioned, signed, policy-bound interface with koresettlement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreExchange falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreExchange is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreExchange is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreExchange operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreExchange produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreexchange' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreExchange in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Order-book manipulation (layering / spoofing)

**Adversary intent.** An actor attempts the following against KoreExchange: order-book manipulation (layering / spoofing). The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** IntegritySurveillanceHook streams live to Sentinel KrptEngine; detections raise postures up to venue pause.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreexchange.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Elevation of Privilege: Trade entry without KoreID entitlement

**Adversary intent.** An actor attempts the following against KoreExchange: trade entry without koreid entitlement. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Order entry gate is KoreID-entitlement bound; unentitled parties cannot reach the book.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreexchange.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Denial of Service: Order flooding

**Adversary intent.** An actor attempts the following against KoreExchange: order flooding. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Per-identity rate limits + fair-queueing + Sentinel anomaly escalation on burst rates outside envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreexchange.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreExchange from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreExchange. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreExchange over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Enrol.**

KoreExchange performs the `enrol` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Quote.**

KoreExchange performs the `quote` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Match.**

KoreExchange performs the `match` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Clear.**

KoreExchange performs the `clear` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

KoreExchange performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreExchange are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-EX-01 | Market abuse undetected | High | IntegritySurveillanceHook live + Sentinel KrptEngine; residual Low. |
| RR-EX-02 | Match-engine determinism breach | Catastrophic | Deterministic replay required; halt on mismatch; residual Low. |
| RR-EX-03 | Venue control without governance | Catastrophic | QuorumPauseGate sole control path; residual Low. |
| RR-EX-04 | Clearing-leg fail | High | Saga-retry + break workflow + supervisor escalation; residual Medium. |
| RR-EX-05 | Pre-trade data leakage | Medium | Entitlement-graded book visibility; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Match latency | ≤ 5 ms p99 | in-book matching |
| Clearing finality | ≤ 30 s | match-to-anchor |
| Integrity events | 0 silent | every breach raised |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- MiFID II — Markets in Financial Instruments Directive
- EMIR — European Market Infrastructure Regulation (where applicable)
- IOSCO Principles for Financial Market Infrastructures
- ISO 27037 — Digital evidence chain of custody
- FIX Protocol 5.0 SP2 — Order routing reference
- KoreNet internal: `KoreExchange.Module/Services/IExchangeService.cs`, `KoreExchangeUetrSearchService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-032.*
