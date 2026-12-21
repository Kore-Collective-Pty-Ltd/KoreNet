# Kore Academy — Compliance, Enforcement & Sovereignty — Associate (KN-A-CES) — Student Handbook

## 1. Abstract

This handbook is the sovereign institutional textbook for the Kore Academy
Compliance, Enforcement & Sovereignty Associate credential. It explains how the
Kore Nation enforces fail-closed risk controls across `Sentinel.Module`,
`KoreNet.Sentinel.Contracts`, `Hummingbird`, `GBCC`, and the compliance lane of
`KorePulse`. The handbook trains candidates to interpret real enforcement
artefacts, not generic compliance summaries, and to understand why sovereign
screening, behavioural review, and freeze governance must remain attributable
and reviewable.

The Associate tier focuses on correct reading and bounded execution. Candidates
learn how `TransactionState` and `SentinelState` interact, what a
`HummingbirdSniff` contributes to case formation, why `GBCCFilter` must act
before corridor movement, how `TravelRulePayload` supports lawful dispatch, and
why `FreezeOrder`, `LiftAuthorisation`, `STRArtefact`, and `EnforcementLedger`
form an unbroken chain of evidence. The handbook ties each concept to named
subsystems and expected evidence handling so later labs and examinations remain
grounded in production-shaped reality.

This handbook is read alongside the syllabus, lab runbook, mock examination,
case scenarios, and instructor guide. Together the six artefacts form the full
credential pack.

## 2. Sovereign Pillars

1. Fail-closed enforcement outranks throughput pressure.
2. State, signal, and authority must never be conflated.
3. Behavioural intelligence is a disciplined evidentiary input, not a free-form suspicion engine.
4. Jurisdiction and sanctions controls are corridor architecture, not optional overlays.
5. A freeze without preserved evidence is a governance defect.
6. A lift without attributable authority is unlawful.
7. Compliance attestation must rest on source artefacts.
8. Honour applies to case handling, not only to value handling.

## 3. Historical & Doctrinal Context

### 3.1 Why the Kore Nation authored the track

The Kore Nation operates in corridors where value movement, identity,
jurisdiction, and enforcement risk intersect continuously. Generic AML training
does not tell an operator how a sovereign system behaves when a corridor must be
paused, a freeze must be recorded, an external authority must be reflected in
state, or a behavioural anomaly must be evaluated without destroying lawful
process. The Compliance, Enforcement & Sovereignty track exists because the
Nation needs operators who can speak the language of real enforcement systems
with audit-grade precision.

### 3.2 Sovereign posture

The sovereign posture is fail-closed. A questionable corridor event is not
allowed to outrun the evidence needed to justify or reject it. `Sentinel.Module`
does not provide a mere rules engine; it provides constitutional machinery for
stateful enforcement. `Hummingbird` does not replace human judgment; it shapes
behavioural evidence. `GBCC` is not a convenience filter; it is a boundary
surface for sovereign and bank-specific obligations.

### 3.3 Failure modes guarded against

The track is structured around the enforcement failures the Kore Nation must
avoid:

1. Operators treating `TransactionState` as a cosmetic status rather than a
   constitutional record.
2. Behavioural anomalies acted on without disciplined evidence packaging.
3. Jurisdiction mismatches discovered after movement has already begun.
4. Travel-rule payloads assembled incompletely but treated as operationally sufficient.
5. Freeze and lift decisions recorded without attributable legal basis.
6. Suspicious-transaction reporting reduced to narrative prose without source artefacts.

### 3.4 Associate posture

At Associate level the candidate is not authorised to redefine enforcement
policy. The candidate is required to read, prepare, and package evidence
correctly, and to know when escalation to Practitioner or higher authority is
mandatory. That boundedness protects the corridor.

## 4. Module Deep-Dive

### 4.1 Sentinel.Module

#### 4.1.1 Purpose & charter

`Sentinel.Module` is the sovereign enforcement plane that decides when a
transaction or corridor event is allowed to continue, pause, escalate, or stop.
Its charter is to preserve lawful control over risky movement by binding action
to attributable evidence and state transition.

#### 4.1.2 Subsystems and named components

1. `RiskGate` evaluates inbound risk posture.
2. `StateTransitionGuard` controls lawful `TransactionState` progression.
3. `FreezeDirectiveService` issues or records `FreezeOrder` events.
4. `EscalationRouter` advances the `TierEscalationLadder`.
5. `TravelRuleValidator` checks originator and beneficiary completeness.
6. `CaseAssembler` packages escalated cases for human review.
7. `DirectivePublisher` records outcomes in `EnforcementLedger`.

#### 4.1.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `case_id` | Sentinel case handle | 7 years |
| `transaction_state` | `TransactionState` value 0..12 | 7 years |
| `sentinel_state` | Escalation state | 7 years |
| `freeze_reason` | Legal or risk basis for freeze | 7 years |
| `travel_rule_status` | Payload completeness summary | 7 years |
| `directive_timestamp` | Time of stateful directive | 7 years |

#### 4.1.4 Public interfaces

- `POST /v1/sentinel/evaluate`
- `GET /v1/sentinel/cases/{caseId}`
- `POST /v1/sentinel/cases/{caseId}/freeze`
- `POST /v1/sentinel/cases/{caseId}/lift-review`
- `GET /v1/sentinel/ledger/{directiveId}`

#### 4.1.5 State machines

Associates must understand the dual-enum model. `TransactionState` tracks the
transaction lifecycle, including `FROZEN = 12` as the hard stop. `SentinelState`
tracks tiered enforcement progression from case opening through human-required
conditions. The two enums explain different constitutional facts and both may be
needed to interpret one event.

#### 4.1.6 Security posture

Threats include silent bypass of enforcement checks, forged or incomplete freeze
reasons, invalid travel-rule acceptance, and unauthorised lift attempts. The
defensive posture is fail-closed, signed, and attributable.

#### 4.1.7 Operational posture

Operators monitor freeze counts, escalation latency, case age, false-positive
pressure, and pending lift reviews. Stale cases and unexplained freezes are both
governance concerns.

### 4.2 KoreNet.Sentinel.Contracts

#### 4.2.1 Purpose & charter

`KoreNet.Sentinel.Contracts` defines the shared contract surface for enforcement
events, states, directives, and escalations. Its charter is to stabilise the
language and schema by which Sentinel speaks to the rest of the sovereign stack.

#### 4.2.2 Subsystems and named components

1. `TransactionState` enum
2. `SentinelState` enum
3. `DirectiveEnvelope`
4. `CaseMetadata`
5. `LiftReviewEnvelope`
6. `FreezeReference`
7. `RegulatorPackageReference`

#### 4.2.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `directive_id` | Contract-level directive handle | 7 years |
| `enum_value` | Canonical numeric state value | Permanent reference |
| `case_metadata` | Case description and bindings | 7 years |
| `regulator_ref` | Linked reporting package | 7 years |

#### 4.2.4 Public interfaces

- Contract payloads are exchanged through Sentinel and compliance-lane APIs.
- Associates are expected to read the envelopes rather than mutate them.

#### 4.2.5 State machines

The contract surface does not decide risk; it preserves the canonical state
language so later forensic review can remain exact.

#### 4.2.6 Security posture

Incorrect enum handling, schema drift, and stale contract definitions all damage
auditability. Canonical contract use is therefore itself a security control.

#### 4.2.7 Operational posture

Contract consumers are monitored for schema mismatches, invalid enum values, and
version skew.

### 4.3 Hummingbird

#### 4.3.1 Purpose & charter

`Hummingbird` is the behavioural intelligence plane. Its charter is to detect
anomalous patterns against known baselines and contribute disciplined evidence to
enforcement review.

#### 4.3.2 Subsystems and named components

1. `BaselineModel`
2. `SniffEngine`
3. `AnomalyScoreCard`
4. `BehaviouralBaseline`
5. `CorrelationWindow`
6. `EvidenceExporter`
7. `ReenrolmentTrigger`

#### 4.3.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `sniff_id` | Behavioural event identifier | 2 years |
| `baseline_id` | Bound behavioural baseline | 2 years |
| `score` | Normalised anomaly score | 2 years |
| `factor_vector` | Contributing behavioural dimensions | 2 years |
| `persona_ref` | Persona under review | 2 years |

#### 4.3.4 Public interfaces

- `POST /v1/hummingbird/sniff`
- `GET /v1/hummingbird/sniffs/{sniffId}`
- `GET /v1/hummingbird/baselines/{baselineId}`

#### 4.3.5 State machines

`Hummingbird` does not freeze or lift directly. It contributes signals and
evidence to a broader stateful enforcement process.

#### 4.3.6 Security posture

Threats include poisoned baselines, over-trusting a single score, and failing to
retain the factors that explain the sniff.

#### 4.3.7 Operational posture

Operators monitor baseline age, model drift, sniff volume, and recurrent false
positives requiring recalibration.

### 4.4 GBCC

#### 4.4.1 Purpose & charter

`GBCC` is the sovereign jurisdiction and banking-boundary control surface. Its
charter is to block corridor actions that violate jurisdictional, institutional,
or bank-specific boundary rules.

#### 4.4.2 Subsystems and named components

1. `GBCCFilter`
2. `BankPostureMatrix`
3. `JurisdictionResolver`
4. `BoundaryRuleSet`
5. `WithdrawalPrepTrigger`
6. `AuthorityWindow`
7. `CorridorRestrictionLedger`

#### 4.4.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `boundary_rule_id` | Active rule handle | 7 years |
| `jurisdiction_code` | Jurisdiction under review | 7 years |
| `bank_posture` | Per-bank posture summary | 7 years |
| `restriction_reason` | Basis of boundary action | 7 years |

#### 4.4.4 Public interfaces

- `POST /v1/gbcc/filter`
- `GET /v1/gbcc/posture/{bankCode}`
- `GET /v1/gbcc/jurisdiction/{code}`

#### 4.4.5 State machines

GBCC contributes boundary decisions that often interact with Sentinel but remain
distinct from transactional state.

#### 4.4.6 Security posture

Threats include stale jurisdiction rules, wrong bank posture application, and
operators treating advisory boundary data as ignorable.

#### 4.4.7 Operational posture

Operators monitor posture-table age, rule update cadence, and unresolved
boundary-trigger cases.

### 4.5 KorePulse (compliance lane)

#### 4.5.1 Purpose & charter

The compliance lane of `KorePulse` aggregates enforcement telemetry, case
workload, attestation cadence, and regulator-report readiness. Its charter is to
make the enforcement posture inspectable without mutating it.

#### 4.5.2 Subsystems and named components

1. `ComplianceDashboard`
2. `CaseAgingView`
3. `AttestationTicker`
4. `STRBacklogMeter`
5. `RubricHeatmap`
6. `DirectiveTrendView`
7. `EscalationLatencyPanel`

#### 4.5.3 Data model with retention rules

| Field | Meaning | Retention |
|---|---|---|
| `metric_id` | Compliance metric handle | 2 years |
| `latency_bucket` | Escalation age bucket | 2 years |
| `attestation_due` | Pending attestation indicator | 2 years |
| `backlog_count` | Outstanding reporting or case count | 2 years |

#### 4.5.4 Public interfaces

- `GET /v1/korepulse/compliance/metrics`
- `GET /v1/korepulse/compliance/cases`
- `GET /v1/korepulse/compliance/attestations`

#### 4.5.5 State machines

KorePulse reports on enforcement posture; it does not itself authorise freezes,
lifts, or regulator packages.

#### 4.5.6 Security posture

Telemetry leakage, stale dashboards, and misleading summaries all undermine
confidence if not clearly bounded.

#### 4.5.7 Operational posture

Operators use KorePulse to monitor backlog, latency, and attestation pressure,
not to replace the source artefacts.

## 5. Cross-Module Flows

### 5.1 Flow 1 — Behavioural anomaly to case review

| Step | Module | Event | Evidence |
|---|---|---|---|
| 1 | Hummingbird | Sniff raised | `sniff_id`, score, baseline |
| 2 | Sentinel | Case opened | `case_id`, `SentinelState` |
| 3 | Sanctions / PEP surfaces | Supporting checks run | Screening outputs |
| 4 | KorePulse | Queue visible | Case-age metrics |
| 5 | Reviewer | Decision note sealed | Case note and directive |

### 5.2 Flow 2 — Freeze under jurisdiction conflict

| Step | Module | Event | Evidence |
|---|---|---|---|
| 1 | GBCC | Boundary conflict detected | Rule reference |
| 2 | Sentinel | `TransactionState` advanced to `FROZEN (12)` | Freeze directive |
| 3 | Contracts | Directive envelope published | Canonical contract payload |
| 4 | EnforcementLedger | Chronology appended | Ledger entry |
| 5 | Reviewer | Lift or onward regulator pack prepared | `LiftAuthorisation` or STR note |

### 5.3 Flow 3 — Suspicious-transaction reporting

| Step | Module | Event | Evidence |
|---|---|---|---|
| 1 | Sentinel / screening surfaces | Suspicion threshold met | Case file |
| 2 | Reporting lane | `STRArtefact` prepared | Regulator package |
| 3 | EnforcementLedger | Submission logged | Ledger chronology |
| 4 | ComplianceAttestation | Periodic posture updated | Attestation note |

## 6. Regulatory & Standards Anchors

1. FATF Recommendations 10, 16, and 20 matter because customer due diligence,
   wire-transfer payload completeness, and suspicious-transaction reporting are
   all directly expressed in this track's evidence surfaces.
2. EU 5AMLD and 6AMLD matter because enhanced due diligence, record retention,
   and escalatory seriousness shape how cases are documented and reviewed.
3. OFAC and UK OFSI sanctions regimes matter because sanctions screening must
   remain attributable, current, and reviewable.
4. ISO 20022 camt.026 and camt.029 matter because negative responses and rejects
   still need structured sovereign framing.
5. ISO 37301 matters because it treats compliance management as a structured,
   auditable system rather than ad hoc caution.

## 7. Concept Catalogue

- `TransactionState`: sentinel transaction lifecycle enum including `FROZEN = 12`.
- `SentinelState`: tier-based case escalation state.
- `TierEscalationLadder`: bounded progression from machine signal to human-required action.
- `HummingbirdSniff`: behavioural anomaly event with score and supporting factors.
- `GBCCFilter`: jurisdiction and bank boundary filter.
- `SanctionsScreener`: sanctions-match surface with fuzzy and explicit matching.
- `PEPScoring`: enhanced-review surface for politically exposed persons.
- `TravelRulePayload`: originator and beneficiary evidence package.
- `FreezeOrder`: directive record pausing movement.
- `LiftAuthorisation`: countersigned record permitting thaw.
- `STRArtefact`: suspicious-transaction report evidence package.
- `RiskRubric`: normalised scoring model across enforcement surfaces.
- `EnforcementLedger`: durable chronology of directives.
- `BehaviouralBaseline`: comparative behavioural reference set.
- `ComplianceAttestation`: periodic assurance statement bound to source artefacts.

## 8. Worked Exemplars

### 8.1 Exemplar 1 — Behavioural anomaly with clean documentary payload

Scenario: Hummingbird raises a high-score anomaly on a known persona, but
travel-rule and sanctions data are complete. The operator opens a case,
packages the behavioural evidence, records the absence of sanctions hits, and
escalates for human review without freezing prematurely.

### 8.2 Exemplar 2 — Boundary-driven freeze

Scenario: a named bank corridor violates a GBCC boundary rule. Sentinel records
`FROZEN (12)`, the rule reference is attached, and a freeze dossier is preserved
for later lift review.

### 8.3 Exemplar 3 — Incomplete travel-rule payload

Scenario: originator information is incomplete. The correct outcome is pause and
evidence request rather than silent progression.

### 8.4 Exemplar 4 — PEP match with no immediate sanctions hit

Scenario: enhanced due diligence is required. The operator packages `PEPScoring`
evidence and escalates review without overstating the result.

### 8.5 Exemplar 5 — STR preparation from accumulated evidence

Scenario: a case moves from anomaly and screening to formal suspicious-
transaction reporting. The operator assembles the `STRArtefact`, cross-references
the ledger chronology, and records regulator packaging discipline.

## 9. Common Pitfalls & Corrective Doctrine

1. Treating `SentinelState` as if it were the same as `TransactionState`.
2. Freezing without preserving the reason and authority chain.
3. Treating Hummingbird scores as verdicts instead of evidence.
4. Accepting incomplete travel-rule payloads because the corridor is busy.
5. Using PEP status as automatic denial rather than enhanced review trigger.
6. Treating GBCC boundaries as advisory.
7. Preparing an STR from narrative memory instead of source artefacts.
8. Using dashboard summaries as substitutes for underlying case material.
9. Forgetting that a lift requires its own attributable authorisation.
10. Failing to preserve chronology inside `EnforcementLedger`.

## 10. Exam Preparation Map

The written paper tests named subsystem literacy, state interpretation, and
evidence packaging. The lab runbook exercises case preparation, screening
review, and freeze/lift evidence handling. The viva expects the candidate to
defend why a given enforcement response is or is not constitutionally sufficient.

## 11. Reading List

1. `docs/whitepapers/koreacademy.md`
2. `docs/whitepapers/build/courses/curriculum.py`
3. FATF Recommendations 10, 16, and 20
4. EU 5AMLD and 6AMLD
5. OFAC sanctions guidance
6. UK OFSI sanctions guidance
7. ISO 20022 camt.026 / camt.029
8. ISO 37301
9. Kore Nation Bond of Honour doctrine
10. Sentinel and Hummingbird enforcement doctrine

## 12. Closing Statement

The Associate handbook teaches the candidate to read sovereign enforcement
evidence correctly and to recognise the distinction between signals, states, and
authorities. It is the foundational manual for anyone entering supervised work
in the Kore Nation's compliance and enforcement lane.

The candidate who masters this handbook can package travel-rule, sanctions,
behavioural, freeze, and reporting artefacts coherently without stepping beyond
their lawful authority.