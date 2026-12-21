# Hummingbird — AI behavioural monitoring and sniff-trace analytics

**Publication.** KN-WP-014 · Adjacent · AI Monitoring
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![Hummingbird — sovereign hero plate](assets/heroes/hummingbird.png)

> *AI behavioural monitoring and sniff-trace analytics.*

## 1. Abstract

Hummingbird is the sovereign behavioural monitoring layer of the Kore
Nation. It is the AI subsystem — the HB777 ensemble model — that
continuously scores every operator action, every service-to-service
call, every correspondent interaction, and every external counterparty
signal against a per-persona, per-corridor, per-scenario behavioural
baseline. Where Sentinel polices the *evidence* of what happened,
Hummingbird polices the *behaviour* of how it happened.

Doctrinally Hummingbird is *fast and advisory on the first pass,
hard-blocking on the second*. The first-pass scoring pipeline returns
an anomaly score in under one second and feeds that score into the
KoreOrchestrator advisory layer. A score above the advisory threshold
triggers supervisor review without blocking execution. A score above
the hard-block threshold, or a sustained above-advisory pattern
across a configured window, transitions the affected session into
the Hummingbird enforcement path: KoreID revocation, KoreVault lock,
Sentinel freeze, and escalation to the operator quorum.

Hummingbird is the source of the canonical *sniff-trace*. Every
transaction in the sovereign evidence dossier carries a sniff-trace
entry: the behavioural score at each state transition, the baseline
against which the score was computed, the features that contributed
to the score (velocity, geography, device, counterparty, corridor,
rail, amount, time-of-day, sequence), and the model version that
produced it. The sniff-trace is the audit trail of the AI reasoning,
recorded alongside the deterministic business evidence.

Finally, Hummingbird runs the *closed-loop learning* discipline.
Every supervisor review outcome — confirmed-true-positive,
confirmed-false-positive, no-decision — is fed back into the HB777
training set with the transaction's redacted feature vector. Model
retraining happens on a weekly cadence in the shadow environment;
promotion from shadow to live requires the Sentinel shadow-mode
discipline (24-72h dry-run, operator sign-off, signed promotion
attestation to KoreChain).

This white paper defines, in sovereign institutional terms, the constitutional role of Hummingbird inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Behaviour precedes breach. Hummingbird listens to the behaviour of the platform before the breach is observable.*

---

## 2. Sovereign Pillars

Hummingbird carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Behavioural Baseline | Per-persona profile |
| Sniff-Trace | Deep packet + semantic trace |
| Anomaly Scoring | HB777 ensemble model |
| Drift Detection | Temporal model drift |
| Evidence Bundling | Traces → Sentinel |
| Closed-Loop Learning | Analyst feedback |

## 3. Scope & Positioning

**Hummingbird is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Behavioural Baseline, Sniff-Trace, Anomaly Scoring, Drift Detection, Evidence Bundling, Closed-Loop Learning |
| Primary flow | Observe → Score → Trace → Escalate → Learn |
| Upstream dependencies (authoritative sources) | KoreNet.API, KoreID, KoreVault, KoreCard, Sentinel, OmniView |
| Downstream consumers (authoritative sinks) | Sentinel, KoreID, KoreVault, KorePulse, KoreChain |
| Regulatory classification | EU AI Act (high-risk), GDPR Art. 22, NIST AI RMF 1.0 |

**Hummingbird is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

Hummingbird is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 HB777 Ensemble Model

**Role.** Per-persona behavioural anomaly scorer.

Ensemble of gradient-boosted trees, sequence transformers, and graph-neural feature embedders. Features span velocity, geography, device, counterparty, corridor, rail, amount, time-of-day and graph-neighbourhood signals. Returns a scalar anomaly score plus a per-feature contribution vector.

### 4.2 BaselineComputer

**Role.** Per-persona, per-corridor, per-scenario baseline.

Continuously maintains rolling baseline distributions per persona. Baselines are segmented by corridor, by counterparty class, and by operational scenario (steady-state vs campaign vs drill). Score is the standardised divergence from the applicable baseline.

### 4.3 SniffTraceEmitter

**Role.** Canonical behavioural trace artefact.

Every transaction emits a sniff-trace entry capturing the score at each state transition, the baseline against which it was computed, the features that contributed, and the model version. Sniff-traces are part of the Sentinel evidence dossier.

### 4.4 DriftDetector

**Role.** Statistical drift monitor on model inputs and outputs.

Monitors input feature distributions and output score distributions against the training reference. Drift beyond the declared band triggers an operator review and (if sustained) a shadow-model retrain cycle.

### 4.5 ClosedLoopTrainer

**Role.** Feedback-driven retraining loop.

Every supervisor review outcome feeds back into the training set. Weekly retraining in the shadow environment; promotion to live follows the Sentinel shadow-mode discipline (24-72h dry-run, operator sign-off, signed promotion attestation to KoreChain).

### 4.6 PepScreener

**Role.** Politically-exposed-person and adverse-media screening.

Continuous screening of counterparties against the PEP list, the adverse-media feed, and the sanctions lists. Hits are written into the sniff-trace and trigger the appropriate Sentinel enforcement path.

### 4.7 BehaviouralBindingCoordinator

**Role.** Live binding of active sessions to behavioural envelope.

In conjunction with KoreID, binds every active session to its behavioural envelope (device, geo, velocity, score). Drift beyond the binding triggers KoreID live revocation.

### 4.8 EnforcementHookSet

**Role.** Sentinel / KoreID / KoreVault integration hooks.

On hard-block thresholds and sustained advisory patterns, dispatches the enforcement actions: KoreID revocation, KoreVault lock, Sentinel freeze, escalation to the operator quorum through QU.E.S.T.

### 4.99 Operational Flow

The canonical operational flow of Hummingbird is:

**Observe → Score → Trace → Escalate → Learn**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

Hummingbird exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Sniff-trace entry

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "persona": "bw-maiden",
  "scoring": [
    { "at_state": "SUBMITTED", "score": 0.08,
      "top_features": ["velocity_30s", "geo_home", "counterparty_history"] },
    { "at_state": "BANK_ACCEPTED", "score": 0.09,
      "top_features": ["amount_band", "velocity_300s", "geo_home"] }
  ],
  "pep_match": false,
  "adverse_media_match": false,
  "model_version": "hb777-2026-04-w03",
  "signed_at": "2026-04-19T18:12:44.982Z",
  "signature": "MEUCIQC..."
}
```

### 5.2 Drift detector output

```json
{
  "model_version": "hb777-2026-04-w03",
  "input_drift_statistic": 0.021,
  "output_drift_statistic": 0.017,
  "drift_band": "within-bounds",
  "window": "24h",
  "observed_at": "2026-04-19T18:00:00Z",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in Hummingbird is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Tampering | Training-set poisoning | Training-set writes require compliance quorum signature; training runs are reproducible with versioned data manifests. |
| Information Disclosure | Model-feature leakage via scoring API | Scoring API returns a scalar score and bounded contribution vector; raw features never leak. |
| Denial of Service | Scoring latency exceeds budget | Hard latency budget (<1s) with graceful degradation to baseline score; degraded mode escalates to operator review. |
| Repudiation | Supervisor denies feedback outcome | Every feedback outcome is a signed envelope with KoreID binding. |
| Elevation of Privilege | Unauthorised model promotion | Promotion follows Sentinel shadow-mode discipline; signed promotion attestation; bypass architecturally impossible. |
| Model Drift | Undetected distributional shift | DriftDetector monitors input and output distributions; breach triggers operator review and retrain cycle. |

### 6.2 Cryptographic Primitives

- Signed training-data manifests
- Versioned model artefacts with SHA-256 identifiers
- LICK-signed feedback outcomes
- KoreChain-anchored promotion attestations
- Encrypted at-rest feature vectors (customer PII redacted)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| EU AI Act (high-risk) | AI model governance and logging |
| GDPR Art. 22 | Rights in automated decision-making |
| NIST AI RMF 1.0 | Risk management framework |
| FATF Recommendation 10 | CDD on AI-driven anomaly surfaces |
| OECD AI Principles | Transparency and accountability |

### 6.4 Fail-Closed Posture

Hummingbird is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

Hummingbird is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Scoring latency p95 | ≤ 800 ms | per transaction |
| Degraded-mode fallback | ≤ 50 ms | baseline score |
| Retraining cadence | Weekly in shadow | base model |
| Promotion cadence | Bi-weekly with operator sign-off | live model |
| Drift detector cadence | Continuous on input + output | 24/7 |

### 7.2 Runbook Triggers

- **Scoring latency breach.** Engage scoring supervisor, scale inference pool, fall back to baseline, open KorePulse P2.
- **Drift detector alert.** Engage data-science supervisor, initiate shadow retrain, halt promotion until drift resolved.
- **Training-set mutation request.** Compliance quorum sign-off, version data manifest, preserve prior manifest.
- **Hard-block threshold breach.** Engage enforcement hook, notify Sentinel + KoreID + KoreVault, open Sentinel CRIT.

### 7.3 Observability Surface

- Prometheus scrape (score_latency, drift_input_stat, drift_output_stat, retrain_cadence).
- OTLP spans on every scoring request.
- Grafana dashboard `hummingbird/<persona>`.
- Model-promotion pipeline with signed attestations.
- Sniff-trace stream federated to Sentinel.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Scoring operation | Signed sniff-trace entry |
| Retraining run | Signed training-data manifest + model SHA |
| Promotion | Signed promotion attestation to KoreChain |
| Feedback outcome | Signed feedback envelope |
| Drift alert | Signed drift envelope to supervisors |

## 8. Deployment Footprint

The production footprint of Hummingbird is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — hummingbird namespace + GPU pool |
| Namespace | hummingbird-prod |
| Runtime | Python 3.12 + ONNX runtime GPU + .NET 10 adapter |
| Container image | kmsacr.azurecr.io/hummingbird:v1.0.0-g3790d613ff80 |
| Replica topology | 8 scorers + 2 retrain pipelines + 1 drift detector |
| Resource footprint (per replica) | 4 vCPU / 16Gi + 1 GPU per scorer; 8 vCPU / 32Gi retrain |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

Hummingbird holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreNet.API | Request metadata |
| KoreID | Persona binding |
| KoreVault | Transaction context |
| KoreCard | Authorisation context |
| Sentinel | Enforcement state |
| OmniView | Cross-tier context |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| Sentinel | Sniff-traces |
| KoreID | Behavioural binding drift |
| KoreVault | Behavioural-hold triggers |
| KorePulse | Behavioural signals |
| KoreChain | Promotion attestations |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of Hummingbird. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Behavioural Baseline | A standing sovereign commitment of Hummingbird — per-persona profile. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sniff-Trace | A standing sovereign commitment of Hummingbird — deep packet + semantic trace. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Anomaly Scoring | A standing sovereign commitment of Hummingbird — hb777 ensemble model. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Drift Detection | A standing sovereign commitment of Hummingbird — temporal model drift. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Bundling | A standing sovereign commitment of Hummingbird — traces → sentinel. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Closed-Loop Learning | A standing sovereign commitment of Hummingbird — analyst feedback. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Observe | A declared step in the canonical operational flow of Hummingbird. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Score | A declared step in the canonical operational flow of Hummingbird. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Trace | A declared step in the canonical operational flow of Hummingbird. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Escalate | A declared step in the canonical operational flow of Hummingbird. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Learn | A declared step in the canonical operational flow of Hummingbird. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within Hummingbird. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KorePulse | A versioned, signed, policy-bound interface with KorePulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreID | A versioned, signed, policy-bound interface with KoreID. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to OmniView | A versioned, signed, policy-bound interface with OmniView. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by Hummingbird falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in Hummingbird is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

Hummingbird is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

Hummingbird operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by Hummingbird produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'hummingbird' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by Hummingbird in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Tampering: Training-set poisoning

**Adversary intent.** An actor attempts the following against Hummingbird: training-set poisoning. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Training-set writes require compliance quorum signature; training runs are reproducible with versioned data manifests.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.hummingbird.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Information Disclosure: Model-feature leakage via scoring API

**Adversary intent.** An actor attempts the following against Hummingbird: model-feature leakage via scoring api. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Scoring API returns a scalar score and bounded contribution vector; raw features never leak.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.hummingbird.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Denial of Service: Scoring latency exceeds budget

**Adversary intent.** An actor attempts the following against Hummingbird: scoring latency exceeds budget. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Hard latency budget (<1s) with graceful degradation to baseline score; degraded mode escalates to operator review.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.hummingbird.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing Hummingbird from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in Hummingbird. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to Hummingbird over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Observe.**

Hummingbird performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Score.**

Hummingbird performs the `score` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Trace.**

Hummingbird performs the `trace` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Escalate.**

Hummingbird performs the `escalate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Learn.**

Hummingbird performs the `learn` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for Hummingbird are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-HB-01 | Training-set poisoning | High | Compliance-quorum gate + versioned manifests; residual Low. |
| RR-HB-02 | Model drift unnoticed | High | DriftDetector + retrain cycle + promotion block; residual Low. |
| RR-HB-03 | Scoring latency breach | Medium | Budget + graceful degradation to baseline; residual Low. |
| RR-HB-04 | False positive enforcement | Medium | Operator review + reinstatement path; residual Low. |
| RR-HB-05 | Feature leak via API | Medium | Bounded contribution vector only; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Model | HB777 | ensemble anomaly scorer |
| Latency | < 1 s | score per event |
| Baselines | Per-persona | behavioural profile |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- EU AI Act (2024/1689) — High-risk AI systems
- GDPR Art. 22 — Automated individual decision-making
- NIST AI RMF 1.0
- FATF Recommendation 10
- KoreNet internal: `Hummingbird.Module/HB777/*`, `BaselineComputer/*`, `DriftDetector/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-014.*
