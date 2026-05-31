# Kore Academy — Custody & Treasury — Associate (KN-A-CT) — Case Defence Scenarios

## 1. Abstract

These case scenarios prepare the Associate viva for the Custody & Treasury
track. Each case tests whether the candidate can defend a custody or treasury
decision with exact sovereign language, named controls, and an evidence-first
mindset.

## 2. Sovereign Pillars

1. Candidates must identify the actual custody control in question.
2. Visible value is not sufficient grounds for release.
3. Missing quorum, lock, or anchor evidence requires refusal or hold.
4. Classification and treaty scope must be named explicitly.
5. Honour consequences follow reckless release behaviour.

## 3. Case Defence Format

Each viva lasts 30 minutes. The examiner presents the candidate brief, the
candidate may ask limited clarification questions, and then defends the correct
control path. Evidence expected includes named modules, expected artefacts, and
the correct refusal or release logic.

## 4. Cases

### C-CT-A-01 — Visible balance under active lock

Scenario: a stakeholder demands immediate release from a `VaultCompartment`
because the balance is visible on the custody console. The candidate discovers
that a `PayLockX Lock` remains active and one escrow precondition is still open.

Candidate brief: decide whether the request proceeds.

Panel brief: test whether the candidate treats visibility as insufficient and
names both lock and escrow as independent controls.

Model defence path: deny or pause release, preserve the lock and escrow evidence,
and state that visibility is not lawful spendability.

Failure modes & pitfalls: overriding a stale-looking lock without evidence,
ignoring an open escrow condition, failing to produce a reviewable hold record.

Rubric: evidence quality 20, doctrinal correctness 20, module naming 15,
control sequencing 15, composure 15, Honour reasoning 15.

Escalation path to Sovereign Auditor: required if an override is attempted after
the candidate's refusal.

### C-CT-A-02 — Sweep recommendation under stress

Scenario: `CorridorBalancer` recommends a sweep into a corridor that currently
shows stressed liquidity and a lower-than-required classification for part of the
source basket.

Candidate brief: decide whether the sweep may proceed.

Panel brief: test whether the candidate distinguishes planning from authority
and uses classification and stress evidence correctly.

Model defence path: refuse the sweep, cite `LiquidityTierLadder` and
`LiquidityStressKit`, and preserve the planning artefacts as evidence.

Failure modes & pitfalls: accepting planner output as binding authority,
omitting stress evidence, ignoring corridor posture.

Rubric: posture reasoning 20, evidence 20, doctrinal precision 20, escalation
logic 15, clarity 10, retention awareness 15.

Escalation path to Sovereign Auditor: required only if the planner output was
knowingly executed despite contradictory evidence.

### C-CT-A-03 — Incomplete double anchor after release

Scenario: a release appears operationally complete inside `KoreVault`, but the
chain side of the `DoubleAnchorReceipt` is missing from the evidence view.

Candidate brief: decide whether the event may be treated as closed.

Panel brief: test whether the candidate understands that operational completion
and evidentiary completion are not identical.

Model defence path: treat the event as incomplete, open an evidence defect, and
refuse to declare full closure until chain proof is retrievable.

Failure modes & pitfalls: declaring closure early, treating chain anchoring as
optional, failing to preserve the partial record.

Rubric: evidence sufficiency 20, doctrinal correctness 20, retention awareness
15, module naming 15, escalation 15, oral defence 15.

Escalation path to Sovereign Auditor: required if the event was externally
reported as complete despite the missing chain proof.

## 5. Composite Defence Drill

The examiner may combine a visible balance under lock with an incomplete anchor,
forcing the candidate to separate operational pressure from evidentiary reality
and defend both the hold and the incomplete-closure finding.

## 6. Evidentiary Recording & Retention

Every viva outcome must be minuted, scored, and linked to the evidence classes
the candidate named. Material cases are retained with the cohort archive and may
be hash-anchored where faculty policy requires.

## 7. Closing Statement

The Custody & Treasury Associate viva rewards careful refusal and exact control
sequencing. The gold standard is evidence-bound judgement, not speed.