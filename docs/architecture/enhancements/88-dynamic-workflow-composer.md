# Rank 87 · #15 — Dynamic Workflow Composer

**TITLE:** Dynamic Workflow Composer
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.25

## A. Business Value
Assembles workflows on the fly from governed building blocks (steps/capabilities) to satisfy an
intent (#14) — adapting to context without hard-coding every flow. Faster delivery of new
processes while every step remains individually governed.

## B. Technical Purpose
Compose a workflow DAG from a registry of governed steps, validated against policy (no
ungoverned/unauthorized step, money steps still gated), executed via checkpointing (#20).

## C. Architecture Design
- **Control plane:** composer + step registry.
- **Data plane:** composed workflow → durable execution (#20).
- **Governance:** composed workflows validated pre-execution.

```mermaid
C4Component
  title Workflow Composer
  Container(comp,"Composer","","intent -> DAG")
  ContainerDb(sr,"Step Registry","","governed steps")
  Container(val,"Policy Validation (#21)","","authorize DAG")
  Container(exec,"Checkpointed Exec (#20)","","run")
  Rel(comp,sr,"select steps")
  Rel(comp,val,"validate DAG")
  Rel(val,exec,"execute")
```

## D. Components
Composer, step registry (governed, versioned), DAG validator (policy #21), execution bridge
(#20), composition audit.

## E. APIs
```
POST /api/v1/workflows/compose         # intent + context -> validated DAG
POST /api/v1/workflows/compose/{id}/execute   # gated for money steps
```

## F. Event Contracts
`korenet.workflow.composed.v1`, `korenet.workflow.composition.rejected.v1`.

## G. Data Models
```sql
CREATE TABLE orchestration.workflow_step_def (
  step_id TEXT PRIMARY KEY, capability TEXT, io_contract JSONB, authority_tier TEXT, gated BOOLEAN);
CREATE TABLE orchestration.composed_workflow (
  workflow_id UUID PRIMARY KEY, intent TEXT, dag JSONB, validated BOOLEAN, composed_at TIMESTAMPTZ);
```

## H. Security Controls
Only registered/governed steps composable; DAG authorized (#21) before execution; money steps
carry gate + idempotency (#20/#27).

## I. Governance Controls
Composed DAG validated against policy; unauthorized/ungoverned step → reject; money steps never
auto-executed.

## J. Audit Controls
Composition + validation + execution anchored; DAG reproducible.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** compose from a fixed step registry; static validation.
**Phase 2 — Production:** policy validation (#21); checkpointed execution (#20).
**Phase 3 — Scale:** intent-driven composition (#14); dynamic step selection.
**Phase 4 — Enterprise:** optimization (cost/latency); learned compositions.

## L. Test Strategy
Ungoverned step rejected; money step gated; DAG validated pre-exec; composition reproducible.

## M. Rollout Strategy
Fixed steps → policy-validated → intent-driven.

## N. Risk Analysis
Composed workflow bypasses a control by omitting a step — **HIGH**.

## O. Safer Alternative
Mandatory-step policy: certain steps (screening/approval) auto-injected into any money DAG and
cannot be omitted; DAG must pass compliance validation (#23) before execution.
