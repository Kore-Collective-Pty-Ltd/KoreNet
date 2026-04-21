# Watchdog — Sovereign liveness, health-attestation and recovery-governor for the Kore Nation module estate

**Publication.** KN-WP-050 · Core Platform · Liveness & Recovery
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

Watchdog is the sovereign liveness and health-attestation
governor of the Kore Nation. It is the single module authorised
to declare whether a Kore Nation surface — KoreNet.API,
Fabric.Data, KoreID, KorePulse, Sentinel, RailSync, KoreLedger,
KoreChain validators, RTGS connectors, clearing cycles, every
.NET module on AKS cluster `akskoreneet` and every Python
service under `korenet_infrastructure` — is healthy, degraded
or unhealthy at any moment. No other module may publish its own
posture as authoritative; the Watchdog envelope is the
constitutional source on liveness.

Operationally, Watchdog runs a continuous probe fleet against
the registered endpoint catalogue. Each registration carries a
`HealthCheckConfig` (interval, timeout, failure threshold,
success threshold, health endpoints, auto-recovery toggle,
allowed recovery actions) and is persisted through Fabric.Data.
Probes evaluate against the configured endpoints and produce a
`ServiceHealth` record; crossing the failure threshold
transitions the service to UNHEALTHY, opens a
`WatchdogAlert`, fires a KorePulse signal, composes an
`WatchdogIncident` envelope, and — if the service's
auto-recovery policy permits — dispatches the ranked
`RecoveryAction` list for approval.

Watchdog is paired with Sentinel (escalation on confirmed
incident), KoreID (operator identity on acknowledge / resolve),
LICK (signing on incident close), KoreChain (anchor of every
incident envelope), KorePulse (alert fan-out), OmniView
(operator dashboards), KoreOrchestrator (workflow-side recovery
choreography), Fabric.Data (registration + incident persistence)
and RegulatoryGateway (material-incident disclosure). It operates
under the Kore Society Sovereign DAO Cooperative's operational-
integrity mandate, with the Sovereign Operator accountable for
probe discipline, recovery safety and incident disclosure.

This white paper defines, in sovereign institutional terms, the constitutional role of Watchdog inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Watchdog operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

Watchdog carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Sovereign Liveness | Every critical module health-attested continuously |
| Evidence-Backed Health | No liveness claim without a signed health envelope |
| Graduated Posture | HEALTHY / DEGRADED / UNHEALTHY surfaced per module |
| Incident Lifecycle | Start → escalate → remediate → close, anchored end-to-end |
| Controlled Recovery | Recovery actions quorum-approved before execution |
| KorePulse Fan-Out | Every transition emitted as a KorePulse signal |
| KoreChain-Anchored | Every incident and recovery envelope anchored |

## 3. Scope & Positioning

**Watchdog is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Sovereign Liveness, Evidence-Backed Health, Graduated Posture, Incident Lifecycle, Controlled Recovery, KorePulse Fan-Out, KoreChain-Anchored |
| Primary flow | Register → Probe → Classify → Escalate → Recover → Attest |
| Upstream dependencies (authoritative sources) | fabricdata, KoreID, LICK, KoreVault, KoreOrchestrator |
| Downstream consumers (authoritative sinks) | KorePulse, Sentinel, OmniView, KoreChain, RegulatoryGateway, KoreAudit |
| Regulatory classification | CPMI-IOSCO PFMI Principle 17, ISO 27001 Annex A.12 / A.17, ISO 22301 |

**Watchdog is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

Watchdog is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 WatchdogService

**Role.** Authoritative liveness orchestrator.

Implemented in `Watchdog.Module/Services/WatchdogService.cs`. Holds the registered catalogue of monitored services, drives probes against the configured `HealthCheckConfig`, classifies each probe into HEALTHY / DEGRADED / UNHEALTHY and composes the `WatchdogStatus` envelope that Sentinel, OmniView and RegulatoryGateway consume.

### 4.2 MonitoringService

**Role.** Probe fleet and metrics aggregator.

Implemented in `Watchdog.Module/MonitoringService.cs`. Runs the continuous probe fleet against the registered endpoint catalogue — `https://api.korenet.cloud/health`, `https://fabric.korenet.cloud/health`, `https://koreid.korenet.cloud/health`, `https://korepulse.korenet.cloud/health` and every additional registered surface — aggregates per-service metrics and publishes the `MetricsSnapshot` consumed by the dashboard.

### 4.3 RegistrationRegistry

**Role.** Service-catalogue custody.

Admits `ServiceRegistration` envelopes, validates the `HealthCheckConfig` for interval floor, timeout ceiling, failure / success threshold coherence and recovery-action authorisation; persists the registration through Fabric.Data so the catalogue survives restart and rolling deployment.

### 4.4 HealthCheckConductor

**Role.** Per-service probe scheduler.

Schedules the probe cadence per service against the `IntervalSeconds` configured in the `HealthCheckConfig`; enforces `TimeoutSeconds` via `HttpClient` cancellation tokens; tracks `ConsecutiveFailures` for failure-threshold crossing; respects the `SuccessThreshold` before a service is re-classified HEALTHY.

### 4.5 ClassificationEngine

**Role.** Graduated posture classifier.

Reduces the stream of `ServiceHealth` records to a posture (HEALTHY, DEGRADED, UNHEALTHY) using the service's classification policy — consecutive-failure floor, response-time envelope, error-rate ceiling, dependency-posture propagation — and emits a KorePulse signal on every transition.

### 4.6 AlertEngine

**Role.** WatchdogAlert composer and router.

Opens a `WatchdogAlert` on crossing into DEGRADED or UNHEALTHY, carrying severity, title, description, creation timestamp and initial acknowledgement state; routes to KorePulse for fan-out and to the QU.E.S.T. operator console for paging.

### 4.7 IncidentLifecycleEngine

**Role.** WatchdogIncident state machine.

Composes and closes `WatchdogIncident` envelopes — IncidentId, ServiceId, Type, StartedAt, ResolvedAt, Duration, Resolution, chronologically-ordered IncidentEvent list. Anchored on KoreChain on creation and on close so the incident record is immutable from end to end.

### 4.8 RecoveryActionEngine

**Role.** Controlled-recovery dispatcher.

Enumerates `RecoveryAction` entries for a service — restart, failover, scale-out, circuit-break, traffic-shed, cache-warm — gated on the registration's `EnableAutoRecovery` flag and the operator-or-quorum approval required by sovereign policy; dispatches only the approved action against the target.

### 4.9 WatchdogUetrSearchService

**Role.** UETR-indexed incident lookup.

Implemented in `Watchdog.Module/Services/WatchdogUetrSearchService.cs`. Exposes the authoritative UETR-indexed surface so OmniView and RegulatoryGateway can trace a specific incident back to the UETR it disrupted, even across aged incidents retained under the statutory retention class.

### 4.10 EvidenceRetainer

**Role.** Incident-envelope retention.

Retains the per-incident evidence matrix — probe tape, metrics snapshot, recovery-action receipts, acknowledgement records — under the sovereign retention class, indexed by IncidentId and UETR, anchored on KoreChain at incident close.

### 4.11 MetricsPublisher

**Role.** Prometheus / KorePulse fan-out.

Publishes `WatchdogMetrics` — TotalHealthChecks, SuccessfulChecks, FailedChecks, AverageResponseTimeMs, TotalIncidents, TotalDowntime, per-service availability / failure counts — to Prometheus via scrape endpoint and to KorePulse as rolled-up posture signals.

### 4.12 SentinelIntegrator

**Role.** Corridor-posture bridge to Sentinel.

On incident escalation, binds the incident envelope to the affected corridor(s) in Sentinel so corridor posture — OPEN, DEGRADED, FROZEN, QUARANTINED — can be re-evaluated against the live liveness signal without Watchdog having to speak corridor-state directly.

### 4.99 Operational Flow

The canonical operational flow of Watchdog is:

**Register → Probe → Classify → Escalate → Recover → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

Watchdog exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Register a monitored service (gRPC)

```proto
rpc RegisterService(ServiceRegistration) returns (RegistrationReceipt);
rpc CheckAllServicesHealth(google.protobuf.Empty) returns (stream ServiceHealth);

message ServiceRegistration {
  string service_id = 1;               // korenet-api | fabric-data | koreid | korepulse
  string name = 2;
  string endpoint = 3;
  HealthCheckConfig config = 4;
  map<string, string> metadata = 5;
}

message HealthCheckConfig {
  int32 interval_seconds = 1;          // probe cadence
  int32 timeout_seconds = 2;
  int32 failure_threshold = 3;
  int32 success_threshold = 4;
  repeated string health_endpoints = 5;
  bool enable_auto_recovery = 6;
  repeated string recovery_actions = 7;
}

message ServiceHealth {
  string service_id = 1;
  string status = 2;                   // HEALTHY | DEGRADED | UNHEALTHY
  google.protobuf.Timestamp checked_at = 3;
  int32 response_time_ms = 4;
  string error_message = 5;
  map<string, string> details = 6;
}
```

### 5.2 Acknowledge an active alert (JSON)

```json
POST /v1/watchdog/alert/WD-ALRT-2026-04-21-00041/acknowledge
Authorization: Bearer <koreid-operator-token>
X-LICK-Signature: 1d8f29c6b4a730e75f03c2a168e47b1d4a9062c3eb85f41a9d6b2e0f7c3d8a1b

{
  "acknowledged_by": "kid:ops.watchdog.on_call_a",
  "note": "Investigating fabric-data p99 latency breach; deploying cache-warm recovery action.",
  "uetr": "9f2e3a7c4b1d0e8a65c4b9f2a0e1d3c5b4e7"
}
```

### 5.3 Query incident history for a service (CLI)

```bash
watchdog incident-history \
    --service korenet-api \
    --from 2026-04-14T00:00:00Z \
    --to 2026-04-21T00:00:00Z \
    --include-events \
    --include-recovery-actions \
    --report /var/evidence/watchdog/korenet-api-history.json
```

## 6. Security & Compliance

Security in Watchdog is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated probe result masking an unhealthy service | Probes are mutual-TLS pinned to the registered endpoint certificate fingerprint and the response payload is HMAC-SHA256-sealed by the target under a shared LICK key; a missing or mismatched seal classifies the service UNHEALTHY immediately. |
| Tampering | Altered incident record post-close | Every `WatchdogIncident` is hash-chained on creation and anchored on KoreChain at open and at close; any alteration breaks the hash chain and fails attestation on read. |
| Repudiation | Operator denies acknowledging an alert | `AcknowledgeAlertAsync` and `ResolveAlertAsync` require a KoreID signature on the operator identity; the acknowledgement envelope is LICK-sealed and KoreChain-anchored so repudiation is refused by the record. |
| Information Disclosure | Leak of per-service metrics or incident narrative to an un-entitled consumer | WatchdogMetrics and WatchdogIncident reads are gated by KoreID entitlement to the service scope; unscoped reads are refused at the edge. |
| Denial of Service | Probe-storm saturating the Watchdog fleet | Probe fleet is bulkheaded per service and KEDA-scaled against probe-depth; overflow is persisted and replayed post-surge without dropping classification cadence. |
| Elevation of Privilege | Unauthorised recovery-action execution | `ExecuteRecoveryActionAsync` requires a quorum-signed approval envelope for CRITICAL-priority services; auto-recovery is refused for services whose registration does not explicitly enable it. |

### 6.2 Cryptographic Primitives

- Mutual-TLS 1.3 on every probe endpoint with per-service certificate pinning
- HMAC-SHA256 LICK seals on probe-response payloads and recovery-action envelopes
- SHA-256 hash-chain across every `WatchdogIncident` event
- BLS threshold signatures on quorum-approved recovery dispatches

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CPMI-IOSCO PFMI Principle 17 | Operational risk and resilience |
| ISO 27001 Annex A.12 / A.17 | Operations security and continuity |
| ISO 22301 | Business continuity management |
| SOC 2 Type II | Availability and monitoring controls |
| NIST SP 800-61 | Computer security incident handling |

### 6.4 Fail-Closed Posture

Watchdog is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

Watchdog is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Probe cadence adherence | ≥ 99.99% | configured interval honoured per service |
| Mean time to detect p95 | ≤ 30 s | failure onset → UNHEALTHY |
| Alert delivery p99 | ≤ 2 s | classification → KorePulse + operator page |
| Recovery-action success | ≥ 99.5% | first-attempt success on approved action |
| False-positive alert rate | ≤ 0.1% | alerts not mapped to a real incident |

### 7.2 Runbook Triggers

- **Probe saturation.** Probe fleet queue-depth crosses the warning threshold; KEDA scales the fleet; if saturation persists, the affected service cohort is bulkhead-isolated and probe-cadence is preserved on the critical subset until capacity is restored.
- **False-positive surge.** False-positive rate crosses 0.1% on a service; `ClassificationEngine` tuning ticket opens; probe envelope and classification policy are reviewed; registration is re-issued under governance sign-off before the service re-enters auto-recovery.
- **Recovery-action failure.** `ExecuteRecoveryActionAsync` returns a non-success receipt; incident escalates through Sentinel; secondary action from the ranked list is attempted under quorum approval; incident is held OPEN until a successful remediation is recorded.
- **Incident-anchor backlog.** KoreChain anchor fan-out falls behind the sovereign anchor window; anchor-dispatch fleet is scaled; backlog drains; incident records are re-verified against the anchor on completion.

### 7.3 Observability Surface

- KorePulse signals: `watchdog.service.registered`, `watchdog.probe.failed`, `watchdog.service.degraded`, `watchdog.service.unhealthy`, `watchdog.alert.opened`, `watchdog.incident.opened`, `watchdog.incident.closed`, `watchdog.recovery.executed`.
- Metrics: `probe_latency_ms`, `probe_failure_rate`, `classification_transition_count`, `alert_delivery_latency_ms`, `recovery_success_rate`, `service_availability_pct`.
- Traces: register → probe → classify → alert → incident → recover → attest → anchor.
- Dashboards: Service Health Grid, Probe Latency Heatmap, Incident Lifecycle, Recovery Success, Corridor-Posture Impact.
- Per-service id + incident id + UETR in structured logs across every transition.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-incident event tape | Hash-chained IncidentEvent record |
| Per-incident alert envelope | LICK-sealed WatchdogAlert capture |
| Per-incident recovery-action receipt | Quorum-signed action envelope |
| Per-incident KoreChain anchor | Anchored open + close attestation |

## 8. Deployment Footprint

The production footprint of Watchdog is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — watchdog namespace |
| Namespace | watchdog-prod |
| Runtime | .NET 10 (`Watchdog.Module.csproj`) + gRPC + EF Core migrations |
| Container image | kmsacr.azurecr.io/watchdog:v1.0.0-g422718fe17b0 |
| Replica topology | 4 probe / 2 classifier / 2 alert / 2 incident / 2 recovery / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; dedicated egress NSG to every monitored endpoint; active-active across two sovereign regions |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

Watchdog holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| fabricdata | Registration + incident persistence |
| KoreID | Operator identity on acknowledge / resolve |
| LICK | Signing on incident close |
| KoreVault | Recovery-action credential custody |
| KoreOrchestrator | Workflow-side recovery choreography |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KorePulse | Classification + alert fan-out |
| Sentinel | Confirmed-incident escalation + corridor posture |
| OmniView | Operator dashboards |
| KoreChain | Incident-envelope anchor |
| RegulatoryGateway | Material-incident disclosure |
| KoreAudit | Incident evidence retention |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of Watchdog. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Sovereign Liveness | A standing sovereign commitment of Watchdog — every critical module health-attested continuously. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence-Backed Health | A standing sovereign commitment of Watchdog — no liveness claim without a signed health envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Graduated Posture | A standing sovereign commitment of Watchdog — healthy / degraded / unhealthy surfaced per module. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Incident Lifecycle | A standing sovereign commitment of Watchdog — start → escalate → remediate → close, anchored end-to-end. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Controlled Recovery | A standing sovereign commitment of Watchdog — recovery actions quorum-approved before execution. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KorePulse Fan-Out | A standing sovereign commitment of Watchdog — every transition emitted as a korepulse signal. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KoreChain-Anchored | A standing sovereign commitment of Watchdog — every incident and recovery envelope anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Register | A declared step in the canonical operational flow of Watchdog. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Probe | A declared step in the canonical operational flow of Watchdog. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Classify | A declared step in the canonical operational flow of Watchdog. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Escalate | A declared step in the canonical operational flow of Watchdog. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Recover | A declared step in the canonical operational flow of Watchdog. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of Watchdog. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within Watchdog. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to omniview | A versioned, signed, policy-bound interface with omniview. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by Watchdog falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in Watchdog is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

Watchdog is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

Watchdog operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by Watchdog produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'watchdog' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by Watchdog in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated probe result masking an unhealthy service

**Adversary intent.** An actor attempts the following against Watchdog: fabricated probe result masking an unhealthy service. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Probes are mutual-TLS pinned to the registered endpoint certificate fingerprint and the response payload is HMAC-SHA256-sealed by the target under a shared LICK key; a missing or mismatched seal classifies the service UNHEALTHY immediately.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.watchdog.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered incident record post-close

**Adversary intent.** An actor attempts the following against Watchdog: altered incident record post-close. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every `WatchdogIncident` is hash-chained on creation and anchored on KoreChain at open and at close; any alteration breaks the hash chain and fails attestation on read.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.watchdog.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Operator denies acknowledging an alert

**Adversary intent.** An actor attempts the following against Watchdog: operator denies acknowledging an alert. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** `AcknowledgeAlertAsync` and `ResolveAlertAsync` require a KoreID signature on the operator identity; the acknowledgement envelope is LICK-sealed and KoreChain-anchored so repudiation is refused by the record.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.watchdog.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing Watchdog from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in Watchdog. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to Watchdog over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Register.**

Watchdog performs the `register` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Probe.**

Watchdog performs the `probe` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Classify.**

Watchdog performs the `classify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Escalate.**

Watchdog performs the `escalate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Recover.**

Watchdog performs the `recover` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**6. Attest.**

Watchdog performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for Watchdog are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-WDG-01 | Silent probe failure masking an unhealthy service | Catastrophic | Mutual-TLS pinning + LICK-sealed probe responses + ClassificationEngine consecutive-failure floor; residual Low. |
| RR-WDG-02 | Unauthorised recovery-action execution | High | Quorum-signed approval for CRITICAL services + `EnableAutoRecovery` gating + per-service recovery-action allow-list; residual Low. |
| RR-WDG-03 | Incident-anchor backlog | High | Anchor-dispatch fleet scaling + Sentinel escalation on backlog crossing; residual Low. |
| RR-WDG-04 | False-positive alert flood | Medium | ClassificationEngine policy review + per-service tuning under governance sign-off + alert-rate ceiling gating; residual Medium. |
| RR-WDG-05 | Registration-catalogue drift across regions | Medium | Fabric.Data replication floor + cross-region registration reconciliation job + drift-signal KorePulse; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Probe cadence adherence | ≥ 99.99% | configured interval honoured per service |
| Mean time to detect (MTTD) p95 | ≤ 30 s | failure onset → UNHEALTHY classification |
| Alert delivery p99 | ≤ 2 s | classification → KorePulse + operator page |
| Recovery-action success-rate | ≥ 99.5% | first-attempt success on approved action |
| False-positive alert rate | ≤ 0.1% | alerts that do not map to a real incident |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CPMI-IOSCO PFMI Principle 17 — Operational risk and resilience
- ISO 27001 Annex A.12 — Operations security
- ISO 27001 Annex A.17 — Information security aspects of business continuity
- ISO 22301 — Societal security, business continuity management systems
- SOC 2 Type II — Availability and monitoring controls
- NIST SP 800-61 — Computer security incident handling guide
- NIST FIPS 180-4 — SHA-256
- IETF RFC 9380 — BLS signatures
- KoreNet internal: `Watchdog.Module/Services/WatchdogService.cs`
- KoreNet internal: `Watchdog.Module/MonitoringService.cs`
- KoreNet internal: `Watchdog.Module/Services/WatchdogUetrSearchService.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-050.*
