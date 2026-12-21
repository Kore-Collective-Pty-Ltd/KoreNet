# Rank 08 · #28 — Separation-of-Duties Enforcement

**TITLE:** Separation-of-Duties (SoD) Enforcement Engine
**PRIORITY:** P0.
**TIER:** T0 · **Composite:** 4.35

## A. Business Value
Prevents any single actor (human or agent) from unilaterally completing a sensitive workflow
(propose + approve + execute). Core control for SOX/Basel/MiFID and the doctrine's dual-approval
requirement. Directly reduces insider-fraud and single-point-of-compromise risk.

## B. Technical Purpose
Detect and block toxic combinations of duties across a workflow instance, using role sets and
actor identity, enforced both at approval time (#25) and execution time (runbook-executor).

## C. Architecture Design
- **Control plane:** SoD rule set (Rego) + conflict evaluator.
- **Data plane:** consulted by Approval Matrix (#25) and runbook-executor.
- **Governance/Compliance:** dominant control.
- **Security:** blocks self-approval and duty stacking.

```mermaid
sequenceDiagram
  participant R as Requester (proposer)
  participant AM as Approval Matrix
  participant SoD as SoD Evaluator
  participant RBX as Runbook Executor
  R->>AM: propose action
  AM->>SoD: check(actorSet, workflowId)
  SoD-->>AM: no-conflict (proposer != approver != executor)
  AM-->>RBX: approval token
  RBX->>SoD: re-check at execution (executor != proposer/approver)
  SoD-->>RBX: OK -> execute
```

## D. Components
SoD rule set (Rego), workflow actor ledger, conflict evaluator, integration hooks in #25 and
runbook-executor.

## E. APIs
```
POST /api/v1/sod/check        # {workflowId, actorSub, dutyRole} -> {conflict, reason}
GET  /api/v1/sod/rules
```

## F. Event Contracts
`korenet.sod.violation.v1` → `korenet-compliance-errors` (HIGH) on any detected conflict.

## G. Data Models
```sql
CREATE TABLE governance.sod_rule (
  rule_id UUID PRIMARY KEY, incompatible_duties TEXT[], scope TEXT, active BOOLEAN);
CREATE TABLE governance.workflow_actor (
  workflow_id UUID, actor_sub TEXT, duty_role TEXT, at TIMESTAMPTZ,
  PRIMARY KEY(workflow_id, actor_sub, duty_role));
```

## H. Security Controls
Actor identity from unified JWT; duty ledger append-only; re-check at execution defeats
time-of-check/time-of-use gaps.

## I. Governance Controls
SoD rules are policy (versioned + gated); default = conflict when duties overlap.

## J. Audit Controls
Every check + violation anchored; violations block execution and alert compliance.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** self-approval block (proposer ≠ approver) via workflow actor ledger.
**Phase 2 — Production:** configurable incompatible-duty rule set; enforce in #25.
**Phase 3 — Scale:** execution-time re-check in runbook-executor; role-mining reports.
**Phase 4 — Enterprise:** cross-workflow duty accumulation analysis; tenant scoping.

## L. Test Strategy
Proposer=approver → blocked; executor=proposer → blocked at execution; distinct actors → pass;
concurrency test on the actor ledger.

## M. Rollout Strategy
Enforce self-approval block first (highest value, lowest risk) → full rule set.

## N. Risk Analysis
Overly-broad rules deadlock small teams (no distinct approver available) — **MEDIUM**.

## O. Safer Alternative
Break-glass path: SoD override itself requires a *higher* quorum + is anchored + alerts;
never a silent bypass.
