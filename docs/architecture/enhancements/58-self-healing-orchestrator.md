# Rank 57 · #95 — Self-Healing Orchestrator

**TITLE:** Self-Healing Orchestrator (supervised remediation)
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.65

## A. Business Value
Automatically remediates common failures (pod restart, scale-out, cache flush, dependency
failover) to keep services healthy without waking on-call — while never autonomously touching
money/settlement paths. Aligns with the existing Autonomous Operator agent.

## B. Technical Purpose
Detect health degradation (#60), match to a remediation playbook, and execute **non-financial,
reversible** remediations autonomously; anything money-adjacent goes through the gate (#27).

## C. Architecture Design
- **Control plane:** healing orchestrator + playbook library.
- **Data plane:** K8s/infra remediation actions.
- **Reliability:** dominant.
- **Governance:** Tier-0/1 autonomous; Tier-2 propose-only (per authority-tiers doc).

```mermaid
sequenceDiagram
  participant FH as Fleet Health (#60)
  participant SH as Self-Healing Orchestrator
  participant K8s
  participant Gate as Runbook Gate (#27)
  FH->>SH: degraded(entity, symptom)
  SH-->>SH: match playbook
  alt non-financial + reversible
    SH->>K8s: remediate (restart/scale)
  else money-adjacent
    SH->>Gate: PROPOSE runbook (never auto-execute)
  end
```

## D. Components
Healing orchestrator, playbook library (classified by risk tier), K8s action executor
(restart/scale/rollout), verification loop, gate bridge for Tier-2.

## E. APIs
```
GET  /api/v1/healing/playbooks
POST /api/v1/healing/trigger/{symptom}   # auto for Tier-0/1; proposes for Tier-2
GET  /api/v1/healing/actions             # remediation history
```

## F. Event Contracts
`korenet.healing.remediated.v1`, `korenet.healing.proposed.v1` (Tier-2),
`korenet.healing.failed.v1` → `korenet-infrastructure-errors`.

## G. Data Models
```sql
CREATE TABLE ops.healing_action (
  action_id UUID PRIMARY KEY, entity_id TEXT, symptom TEXT, playbook TEXT, tier TEXT,
  auto_executed BOOLEAN, outcome TEXT, at TIMESTAMPTZ);
```

## H. Security Controls
Executor least-privilege (scoped K8s RBAC); no `kubectl exec`; no privileged actions;
money-adjacent = propose-only.

## I. Governance Controls
Playbooks classified by tier (authority-tiers doc); Tier-2 never auto-executed; loop-breaker
prevents remediation storms.

## J. Audit Controls
Every action/proposal anchored; remediation storms detected + halted; Teams notified.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** auto-restart crash-looping non-financial pods on health signal.
**Phase 2 — Production:** scale-out + rollout-restart playbooks; verification loop; loop-breaker.
**Phase 3 — Scale:** dependency failover; Tier-2 propose-to-gate bridge; more playbooks.
**Phase 4 — Enterprise:** predictive healing (pre-failure); multi-region failover (#96).

## L. Test Strategy
Crash-loop auto-restarted; money-adjacent symptom → proposal only (never auto); loop-breaker
stops repeated failed remediation; scoped RBAC prevents over-reach.

## M. Rollout Strategy
Restart-only → scale/rollout → failover; always propose-only for money.

## N. Risk Analysis
Automated action worsens an incident or masks root cause — **HIGH**.

## O. Safer Alternative
Only reversible, non-financial remediations autonomous; hard loop-breaker + cool-down;
Tier-2 strictly propose-to-gate; every action alerts so humans retain awareness.
