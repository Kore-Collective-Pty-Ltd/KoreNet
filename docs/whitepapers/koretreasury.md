# KoreTreasury — Institutional treasury, liquidity planning and FX hedging

**Publication.** KN-WP-017 · Adjacent · Treasury Operations
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreTreasury — sovereign hero plate](assets/heroes/koretreasury.png)

> *Institutional treasury, liquidity planning and FX hedging.*

## 1. Abstract

KoreTreasury is the sovereign institutional treasury, liquidity
planning and FX hedging desk of the Kore Nation. It operates the
money-supply view across all KoreVault pools, plans the intraday
cash ladder, executes the FX hedging programme, maintains the
real-time position book, and owns the treasury-controls envelope
(limits, counterparties, exposure caps, stress-test scenarios) that
governs every capital movement the platform executes.

Doctrinally KoreTreasury is the *position-keeping spine*. Every
KoreVault encumbrance, every PayLockX execution, every KoreBridge
atomic swap, every KoreCard authorisation, every KoreSettlement
dispatch, every GBCC correspondent draw creates a real-time position
entry in the KoreTreasury book. A composite view of the book is
continuously compared against the treasury envelope; a breach of
any limit halts the affected activity until the breach is
reconciled, hedged or approved by the treasury quorum.

KoreTreasury owns the *money-supply aggregate*. On a one-second
cadence it aggregates across every KoreVault pool, every correspondent
nostro (Investec, Standard Chartered, Bank ABC Zimbabwe, HSBC, Wise,
Standard Bank), every institutional stablecoin position, every active
KoreBridge bridge-in-flight, and every KoreCard outstanding. The
aggregate is the authoritative sovereign money-supply figure, surfaced
through OmniView's treasury dashboard and included in the daily
sovereign reporting pack.

Finally, KoreTreasury operates the *stress-test programme*. Scenario
simulations (adverse FX moves, correspondent-bank shocks, rail
outages, sanctions escalations) are executed continuously against
the position book, with the outcomes fed back into the treasury
envelope as dynamic limits. The stress-test programme is signed off
monthly by the sovereign operator quorum and archived to KoreChain
as part of the regulatory reporting pack.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreTreasury inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Treasury is not a balance sheet. It is the continuously attested sovereign position of the Kore Nation.*

---

## 2. Sovereign Pillars

KoreTreasury carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Liquidity Planning | Forecast · cash ladder |
| FX Hedging | Multi-currency exposure |
| Money Supply View | Aggregate sovereign lens |
| Position Keeping | Real-time book |
| Treasury Controls | Limits · counterparties |
| Reporting | Regulatory · internal |

## 3. Scope & Positioning

**KoreTreasury is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Liquidity Planning, FX Hedging, Money Supply View, Position Keeping, Treasury Controls, Reporting |
| Primary flow | Forecast → Plan → Hedge → Execute → Report |
| Upstream dependencies (authoritative sources) | KoreVault, PayLockX, KoreBridge, KoreCard, GBCC, OmniView |
| Downstream consumers (authoritative sinks) | KoreOrchestrator, KoreBridge, KorePulse, KoreChain, QU.E.S.T. |
| Regulatory classification | Basel III LCR / NSFR, IFRS 9, EMIR |

**KoreTreasury is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreTreasury is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 PositionBook

**Role.** Real-time consolidated position across all pools and rails.

Every KoreVault encumbrance, PayLockX execution, KoreBridge swap, KoreCard authorisation, KoreSettlement dispatch, GBCC correspondent draw produces a position entry. The book is maintained in memory with durable snapshots to Fabric.Data on a 1s cadence.

### 4.2 LiquidityLadder

**Role.** Intraday through 90-day cash ladder planner.

Projects available, committed, encumbered, in-flight, and forecast liquidity across all currencies and rails. Planning horizons: intraday (15-minute buckets), daily (next 14 days), and strategic (next 90 days).

### 4.3 FxHedgingDesk

**Role.** Multi-currency exposure hedging programme.

Computes aggregate FX exposure per currency pair, proposes hedges against the declared risk envelope, and executes approved hedges through the relevant rail (KoreBridge for crypto-denominated hedges, KoreSettlement for bank-counterparty hedges, KoreCard for scheme-denominated hedges).

### 4.4 ExposureLimitEngine

**Role.** Per-counterparty, per-corridor, per-asset limit enforcement.

Enforces the declared exposure limits in real time. A proposed action that would breach any limit is either quorum-reviewed, hedged, or refused. Breaches produce an OmniView exception and a Sentinel enforcement event.

### 4.5 MoneySupplyAggregator

**Role.** Sovereign money-supply aggregate across all pools.

Aggregates across every KoreVault pool, nostro / vostro, stablecoin position, active bridge, outstanding card float. The aggregate is the authoritative sovereign money-supply figure for the Kore Nation.

### 4.6 StressTestRunner

**Role.** Scenario simulation of adverse FX / rail / sanctions events.

Continuously simulates adverse scenarios — FX shocks, correspondent-bank shocks, rail outages, sanctions escalations. Outcomes feed back into the treasury envelope as dynamic limits.

### 4.7 ReportingPackGenerator

**Role.** Regulatory and internal reporting pack producer.

Produces the daily sovereign reporting pack (liquidity, exposure, FX, stress-test outcomes), the monthly regulatory pack, and the quarterly institutional pack. Signed by the treasury quorum and committed to KoreChain.

### 4.99 Operational Flow

The canonical operational flow of KoreTreasury is:

**Forecast → Plan → Hedge → Execute → Report**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreTreasury exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Position-book entry

```json
{
  "snapshot_at": "2026-04-19T18:12:44Z",
  "pool": "KORE-KCSA-EUR500B",
  "available": "498120000000.00",
  "committed":   "1450000000.00",
  "encumbered":   "430000000.00",
  "in_flight":    "250000.00",
  "forecast_24h": "497800000000.00",
  "signature": "MEUCIQC..."
}
```

### 5.2 Exposure envelope

```json
{
  "counterparty": "Investec Bank (ZAF)",
  "corridor": "gbcc-swift-zar",
  "asset_class": "fiat",
  "exposure_cap_zar": "5000000000.00",
  "current_exposure_zar": "842301551.27",
  "breach": false,
  "signed_by": "koretreasury-quorum-2026-03",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in KoreTreasury is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Position-book mutation outside the authoritative path | Every position entry traces back to a source commit (KoreVault, PayLockX, KoreBridge, KoreCard); reconciliation invariant. |
| Repudiation | Treasury quorum denies approval of a hedge | Hedge approval is LICK-signed envelope; KoreChain-anchored. |
| Information Disclosure | Position leak to market participants | Position aggregates are persona-scoped; external hedge execution uses order-shredding where appropriate. |
| Denial of Service | Exposure-limit engine lag on high-volume | Limit evaluation is budgeted; lag raises KorePulse alert; degraded mode tightens limits. |
| Elevation of Privilege | Unauthorised envelope mutation | Envelope mutations require treasury quorum plus KoreNation constitutional authority sign-off. |
| Stress-test Manipulation | Scenario suppression | Stress-test outcomes are mandatory reports; suppression architecturally absent. |

### 6.2 Cryptographic Primitives

- LICK-signed hedge-approval envelopes
- Signed position-book snapshots
- KoreChain-anchored envelope definitions
- Signed monthly stress-test outcome pack
- Persona-scoped position encryption

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| Basel III LCR / NSFR | Liquidity coverage and net stable funding |
| IFRS 9 | Expected credit loss and hedge accounting |
| EMIR | Derivative reporting for EU corridors |
| Dodd-Frank Title VII | Swap reporting for US corridors |
| FATF Recommendation 10 | Treasury counterparty due diligence |

### 6.4 Fail-Closed Posture

KoreTreasury is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreTreasury is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Position-book update p95 | ≤ 30 ms | per event |
| Exposure-limit eval p95 | ≤ 15 ms | per proposed action |
| Ladder refresh cadence | 15-min bucket | intraday |
| Stress-test run cadence | Continuous rolling | adverse scenarios |
| Reporting-pack cadence | Daily / Monthly / Quarterly | per pack class |

### 7.2 Runbook Triggers

- **Limit breach.** Halt breaching action, engage treasury supervisor, consider hedge, open OmniView exception.
- **Ladder projection anomaly.** Engage treasury supervisor, reconcile source inputs, refresh forecast.
- **Stress-test CRIT outcome.** Engage treasury + sovereign operator quorum, tighten envelope, open Sentinel CRIT.
- **Reporting-pack generation fail.** Engage compliance supervisor, regenerate from snapshot, commit signed pack.

### 7.3 Observability Surface

- Prometheus scrape (position_update_latency, limit_eval_latency, ladder_refresh_cadence, stress_test_runtime).
- OTLP spans on every position update and limit eval.
- Grafana dashboard `koretreasury/position` + `koretreasury/ladder`.
- Stress-test outcome dashboard.
- Reporting-pack delivery tracking.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Position entry | Signed entry with source commit |
| Hedge approval | Treasury-quorum-signed envelope |
| Envelope definition | Sovereign-quorum-signed envelope |
| Stress-test outcome | Signed stress-test pack |
| Regulatory reporting pack | Signed per-period pack |

## 8. Deployment Footprint

The production footprint of KoreTreasury is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — treasury namespace |
| Namespace | koretreasury-prod |
| Runtime | .NET 10 + Fabric.Data + Azure Service Bus |
| Container image | kmsacr.azurecr.io/koretreasury:v1.0.0-g6250fefe6f63 |
| Replica topology | 6 position / 4 exposure / 4 stress-test / 2 reporting |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; stress-test pool 4 vCPU / 8Gi |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreTreasury holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreVault | Vault positions |
| PayLockX | Execution positions |
| KoreBridge | Swap positions |
| KoreCard | Float positions |
| GBCC | Correspondent positions |
| OmniView | Consistency drift |
| Sentinel | Enforcement state |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Exposure envelope inputs |
| KoreBridge | Corridor register |
| KorePulse | Treasury signals |
| KoreChain | Envelope + reporting anchor |
| QU.E.S.T. | Stress-test dashboards |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreTreasury. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Liquidity Planning | A standing sovereign commitment of KoreTreasury — forecast · cash ladder. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| FX Hedging | A standing sovereign commitment of KoreTreasury — multi-currency exposure. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Money Supply View | A standing sovereign commitment of KoreTreasury — aggregate sovereign lens. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Position Keeping | A standing sovereign commitment of KoreTreasury — real-time book. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Treasury Controls | A standing sovereign commitment of KoreTreasury — limits · counterparties. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Reporting | A standing sovereign commitment of KoreTreasury — regulatory · internal. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Forecast | A declared step in the canonical operational flow of KoreTreasury. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Plan | A declared step in the canonical operational flow of KoreTreasury. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Hedge | A declared step in the canonical operational flow of KoreTreasury. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Execute | A declared step in the canonical operational flow of KoreTreasury. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Report | A declared step in the canonical operational flow of KoreTreasury. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreTreasury. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreSettlement | A versioned, signed, policy-bound interface with KoreSettlement. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to GBCC | A versioned, signed, policy-bound interface with GBCC. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to OmniView | A versioned, signed, policy-bound interface with OmniView. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreTreasury falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreTreasury is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreTreasury is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreTreasury operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreTreasury produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koretreasury' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreTreasury in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Position-book mutation outside the authoritative path

**Adversary intent.** An actor attempts the following against KoreTreasury: position-book mutation outside the authoritative path. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every position entry traces back to a source commit (KoreVault, PayLockX, KoreBridge, KoreCard); reconciliation invariant.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koretreasury.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Repudiation: Treasury quorum denies approval of a hedge

**Adversary intent.** An actor attempts the following against KoreTreasury: treasury quorum denies approval of a hedge. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Hedge approval is LICK-signed envelope; KoreChain-anchored.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koretreasury.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Position leak to market participants

**Adversary intent.** An actor attempts the following against KoreTreasury: position leak to market participants. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Position aggregates are persona-scoped; external hedge execution uses order-shredding where appropriate.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koretreasury.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreTreasury from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreTreasury. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreTreasury over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Forecast.**

KoreTreasury performs the `forecast` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Plan.**

KoreTreasury performs the `plan` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Hedge.**

KoreTreasury performs the `hedge` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Execute.**

KoreTreasury performs the `execute` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Report.**

KoreTreasury performs the `report` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreTreasury are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-TRSY-01 | Limit-engine lag | High | Budgeted evaluation + KorePulse alert; residual Medium. |
| RR-TRSY-02 | Envelope mutation outside governance | High | Treasury + sovereign operator quorum required; residual Low. |
| RR-TRSY-03 | Position-book divergence | High | Reconciliation invariant + OmniView drift; residual Low. |
| RR-TRSY-04 | Stress-test suppression | High | Mandatory reports + archival; residual Low. |
| RR-TRSY-05 | Hedge execution slippage | Medium | Approval envelope + SLA monitor; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Horizon | Intraday → 90d | cash-ladder |
| FX | Multi-ccy | hedging + position |
| Reporting | Regulatory | institutional tier |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- Basel III LCR / NSFR
- IFRS 9 — Expected credit loss
- EMIR — European Market Infrastructure Regulation
- Dodd-Frank Title VII — Swap reporting
- KoreNet internal: `KoreTreasury.Module/PositionBook/*`, `LiquidityLadder/*`, `ExposureLimitEngine/*`, `StressTestRunner/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-017.*
