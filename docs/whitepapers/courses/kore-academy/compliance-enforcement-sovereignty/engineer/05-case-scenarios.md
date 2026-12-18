# Kore Academy — Compliance, Enforcement & Sovereignty — Engineer (KN-E-CES) — Case Scenarios

## 1. Abstract

These cases require Engineer candidates to defend corrective design decisions
for enforcement-system failures.

## 2. Sovereign Pillars

1. Diagnose root cause.
2. Redesign for attributable action.
3. Preserve route and authority boundaries.
4. Justify hardening choices.

## 3. Case Defence Format

Read, design, defend, and answer Board-style challenges.

The panel should require a complete engineering defence: decisive defect,
hardening principle, proving test, residual risk, and rollback path. A
candidate who only describes the failure has not completed the Engineer task.

## 4. Cases

### 4.1 CES-E-01 — Lift Workflow Allows Ambiguous Countersignature Handling

Scenario: a lift packet reaches a releasable state even though the decisive
countersignature or delegated authority chain cannot be reconstructed cleanly.

Model defence: redesign the lift workflow so ambiguous authority cannot advance
to closure, then prove it with transition tests around missing and conflicting
signatures.

### 4.2 CES-E-02 — Reporting Pipeline Mixes Corridor Evidence

Scenario: a regulator-facing report renders correctly but combines evidence from
more than one route or boundary context under one apparently clean package.

Model defence: reject the current reporting path and rebuild route-pure package
generation with explicit schema and boundary validation.

### 4.3 CES-E-03 — Behavioural-Model Drift Creates False Escalation Pressure

Scenario: a baseline change pushes benign activity toward repeated escalation,
yet the explanation path is too weak for reviewers to distinguish model drift
from genuine risk.

Model defence: harden baseline governance and explanation export so model shifts
become attributable and challengeable.

### 4.4 CES-E-04 — Boundary Rule Propagation Lags Behind Corridor Updates

Scenario: corridor or bank rule changes are accepted in one service but arrive
late or incompletely in downstream boundary enforcement paths.

Model defence: redesign propagation so route-specific posture remains consistent
and testable across all affected services.

### 4.5 CES-E-05 — Attestation Readiness Dashboard Hides Chronology Defects

Scenario: the readiness surface remains green while source-case chronology is
degrading under backlog load and missing enforcement milestones.

Model defence: restore attestation as a data-quality test rather than a summary
comfort surface, then prove the new degradation logic under backlog stress.

### 4.6 CES-E-06 — Enforcement Ledger Loses Ordered Causality Under Backlog Load

Scenario: the ledger preserves that events occurred but no longer preserves the
causal order needed to defend a freeze, escalation, or reporting chain later.

Model defence: rebuild chronology handling so causality and authority sequence
survive high-volume replay and delayed processing.

## 5. Panel Challenge Prompts

Panels should press candidates on:

1. The single disqualifying design defect.
2. The hardening principle rather than the patch alone.
3. The proving test that confirms the redesign.
4. The explainability, route, or authority harm if the defect persists.
5. The rollback path if the hardening fails in production.

## 6. Composite Drill

Present a combined failure where route mixing, behavioural drift, and ambiguous
lift authority coexist. Candidates must prioritise the first structural defect
and then explain the sequence of remaining corrections.

## 7. Panel Notes

Reward coherent design remediation and penalise patches that do not preserve
auditability and explainability.

Top marks go to candidates who defend why their design survives hostile review,
not only why it appears to work in nominal workflow playback.

## 8. Closing Statement

The Engineer viva tests whether the candidate can repair sovereign enforcement
systems rather than merely describe their failure.