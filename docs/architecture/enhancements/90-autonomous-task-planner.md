# Rank 89 · #17 — Autonomous Task Planner

**TITLE:** Autonomous Task Planner
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.20

## A. Business Value
Plans the sequence + resourcing of tasks to achieve a goal (#16) autonomously — selecting
agents (#12), ordering by dependency, and adapting to failures — while every action remains
within governance. Reduces manual orchestration for complex objectives.

## B. Technical Purpose
Produce and adapt an executable plan (ordered tasks, assigned agents, checkpoints) using a
governed planning model, with re-planning on failure and hard governance guards.

## C. Architecture Design
- **Control plane:** planner + plan store.
- **Data plane:** plan → checkpointed execution (#20).
- **Governance:** plan validated; money steps gated; re-planning bounded.

```mermaid
sequenceDiagram
  participant Goal as Goal (#16)
  participant Plan as Task Planner
  participant Val as Policy Validation
  participant Exec as Execution (#20)
  Goal->>Plan: task tree
  Plan-->>Plan: order + assign + checkpoint
  Plan->>Val: validate plan
  Val->>Exec: execute (money -> gate)
  Note over Plan,Exec: failure -> bounded re-plan
```

## D. Components
Planner (governed model #45), plan validator (#21/#23), execution bridge (#20), re-planner with
bounds, plan store.

## E. APIs
```
POST /api/v1/plans                     # goal -> validated plan
POST /api/v1/plans/{id}/replan         # bounded re-plan on failure
GET  /api/v1/plans/{id}
```

## F. Event Contracts
`korenet.plan.created.v1`, `korenet.plan.replanned.v1`, `korenet.plan.blocked.v1`.

## G. Data Models
```sql
CREATE TABLE orchestration.plan (
  plan_id UUID PRIMARY KEY, goal_id UUID, steps JSONB, validated BOOLEAN, replan_count INT,
  state TEXT, created_at TIMESTAMPTZ);
```

## H. Security Controls
Plan validated before execution; re-plan count capped (no infinite loops); money steps gated;
planner output untrusted until validated.

## I. Governance Controls
Plans never include unauthorized/ungoverned actions; re-planning cannot escalate authority;
money steps require HITL (#27).

## J. Audit Controls
Plans + re-plans + outcomes anchored; deviation from plan logged.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** dependency-ordered planning for template goals.
**Phase 2 — Production:** planner model (#45); validation; checkpointed execution (#20).
**Phase 3 — Scale:** re-planning on failure (bounded); agent assignment (#12).
**Phase 4 — Enterprise:** cost/latency-optimized planning; learned plans.

## L. Test Strategy
Plan validated pre-exec; re-plan cap enforced; money step gated; unauthorized action never planned.

## M. Rollout Strategy
Template planning → model planning → adaptive re-planning.

## N. Risk Analysis
Autonomous planner takes unsafe action or loops — **HIGH**.

## O. Safer Alternative
Plans are proposals — validated + (for money) human-gated before any execution; hard re-plan cap
+ cool-down; authority boundaries (#69) enforced regardless of plan content.
