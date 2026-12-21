# FX — Sovereign foreign-exchange engine with rate envelopes, hedged positions and UETR-linked settlement

**Publication.** KN-WP-048 · Core Platform · FX
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

FX is the sovereign foreign-exchange engine of the Kore Nation.
It is authoritative for every cross-currency exposure the
platform admits — every quote, every match, every hedge leg,
every net open position on the book. Every quote derives from a
KoreOracle mid, is bounded by the sovereign rate envelope
published per corridor, and carries a UETR that follows both the
buy leg and the sell leg through their respective rails to
settlement.

An FX match is matched against an opposite-side obligation before
it is released. That opposite side may be another customer order,
a scheduled corridor flow, a hedge leg booked against a
correspondent, or — when none is available in the book — a
hedge leg opened on a Kore-operated exchange venue (KoreExchange
for sovereign venues, KoreDex for the sovereign DEX). The match
is posted to the hedge ledger; the hedge ledger surfaces the net
open position to governance continuously and holds any further
match that would breach the net-open envelope. Settlement is
coupled to the atomic-settlement primitive — both legs crystallise
or neither does. A match whose settlement partially fails is
escalated as a sovereign incident, never silently rolled back.

FX is paired with KoreOracle (mid rate), KoreLedger (posting),
KoreExchange / KoreDex (hedge venues), Stablecoin (settlement
tokens), NostroManagement (correspondent-side coverage),
CorridorManagement (corridor scope), PaymentFinality
(crystallisation) and Sentinel (incident escalation). It operates
under the Kore Society Sovereign DAO Cooperative's FX mandate,
with the Sovereign Operator accountable for rate-envelope
discipline, net-open governance and atomic-settlement integrity.

This white paper defines, in sovereign institutional terms, the constitutional role of FX inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *FX operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

FX carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Rate Envelope | Sovereign rate band around oracle mid |
| Matched Position | Every leg matched to an opposite-side obligation |
| Atomic Settlement Link | Coupled to atomic settlement primitive |
| UETR Indexing | Cross-leg UETR traceability |
| Hedge Ledger | Deterministic hedge position and unwind |
| Sovereign Posture | Net open position surfaced to governance |

## 3. Scope & Positioning

**FX is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Rate Envelope, Matched Position, Atomic Settlement Link, UETR Indexing, Hedge Ledger, Sovereign Posture |
| Primary flow | Quote → Match → Hedge → Settle → Attest |
| Upstream dependencies (authoritative sources) | KoreOracle, KoreID, NostroManagement, CorridorManagement, KoreTreasury |
| Downstream consumers (authoritative sinks) | KoreLedger, KoreExchange, KoreDex, Stablecoin, PaymentFinality, Sentinel |
| Regulatory classification | FX Global Code, CPMI-IOSCO PFMI Principle 8 / 9, MiFID II / MiFIR |

**FX is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

FX is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 FXService

**Role.** Authoritative FX engine.

Accepts quote and order requests, composes quotes, routes matches and drives settlement. Lives in `FX.Module/Services/FXService.cs` with grpc surface via `FXGrpcService`.

### 4.2 RateEnvelopeEngine

**Role.** Sovereign rate-band governor.

Applies the sovereign rate envelope around the KoreOracle mid per corridor; a quote outside the envelope is rejected and the attempt logged for governance review.

### 4.3 MatchingEngine

**Role.** Opposite-side obligation matcher.

Matches a request against book obligations, scheduled corridor flows, correspondent coverage and hedge-venue liquidity — in that priority — before release.

### 4.4 HedgeLedger

**Role.** Net-open position ledger.

Records hedge legs, exposes the net open position per corridor and per currency pair continuously, and holds any further match that would breach the net-open envelope.

### 4.5 AtomicSettlementBinder

**Role.** Atomic-settlement primitive hook.

Couples buy and sell legs to the atomic-settlement primitive so both legs crystallise or neither does; a partial crystallisation is escalated as a sovereign incident.

### 4.6 CorrespondentCoverage

**Role.** NostroManagement coverage binder.

Validates correspondent-side coverage for each out-leg against NostroManagement, holds any leg without coverage and flags the gap to Sentinel.

### 4.7 FxUetrSearchService

**Role.** UETR-indexed FX lookup.

Implemented in `FX.Module/Services/FXUetrSearchService.cs`; exposes cross-leg UETR search so an operator can trace a paired-currency flow end to end.

### 4.8 PositionAttestor

**Role.** Governance posture publisher.

Publishes net-open position, realised and unrealised P&L, envelope utilisation and hedge coverage to governance dashboards and to RegulatoryGateway's FX lens.

### 4.99 Operational Flow

The canonical operational flow of FX is:

**Quote → Match → Hedge → Settle → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

FX exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Quote and match (gRPC)

```proto
rpc Quote(QuoteRequest) returns (QuoteReceipt);
rpc Match(MatchRequest) returns (MatchReceipt);

message QuoteRequest {
  string pair = 1;                 // ZAR/USD | USD/EUR | EUR/GBP | USD/AED | SGD/USD | USD/JPY
  double notional = 2;
  string side = 3;                 // BUY | SELL
  string corridor = 4;
  string customer_kid = 5;
}

message QuoteReceipt {
  string quote_id = 1;
  double rate = 2;
  google.protobuf.Timestamp valid_until = 3;
  string envelope_hash = 4;
}

message MatchRequest {
  string quote_id = 1;
  string counterparty_uetr = 2;
}

message MatchReceipt {
  string pair_uetr = 1;
  string hedge_venue = 2;          // BOOK | KOREEXCHANGE | KOREDEX | NOSTRO
  string atomic_anchor = 3;
}
```

### 5.2 Sovereign rate envelope update (JSON)

```json
POST /v1/fx/envelope
Authorization: Bearer <governance-quorum-token>

{
  "corridor": "kn-zar-za",
  "pair": "ZAR/USD",
  "mid_source": "oracle:fx.zarusd.mid",
  "band_bps": 25,
  "effective_from": "2026-04-19T12:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:fx_gov_a", "sig": "bls:0x2ec3..."},
    {"signer_kid": "kid:fx_gov_b", "sig": "bls:0xb9a4..."}
  ]
}
```

### 5.3 FX UETR lookup (CLI)

```bash
fx search-uetr \
    --uetr 8e1c3a7f0b2d4e6a9c1b3d5f7a0e2c4b6d8f \
    --include-hedge-leg \
    --report /var/evidence/fx/lookup.json
```

## 6. Security & Compliance

Security in FX is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Altered quote in flight | Quotes carry a canonical hash bound to the KoreOracle mid, the corridor envelope and the customer tier; mismatch at acceptance voids the quote. |
| Spoofing | Fabricated counterparty match | Matches are bound to KoreID-signed book obligations or hedge-venue fills; unsigned matches are refused by MatchingEngine. |
| Information Disclosure | Leak of net-open position to market participant | Net-open state is lens-scoped to treasury / governance; market-participant lenses show only executed prints. |
| Repudiation | Counterparty denies a filled leg | Every fill carries the pair-wise UETR, the canonical fill hash and the atomic-settlement anchor; reversal requires breaking the anchored record. |
| Elevation of Privilege | Attempt to quote outside rate envelope | RateEnvelopeEngine refuses any quote outside the sovereign band; attempts are logged for governance review. |
| Denial of Service | Order-book flood from a single counterparty | MatchingEngine enforces per-counterparty admission limits; sustained flood escalates through Sentinel. |

### 6.2 Cryptographic Primitives

- KoreID signatures on every order and fill record
- SHA-256 canonical hash on every fill anchored on KoreChain
- HMAC-SHA256 LICK seals on corridor rate-envelope publications
- TLS 1.3 mutual authentication on every hedge-venue connection

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FX Global Code | Principles of good practice in the wholesale FX market |
| CPMI-IOSCO PFMI Principle 8 / 9 | Settlement finality and money settlements |
| MiFID II / MiFIR | Transaction reporting and best execution |
| SOC 2 Type II | Trading-surface integrity |
| ISO 27001 A.12 / A.13 | Operations and communications |

### 6.4 Fail-Closed Posture

FX is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

FX is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Quote latency p99 | ≤ 90 ms | request to quote |
| Match ratio | ≥ 99.8% | fills with opposite-side coverage |
| Net-open drift | ≤ 0.1% | vs sovereign position envelope |
| Envelope violation rate | 0 | fills outside the sovereign rate envelope |
| Settlement-atomicity rate | 100% | both legs crystallise or neither |

### 7.2 Runbook Triggers

- **Oracle mid freshness gap.** KoreOracle tick stale beyond the feed SLA; RateEnvelopeEngine widens the held-quote window and Sentinel alert opens; quoting resumes on mid refresh.
- **Hedge coverage gap.** A leg cannot find opposite-side coverage; MatchingEngine routes to hedge-venue; if venue is unavailable, leg held and Sentinel alert fires.
- **Net-open envelope breach attempt.** Match would breach net-open envelope; MatchingEngine rejects; governance notified if the envelope is persistently constrained.
- **Atomic-settlement partial.** One leg fails crystallisation; sovereign incident; paired leg reversed; root cause investigated through PaymentFinality's reconciliation record.

### 7.3 Observability Surface

- KorePulse signals: `fx.quoted`, `fx.matched`, `fx.hedged`, `fx.settled`, `fx.envelope.violation`, `fx.atomic.partial`.
- Metrics: `quote_latency_ms`, `match_ratio`, `net_open_utilisation_pct`, `hedge_coverage_ratio`, `atomic_settlement_success_rate`.
- Traces: quote → match → hedge → settle → attest → anchor.
- Dashboards: FX Net-Open Heatmap, Match Ratio, Rate Envelope Adherence, Hedge Coverage.
- Per-leg pair-UETR + corridor + net-open slice in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-quote canonical hash | Deterministic quote record |
| Per-fill KoreID-bound receipt | Counterparty attestation |
| Per-fill atomic-settlement anchor | Dual-leg KoreChain anchor |
| Per-corridor envelope record | Sovereign rate-band disclosure |

## 8. Deployment Footprint

The production footprint of FX is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — fx namespace |
| Namespace | fx-prod |
| Runtime | .NET 10 (`FX.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/fx:v1.0.0-g6956e1dffd68 |
| Replica topology | 8 quote / 6 match / 4 hedge / 4 settle / 2 uetr-search |
| Resource footprint (per replica) | 4 vCPU / 8Gi per match replica; HPA on request depth |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

FX holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreOracle | Sovereign mid + corridor envelope feed |
| KoreID | Counterparty identity |
| NostroManagement | Correspondent coverage |
| CorridorManagement | Corridor scope + schedule |
| KoreTreasury | Settlement-account funding |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Match posting |
| KoreExchange | Hedge venue |
| KoreDex | DEX hedge venue |
| Stablecoin | Settlement tokens |
| PaymentFinality | Finality crystallisation |
| Sentinel | Partial-settlement escalation |
| RegulatoryGateway | FX reporting lens |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of FX. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Rate Envelope | A standing sovereign commitment of FX — sovereign rate band around oracle mid. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Matched Position | A standing sovereign commitment of FX — every leg matched to an opposite-side obligation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Atomic Settlement Link | A standing sovereign commitment of FX — coupled to atomic settlement primitive. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Indexing | A standing sovereign commitment of FX — cross-leg uetr traceability. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Hedge Ledger | A standing sovereign commitment of FX — deterministic hedge position and unwind. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Posture | A standing sovereign commitment of FX — net open position surfaced to governance. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Quote | A declared step in the canonical operational flow of FX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Match | A declared step in the canonical operational flow of FX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Hedge | A declared step in the canonical operational flow of FX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of FX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of FX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within FX. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreoracle | A versioned, signed, policy-bound interface with koreoracle. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreexchange | A versioned, signed, policy-bound interface with koreexchange. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koredex | A versioned, signed, policy-bound interface with koredex. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by FX falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in FX is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

FX is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

FX operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by FX produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'fx' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by FX in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Altered quote in flight

**Adversary intent.** An actor attempts the following against FX: altered quote in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Quotes carry a canonical hash bound to the KoreOracle mid, the corridor envelope and the customer tier; mismatch at acceptance voids the quote.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.fx.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Fabricated counterparty match

**Adversary intent.** An actor attempts the following against FX: fabricated counterparty match. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Matches are bound to KoreID-signed book obligations or hedge-venue fills; unsigned matches are refused by MatchingEngine.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.fx.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Leak of net-open position to market participant

**Adversary intent.** An actor attempts the following against FX: leak of net-open position to market participant. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Net-open state is lens-scoped to treasury / governance; market-participant lenses show only executed prints.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.fx.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing FX from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in FX. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to FX over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Quote.**

FX performs the `quote` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Match.**

FX performs the `match` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Hedge.**

FX performs the `hedge` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Settle.**

FX performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

FX performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for FX are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-FX-01 | Quote outside sovereign rate envelope | High | RateEnvelopeEngine hard-reject + governance-review logging; residual Low. |
| RR-FX-02 | Atomic-settlement partial on a fill | Catastrophic | AtomicSettlementBinder + sovereign-incident path + paired reversal; residual Medium. |
| RR-FX-03 | Net-open envelope breach | High | HedgeLedger continuous surface + MatchingEngine hard-stop; residual Low. |
| RR-FX-04 | Correspondent coverage gap | Medium | NostroManagement coverage validation + Sentinel escalation; residual Low. |
| RR-FX-05 | Counterparty match forgery | High | KoreID signer bind on every book obligation + unsigned-match refusal; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Quote latency p99 | ≤ 90 ms | request to quote |
| Match ratio | ≥ 99.8% | fills with opposite-side coverage |
| Net-open drift | ≤ 0.1% | vs sovereign position envelope |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FX Global Code — Wholesale FX market conduct principles
- CPMI-IOSCO PFMI Principle 8 / 9 — Settlement finality and money settlements
- MiFID II / MiFIR — Transaction reporting and best execution
- SOC 2 Type II — Trading-surface integrity
- ISO 27001 Annex A.12 / A.13 — Operations and communications
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `FX.Module/Services/*` (FXService, FXGrpcService, FXUetrSearchService)
- KoreNet internal: `KoreOracle.Module` — sovereign mid and envelope feeds

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-048.*
