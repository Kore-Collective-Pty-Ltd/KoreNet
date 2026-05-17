# KoreOracle — Sovereign price, rate and reference-list oracle with quorum-attested publication

**Publication.** KN-WP-046 · Core Platform · Reference Data
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreOracle is the sovereign reference-data oracle of the Kore
Nation. It is the single module authorised to publish prices,
foreign-exchange rates, sanctions-list updates, reference-rate
attestations and supply-data attestations that the platform's
finality layers consume. Every tick that appears downstream — on
FX, on KoreExchange, on KoreDex, on Stablecoin, on MoneySupply —
derives from a KoreOracle publication; no module may consume a
price or rate that did not cross the oracle's publication
envelope.

KoreOracle is built to survive individual upstream compromise.
Every feed aggregates at least five independent upstream providers;
the aggregation applies a median-of-medians reduction that is
robust to outlier manipulation; a tick whose source spread
exceeds the deviation envelope published for that feed is
rejected and the incident escalated through Sentinel; a tick that
survives aggregation is sealed by a BLS-threshold quorum of
sovereign oracle validators before it is published. Consumers
subscribe through entitled lenses: an FX consumer sees rates, a
sanctions consumer sees list updates, a regulator lens sees
publication integrity metadata — each tick anchored on KoreChain.

KoreOracle is paired with KorePulse (signal bus), KoreLedger
(publication record), FX / KoreExchange / KoreDex (quote
consumers), Stablecoin (peg-oracle consumer), Sentinel (incident
escalation) and LICK (envelope sealing). It operates under the
Kore Society Sovereign DAO Cooperative's reference-data mandate,
with the Sovereign Operator accountable for publication
integrity, deviation discipline and consumer entitlement scoping.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreOracle inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreOracle operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreOracle carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Multi-Source Ingest | ≥ 5 upstream providers per feed |
| Median-of-Medians | Outlier-robust aggregation |
| Quorum Publication | BLS-threshold signature on every tick |
| Deviation Gating | Tick rejected when source spread exceeds envelope |
| KoreChain Anchoring | Every published tick anchored |
| Sovereign Subscription | Per-consumer lens + entitlement |

## 3. Scope & Positioning

**KoreOracle is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Multi-Source Ingest, Median-of-Medians, Quorum Publication, Deviation Gating, KoreChain Anchoring, Sovereign Subscription |
| Primary flow | Ingest → Aggregate → Attest → Publish → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, LICK |
| Downstream consumers (authoritative sinks) | KorePulse, KoreLedger, FX, KoreExchange, KoreDex, Stablecoin |
| Regulatory classification | IOSCO Principles for Financial Benchmarks, EU Benchmark Regulation (BMR), CPMI-IOSCO PFMI Principle 17 |

**KoreOracle is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreOracle is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 IngestionFleet

**Role.** Upstream provider ingest.

Connects to each upstream provider for each feed — at least five per feed — normalises per-provider tick schemas into the sovereign tick schema and fires KorePulse signals per ingest.

### 4.2 MedianOfMediansReducer

**Role.** Outlier-robust aggregator.

Reduces provider-level ticks to a single aggregate tick by median-of-medians; preserves the per-provider contribution record for deterministic replay and for deviation-rejection audit.

### 4.3 DeviationGate

**Role.** Source-spread envelope gate.

Rejects any tick whose source spread exceeds the feed's deviation envelope; fires a Sentinel escalation carrying the per-provider contributions and the rejected aggregate.

### 4.4 QuorumSigner

**Role.** BLS-threshold publication quorum.

Collects the BLS-threshold signature from the sovereign oracle validator set; a tick without a complete quorum signature is never published to a consumer lens.

### 4.5 LensEntitlementService

**Role.** Per-consumer subscription surface.

Enforces consumer entitlements per feed (FX mid, sanctions list, supply attestation, peg oracle, regulator publication lens); each lens delivers the subset of tick fields the consumer is authorised to see.

### 4.6 PublicationAnchor

**Role.** KoreChain publication anchor.

Anchors every published tick on KoreChain within the configured anchor window; the anchor hash is the consumer-facing finality handle.

### 4.7 OracleDataService

**Role.** Historical tick archive.

Implemented in `KoreOracle.Module/Services/OracleDataService.cs`; retains historical ticks under the reference-data retention class and powers replay / back-test surfaces for governance.

### 4.8 FeedHealthMonitor

**Role.** Upstream liveness surface.

Monitors per-provider liveness and quality (tick rate, spread, outlier frequency, disconnect count) and demotes providers below the feed-health floor pending Sentinel review.

### 4.99 Operational Flow

The canonical operational flow of KoreOracle is:

**Ingest → Aggregate → Attest → Publish → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreOracle exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Subscribe to a published feed (gRPC)

```proto
rpc Subscribe(FeedSubscription) returns (stream FeedTick);

message FeedSubscription {
  string feed_id = 1;              // fx.zarusd.mid | sanctions.ofac.full | peg.koreusd
  string consumer_kid = 2;
  string lens = 3;                 // MID | FULL | REGULATOR_LENS
}

message FeedTick {
  string feed_id = 1;
  string tick_id = 2;
  google.protobuf.Timestamp ts = 3;
  double value = 4;                // mid / rate / hash-index
  string aggregate_hash = 5;
  string quorum_signature = 6;     // BLS-threshold signature
  string anchor_block = 7;
}
```

### 5.2 Provider admission (JSON)

```json
POST /v1/oracle/provider
Authorization: Bearer <koreid-governance-token>

{
  "provider_id": "bloomberg-fxcross-za",
  "feeds": ["fx.zarusd.mid", "fx.zareur.mid", "fx.zargbp.mid"],
  "endpoint": "https://feed.bloomberg.com/ngx/providers/korecollective",
  "certificate_fingerprint": "sha256:89e1c4a2b3d5f7609e1c2b3a4f5d6c7b8a9e0d1c2b3a4f5d6c7b8a9e0d1c2b3a",
  "health_floor": {"tick_rate_per_min": 30, "max_spread_bps": 25},
  "quorum_signers": ["kid:oracle_gov_a", "kid:oracle_gov_b"]
}
```

### 5.3 Replay a published tick (CLI)

```bash
koreoracle replay-tick \
    --feed fx.zarusd.mid \
    --tick 2026-04-19T13:45:00.123Z \
    --include-contributions \
    --report /var/evidence/oracle/replay.json
```

## 6. Security & Compliance

Security in KoreOracle is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Upstream provider impersonation | Every provider connection is bound to a provisioned certificate; impersonation fails ingest at the transport layer. |
| Tampering | Coordinated outlier injection from multiple upstreams | Median-of-medians reduction plus the deviation gate reject coordinated outliers; affected feed is escalated through Sentinel. |
| Information Disclosure | Unentitled consumer receives a paid feed | LensEntitlementService rejects any tick delivery to an un-entitled consumer; entitlements are quorum-signed on provisioning. |
| Repudiation | Consumer denies consuming a tick | Tick delivery is logged with the consumer's KoreID attestation and the tick's anchor hash; repudiation requires forging both. |
| Elevation of Privilege | Attempt to publish without full quorum | QuorumSigner fails closed on any incomplete BLS-threshold set; partial-quorum ticks do not leave the publisher. |
| Denial of Service | Upstream flood on a single feed | FeedHealthMonitor demotes flooding providers below the health floor and reduces feed weight; aggregate stays alive on the remaining healthy subset. |

### 6.2 Cryptographic Primitives

- BLS threshold signatures on every published tick
- SHA-256 canonical hash on the tick record anchored on KoreChain
- TLS 1.3 mutual authentication on every upstream provider connection
- HMAC-SHA256 LICK seals on channel provisioning envelopes

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| IOSCO Principles for Financial Benchmarks | Governance, quality and accountability |
| EU Benchmark Regulation (BMR) | Critical and non-critical benchmark rules |
| CPMI-IOSCO PFMI Principle 17 | Operational risk |
| SOC 2 Type II | Data-integrity and availability |
| ISO 27001 A.14 | System acquisition, development and maintenance |

### 6.4 Fail-Closed Posture

KoreOracle is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreOracle is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Tick latency p99 | ≤ 250 ms | upstream print to consumer tick |
| Deviation-rejection rate | ≤ 0.5% | of ticks rejected for spread |
| Publication integrity | 100% | every tick quorum-signed |
| Provider availability floor | ≥ 95% | per feed across the healthy subset |
| Replay determinism | 100% | same providers → same aggregate |

### 7.2 Runbook Triggers

- **Provider demotion.** FeedHealthMonitor demotes a provider below the floor; feed continues on the remaining healthy subset; provider re-admission requires signed remediation envelope.
- **Deviation flood.** Deviation-rejection rate crosses the escalation threshold for a feed; Sentinel alert opens; feed held for review; governance decides between narrowing the envelope, adding providers or suspending the feed.
- **Quorum shortfall.** Fewer than threshold validators present at publication; tick held; validator-set refresh paged; publication resumes once quorum restored.
- **Anchor backlog.** PublicationAnchor falls behind the anchor window; anchor-dispatch fleet scaled; backlog drained; window SLA restored.

### 7.3 Observability Surface

- KorePulse signals: `oracle.tick.ingested`, `oracle.tick.aggregated`, `oracle.tick.rejected`, `oracle.tick.published`, `oracle.tick.anchored`.
- Metrics: `tick_latency_ms`, `deviation_rejection_rate`, `quorum_completion_rate`, `anchor_backlog_count`, `provider_health_score`.
- Traces: ingest → aggregate → deviation-check → quorum-sign → publish → anchor.
- Dashboards: Feed Health, Tick Latency, Deviation Rejection, Anchor Backlog, Validator Quorum.
- Per-tick feed + aggregator + quorum-height in structured logs.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-tick provider contribution record | Deterministic replay input |
| Per-tick aggregate hash | Canonical aggregate record |
| Per-tick quorum signature | BLS-threshold validator seal |
| Per-tick KoreChain anchor | Anchored publication receipt |

## 8. Deployment Footprint

The production footprint of KoreOracle is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreoracle namespace |
| Namespace | koreoracle-prod |
| Runtime | .NET 10 (`KoreOracle.Module.csproj`) + gRPC streaming |
| Container image | kmsacr.azurecr.io/koreoracle:v1.0.0-g478eddd43306 |
| Replica topology | 12 ingest / 6 aggregate / 4 deviation / 4 quorum-sign / 2 data-archive |
| Resource footprint (per replica) | 2 vCPU / 4Gi per ingest replica; high-memory pods for archival and back-test |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreOracle holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Provider + validator identity |
| KoreVault | Validator key custody |
| LICK | Channel provisioning + publication seal |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KorePulse | Tick signal bus |
| KoreLedger | Publication record |
| FX | FX mid consumer |
| KoreExchange | Instrument price consumer |
| KoreDex | DEX price consumer |
| Stablecoin | Peg oracle consumer |
| MoneySupply | Peer-aggregate benchmark consumer |
| RegulatoryGateway | Regulator publication lens |
| Sentinel | Deviation / demotion escalation |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreOracle. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Multi-Source Ingest | A standing sovereign commitment of KoreOracle — ≥ 5 upstream providers per feed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Median-of-Medians | A standing sovereign commitment of KoreOracle — outlier-robust aggregation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum Publication | A standing sovereign commitment of KoreOracle — bls-threshold signature on every tick. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deviation Gating | A standing sovereign commitment of KoreOracle — tick rejected when source spread exceeds envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain Anchoring | A standing sovereign commitment of KoreOracle — every published tick anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Subscription | A standing sovereign commitment of KoreOracle — per-consumer lens + entitlement. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Ingest | A declared step in the canonical operational flow of KoreOracle. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Aggregate | A declared step in the canonical operational flow of KoreOracle. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreOracle. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Publish | A declared step in the canonical operational flow of KoreOracle. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreOracle. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreOracle. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to fx | A versioned, signed, policy-bound interface with fx. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreexchange | A versioned, signed, policy-bound interface with koreexchange. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreOracle falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreOracle is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreOracle is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreOracle operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreOracle produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreoracle' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreOracle in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Upstream provider impersonation

**Adversary intent.** An actor attempts the following against KoreOracle: upstream provider impersonation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every provider connection is bound to a provisioned certificate; impersonation fails ingest at the transport layer.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreoracle.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Coordinated outlier injection from multiple upstreams

**Adversary intent.** An actor attempts the following against KoreOracle: coordinated outlier injection from multiple upstreams. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Median-of-medians reduction plus the deviation gate reject coordinated outliers; affected feed is escalated through Sentinel.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreoracle.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Unentitled consumer receives a paid feed

**Adversary intent.** An actor attempts the following against KoreOracle: unentitled consumer receives a paid feed. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** LensEntitlementService rejects any tick delivery to an un-entitled consumer; entitlements are quorum-signed on provisioning.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreoracle.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreOracle from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreOracle. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreOracle over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Ingest.**

KoreOracle performs the `ingest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Aggregate.**

KoreOracle performs the `aggregate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Attest.**

KoreOracle performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Publish.**

KoreOracle performs the `publish` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

KoreOracle performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreOracle are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-ORC-01 | Coordinated outlier attack across upstreams | High | Median-of-medians + deviation gate + FeedHealthMonitor demotion; residual Low. |
| RR-ORC-02 | Validator quorum compromise | Catastrophic | BLS threshold + validator-set rotation + KoreVault custody; residual Low. |
| RR-ORC-03 | Unauthorised feed consumer | High | LensEntitlementService per-consumer scope + KoreID bind on subscription; residual Low. |
| RR-ORC-04 | Anchor-window overrun | Medium | Anchor-dispatch fleet scaling + Sentinel escalation on backlog; residual Low. |
| RR-ORC-05 | Provider impersonation | High | Provisioned certificate + mutual-TLS 1.3; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Tick latency p99 | ≤ 250 ms | upstream print to consumer tick |
| Deviation-rejection rate | ≤ 0.5% | ticks rejected for spread |
| Publication integrity | 100% | every tick quorum-signed |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- IOSCO Principles for Financial Benchmarks
- EU Benchmark Regulation (BMR)
- CPMI-IOSCO PFMI Principle 17 — Operational risk
- SOC 2 Type II — Data integrity and availability
- ISO 27001 Annex A.14 — System acquisition, development and maintenance
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreOracle.Module/Services/*` (KoreOracleService, KoreOracleGrpcService, OracleDataService)
- KoreNet internal: `KorePulse.Module` — tick signal bus

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-046.*
