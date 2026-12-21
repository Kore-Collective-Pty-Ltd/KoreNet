# Kore Academy — Observability & Operations — Engineer (KN-E-OPS) — Case Scenarios

## 1. Abstract

These cases require Engineer candidates to defend corrective design decisions
for observability and operations failures.

## 2. Sovereign Pillars

1. Diagnose root cause.
2. Redesign for attributable truth.
3. Preserve readiness and authority boundaries.
4. Justify hardening choices.

## 3. Case Defence Format

Read, design, defend, and answer Board-style challenges.

The panel should require a complete engineering defence: decisive defect,
hardening principle, proving test, residual risk, and rollback path. A
candidate who only describes the failure has not completed the Engineer task.

## 4. Cases

### 4.1 OPS-E-01 — UV Pipeline Allows Stale State to Look Current

Scenario: the UV presentation layer remains green after a source freshness fault
because the confidence model treats cached continuity as equivalent to current
evidence.

Model defence: redesign freshness attribution so degraded source lineage becomes
visible immediately, then prove the change under source-loss simulation.

### 4.2 OPS-E-02 — Drift Engine Hides a Missing Source Layer

Scenario: a roll-up view continues to publish a confident drift score even when
one of the decisive source layers is absent or stale.

Model defence: reject the summary logic and require drift rendering that exposes
missing-source conditions explicitly rather than smoothing them away.

### 4.3 OPS-E-03 — Runbook System Allows Witnessless Execution

Scenario: a runbook path records witness metadata but does not structurally
prevent execution when the binding witness is absent.

Model defence: harden the execution path so witnessless actions cannot be
closed, promoted, or later mistaken for compliant execution.

### 4.4 OPS-E-04 — KORS.GoLive Gate Can Be Bypassed by Summary Status

Scenario: a healthy summary dashboard allows deployment confidence to outrun
section-level evidence, leaving a blocking defect hidden behind aggregate green
status.

Model defence: restore section binding as the authoritative readiness control
and prove that summary health cannot override a blocking requirement.

### 4.5 OPS-E-05 — Revert Workflow Accepts Thin Evidence

Scenario: a revert control permits rollback on operator confidence without
sufficient evidence of the triggering condition, creating later chronology and
postmortem ambiguity.

Model defence: redesign revert gating to require attributable triggering
evidence, explicit authority, and retained before-and-after states.

### 4.6 OPS-E-06 — Postmortem Tooling Loses Action Ownership

Scenario: the postmortem record preserves findings and tasks but drops durable
ownership lineage once actions move across workflow systems.

Model defence: rebuild traceability so findings, owners, deadlines, and closure
states remain attributable throughout the correction lifecycle.

## 5. Panel Challenge Prompts

Panels should press candidates on:

1. The single disqualifying design defect.
2. The hardening principle rather than the patch alone.
3. The proving test that confirms the redesign.
4. The governance or chronology harm if the defect persists.
5. The rollback path if the hardening fails in production.

## 6. Composite Drill

Present a combined failure where stale UV, weak gate enforcement, and thin
revert evidence all coexist. Candidates must prioritise the first structural
defect and then describe how the remaining issues would be sequenced.

## 7. Panel Notes

Reward coherent design remediation and penalise patches that do not preserve
auditability and chronology.

Top marks go to candidates who defend why their design survives hostile review,
not only why it appears sensible during a friendly demo.

## 8. Evidentiary Recording

Each viva record should preserve the defect named, the hardening principle, the
proving test proposed, the residual risk identified, and the rollback path if
the redesign fails.

## 9. Closing Statement

The Engineer viva tests whether the candidate can repair sovereign operations
systems rather than merely describe their failure.