# Kore Academy — Observability & Operations — Associate (KN-A-OPS) — Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the Kore Academy
Observability & Operations Associate credential. It explains how the Kore Nation
operates its observability, incident, and readiness plane across `OmniView`,
`KorePulse`, `Quest`, `KORS.GoLive.Module`, and the operations lane of
`Hummingbird`. The handbook trains candidates to interpret real operations
artefacts rather than generic monitoring summaries and to understand why
visibility, drift, and runbook discipline are constitutional concerns.

The Associate tier focuses on correct reading and bounded execution. Candidates
learn how UV is broadcast, how drift is measured across independent layers, what
KORS.GoLive's 19 sections mean for lawful activation, why runbooks must be
signed and witnessed, how alerts and traces support forensics, and why incident
and postmortem records must remain attributable. The handbook ties every concept
to named subsystems so later labs and examinations remain grounded in
production-shaped reality.

This handbook is read alongside the syllabus, lab runbook, mock examination,
case scenarios, and instructor guide. Together the six artefacts form the full
credential pack.

## 2. Sovereign Pillars

1. Visibility is only useful if it is attributable and current.
2. Drift must be explained against independent evidence, not blamed on tooling vagueness.
3. Readiness is constitutional; KORS.GoLive is not negotiable theatre.
4. Runbooks bind operators to action and review.
5. Alerts and traces must preserve later forensic truth.
6. Incident closure requires documentary sufficiency, not exhaustion.
7. Revert authority demands quorum because fail-closed posture protects the Nation.
8. Postmortems are evidence of learning only when they contain signed corrective action.

## 3. Historical & Doctrinal Context

### 3.1 Why the Kore Nation authored the track

The Kore Nation operates across corridors where value, identity, enforcement,
and infrastructure meet. In such an environment, operations cannot rely on
intuition or consumer-grade observability habits. The Nation requires named,
traceable, and reviewable operational evidence so that incidents, readiness
claims, and recovery actions remain lawful and comprehensible under scrutiny.
The Observability & Operations track exists to teach that discipline.

### 3.2 Sovereign posture

The sovereign posture is evidence-first and fail-closed. `OmniView` does not
exist to decorate operator consoles; it exists to broadcast common truth.
`KorePulse` does not replace source evidence; it concentrates operational
posture. `KORS.GoLive` does not provide a friendly checklist; it defines the
constitutional threshold for activation. `Quest` preserves durable mission
memory, and `Hummingbird` in the operations lane contributes behavioural context
when operator conduct or procedure adherence matters.

### 3.3 Failure modes guarded against

The track is structured around operations failures the Kore Nation must avoid:

1. Dashboards whose state cannot be traced back to named sources.
2. Drift ignored because one system asserts its own correctness.
3. Go-live claims made with incomplete section evidence.
4. Runbooks executed without signed operator identity or witness context.
5. Alert and telemetry streams too weak to support incident closure.
6. Postmortems that hide chronology, ownership, or corrective action.

### 3.4 Associate posture

At Associate level the candidate is not authorised to approve go-live or order
reverts. The candidate is expected to read and package evidence correctly, and
to know when escalation to Practitioner or higher authority is mandatory. That
boundedness protects operations.

## 4. Module Deep-Dive

### 4.1 OmniView

#### 4.1.1 Purpose & charter

`OmniView` is the sovereign observability plane that broadcasts canonical state
to operators and reviewers. Its charter is to make operational truth visible in
a way that remains attributable, current, and explainable.

#### 4.1.2 Subsystems and named components

1. `UniversalVisibilityBroadcaster`
2. `StateProjector`
3. `SignalRHub`
4. `DriftPanel`
5. `IncidentBoard`
6. `OperatorConsoleView`
7. `ReconciliationLens`

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `uv_event_id` | UV broadcast identifier | 2 years |
| `source_system` | Source subsystem name | 2 years |
| `broadcast_state` | Canonical displayed state | 2 years |
| `drift_vector_ref` | Linked drift summary | 2 years |
| `console_scope` | Corridor and role scope | 2 years |

#### 4.1.4 Public interfaces

- `GET /v1/omniview/uv/{eventId}`
- `GET /v1/omniview/drift/{corridor}`
- `GET /v1/omniview/incidents/{incidentId}`
- `GET /v1/omniview/consoles/{scope}`

#### 4.1.5 State machines

OmniView presents operational state; it does not authorise changes itself. The
Associate must therefore know that UV reflects, but does not replace, source
subsystem authority.

#### 4.1.6 Security posture

Threats include stale UV, mismapped source identity, ambiguous corridor scope,
and dashboards that blur source truth. Defensive posture requires source naming,
scoped visibility, and audit-ready chronology.

#### 4.1.7 Operational posture

Operators monitor freshness of UV events, gap frequency, and drift reconciliation
consistency. Stale UV is a governance risk.

### 4.2 KorePulse

#### 4.2.1 Purpose & charter

`KorePulse` concentrates operational telemetry, incident aging, SLO posture, and
readiness pressure into one sovereign operations lens. Its charter is to make
operational posture visible without displacing source evidence.

#### 4.2.2 Subsystems and named components

1. `OpsDashboard`
2. `SLOBurnPanel`
3. `IncidentAgeView`
4. `CapacityTracker`
5. `GoLivePressureBoard`
6. `LatencyWindow`
7. `QuestIntegrationPanel`

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `metric_id` | Operations metric identifier | 2 years |
| `error_budget_burn` | SLO burn summary | 2 years |
| `incident_age_bucket` | Incident age category | 2 years |
| `capacity_snapshot` | Capacity budget state | 2 years |
| `quest_ref` | Linked mission handle | 2 years |

#### 4.2.4 Public interfaces

- `GET /v1/korepulse/ops/metrics`
- `GET /v1/korepulse/ops/incidents`
- `GET /v1/korepulse/ops/slo`
- `GET /v1/korepulse/ops/capacity`

#### 4.2.5 State machines

KorePulse reports posture. It must never be mistaken for the underlying incident
authority or go-live approval surface.

#### 4.2.6 Security posture

Risks include stale metrics, misleading roll-ups, and summary views outranking
source artefacts. Defensive posture requires traceability and explicit limits on
summary interpretation.

#### 4.2.7 Operational posture

Operators use KorePulse for trend, burn, and backlog awareness while always
returning to source artefacts for decisive review.

### 4.3 Quest

#### 4.3.1 Purpose & charter

`Quest` is the durable mission-tracking plane for long-running operational work.
Its charter is to preserve assignment, progress, evidence, and closure across
missions that extend beyond one shift or one operator.

#### 4.3.2 Subsystems and named components

1. `QuestLedger`
2. `MissionBoard`
3. `CheckpointRecorder`
4. `ClosureVerifier`
5. `WitnessBinder`
6. `EscalationMarker`
7. `EvidenceAttachmentStore`

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `quest_id` | Mission identifier | 7 years |
| `operator_ref` | Assigned operator | 7 years |
| `mission_state` | Mission progress state | 7 years |
| `checkpoint_note` | Recorded checkpoint summary | 7 years |
| `closure_note` | Closure basis | 7 years |

#### 4.3.4 Public interfaces

- `GET /v1/quest/missions/{questId}`
- `POST /v1/quest/missions/{questId}/checkpoint`
- `POST /v1/quest/missions/{questId}/close`

#### 4.3.5 State machines

Quest tracks operational mission state, not financial or enforcement state. The
Associate must preserve that distinction.

#### 4.3.6 Security posture

Threats include unsigned mission updates, missing handover evidence, and closure
without witness context.

#### 4.3.7 Operational posture

Quest is monitored for stalled missions, missing checkpoints, and unsigned
closures.

### 4.4 KORS.GoLive.Module

#### 4.4.1 Purpose & charter

`KORS.GoLive.Module` governs sovereign activation readiness. Its charter is to
make deployment legality section-based, inspectable, and non-bypassable.

#### 4.4.2 Subsystems and named components

1. `GoLiveSectionRegister`
2. `ReadinessGate`
3. `SectionEvidenceBinder`
4. `BlockingDefectIndex`
5. `ActivationReviewBoard`
6. `SectionMatrixPublisher`
7. `RollbackPreparednessCheck`

#### 4.4.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `go_live_packet_id` | Packet identifier | 7 years |
| `section_id` | One of 19 readiness sections | 7 years |
| `section_status` | Pass / fail / blocked posture | 7 years |
| `evidence_ref` | Supporting artefact reference | 7 years |
| `board_note` | Review rationale | 7 years |

#### 4.4.4 Public interfaces

- `GET /v1/kors/golive/packets/{packetId}`
- `GET /v1/kors/golive/sections/{packetId}`
- `POST /v1/kors/golive/review/{packetId}`

#### 4.4.5 State machines

KORS.GoLive does not accept partial optimism. A failed or missing section blocks
activation until evidence is corrected or the packet is formally remediated.

#### 4.4.6 Security posture

Threats include fabricated readiness, missing observability proof, and section
status drift between teams.

#### 4.4.7 Operational posture

Operators monitor section completion, blocked readiness, and packet age.

### 4.5 Hummingbird (operations lane)

#### 4.5.1 Purpose & charter

In the operations lane, `Hummingbird` contributes behavioural evidence on
operator pattern deviation, runbook adherence, and anomalous interaction with
operational controls.

#### 4.5.2 Subsystems and named components

1. `OperatorBaseline`
2. `RunbookDeviationSignal`
3. `OpsAnomalyScore`
4. `ShiftPatternComparer`
5. `ProcedureBreachFlag`
6. `EvidenceExporter`
7. `ReenrolmentTrigger`

#### 4.5.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `ops_sniff_id` | Operations anomaly identifier | 2 years |
| `baseline_ref` | Behavioural baseline reference | 2 years |
| `procedure_ref` | Linked runbook or mission | 2 years |
| `score` | Normalised anomaly score | 2 years |

#### 4.5.4 Public interfaces

- `POST /v1/hummingbird/ops/sniff`
- `GET /v1/hummingbird/ops/sniffs/{sniffId}`

#### 4.5.5 State machines

Operations-lane Hummingbird contributes signals and evidence. It does not itself
revert systems or approve operator action.

#### 4.5.6 Security posture

Risks include stale baselines, hidden procedure deviation, and misreading
behavioural signals as final operational judgment.

#### 4.5.7 Operational posture

Operations leads monitor baseline age, anomaly repetition, and correlation with
mission or runbook breaches.

## 5. Cross-Module Flows

### 5.1 Flow 1 — Drift discovery to incident dossier

| Step | Module | Event | Evidence |
|---|---|---|---|
| 1 | OmniView | Drift visible | UV and drift references |
| 2 | KorePulse | Alert and burn reviewed | Metric and alert context |
| 3 | Quest | Mission opened | `quest_id` and checkpoint |
| 4 | Incident lane | Dossier prepared | `IncidentDossier` |
| 5 | Reviewers | Corrective action assigned | Postmortem or mission note |

### 5.2 Flow 2 — Go-live packet review

| Step | Module | Event | Evidence |
|---|---|---|---|
| 1 | KORS.GoLive | Packet assembled | `go_live_packet_id` |
| 2 | Observability lane | Telemetry and UV evidence checked | Section references |
| 3 | Review board | Status decided | Board note |
| 4 | Quest / Incident | Remediation mission or incident opened | Quest or dossier reference |

### 5.3 Flow 3 — Fail-closed halt and revert consideration

| Step | Module | Event | Evidence |
|---|---|---|---|
| 1 | Ops lane | Halt triggered | Alert and runbook evidence |
| 2 | Quest | Response mission tracked | Mission chronology |
| 3 | Reviewers | Revert considered | `RevertQuorum` pack |
| 4 | Post-incident | `PostmortemEnvelope` sealed | Signed corrective action |

## 6. Regulatory & Standards Anchors

1. ISO/IEC 20000-1 matters because operations discipline must remain structured and reviewable.
2. ISO/IEC 27035 matters because incidents must be handled with repeatable evidence practice.
3. NIST SP 800-61 Rev 2 matters because incident handling requires preparation, detection, containment, eradication, recovery, and lessons-learned discipline.
4. BCBS 239 matters because operational risk reporting depends on reliable, aggregated data.
5. SOC 2 Type II matters because availability and processing-integrity claims require evidentiary backing.

## 7. Concept Catalogue

- `UniversalVisibility`: canonical UV state broadcast.
- `DriftScore`: delta vector across five independent sources.
- `KORSGoLive19`: nineteen-section sovereign activation pipeline.
- `OperatorPersona`: LICK-bound operator identity.
- `RunbookEnvelope`: signed runbook with scope and witnesses.
- `TelemetrySpan`: corridor-tagged trace unit.
- `PrometheusAlertRule`: declarative alert surface.
- `SignalRHub`: real-time UV broadcast hub.
- `IncidentDossier`: incident evidence record.
- `QuestLedger`: durable mission ledger.
- `RevertQuorum`: multi-signatory reverse authority.
- `ChaosExerciseKit`: drill kit with invariant expectations.
- `CapacityBudget`: owned capacity commitment.
- `SLOContract`: formal service-level objective with error budget.
- `PostmortemEnvelope`: signed postmortem with corrective action.

## 8. Worked Exemplars

### 8.1 Exemplar 1 — Drift without panic

Scenario: OmniView shows rising drift across two layers. The operator checks the
drift references, ties them to source telemetry, opens a Quest mission, and
prepares an incident dossier without improvising a root cause.

### 8.2 Exemplar 2 — Blocked go-live packet

Scenario: a KORS.GoLive packet has 18 complete sections and one missing
observability section. The correct outcome is block and remediation, not
activation optimism.

### 8.3 Exemplar 3 — Unsigned runbook execution

Scenario: an operator performed a recovery step but the `RunbookEnvelope` is
missing witness context. The record is operationally and governance-wise weak.

### 8.4 Exemplar 4 — Revert pressure under outage stress

Scenario: a team wants to reverse a fail-closed halt quickly. The operator must
explain why `RevertQuorum` and evidence still control the response.

### 8.5 Exemplar 5 — Postmortem without proof

Scenario: the narrative sounds polished, but telemetry and action timestamps are
incomplete. The postmortem is not yet sovereignly sufficient.

## 9. Common Pitfalls & Corrective Doctrine

1. Treating dashboards as proof rather than entry points to proof.
2. Ignoring drift because one source self-certifies.
3. Calling KORS.GoLive a checklist instead of a constitutional gate.
4. Executing runbooks without signed operator identity.
5. Treating alert rules as self-explanatory without ownership context.
6. Closing incidents because the team is tired rather than the evidence is complete.
7. Attempting revert without sufficient quorum.
8. Running chaos drills without declared invariants.
9. Describing capacity as aspiration rather than owned budget.
10. Writing postmortems without attributable corrective action.

## 10. Exam Preparation Map

The written paper tests named subsystem literacy, drift and readiness
interpretation, and evidence packaging. The lab runbook exercises dashboard
review, runbook handling, go-live inspection, and incident evidence assembly.
The viva expects the candidate to defend why an operations response is or is not
constitutionally sufficient.

## 11. Reading List

1. `docs/whitepapers/koreacademy.md`
2. `docs/whitepapers/build/courses/curriculum.py`
3. `docs/whitepapers/kors-golive.md`
4. ISO/IEC 20000-1
5. ISO/IEC 27035
6. NIST SP 800-61 Rev 2
7. BCBS 239
8. SOC 2 Type II guidance
9. Kore Nation Bond of Honour doctrine
10. OmniView, KorePulse, Quest, and KORS.GoLive doctrine

## 12. Closing Statement

The Associate handbook teaches the candidate to read sovereign operations
evidence correctly and to recognise the distinction between visibility, source
truth, and authority. It is the foundational manual for anyone entering
supervised work in the Kore Nation's operations lane.

The candidate who masters this handbook can package UV, drift, go-live,
runbook, incident, and postmortem artefacts coherently without stepping beyond
their lawful authority.