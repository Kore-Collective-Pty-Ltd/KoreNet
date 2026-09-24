# KorePulse — Real-time universal signal bus and system vital signs

**Publication.** KN-WP-005 · Core Platform · Telemetry Fabric
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KorePulse — sovereign hero plate](assets/heroes/korepulse.png)

> *Real-time universal signal bus and system vital signs.*

## 1. Abstract

KorePulse is the sovereign nervous system of the Kore Nation. It is the
real-time signal bus, observability fabric and cross-module universal
orchestrator through which every other module surfaces its state,
announces its events, escalates its anomalies, and receives the vital
signs that govern self-healing. KorePulse routes SignalR streams to the
operator consoles, publishes Azure Service Bus events to the worker
fleets, emits OpenTelemetry traces to the central observability stack,
and runs the KoreDoctor diagnostic subsystem that performs live
remediation when an actionable anomaly is detected.

Doctrinally KorePulse operates under the *golden-signals* discipline:
every module is required to emit continuous signals for latency (p50,
p95, p99), saturation (queue depth, in-flight count, memory watermark),
error rate (HTTP 5xx, gRPC UNAVAILABLE, business-level FAILED), and
traffic (requests per second, events per second). A module that stops
emitting its golden signals for longer than 30 seconds is presumed
unhealthy and the KoreDoctor remediation playbook is invoked. A module
whose golden signals cross the defined SLO band causes KorePulse to
open a P1/P2/P3 incident against the appropriate on-call persona.

KorePulse is also the *Vital Signs* substrate for the sovereign drift
calculation. In conjunction with OmniView, it computes the cross-layer
drift score — the scalar divergence between the edge ledger, the core
ledger, the vault ledger, the chain ledger and the rail ledger — on a
one-second cadence. A drift score above the configured threshold is
routed by KorePulse to Sentinel for enforcement, to KoreTreasury for
position hold, and to the operator console for supervisor review.

Finally, KorePulse is the *bus of intents*. When any module emits a
business intent (e.g. Sentinel emits an enforcement intent, KoreVault
emits an APO-advancement intent, PayLockX emits a trace-pack-ready
intent), KorePulse is the canonical fabric that delivers the intent to
its addressee. Intents are routed with the same at-least-once delivery
guarantees and evidence-bound retention as the underlying commits, so
that a replay of the intent stream reproduces the platform's behaviour
deterministically.

This white paper defines, in sovereign institutional terms, the constitutional role of KorePulse inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *What is not observed by KorePulse did not happen.*

---

## 2. Sovereign Pillars

KorePulse carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Universal Orchestrator | Cross-module event fabric |
| Vital Signs | Latency · throughput · drift |
| KoreDoctor | Diagnostics · self-healing |
| SignalR Streams | Edge-pushed telemetry |
| Event Hub Fan-out | Azure Service Bus · KEDA |
| Golden Signals | Saturation · error-rate · traffic |

## 3. Scope & Positioning

**KorePulse is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Universal Orchestrator, Vital Signs, KoreDoctor, SignalR Streams, Event Hub Fan-out, Golden Signals |
| Primary flow | Emit → Enrich → Route → Observe → Remediate |
| Upstream dependencies (authoritative sources) | all modules, OmniView, Sentinel |
| Downstream consumers (authoritative sinks) | QU.E.S.T., KoreOrchestrator, Sentinel |
| Regulatory classification | ISO/IEC 27037, NIST SP 800-92, SOC 2 Type II |

**KorePulse is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KorePulse is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 SignalIngress

**Role.** Accepts golden-signal telemetry from every module.

Every module publishes latency/saturation/error-rate/traffic signals to the `signal.ingress` KorePulse endpoint at a minimum cadence of 1Hz. The ingress layer validates the signal schema, stamps arrival time, tags the emitting module identity, and fans out to the enrichment layer.

### 4.2 Enricher

**Role.** Joins signals against identity, corridor, and persona metadata.

Enriches every incoming signal with the corridor, rail, persona, and current Sentinel enforcement state. Joined signals are the primary input to the vital-signs computation and to the SignalR fan-out for operator consoles.

### 4.3 GoldenSignalsEngine

**Role.** Computes p50/p95/p99, error rate, saturation, traffic per module.

Streaming aggregation over a rolling 1s / 10s / 1m / 5m window. Each module is compared against its declared SLO band; breaches drive Sentinel observe/enforce events and opens a P1/P2/P3 incident according to the severity matrix.

### 4.4 DriftScoreComputer

**Role.** Computes the cross-layer drift score in conjunction with OmniView.

Ingests the per-ledger balance snapshots from OmniView's collectors, computes the scalar divergence across the five ledger tiers, and publishes the per-corridor drift score on `drift.score` at 1Hz. A non-zero drift halts outbound traffic on the affected corridor.

### 4.5 KoreDoctor

**Role.** Self-healing remediation playbook runner.

Consumes the golden-signals breach and drift-score events, selects the matching remediation playbook (pod restart, queue drain, cache purge, rail failover, sanctions-list refresh, HSM handshake), and executes it via the appropriate KoreOrchestrator saga. Every remediation is logged as an intent-anchored event.

### 4.6 EventBusFanOut

**Role.** Azure Service Bus and KEDA-scaled worker fan-out.

Every KorePulse event is published to the Azure Service Bus topic tree under `korepulse/<domain>/<event>`. Subscribed workers are KEDA-scaled on queue depth; scaling events are themselves monitored as golden signals.

### 4.7 SignalRFanOut

**Role.** Operator-console live stream for every subscribed persona.

Per-corridor, per-persona SignalR groups carry the subset of the event bus that the subscribed persona is entitled to see. The entitlement scope is enforced on subscribe (KoreID signed decision) and re-validated per-event at the hub.

### 4.8 TelemetryStore (Prometheus + OTLP)

**Role.** Long-horizon storage of signals and spans.

Prometheus scrapes every module's `/metrics` endpoint at 15s cadence; OTLP spans flow to Azure Monitor. Grafana dashboards federate both sources for operator and supervisor views.

### 4.99 Operational Flow

The canonical operational flow of KorePulse is:

**Emit → Enrich → Route → Observe → Remediate**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KorePulse exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Golden-signal ingress (from any module)

```json
{
  "emitter": "korenet-api",
  "corridor": "gbcc-swift-eu",
  "signals": {
    "request_rate_per_second": 14822.0,
    "p95_latency_ms": 132.0,
    "error_rate":      0.0012,
    "saturation":      0.41
  },
  "window": "10s",
  "observed_at": "2026-04-19T18:12:44Z",
  "signature": "MEUCIQC..."
}
```

### 5.2 Drift score publication

```json
{
  "corridor": "gbcc-swift-eu",
  "drift_score": 0.0,
  "tier_contributions": {
    "edge":  0.0, "core": 0.0, "vault": 0.0, "chain": 0.0, "rail": 0.0
  },
  "observed_at": "2026-04-19T18:12:44Z",
  "signature": "MEUCIQC..."
}
```

### 5.3 Remediation invocation (KoreDoctor)

```json
{
  "playbook": "api-latency-drain",
  "reason": "p95_latency_ms_breach",
  "target": { "module": "korenet-api", "region": "eu-west" },
  "invoked_by": "korepulse.koredoctor",
  "invoked_at": "2026-04-19T18:12:49Z",
  "signature": "MEUCIQC..."
}
```

## 6. Security & Compliance

Security in KorePulse is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated signal injection | Every signal ingress is authenticated with a LICK signature bound to the emitting service identity. |
| Tampering | Altered signal en route to subscribers | Azure Service Bus messages carry end-to-end content signatures; SignalR streams are over mTLS in the service mesh. |
| Information Disclosure | Persona-scoped stream leakage | SignalR subscription scope enforced by EntitlementResolver at subscription time and re-validated per-event at the hub. |
| Denial of Service | Signal flood from misbehaving module | Per-module ingress rate limits; signal rate KRPT tripwire; golden-signal self-monitoring triggers KoreDoctor remediation. |
| Repudiation | Module denies having emitted a breach signal | Every signal is signed by the emitting service and retained in the TelemetryStore for the regulatory retention window. |
| Drift | Signal clocks diverge across modules | PTP time discipline across AKS node pools; Prometheus cross-probe verifies clock convergence. |

### 6.2 Cryptographic Primitives

- LICK-signed service identities on every signal
- mTLS in the service mesh (ECDHE-ECDSA-AES128-GCM)
- Azure Service Bus content signing
- OpenTelemetry OTLP over TLS 1.3
- Prometheus scrape targets with mTLS

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO/IEC 27037 | Evidence preservation for telemetry artefacts |
| NIST SP 800-92 | Log management guidance |
| SOC 2 Type II | Continuous monitoring control |
| PCI-DSS Req. 10 | Logging and monitoring controls |
| GDPR Art. 30 | Records of processing activities |

### 6.4 Fail-Closed Posture

KorePulse is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KorePulse is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Signal ingest p95 | ≤ 20 ms | edge to enrichment |
| SignalR fan-out p95 | ≤ 150 ms | edge to subscriber |
| Golden-signal alert latency | ≤ 10 s | breach to alert |
| Remediation playbook success rate | ≥ 97% | rolling 7-day |
| Drift-score publish cadence | 1 Hz | per corridor |

### 7.2 Runbook Triggers

- **Ingest lag.** Scale enrichment workers, open KorePulse P2, verify time-discipline, engage KoreDoctor playbook.
- **Fan-out starvation.** Tighten subscription scope, scale hub replicas, open KorePulse P2.
- **Remediation failure.** Halt automated remediation for the affected playbook, escalate to QU.E.S.T., open Sentinel review.
- **Drift-score stuck.** Verify tier collectors, force DriftScoreComputer restart, open OmniView CRIT if persists.

### 7.3 Observability Surface

- Prometheus scrape (signal_ingress_rate, fanout_latency, remediation_success_rate, drift_publish_cadence).
- OTLP spans on every signal ingest and fan-out.
- Grafana dashboard `korepulse/signals`.
- Self-monitoring dashboard for KorePulse itself.
- KoreDoctor execution trace fed back into telemetry.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Signal ingest | LICK-signed by emitting service |
| Remediation execution | Signed remediation receipt |
| Golden-signal baseline | Weekly signed baseline attestation |
| Drift attestation | Daily signed drift summary |
| Incident timeline | Signed incident pack |

## 8. Deployment Footprint

The production footprint of KorePulse is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korepulse namespace |
| Namespace | korepulse-prod |
| Runtime | .NET 10 + Azure Service Bus + SignalR Azure |
| Container image | kmsacr.azurecr.io/korepulse:v1.0.0-g3502ba402d5c |
| Replica topology | 16 ingress / 8 enricher / 4 koredoctor / 4 fan-out |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; KEDA on queue depth |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KorePulse holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| all modules | Golden signals + state events + drift scores |
| OmniView | Cross-tier drift inputs |
| Sentinel | State-change signals |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| QU.E.S.T. | Operator console stream |
| KoreOrchestrator | KoreDoctor remediation invocations |
| Sentinel | KRPT tripwire inputs on breach |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KorePulse. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Universal Orchestrator | A standing sovereign commitment of KorePulse — cross-module event fabric. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Vital Signs | A standing sovereign commitment of KorePulse — latency · throughput · drift. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreDoctor | A standing sovereign commitment of KorePulse — diagnostics · self-healing. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| SignalR Streams | A standing sovereign commitment of KorePulse — edge-pushed telemetry. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Event Hub Fan-out | A standing sovereign commitment of KorePulse — azure service bus · keda. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Golden Signals | A standing sovereign commitment of KorePulse — saturation · error-rate · traffic. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Emit | A declared step in the canonical operational flow of KorePulse. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Enrich | A declared step in the canonical operational flow of KorePulse. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Route | A declared step in the canonical operational flow of KorePulse. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Observe | A declared step in the canonical operational flow of KorePulse. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Remediate | A declared step in the canonical operational flow of KorePulse. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KorePulse. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Hummingbird | A versioned, signed, policy-bound interface with Hummingbird. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to OmniView | A versioned, signed, policy-bound interface with OmniView. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KorePulse falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KorePulse is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KorePulse is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KorePulse operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KorePulse produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korepulse' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KorePulse in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated signal injection

**Adversary intent.** An actor attempts the following against KorePulse: fabricated signal injection. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every signal ingress is authenticated with a LICK signature bound to the emitting service identity.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepulse.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered signal en route to subscribers

**Adversary intent.** An actor attempts the following against KorePulse: altered signal en route to subscribers. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Azure Service Bus messages carry end-to-end content signatures; SignalR streams are over mTLS in the service mesh.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepulse.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Information Disclosure: Persona-scoped stream leakage

**Adversary intent.** An actor attempts the following against KorePulse: persona-scoped stream leakage. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** SignalR subscription scope enforced by EntitlementResolver at subscription time and re-validated per-event at the hub.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korepulse.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KorePulse from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KorePulse. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KorePulse over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Emit.**

KorePulse performs the `emit` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Enrich.**

KorePulse performs the `enrich` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Route.**

KorePulse performs the `route` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Observe.**

KorePulse performs the `observe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Remediate.**

KorePulse performs the `remediate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KorePulse are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-PULSE-01 | Signal spoofing by rogue service | Medium | LICK signing + service identity binding; residual Low. |
| RR-PULSE-02 | Fan-out starvation under load | Medium | Scope tightening + replica scaling; residual Low. |
| RR-PULSE-03 | Remediation playbook failure | High | Halt auto-remediation + escalate to QU.E.S.T.; residual Medium. |
| RR-PULSE-04 | Drift-score publish cadence miss | High | Self-monitoring + OmniView CRIT + corridor halt; residual Low. |
| RR-PULSE-05 | Telemetry leak via fan-out | Medium | Persona-scoped fan-out + entitlement re-eval; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Signal Rate | 10⁵ /s | peak event throughput |
| Detection | < 1 s | vital-sign anomaly |
| Remediation | < 30 s | auto-heal window |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- NIST SP 800-92 — Guide to Computer Security Log Management
- ISO/IEC 27037 — Identification, Collection, Acquisition and Preservation of Digital Evidence
- OpenTelemetry Specification v1.35
- Prometheus Exposition Format v0.0.4
- SOC 2 Type II — Continuous Monitoring
- KoreNet internal: `KorePulse/SignalIngress/*`, `Enricher/*`, `GoldenSignalsEngine/*`, `DriftScoreComputer/*`, `KoreDoctor/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-005.*
