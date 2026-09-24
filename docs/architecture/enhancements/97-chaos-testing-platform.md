# Rank 96 · #97 — Chaos Testing Platform

**TITLE:** Chaos Testing Platform
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.00

## A. Business Value
Proactively verifies resilience by injecting controlled failures (pod kills, network partitions,
dependency latency, region loss) in non-prod (and carefully in prod) — finds weaknesses before
real outages hit the financial stack. Aligns with the existing Ananzi chaos agent.

## B. Technical Purpose
Run governed chaos experiments with steady-state hypotheses, blast-radius limits, automatic
abort, and result analysis — never touching money-in-flight.

## C. Architecture Design
- **Control plane:** experiment orchestrator.
- **Data plane:** fault injection into target namespaces.
- **Reliability:** dominant.
- **Governance:** experiments gated + blast-radius bounded.

```mermaid
sequenceDiagram
  participant Exp as Chaos Orchestrator
  participant Hyp as Steady-state hypothesis
  participant Tgt as Target (non-prod first)
  participant Mon as Monitoring
  Exp->>Hyp: define + verify baseline
  Exp->>Tgt: inject fault (bounded)
  Mon-->>Exp: steady-state holds?
  alt violated
    Exp->>Tgt: ABORT + rollback
  end
```

## D. Components
Experiment orchestrator (Chaos Mesh / Azure Chaos Studio), fault library, steady-state monitor,
blast-radius limiter, auto-abort, result analyzer.

## E. APIs
```
POST /api/v1/chaos/experiments         # gated; define hypothesis + blast radius
POST /api/v1/chaos/experiments/{id}/abort
GET  /api/v1/chaos/experiments/{id}/results
```

## F. Event Contracts
`korenet.chaos.started.v1`, `korenet.chaos.aborted.v1`, `korenet.chaos.finding.v1`.

## G. Data Models
```sql
CREATE TABLE ops.chaos_experiment (
  experiment_id UUID PRIMARY KEY, hypothesis TEXT, fault JSONB, blast_radius JSONB,
  env TEXT, outcome TEXT, findings JSONB, run_at TIMESTAMPTZ);
```

## H. Security Controls
Experiments scoped (namespace/blast-radius); no fault on money-in-flight paths; prod experiments
require high gate + business-hours + auto-abort.

## I. Governance Controls
Experiments gated (#25); steady-state violation → auto-abort; prod chaos never on settlement path.

## J. Audit Controls
Experiments + findings anchored; findings feed resilience backlog + self-healing (#95) rules.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** pod-kill experiments in non-prod with steady-state monitoring.
**Phase 2 — Production:** network/latency faults; blast-radius limits; auto-abort.
**Phase 3 — Scale:** dependency + region-loss experiments; result analysis.
**Phase 4 — Enterprise:** carefully-gated prod chaos (game days); continuous resilience verification.

## L. Test Strategy
Steady-state violation triggers abort; blast radius contained; no money path targeted;
findings recorded.

## M. Rollout Strategy
Non-prod pod-kill → network/dependency → gated prod game-days.

## N. Risk Analysis
Chaos experiment causes real customer-impacting outage — **HIGH**.

## O. Safer Alternative
Non-prod first; prod experiments gated + business-hours + tight blast radius + auto-abort on
steady-state breach; settlement/money-in-flight paths excluded entirely.
