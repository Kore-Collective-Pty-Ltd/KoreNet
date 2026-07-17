# Rank 27 · #20 — Workflow Checkpointing

**TITLE:** Workflow Checkpointing & Durable Resumption
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.00

## A. Business Value
Long-running orchestrations (deal pipelines, multi-agent tasks, settlements) survive crashes
and restarts by resuming from the last durable checkpoint — no lost work, no duplicated
side-effects, no manual recovery.

## B. Technical Purpose
Persist deterministic workflow state at each step boundary (durable-function / saga pattern)
so an interrupted workflow resumes exactly-once, with compensations for partial progress.

## C. Architecture Design
- **Control plane:** workflow engine (durable orchestration).
- **Data plane:** checkpoint store + step ledger.
- **Reliability:** dominant.
- **Observability:** in-flight workflow inventory + step latency.

```mermaid
sequenceDiagram
  participant O as Orchestrator
  participant CP as Checkpoint Store
  participant S as Step
  O->>CP: save(state, stepN)
  O->>S: execute stepN (idempotent)
  S-->>O: result
  O->>CP: save(state, stepN+1)
  Note over O,CP: crash -> resume from last checkpoint (no re-run of completed steps)
```

## D. Components
Workflow engine (Durable Functions / Temporal-style), checkpoint store (Postgres), step
ledger, compensation (saga) handlers, replay-safe step wrappers.

## E. APIs
```
POST /api/v1/workflows                 # start
GET  /api/v1/workflows/{id}            # state + step history
POST /api/v1/workflows/{id}/resume     # manual resume (gated if money step)
POST /api/v1/workflows/{id}/compensate # trigger saga rollback (gated)
```

## F. Event Contracts
`korenet.workflow.checkpointed.v1`, `korenet.workflow.resumed.v1`,
`korenet.workflow.compensated.v1`.

## G. Data Models
```sql
CREATE TABLE orchestration.workflow (
  workflow_id UUID PRIMARY KEY, type TEXT, state TEXT, current_step INT,
  payload JSONB, started_at TIMESTAMPTZ, updated_at TIMESTAMPTZ);
CREATE TABLE orchestration.workflow_step (
  workflow_id UUID, step_no INT, name TEXT, status TEXT, idempotency_key TEXT,
  result_ref TEXT, at TIMESTAMPTZ, PRIMARY KEY(workflow_id, step_no));
```

## H. Security Controls
Checkpoints classified; money steps carry idempotency keys (with #19); resume of a money step
requires gated approval.

## I. Governance Controls
Compensation of a settled financial step is gated + evidenced; no silent auto-compensate on money.

## J. Audit Controls
Every checkpoint/resume/compensation anchored; step ledger is the workflow audit trail.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** checkpoint store + step ledger for non-financial workflows.
**Phase 2 — Production:** crash-resume with idempotent step wrappers; compensation handlers.
**Phase 3 — Scale:** deal-pipeline (#40) + multi-agent orchestration integration; in-flight dashboard.
**Phase 4 — Enterprise:** cross-region durable execution (#96); long-timer/eternal workflows.

## L. Test Strategy
Kill mid-workflow → resume skips completed steps; money step not double-executed (idempotency);
compensation rolls back correctly; concurrent resume guarded.

## M. Rollout Strategy
Non-financial workflows → deal pipeline (with gated money steps).

## N. Risk Analysis
Resume re-executes a completed money step — **CRITICAL**.

## O. Safer Alternative
Money steps gated behind idempotency-key acknowledgement + resume requires HITL confirmation;
compensation for settled steps never automatic.
