# Rank 85 · #30 — Governance Simulation Environment

**TITLE:** Governance Simulation Environment
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.30

## A. Business Value
Test governance changes (new policy, matrix, SoD rule, threshold) against historical/synthetic
data before production — see exactly what would have been allowed/denied/escalated. Prevents
governance changes from causing outages or control gaps.

## B. Technical Purpose
A sandbox that replays real (anonymized) or synthetic decision inputs against candidate
governance artifacts (#22), producing a diff of outcomes vs current production.

## C. Architecture Design
- **Control plane:** simulation runner.
- **Data plane:** replays inputs (read-only, no side effects).
- **Governance:** pre-production validation of changes.

```mermaid
sequenceDiagram
  participant Cand as Candidate artifact (#22)
  participant Sim as Simulation Runner
  participant Data as Historical/synthetic inputs
  Sim->>Data: load decision inputs
  Sim->>Cand: evaluate (sandbox PDP)
  Sim-->>Sim: diff vs current prod outcomes
  Note over Sim: report allow/deny/escalate changes
```

## D. Components
Simulation runner, sandbox PDP (isolated OPA), input corpus (anonymized historical + synthetic),
outcome differ, report generator, CI integration.

## E. APIs
```
POST /api/v1/simulate                  # {candidateArtifact, corpus} -> outcome diff
GET  /api/v1/simulate/{id}/report
```

## F. Event Contracts
`korenet.simulation.completed.v1`.

## G. Data Models
```sql
CREATE TABLE governance.simulation_run (
  run_id UUID PRIMARY KEY, artifact_ref TEXT, corpus TEXT, outcome_diff JSONB,
  regressions INT, run_at TIMESTAMPTZ);
```

## H. Security Controls
Inputs anonymized; sandbox fully isolated (no prod side effects); no secrets in corpus.

## I. Governance Controls
Governance changes (#22) require a simulation with acceptable diff before promotion (gate in CI).

## J. Audit Controls
Simulation reports retained + linked to the change PR (#22); regression count tracked.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** replay historical policy inputs vs candidate policy; diff.
**Phase 2 — Production:** matrix/SoD/threshold simulation; CI integration.
**Phase 3 — Scale:** synthetic scenario library; regression gating.
**Phase 4 — Enterprise:** what-if scenarios for new regulations (#24); digital-twin (#99) linkage.

## L. Test Strategy
Known-bad change shows regressions; benign change shows no unexpected diff; sandbox has no side
effects; CI blocks on regressions.

## M. Rollout Strategy
Policy sim → all artifacts → CI gate.

## N. Risk Analysis
Simulation corpus not representative → false confidence — **MEDIUM**.

## O. Safer Alternative
Combine historical + adversarial synthetic corpus; require min coverage; simulation is a gate on
#22 promotion (advisory-then-blocking), not optional.
