# KoreDex — Sovereign decentralised exchange with quorum-governed on-chain matching

**Publication.** KN-WP-037 · Core Platform · Sovereign Venue
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreDex is the sovereign decentralised exchange of the Kore Nation. It
is the on-chain venue where sovereign-grade counterparties quote, match
and settle digital-asset trades against the same ledger and the same
governance discipline that every other module in the ecosystem is held
to. It is explicitly not a permissionless exchange: every pool is
created under a quorum-signed charter recorded on KoreChain, every
counterparty is entitlement-attested by KoreID, every order passes a
Sentinel sanctions gate before it is eligible to fill, and every fill
mirrors to KoreLedger as a dual-entry posting the instant the block
containing the match is final.

The match engine is KoreChain-native. Orders are submitted as signed
transactions to the validator mesh, matched deterministically by the
protocol's priority rules, and the resulting fills are recorded in the
same block as the corresponding pool-state transitions. Because the
mesh is quorum-governed and the protocol is deterministic, the
match-evidence a counterparty receives is reproducible by any
authorised observer from the anchored block alone — the trade record
and the settlement record are the same record. KoreDex does not
custody assets; the pools are on-chain positions backed by KoreVault
slices whose APO state is a pre-condition for order eligibility, so a
counterparty that advances past DEPENDABLE into SPENDABLE is the
counterparty whose order is legal to fill.

KoreDex interacts with KoreVault (collateral posture), KoreLedger
(post-fill dual-entry posting), Sentinel (sanctions and surveillance
gates), OmniView (pool-depth publication on the UV plane),
KoreNation (corridor governance for pool admission) and KoreID
(counterparty attestation). The venue is explicitly positioned under
Kore Society Sovereign DAO Cooperative governance — pool creation,
parameter changes and emergency halts all require a sovereign quorum
— so operational control of the venue is structurally distinct from
the counterparties who trade on it.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreDex inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreDex operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreDex carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Quorum-Governed Pools | No unilateral pool creation |
| On-Chain Match | KoreChain-native deterministic matching |
| Sanctions Gate | Sentinel clearance on every order |
| UETR-Bound Orders | Every order traceable end-to-end |
| Mirror to Ledger | Every fill posts to KoreLedger |
| Omnivision Anchored | Pool depth visible on UV plane |

## 3. Scope & Positioning

**KoreDex is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Quorum-Governed Pools, On-Chain Match, Sanctions Gate, UETR-Bound Orders, Mirror to Ledger, Omnivision Anchored |
| Primary flow | Enrol → Quote → Match → Fill → Mirror |
| Upstream dependencies (authoritative sources) | KoreChain, KoreVault, KoreID, Sentinel, LICK, KoreNation |
| Downstream consumers (authoritative sinks) | KoreLedger, OmniView, UnifiedAccountView, RegulatoryGateway, KoreAudit |
| Regulatory classification | MiCA Art. 68-70, IOSCO PFMI, FATF R.15 |

**KoreDex is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreDex is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 PoolCharterRegistry

**Role.** Quorum-signed pool charter store.

Every trading pool is admitted through a sovereign multi-signer charter recorded here and anchored on KoreChain. Pool parameters (fee band, sanctions tier, eligibility filter, allowed corridors) are fields of the charter — a change requires a new envelope, never an in-place edit.

### 4.2 OrderAttestor

**Role.** Pre-fill eligibility and signature attestor.

Validates the LICK envelope on every order, resolves the counterparty's KoreID entitlement for the pool, confirms APO-slice eligibility from the RailSync UV plane and stamps the order with a pre-fill attestation that the match engine will accept.

### 4.3 MatchEngine

**Role.** KoreChain-native deterministic matcher.

Matches orders on the validator mesh using the protocol's deterministic priority rules. Match output and the resulting pool-state transition are committed in the same block; match evidence is reproducible by any authorised observer from the anchored block alone.

### 4.4 SanctionsGate

**Role.** Pre-fill Sentinel clearance binding.

Injects a Sentinel clearance token into every order before it is eligible to fill. The token is time-bound and tier-bound; a token that expires or degrades between submission and fill halts the order at the match engine.

### 4.5 FillMirror

**Role.** Post-fill KoreLedger posting dispatcher.

Mirrors every fill to KoreLedger as a dual-entry posting the instant the block carrying the match is final. The posting carries the block hash, the order hash and the fill hash as evidence; a fill that cannot be posted halts further matching in the affected pool.

### 4.6 DepthPublisher

**Role.** OmniView UV-plane pool-depth feed.

Publishes per-pool depth, last-fill and drift observation to the Universal Visibility plane at sub-second cadence so OmniView, UnifiedAccountView and regulator lenses can present a consistent view without polling the chain.

### 4.7 GovernanceHook

**Role.** Kore Society DAO parameter-change surface.

Accepts quorum-signed parameter changes (fee bands, halts, pool retirement) and applies them in the next block. Emergency halts land within one block; routine changes land at the scheduled epoch boundary.

### 4.99 Operational Flow

The canonical operational flow of KoreDex is:

**Enrol → Quote → Match → Fill → Mirror**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreDex exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Order submission (gRPC)

```proto
rpc SubmitOrder(OrderEnvelope) returns (OrderReceipt);

message OrderEnvelope {
  string uetr = 1;              // canonical UETR
  string pool_id = 2;           // charter-admitted pool
  string side = 3;              // BID | ASK
  string quantity = 4;
  string limit_price = 5;
  string counterparty_koreid = 6;
  bytes  lick_envelope = 7;     // HMAC-SHA256 signature
}

message OrderReceipt {
  string order_hash = 1;
  google.protobuf.Timestamp accepted_at = 2;
  string sanctions_token = 3;   // Sentinel clearance, time-bound
}
```

### 5.2 Pool-depth subscription (JSON over KorePulse)

```json
{
  "signal": "dex.depth.snapshot",
  "pool_id": "pool_ZAR_KRC",
  "depth": {
    "bids": [["1.0421", "250000"], ["1.0420", "180000"]],
    "asks": [["1.0425", "140000"], ["1.0426", "220000"]]
  },
  "anchored_block": "0x7f2a1c8b4e6d9f0a3c5b7e2d4f6a8b1c5e9d0f7a2b4c6e8d1f3a5b7c9e0d2f4",
  "observed_at": "2026-04-19T13:30:00Z"
}
```

### 5.3 Pool halt (quorum CLI)

```bash
koredex halt-pool \
    --pool pool_ZAR_KRC \
    --reason "sanctions-feed-degraded" \
    --quorum @/etc/kore/dao/quorum.yaml \
    --anchor korechain
```

## 6. Security & Compliance

Security in KoreDex is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Unauthorised pool parameter change | Pool parameters live only in the quorum-signed charter and are anchored on KoreChain; an out-of-band change fails signature replay at admission. |
| Spoofing | Forged order from an unentitled counterparty | LICK envelope + KoreID entitlement resolved by OrderAttestor; unsigned or mis-entitled orders rejected pre-match. |
| Information Disclosure | Pre-trade depth leakage to unentitled callers | DepthPublisher feeds are scoped on the UV plane by lens; counterparty views are aggregated, regulator views full. |
| Denial of Service | Order-flood targeting a pool | Per-counterparty token-bucket at the attestor, per-pool rate limit at the match engine, Sentinel throttle on sustained abuse. |
| Elevation of Privilege | Administrative match bypass | Architectural — matches are produced only by the KoreChain-native protocol; there is no administrative match path. |
| Repudiation | Counterparty denies placing a filled order | LICK-signed order and block-anchored fill preserve signer identity, cert hash and canonical body hash indefinitely. |
| Tampering | Post-fill posting suppression | FillMirror halts further matching in a pool where a fill cannot be posted; no match can outrun its ledger posting. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every order and charter envelope
- BLS threshold signatures on sovereign-quorum parameter changes
- SHA-256 block anchors on KoreChain carrying match and pool-state transitions
- X.509 counterparty certificates from KoreID PKI with short validity

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| MiCA Art. 68-70 | Trading-platform authorisation and governance |
| IOSCO PFMI | Principles for financial market infrastructures |
| FATF R.15 | Virtual asset service provider obligations |
| ESMA MiFID II RTS 7 | Organisational requirements for trading venues |
| ISO 20022 | Post-trade posting messages |

### 6.4 Fail-Closed Posture

KoreDex is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreDex is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Order acceptance p99 | ≤ 150 ms | submit-to-attestor |
| Match latency p99 | ≤ 2 s | block-finality bound |
| Fill-to-posting latency p99 | ≤ 1 s | fill-to-KoreLedger |
| Sanctions pass-rate | ≥ 99.9% | pre-fill clearance success |
| Pool availability | 99.95% | trading hours |

### 7.2 Runbook Triggers

- **Pool halt on CRIT signal.** PostureController halts the pool within one block; depth feed flags HALTED; counterparty notifications dispatched via OmniView.
- **Match engine lag.** Scale validator-adjacent attestor pods, drain the matcher queue, pause order acceptance if the 2s p99 budget is breached for more than 60s.
- **Charter parameter change.** Collect quorum envelope, anchor on KoreChain, publish to the matcher at the next epoch boundary; emergency halts land within one block.
- **Sanctions clearance outage.** Pool halts automatically via SanctionsGate fail-closed; orders in flight are rolled back; resumption requires Sentinel green signal.

### 7.3 Observability Surface

- KorePulse signals: `dex.order.accepted`, `dex.order.denied`, `dex.match.committed`, `dex.fill.mirrored`, `dex.pool.halted`.
- Metrics: `order_attest_latency_ms`, `match_latency_ms`, `fill_post_latency_ms`, `pool_depth_usd`, `sanctions_pass_rate`.
- Per-order UETR + counterparty KoreID + charter id in structured logs.
- Traces: submit → attest → match → fill → mirror.
- Dashboards: DEX Health, Pool Depth, Match Latency, Sanctions Pass-Rate.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-order LICK envelope | Counterparty signature + entitlement proof |
| Per-fill block anchor | KoreChain block hash + fill hash |
| Per-pool charter envelope | Quorum signers + parameter set |
| Per-halt posture transition | LICK-sealed governance envelope |

## 8. Deployment Footprint

The production footprint of KoreDex is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koredex namespace |
| Namespace | koredex-prod |
| Runtime | .NET 10 (`KoreDex.Module.csproj`) + KoreChain validator-adjacent sidecar |
| Container image | kmsacr.azurecr.io/koredex:v1.0.0-gb98231c1d03e |
| Replica topology | 6 attestor / 6 matcher-adjacent / 4 mirror / 4 depth-publisher |
| Resource footprint (per replica) | 4 vCPU / 8Gi per attestor; 8 vCPU / 16Gi per matcher-adjacent replica |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreDex holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreChain | Validator mesh carries orders and matches |
| KoreVault | APO slice posture for order eligibility |
| KoreID | Counterparty entitlement and signature attestation |
| Sentinel | Sanctions + surveillance pre-fill gate |
| LICK | LICK envelope signing and verification |
| KoreNation | DAO admission of pool charters |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Post-fill dual-entry posting |
| OmniView | UV-plane depth publication |
| UnifiedAccountView | Holder-lens fill rendering |
| RegulatoryGateway | Pool-activity disclosure |
| KoreAudit | Order, fill and halt evidence |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreDex. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Quorum-Governed Pools | A standing sovereign commitment of KoreDex — no unilateral pool creation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| On-Chain Match | A standing sovereign commitment of KoreDex — korechain-native deterministic matching. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sanctions Gate | A standing sovereign commitment of KoreDex — sentinel clearance on every order. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| UETR-Bound Orders | A standing sovereign commitment of KoreDex — every order traceable end-to-end. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Mirror to Ledger | A standing sovereign commitment of KoreDex — every fill posts to koreledger. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Omnivision Anchored | A standing sovereign commitment of KoreDex — pool depth visible on uv plane. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Enrol | A declared step in the canonical operational flow of KoreDex. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Quote | A declared step in the canonical operational flow of KoreDex. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Match | A declared step in the canonical operational flow of KoreDex. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Fill | A declared step in the canonical operational flow of KoreDex. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Mirror | A declared step in the canonical operational flow of KoreDex. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreDex. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreledger | A versioned, signed, policy-bound interface with koreledger. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreDex falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreDex is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreDex is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreDex operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreDex produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koredex' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreDex in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Unauthorised pool parameter change

**Adversary intent.** An actor attempts the following against KoreDex: unauthorised pool parameter change. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Pool parameters live only in the quorum-signed charter and are anchored on KoreChain; an out-of-band change fails signature replay at admission.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koredex.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged order from an unentitled counterparty

**Adversary intent.** An actor attempts the following against KoreDex: forged order from an unentitled counterparty. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** LICK envelope + KoreID entitlement resolved by OrderAttestor; unsigned or mis-entitled orders rejected pre-match.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koredex.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Pre-trade depth leakage to unentitled callers

**Adversary intent.** An actor attempts the following against KoreDex: pre-trade depth leakage to unentitled callers. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** DepthPublisher feeds are scoped on the UV plane by lens; counterparty views are aggregated, regulator views full.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koredex.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreDex from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreDex. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreDex over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Enrol.**

KoreDex performs the `enrol` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Quote.**

KoreDex performs the `quote` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Match.**

KoreDex performs the `match` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Fill.**

KoreDex performs the `fill` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Mirror.**

KoreDex performs the `mirror` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreDex are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-DEX-01 | Unauthorised pool parameter change | Catastrophic | Parameters bound only to quorum-signed charter anchored on KoreChain; residual Low. |
| RR-DEX-02 | Sanctions-clearance bypass at match | Catastrophic | SanctionsGate fail-closed; per-order token bound at fill; residual Low. |
| RR-DEX-03 | Match-engine lag breaching 2s p99 | High | Validator-adjacent scale-set + Sentinel throttle on sustained breach; residual Medium. |
| RR-DEX-04 | Post-fill posting failure leaving fills unmirrored | High | FillMirror halts pool matching until KoreLedger posting recovers; residual Low. |
| RR-DEX-05 | Pool-depth leakage to unentitled caller | Medium | UV-plane lens scoping + counterparty aggregation; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Match latency | ≤ 2 s p99 | block-finality bound |
| Pool creation quorum | ≥ 4-of-6 | governance signers |
| Sanctions pass-rate | ≥ 99.9% | pre-fill screening |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- MiCA Regulation (EU) 2023/1114 Articles 68-70 — Trading-platform authorisation
- IOSCO Principles for Financial Market Infrastructures (PFMI)
- FATF Recommendation 15 — Virtual asset service providers
- ESMA MiFID II RTS 7 — Organisational requirements for trading venues
- ISO 20022 pacs.002.001.14 — Financial institution credit-transfer status
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreDex.Module/*` (attestor, match-sidecar, fill-mirror, depth-publisher, governance hook)
- KoreNet internal: `KoreLedger.Module/Services/KoreLedgerService.cs` — post-fill dual-entry posting

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-037.*
