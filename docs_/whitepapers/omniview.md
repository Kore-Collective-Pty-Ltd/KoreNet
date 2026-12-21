# OmniView — Multi-tier ledger visibility — the Omnivision (UV) plane

**Publication.** KN-WP-015 · Core Platform · Visibility Plane
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![OmniView — sovereign hero plate](assets/heroes/omniview.png)

> *Multi-tier ledger visibility — the Omnivision (UV) plane.*

## 1. Abstract

OmniView — the Omnivision (UV) plane — is the sovereign visibility
layer of the Kore Nation. It continuously reconciles the five ledger
tiers of the platform (the edge ledger at KoreNet.API, the core
ledger in Fabric.Data, the vault ledger in KoreVault, the chain
ledger on KoreChain, and the rail ledger via GBCC/KoreSettlement) and
surfaces the cross-tier divergence — the *drift score* — as the
authoritative sovereign lens on the platform's consistency.

Doctrinally OmniView is the *sovereign lens*. Where other modules
compute local truth (KoreVault computes the vault balance; KoreChain
computes the anchor; GBCC computes the rail posture), OmniView
computes the *composite truth* — the state that must simultaneously
hold across all five tiers for the platform to be in a valid
operational posture. A non-zero drift score on any corridor halts
that corridor's outbound traffic under the fail-closed doctrine
until the drift is reconciled.

OmniView surfaces its truth through persona-scoped dashboards. A
KoreTreasury operator sees treasury-relevant drift (liquidity-tier
inconsistency, FX exposure divergence). A Sentinel supervisor sees
risk-relevant drift (enforcement-state divergence, quarantine
inconsistency). A KoreNation sovereign operator sees jurisdiction-
relevant drift (corridor-state divergence, sanctions-enforcement
inconsistency). Every dashboard is fed from the same underlying
canonical ledger union, so the sovereign lens is consistent across
personas — what differs is the scope, not the truth.

Finally, OmniView runs the *continuous reconciliation* job. Every
reconciliation cycle produces a signed reconciliation attestation
that is stored in KoreChain as part of the daily audit pack. The
attestation carries the drift score per corridor, the set of
unresolved exceptions, and the supervisor acknowledgements. This
attestation is the sovereign record of the platform's daily
consistency posture and is delivered to regulators as part of the
standard audit stream.

This white paper defines, in sovereign institutional terms, the constitutional role of OmniView inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Visibility is not a dashboard. It is a continuously reconciled ledger of all ledgers.*

---

## 2. Sovereign Pillars

OmniView carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| 5 Ledger Layers | Edge · core · vault · chain · rail |
| Drift Score | Cross-layer divergence |
| Live Dashboards | Per-corridor views |
| Reconciliation | Continuous · evidence-bound |
| Operator Lens | Persona-scoped visibility |
| Exception Queue | Supervisor escalation |

## 3. Scope & Positioning

**OmniView is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | 5 Ledger Layers, Drift Score, Live Dashboards, Reconciliation, Operator Lens, Exception Queue |
| Primary flow | Collect → Normalise → Diff → Reconcile → Surface |
| Upstream dependencies (authoritative sources) | KoreNet.API, KoreVault, KoreChain, GBCC, KoreSettlement, KoreTreasury |
| Downstream consumers (authoritative sinks) | Sentinel, KorePulse, QU.E.S.T., KoreChain |
| Regulatory classification | BCBS 239, SOC 2 Type II, ISO/IEC 27035 |

**OmniView is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

OmniView is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 FiveTierCollector

**Role.** Scheduled balance collectors for edge / core / vault / chain / rail.

Five specialised collectors: the edge collector queries KoreNet.API's ingress attestations; the core collector queries Fabric.Data's canonical tables; the vault collector queries KoreVault's APO ledger; the chain collector queries KoreChain's committed leaves; the rail collector queries GBCC and KoreSettlement's rail-side reconciliation.

### 4.2 CanonicalUnion

**Role.** Normalises the five tiers into a single canonical composite.

Resolves timezone, currency, decimal-precision and identifier differences across the five tiers into a single canonical representation. The canonical union is the sovereign source of consistency truth.

### 4.3 DriftScoreComputer

**Role.** Scalar cross-tier divergence per corridor.

Computes the scalar drift score as a weighted sum of tier divergences, published on a 1Hz cadence to KorePulse. A non-zero drift halts outbound traffic on the affected corridor.

### 4.4 ExceptionQueue

**Role.** Persistent queue of unresolved drift events.

Every non-zero drift opens an exception in the queue with its context (corridor, tiers involved, current score, trend). Exceptions are routed to the appropriate persona (treasury for FX, compliance for sanctions, operations for rail reconciliation).

### 4.5 PersonaDashboards

**Role.** Corridor-scoped, persona-scoped live dashboards.

Dashboards for KoreTreasury (liquidity drift), Sentinel supervisor (enforcement drift), KoreNation sovereign operator (jurisdiction drift), KoreCard processor (scheme drift), PayLockX operator (transaction drift). All fed from the canonical union.

### 4.6 ReconciliationRunner

**Role.** Scheduled reconciliation jobs per tier pair.

Pairs (edge, core), (core, vault), (vault, chain), (chain, rail) run scheduled reconciliations at corridor-specific cadence (seconds for the hot corridors, minutes for the warm, hours for the cold).

### 4.7 SignedAttestationProducer

**Role.** Daily signed reconciliation attestation to KoreChain.

Produces the signed daily reconciliation attestation carrying the drift score per corridor, the set of unresolved exceptions, and the supervisor acknowledgements. Committed to KoreChain as part of the daily audit pack.

### 4.99 Operational Flow

The canonical operational flow of OmniView is:

**Collect → Normalise → Diff → Reconcile → Surface**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

OmniView exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Canonical union record

```json
{
  "corridor": "gbcc-swift-eu",
  "tiers": {
    "edge":  { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" },
    "core":  { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" },
    "vault": { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" },
    "chain": { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" },
    "rail":  { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" }
  },
  "drift_score": 0.0,
  "signed_at": "2026-04-19T18:12:44.992Z",
  "signature": "MEUCIQC..."
}
```

### 5.2 Exception record

```json
{
  "exception_id": "ov-exc-01HW9DQR...",
  "corridor": "koresettlement-gb",
  "drift_score": 0.023,
  "tiers_involved": ["core", "rail"],
  "opened_at": "2026-04-19T18:12:44Z",
  "acknowledged_by": "compliance-supervisor-02",
  "acknowledged_at": "2026-04-19T18:18:14Z",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in OmniView is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Canonical union divergence from ground truth | Each tier collector is authenticated; union process is deterministic and replayable from signed snapshots. |
| Information Disclosure | Persona scope bypass in dashboards | Dashboards enforce KoreID persona-scope at every query; bypass requires entitlement-graph rewrite. |
| Denial of Service | Collector saturation during spike | Collectors are KEDA-scaled on queue depth; cold tiers have longer cadences; degraded mode raises a KorePulse alert. |
| Repudiation | Supervisor denies having acknowledged an exception | Exception ack is a LICK-signed envelope; KoreChain-anchored. |
| Elevation of Privilege | Unauthorised dashboard subscription | Subscription requires the persona's signed entitlement decision; bypass architecturally impossible. |
| Drift Masking | Non-zero drift not surfaced | Drift publication is mandatory and non-suppressible; the DriftScoreComputer emits on every cycle including zero. |

### 6.2 Cryptographic Primitives

- LICK-signed tier-collector output
- Canonical union hashing (SHA-256)
- Daily signed reconciliation attestation
- Exception-acknowledgement envelopes
- KoreChain-anchored drift baselines

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| BCBS 239 | Risk data aggregation principles |
| SOC 2 Type II | Continuous monitoring |
| ISO/IEC 27035 | Information security incident management |
| MiFID II Art. 16 | Record-keeping and reconciliation |
| Basel III Pillar 2 | Supervisory review of consistency |

### 6.4 Fail-Closed Posture

OmniView is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

OmniView is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Tier collector cadence | Corridor-specific (sec-min-hr) | per tier |
| Canonical union latency p95 | ≤ 1.5 s | per union cycle |
| Drift-score publish cadence | 1 Hz | per corridor |
| Exception acknowledgement SLA | ≤ 10 min | per exception |
| Daily attestation cadence | 23:59 UTC | per day |

### 7.2 Runbook Triggers

- **Collector lag.** Engage collector supervisor, scale KEDA pool, open KorePulse P2.
- **Canonical union divergence.** Engage OmniView supervisor, rebuild from signed snapshot, open Sentinel CRIT-2.
- **Exception queue backlog.** Engage supervisor quorum, prioritise by corridor risk, open KorePulse P2 if sustained.
- **Daily attestation fail.** Engage compliance supervisor, preserve evidence, open Sentinel review.

### 7.3 Observability Surface

- Prometheus scrape (collector_latency, union_latency, drift_publish_cadence, exception_queue_depth).
- OTLP spans on every collector run and union cycle.
- Grafana dashboard `omniview/<corridor>`.
- Per-persona dashboard subscription stream.
- Daily reconciliation attestation feed.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Tier snapshot | Signed tier-collector output |
| Canonical union | Signed union envelope |
| Drift publication | Signed drift envelope |
| Exception acknowledgement | LICK-signed envelope |
| Daily attestation | Signed daily reconciliation attestation |

## 8. Deployment Footprint

The production footprint of OmniView is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — omniview namespace |
| Namespace | omniview-prod |
| Runtime | .NET 10 + Fabric.Data collectors |
| Container image | kmsacr.azurecr.io/omniview:v1.0.0-g386de061f90d |
| Replica topology | 5 tier-collectors + 4 union + 2 drift-computer |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

OmniView holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreNet.API | Edge balance snapshots |
| KoreVault | Vault ledger snapshots |
| KoreChain | Inclusion proofs |
| GBCC | Rail reconciliation feeds |
| KoreSettlement | Settlement finality feeds |
| KoreTreasury | Position book snapshots |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| Sentinel | Drift-triggered enforcement |
| KorePulse | Drift-score stream |
| QU.E.S.T. | Persona dashboards |
| KoreChain | Daily attestations |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of OmniView. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| 5 Ledger Layers | A standing sovereign commitment of OmniView — edge · core · vault · chain · rail. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Drift Score | A standing sovereign commitment of OmniView — cross-layer divergence. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Live Dashboards | A standing sovereign commitment of OmniView — per-corridor views. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Reconciliation | A standing sovereign commitment of OmniView — continuous · evidence-bound. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Operator Lens | A standing sovereign commitment of OmniView — persona-scoped visibility. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Exception Queue | A standing sovereign commitment of OmniView — supervisor escalation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Collect | A declared step in the canonical operational flow of OmniView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Normalise | A declared step in the canonical operational flow of OmniView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Diff | A declared step in the canonical operational flow of OmniView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Reconcile | A declared step in the canonical operational flow of OmniView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Surface | A declared step in the canonical operational flow of OmniView. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within OmniView. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreChain | A versioned, signed, policy-bound interface with KoreChain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to GBCC | A versioned, signed, policy-bound interface with GBCC. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by OmniView falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in OmniView is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

OmniView is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

OmniView operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by OmniView produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'omniview' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by OmniView in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Canonical union divergence from ground truth

**Adversary intent.** An actor attempts the following against OmniView: canonical union divergence from ground truth. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Each tier collector is authenticated; union process is deterministic and replayable from signed snapshots.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.omniview.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Information Disclosure: Persona scope bypass in dashboards

**Adversary intent.** An actor attempts the following against OmniView: persona scope bypass in dashboards. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Dashboards enforce KoreID persona-scope at every query; bypass requires entitlement-graph rewrite.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.omniview.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Denial of Service: Collector saturation during spike

**Adversary intent.** An actor attempts the following against OmniView: collector saturation during spike. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Collectors are KEDA-scaled on queue depth; cold tiers have longer cadences; degraded mode raises a KorePulse alert.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.omniview.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing OmniView from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in OmniView. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to OmniView over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Collect.**

OmniView performs the `collect` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Normalise.**

OmniView performs the `normalise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Diff.**

OmniView performs the `diff` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Reconcile.**

OmniView performs the `reconcile` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Surface.**

OmniView performs the `surface` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for OmniView are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-OV-01 | Canonical union divergence | High | Signed snapshots + replay + Sentinel CRIT-2; residual Low. |
| RR-OV-02 | Collector lag | Medium | KEDA scale + degraded-mode alert; residual Low. |
| RR-OV-03 | Drift-score suppression | Catastrophic | Mandatory publication + self-monitoring; residual Low. |
| RR-OV-04 | Exception backlog | Medium | Supervisor quorum + priority queue; residual Low. |
| RR-OV-05 | Dashboard scope leak | Medium | Persona entitlement + per-query revalidation; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Layers | 5 | ledger tiers |
| Drift Score | Continuous | cross-layer diff |
| Scope | Corridor-wide | sovereign view |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- BCBS 239 — Principles for effective risk data aggregation
- SOC 2 Type II — Continuous monitoring
- MiFID II Art. 16 — Record-keeping
- Basel III Pillar 2 — Supervisory review
- KoreNet internal: `OmniView.Module/FiveTierCollector/*`, `CanonicalUnion/*`, `DriftScoreComputer/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-015.*
