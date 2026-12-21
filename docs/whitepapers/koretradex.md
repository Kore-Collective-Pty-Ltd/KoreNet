# KoreTradeX — Sovereign trade-execution surface with pre-trade gating and post-trade anchoring

**Publication.** KN-WP-075 · Core Platform · Trade Execution
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreTradeX is the sovereign trade-execution surface of the Kore
Nation. It is the module through which admitted participants
request trade executions against the sovereign order book, the
FX engine and the clearing pipeline. Every execution carries a
pre-trade envelope gate, a sovereign rate envelope anchored on
KoreOracle, a participant-exposure gate anchored on the
governance exposure envelope, and a post-trade anchor on
KoreChain, BTC and ETH. No execution bypasses any of those
gates — a fill outside the envelope is a Sentinel incident and
is held rather than booked.

A KoreTradeX trade is an atomic construct. The quote carries a
canonical hash, a validity window and a signer identity. The
match advances against quote-hash equality and participant-
exposure availability, never on a mutated quote. The
confirmation composes a dual-entry posting to KoreLedger under
the trade UETR and hands the settlement leg to
SettlementClearing for cycle-close crystallisation, with
PaymentFinality classifying the terminal state. Exposure is
netted continuously against the governance envelope so that
surge booking never slips past the envelope even during a
thin-market window.

KoreTradeX is paired with KoreOracle (rate envelope and mid
feed), FX (currency bridging), KoreExchange (book + depth),
SettlementClearing (cycle settlement), PaymentFinality
(crystallisation), Sentinel (incident escalation),
RegulatoryGateway (transaction reporting) and KoreLedger
(posting). It operates under the Kore Society Sovereign DAO
Cooperative's trading mandate, with the Sovereign Operator
accountable for envelope adherence, exposure discipline and
post-trade anchoring.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreTradeX inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreTradeX operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreTradeX carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Pre-Trade Gating | Every trade admitted only after envelope + credit gate |
| Sovereign Rate Envelope | Execution inside the KoreOracle-published rate band |
| Post-Trade Anchoring | Every filled leg anchored before confirmation |
| UETR Linkage | Trade UETR threads match, confirm, settle, anchor |
| Settlement Discipline | Atomic coupling to SettlementClearing and PaymentFinality |
| Risk Netting | Exposure-netted margin consumed against the governance envelope |

## 3. Scope & Positioning

**KoreTradeX is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Pre-Trade Gating, Sovereign Rate Envelope, Post-Trade Anchoring, UETR Linkage, Settlement Discipline, Risk Netting |
| Primary flow | Quote → Match → Confirm → Settle → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, KoreOracle, KoreExchange, FX, Sentinel |
| Downstream consumers (authoritative sinks) | KoreLedger, SettlementClearing, PaymentFinality, KoreChain, RegulatoryGateway, OmniView |
| Regulatory classification | MiFID II / MiFIR, FX Global Code, CPMI-IOSCO PFMI Principle 7 |

**KoreTradeX is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreTradeX is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreTradeXService

**Role.** Trade admission and match surface.

Admits every trade request, allocates the trade UETR, resolves the quote hash and drives the trade through match, confirm, settle and anchor.

### 4.2 PreTradeGate

**Role.** Envelope and credit gate.

Evaluates the quote against the KoreOracle-published sovereign rate envelope and the participant's exposure envelope; trades outside either envelope are refused pre-match.

### 4.3 QuoteCanonicaliser

**Role.** Canonical-hash quote surface.

Canonicalises every quote to a deterministic JSON form, hashes it under SHA-256 and binds the hash to the quote's validity window; a mutated quote fails at match.

### 4.4 MatchingEngine

**Role.** Sovereign matching surface.

Matches admitted quotes against the KoreExchange book under price-time priority; each fill references the accepted quote hash and the participant's exposure seat.

### 4.5 ConfirmationService

**Role.** Dual-entry posting composer.

Composes the dual-entry posting under the trade UETR and hashes the fill into the module's hash chain before settlement handoff.

### 4.6 SettlementBridge

**Role.** Clearing-cycle settlement handover.

Hands the settlement leg to SettlementClearing for cycle-close crystallisation and to PaymentFinality for classification of the terminal state.

### 4.7 PostTradeAnchor

**Role.** Triple-chain post-trade anchor.

Anchors every fill on KoreChain, BTC and ETH within the post-trade anchor window; confirmation is withheld until the anchor triple is present.

### 4.8 SentinelGate

**Role.** Incident-aware admission gate.

Consults Sentinel posture for the corridor, the instrument and the participants; a posture incident holds the quote and does not match.

### 4.9 KoreTradeXUetrSearchService

**Role.** UETR-indexed trade lookup.

Exposes the authoritative UETR-indexed trade search, implemented in `KoreTradeX.Module/Services/KoreTradeXUetrSearchService.cs`; the primary handle for OmniView, RegulatoryGateway and KoreAudit.

### 4.10 EvidenceVault

**Role.** Per-trade evidence envelope.

Retains the quote hash, the exposure snapshot, the match record, the posting hash, the anchor triple and the settlement handoff under the regulatory retention class.

### 4.99 Operational Flow

The canonical operational flow of KoreTradeX is:

**Quote → Match → Confirm → Settle → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreTradeX exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Request a trade match (gRPC)

```proto
rpc SubmitTrade(TradeRequest) returns (TradeReceipt);

message TradeRequest {
  string uetr = 1;
  string instrument = 2;                 // FX:ZAR-USD | BOND:ZAR10 | SPOT:XAU-USD
  TradeSide side = 3;                    // BUY | SELL
  Money amount = 4;
  string quote_id = 5;
  string quote_hash = 6;                 // canonical JSON SHA-256
  string participant_kid = 7;
}

message TradeReceipt {
  string uetr = 1;
  string trade_id = 2;
  string fill_hash = 3;
  Money filled_amount = 4;
  TradeState state = 5;                  // QUOTED | MATCHED | CONFIRMED | SETTLED | ANCHORED
  repeated string anchor_triple = 6;
  google.protobuf.Timestamp confirmed_at = 7;
}
```

### 5.2 Exposure-envelope check (JSON)

```json
POST /v1/koretradex/exposure
Authorization: Bearer <governance-envelope-token>

{
  "participant_kid": "kid:fund_ret_a0b1c2d3e4f5",
  "instrument_class": "FX",
  "window": {"from": "2026-04-01T00:00:00Z", "to": "2026-04-19T23:59:59Z"},
  "envelope_limit_zar": 25000000000,
  "envelope_used_zar": 18250000000,
  "envelope_remaining_zar": 6750000000,
  "sentinel_concurrence": "ok"
}
```

### 5.3 Trade replay from anchor (CLI)

```bash
koretradex replay \
    --trade ktx_2026_04_19_000417 \
    --anchor-block 0x61728394a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0 \
    --include-exposure \
    --report /var/evidence/koretradex/replay.json
```

## 6. Security & Compliance

Security in KoreTradeX is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on the trade-execution surface | Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreTradeX admission gate and logged with the attempted identity. |
| Tampering | Altered trade payload in flight | Every trade carries a canonical SHA-256 hash; the KoreTradeX gate refuses payloads whose hash does not match the signed envelope. |
| Repudiation | Counterparty denies a completed trade | Every trade is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist. |
| Information Disclosure | Leak of trade evidence | KoreTradeX envelopes are sealed by LICK HMAC-SHA256 and scoped to the corridor's retention lens; KoreVault enforces scope and every access is logged. |
| Denial of Service | Flood against the trade-execution surface | The KoreTradeX admission gate is KEDA-scaled on queue depth; per-corridor and per-caller rate envelopes hold requests past ceiling and escalate to Sentinel on sustained surge. |
| Elevation of Privilege | Attempt to act outside the authorised sovereign trading corridor scope | Corridor, runbook and envelope scope is quorum-provisioned through CorridorManagement and RegulatoryGateway; out-of-scope requests fail pre-flight at the KoreTradeX gate. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seal on every trade envelope
- KoreID-bound mutual-TLS 1.3 between the module and every caller, callee and rail endpoint
- SHA-256 canonical hash on every payload, anchored on KoreChain + BTC + ETH
- Ed25519 signer identities across the quorum signer set (RFC 8032)
- BLS threshold signatures on quorum-released envelopes (IETF RFC 9380)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| MiFID II / MiFIR | Transaction reporting and best execution |
| FX Global Code | Wholesale FX market conduct principles |
| CPMI-IOSCO PFMI Principle 7 | Liquidity risk |
| ISO 27001 Annex A.12 / A.13 | Operations and communications |
| SOC 2 Type II | Trading-surface integrity |

### 6.4 Fail-Closed Posture

KoreTradeX is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreTradeX is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Quote-to-match latency p95 | ≤ 120 ms | quote accept → match fill |
| Envelope adherence | 100% | no fill outside sovereign rate envelope |
| Post-trade anchor latency p99 | ≤ 2 s | fill → KoreChain anchor |
| Exposure-envelope breaches | 0 | no fill past governance envelope |
| KoreTradeX evidence-seal rate | 100% | every terminal state LICK-sealed before close |
| KoreTradeX anchor-before-release | 100% | no value released without the triple-chain anchor |

### 7.2 Runbook Triggers

- **KoreTradeX fill stall.** A fill fails to advance within its SLO; the KoreTradeX gate holds the trade, emits a `trade.stall` KorePulse signal and pages the responding operator; the stall is classified and either retried, compensated or escalated.
- **KoreTradeX sovereign-incident hold.** Sentinel raises a posture incident on the corridor or participant; the KoreTradeX gate holds admission, the trade is frozen with evidence intact, and governance clears the posture before resumption.
- **KoreTradeX triple-chain anchor lag.** The KoreChain + BTC + ETH anchor backlog exceeds its SLO; the KoreTradeX anchor gate blocks release, the anchor pipeline is replayed from the fill journal, and Sentinel opens a ticket if the backlog persists beyond two windows.
- **KoreTradeX evidence-seal failure.** The LICK sealer fails to seal a trade at close; the trade is held open, the LICK secret rotation is checked, and the seal is replayed under a governance-signed override if the root cause is a transient transport fault.

### 7.3 Observability Surface

- KorePulse signals: `trade.admitted`, `trade.advanced`, `trade.held`, `trade.released`, `trade.anchored`, `trade.closed`.
- Metrics: `trade_admit_latency_ms`, `trade_advance_latency_ms`, `trade_anchor_latency_ms`, `trade_hold_count`, `trade_close_count`.
- Traces: admit → classify → advance → anchor → close, with the trade UETR as the span key.
- Dashboards: KoreTradeX Funnel, KoreTradeX Corridor Posture, KoreTradeX Anchor Health, KoreTradeX Evidence Integrity.
- Per-trade UETR in structured logs across admission, advance, anchor and close.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-trade envelope hash | Canonical SHA-256 retained on close |
| Per-trade LICK seal | HMAC-SHA256 seal keyed on the corridor |
| Per-trade anchor triple | KoreChain + BTC + ETH block heights |
| Per-trade Sentinel concurrence | Posture snapshot at terminal state |

## 8. Deployment Footprint

The production footprint of KoreTradeX is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koretradex namespace |
| Namespace | koretradex-prod |
| Runtime | .NET 10 (`KoreTradeX.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/koretradex:v1.0.0-gc1dd5c988162 |
| Replica topology | 8 quoter / 8 matcher / 4 confirmer / 4 settle-dispatcher / 2 uetr-search |
| Resource footprint (per replica) | 4 vCPU / 8Gi per match replica; HPA on quote depth and match queue |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreTradeX holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Participant + signer identity |
| KoreOracle | Sovereign rate envelope feed |
| KoreExchange | Order book + depth |
| FX | Currency-bridge execution on FX fills |
| Sentinel | Incident posture on corridor and instrument |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Trade posting |
| SettlementClearing | Cycle-close settlement |
| PaymentFinality | Crystallisation handoff |
| KoreChain | Post-trade anchor (KoreChain leg) |
| RegulatoryGateway | MiFID II / MiFIR transaction reporting |
| OmniView | Trading dashboards |
| KoreAudit | Trade-evidence retention |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreTradeX. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Pre-Trade Gating | A standing sovereign commitment of KoreTradeX — every trade admitted only after envelope + credit gate. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Rate Envelope | A standing sovereign commitment of KoreTradeX — execution inside the koreoracle-published rate band. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Post-Trade Anchoring | A standing sovereign commitment of KoreTradeX — every filled leg anchored before confirmation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR Linkage | A standing sovereign commitment of KoreTradeX — trade uetr threads match, confirm, settle, anchor. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Settlement Discipline | A standing sovereign commitment of KoreTradeX — atomic coupling to settlementclearing and paymentfinality. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Risk Netting | A standing sovereign commitment of KoreTradeX — exposure-netted margin consumed against the governance envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Quote | A declared step in the canonical operational flow of KoreTradeX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Match | A declared step in the canonical operational flow of KoreTradeX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Confirm | A declared step in the canonical operational flow of KoreTradeX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of KoreTradeX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreTradeX. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreTradeX. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreoracle | A versioned, signed, policy-bound interface with koreoracle. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to fx | A versioned, signed, policy-bound interface with fx. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreexchange | A versioned, signed, policy-bound interface with koreexchange. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to settlementclearing | A versioned, signed, policy-bound interface with settlementclearing. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreTradeX falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreTradeX is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreTradeX is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreTradeX operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreTradeX produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koretradex' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreTradeX in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on the trade-execution surface

**Adversary intent.** An actor attempts the following against KoreTradeX: fabricated caller identity on the trade-execution surface. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreTradeX admission gate and logged with the attempted identity.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koretradex.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered trade payload in flight

**Adversary intent.** An actor attempts the following against KoreTradeX: altered trade payload in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every trade carries a canonical SHA-256 hash; the KoreTradeX gate refuses payloads whose hash does not match the signed envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koretradex.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a completed trade

**Adversary intent.** An actor attempts the following against KoreTradeX: counterparty denies a completed trade. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every trade is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koretradex.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreTradeX from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreTradeX. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreTradeX over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Quote.**

KoreTradeX performs the `quote` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Match.**

KoreTradeX performs the `match` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Confirm.**

KoreTradeX performs the `confirm` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Settle.**

KoreTradeX performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

KoreTradeX performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreTradeX are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KTX-01 | Fill outside sovereign rate envelope | Catastrophic | PreTradeGate refuses quotes outside envelope; MatchingEngine references the same envelope at fill; residual Low. |
| RR-KTX-02 | Exposure-envelope breach during thin market | Catastrophic | Participant exposure netted continuously; envelope hard-stop at fill; Sentinel escalation on any breach; residual Low. |
| RR-KTX-03 | Mutated quote accepted at match | High | QuoteCanonicaliser binds every match to the quote hash; mutated quotes produce a different hash and fail; residual Low. |
| RR-KTX-04 | Post-trade anchor lag beyond SLO | High | PostTradeAnchor backlog metric paged on SLO breach; anchor replayable from fill journal; residual Low. |
| RR-KTX-05 | MiFID II transaction reporting drift | Medium | RegulatoryGateway composes the post-trade report against the fill journal; reconciliation audit runs daily; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Quote-to-match latency p95 | ≤ 120 ms | quote accept → match fill |
| Envelope adherence | 100% | no fill outside sovereign rate envelope |
| Post-trade anchor latency p99 | ≤ 2 s | fill → KoreChain anchor |
| Exposure-envelope breaches | 0 | no fill past governance envelope |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- MiFID II / MiFIR — Transaction reporting and best execution
- FX Global Code — Wholesale FX market conduct principles
- CPMI-IOSCO PFMI Principle 7 — Liquidity risk
- CPMI-IOSCO PFMI Principle 14 — Segregation and portability
- ISO 27001 Annex A.12 / A.13 — Operations and communications
- SOC 2 Type II — Trading-surface integrity
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreTradeX.Module/Services/KoreTradeXUetrSearchService.cs`
- KoreNet internal: `KoreOracle.Module` — sovereign rate envelope feed
- KoreNet internal: `FX.Module` — currency bridging
- KoreNet internal: `SettlementClearing.Module` — cycle settlement
- KoreNet internal: `PaymentFinality.Module` — crystallisation

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-075.*
