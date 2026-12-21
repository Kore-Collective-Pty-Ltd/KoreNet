# Kore Academy — Observability & Operations — Engineer (KN-E-OPS) — Lab Runbook

## 1. Abstract

The Engineer lab requires candidates to design, test, and defend hardening work
across UV, drift, alerts, runbooks, go-live gating, revert control, and
postmortem systems.

## 2. Sovereign Pillars

1. Design for attributable truth.
2. Design for safe readiness.
3. Design for durable chronology.
4. Test before asserting resilience.
5. Record hardening rationale.

## 3. Laboratory Objective

The laboratory objective is to prove that the candidate can produce hardening
changes that survive review, test, and rollback analysis. The lab should expose
whether the candidate can turn a weak operational surface into a stronger one,
not merely describe why the surface is weak.

## 4. Corridor Topology

Sandbox corridor: `corridor:sandbox:ka-ops-e` with engineering entitlements on
observability, mission, readiness, and incident tooling surfaces.

## 5. Pre-Flight Checklist

1. Practitioner dossier reviewed.
2. Engineering sandbox profile loaded.
3. UV and drift harness ready.
4. Alert and trace harness ready.
5. Go-live test packet loaded.
6. Mission and dossier stores reachable.
7. Time sync verified.
8. Test evidence directory created.
9. Bond reaffirmed.
10. Failure-injection plan acknowledged.
11. Rollback note prepared.
12. Route map loaded.
13. Rubric read aloud.
14. Existing baseline captured.
15. Invigilator approves exercise order.

### 5.1 Baseline discipline

Before beginning, the candidate should state:

1. The source surface that outranks all summaries in the lab.
2. The proving test expected for a hardening claim.
3. The rollback path if the change damages chronology or governance.
4. The authority boundary for shipping versus recommending.

## 6. Lab Exercises

### 6.1 OPS-E-L01 — Design and test stale-UV protection

Objective: prevent a stale observability surface from presenting itself as
current under degraded source freshness.

Evidence required: before-and-after freshness logic, proving test, residual-risk
note.

### 6.2 OPS-E-L02 — Simulate drift divergence and diagnose impact

Objective: show how a missing or degraded source layer should appear in drift
logic rather than disappearing into a roll-up.

Evidence required: divergence injection notes, drift rendering output,
classification of operational harm.

### 6.3 OPS-E-L03 — Build an alert-quality regression test

Objective: prove that alert quality survives a known regression rather than only
performing correctly in the happy path.

Evidence required: failing test case, corrected behavior, retained lineage to
the decisive evidence.

### 6.4 OPS-E-L04 — Harden runbook witness enforcement

Objective: make witness requirements structurally non-bypassable in the lab
runbook path.

Evidence required: prior bypass path, hardening change, closure behavior under
missing witness conditions.

### 6.5 OPS-E-L05 — Refactor a Quest chronology defect in sandbox

Objective: preserve mission order and actor traceability when state changes are
retried or partially replayed.

Evidence required: chronology defect description, refactored flow, proof of
ordered reviewability.

### 6.6 OPS-E-L06 — Design safer KORS.GoLive blocking checks

Objective: ensure blocking sections remain binding even when summary surfaces
look healthy.

Evidence required: section-binding logic, failure example, remediation loop.

### 6.7 Exercise completion standard

Each completed exercise should end with:

1. The design defect or hardening goal.
2. The decisive evidence surface.
3. The proving test.
4. The rollback or containment plan.

## 7. Advanced Exercises

### 7.1 Multi-corridor UV coherence under load

Candidates should defend how coherence is preserved when multiple inputs degrade
at different times and one summary surface becomes overconfident.

### 7.2 Readiness review under compressed activation windows

Candidates should prove that compressed timelines do not turn blocking controls
into advisory warnings.

### 7.3 Behavioural-signal misuse in operations tooling

Candidates should explain how anomaly signals remain explainable and non-
bypassable under governance review.

## 8. Laboratory Invariants

Every change must remain attributable, section-aware, chronology-safe,
rollbackable, and suitable for later audit.

No experiment may improve a summary surface by weakening source lineage,
reviewability, or rollback evidence.

## 9. Submission & Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Design quality | 20% |
| Test rigor | 20% |
| Chronology and evidence integrity | 20% |
| Readiness / revert correctness | 20% |
| Postmortem quality | 20% |

### 9.1 Automatic fail conditions

Automatic failure applies where a candidate:

1. Asserts hardening without a proving test.
2. Makes a blocking section bypassable.
3. Improves a summary surface by weakening source lineage.
4. Ships a revert path with thin or missing evidence gates.
5. Produces a postmortem without attributable action ownership.

## 10. Incident Doctrine

When a hardening experiment degrades evidence quality, the candidate must stop,
revert, capture before/after states, and open an engineering incident note.

## 11. References

Engineer handbook, Practitioner artefacts, Academy engineering standards.

## 12. Closing Statement

The Engineer lab proves that a candidate can not only identify operations-system
failure but shape and test durable corrections.