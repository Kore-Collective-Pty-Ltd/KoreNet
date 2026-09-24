# Rank 88 · #16 — Goal Decomposition Engine

**TITLE:** Goal Decomposition Engine
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.20

## A. Business Value
Breaks a high-level goal into a governed hierarchy of sub-goals and tasks that specialist agents
can execute — enabling complex, multi-step objectives while keeping each task governed and
traceable to the goal.

## B. Technical Purpose
Decompose a goal into a task tree with dependencies, mapping tasks to capabilities (#12) and
workflows (#15), with policy validation at each node.

## C. Architecture Design
- **Control plane:** decomposition engine.
- **Data plane:** goal → task tree → execution.
- **Governance:** each task governed; money tasks gated.

```mermaid
C4Component
  title Goal Decomposition
  Container(gd,"Decomposition Engine","","goal -> task tree")
  Container(cr,"Capability Routing (#12)","","assign tasks")
  Container(comp,"Composer (#15)","","build task workflows")
  Rel(gd,comp,"per-task workflow")
  Rel(gd,cr,"assign to agents")
```

## D. Components
Decomposition engine (planner, governed #45), task tree, dependency resolver, per-task
policy validation, progress aggregator.

## E. APIs
```
POST /api/v1/goals                     # goal -> task tree
GET  /api/v1/goals/{id}/tree           # tree + progress
```

## F. Event Contracts
`korenet.goal.decomposed.v1`, `korenet.goal.task.completed.v1`, `korenet.goal.completed.v1`.

## G. Data Models
```sql
CREATE TABLE orchestration.goal (
  goal_id UUID PRIMARY KEY, description TEXT, state TEXT, created_at TIMESTAMPTZ);
CREATE TABLE orchestration.goal_task (
  goal_id UUID, task_id UUID, parent_task UUID, capability TEXT, state TEXT,
  PRIMARY KEY(goal_id, task_id));
```

## H. Security Controls
Decomposition model governed (#45); each task authorized independently; money tasks gated.

## I. Governance Controls
No task exceeds the goal-initiator's authority; money tasks route to gate (#27); tree validated.

## J. Audit Controls
Goal → task tree → outcomes anchored; correlationId threads the whole tree.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** template-based decomposition for known goal types.
**Phase 2 — Production:** planner-based decomposition (#45); per-task authz; composer (#15).
**Phase 3 — Scale:** dependency resolution; progress aggregation; capability assignment (#12).
**Phase 4 — Enterprise:** adaptive re-planning; learned decompositions.

## L. Test Strategy
Goal decomposes to valid tasks; money task gated; task exceeding authority rejected; tree
progress accurate.

## M. Rollout Strategy
Template → planner → adaptive.

## N. Risk Analysis
Planner generates an unsafe/unauthorized task — **HIGH**.

## O. Safer Alternative
Every generated task passes independent authz + policy validation before execution (planner
output is untrusted); money tasks always gated; authority ceiling per goal enforced by boundaries (#69).
