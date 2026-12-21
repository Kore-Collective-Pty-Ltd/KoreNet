# Rank 100 · #100 — Autonomous Platform Operations

**TITLE:** Autonomous Platform Operations (supervised)
**PRIORITY:** P3 — **ranked last by design.**
**TIER:** T3 · **Composite:** 2.80

> **Governance note:** Full autonomous operations conflicts with KoreNet MACHINE LAW
> (fail-closed, no silent execution, human confirmation gate). This blueprint is therefore a
> **supervised, constrained** capability — it MUST NOT bypass the runbook confirmation phrase or
> PNR preflight, and MUST NOT touch money/settlement/arming autonomously. Anything higher-risk is
> propose-only. It is delivered last precisely because its safe form is strictly bounded.

## A. Business Value
Reduces operational toil by autonomously handling routine, low-risk operations (scaling, cleanup,
routine patching, cache warming, non-financial remediation) under continuous human oversight —
freeing engineers for high-value work without weakening controls.

## B. Technical Purpose
Coordinate the self-healing (#95), cost (#98), health (#60), and threat (#66) capabilities into a
supervised operations loop that acts autonomously ONLY within a Tier-0/1 allowlist, and proposes
everything else to the gate (#27).

## C. Architecture Design
- **Control plane:** ops coordinator (bounded autonomy).
- **Data plane:** executes allowlisted Tier-0/1 ops; proposes Tier-2.
- **Governance:** dominant constraint — tiered authority (`docs/governance/agent-authority-tiers.md`).
- **Security:** every action least-privilege, reversible, alerted.

```mermaid
sequenceDiagram
  participant Sig as Signals (#60/#66/#98)
  participant Ops as Ops Coordinator
  participant Allow as Tier-0/1 allowlist
  participant Gate as Runbook Gate (#27)
  Sig->>Ops: condition
  Ops->>Allow: action tier?
  alt Tier-0/1 (routine, reversible, non-financial)
    Ops->>Ops: execute + alert
  else Tier-2 (money/settlement/arming/privileged)
    Ops->>Gate: PROPOSE (never auto-execute)
  end
```

## D. Components
Ops coordinator, Tier-0/1 action allowlist, decision policy (OPA #21), gate bridge (#27) for
Tier-2, loop-breaker + rate limits, full audit + Teams notification, kill-switch.

## E. APIs
```
GET  /api/v1/autoops/actions           # recent autonomous + proposed actions
POST /api/v1/autoops/pause             # gated global pause (kill-switch)
GET  /api/v1/autoops/allowlist
```

## F. Event Contracts
`korenet.autoops.action.executed.v1`, `korenet.autoops.action.proposed.v1`,
`korenet.autoops.paused.v1` → `korenet-infrastructure-errors` on failures.

## G. Data Models
```sql
CREATE TABLE ops.autoops_action (
  action_id UUID PRIMARY KEY, trigger TEXT, action TEXT, tier TEXT, mode TEXT
    CHECK (mode IN ('auto','proposed')), outcome TEXT, reversible BOOLEAN, at TIMESTAMPTZ);
```

## H. Security Controls
Autonomy strictly allowlisted (Tier-0/1, reversible, non-financial); Tier-2 propose-only; global
kill-switch; every action least-privilege + alerted; no `kubectl exec`, no privileged.

## I. Governance Controls
Never bypasses confirmation phrase / PNR preflight; allowlist is gated policy; loop-breaker +
rate limits; PNR kill-switch armed → autonomy suspends (fail-closed).

## J. Audit Controls
Every autonomous + proposed action anchored (#70) + Teams-notified; humans retain full visibility;
weekly autonomy review.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** autonomous restart/scale of non-financial workloads (extends #95) with alerting.
**Phase 2 — Production:** allowlist policy (#21); cost/cleanup ops; kill-switch; loop-breaker.
**Phase 3 — Scale:** coordinate health/threat/cost signals; Tier-2 propose-to-gate bridge.
**Phase 4 — Enterprise:** predictive routine ops; broader allowlist ONLY after sustained safe track record + governance sign-off.

## L. Test Strategy
Tier-2 action never auto-executed (always proposed); kill-switch halts all autonomy; loop-breaker
stops runaway; PNR kill-switch suspends autonomy; every action alerted + anchored.

## M. Rollout Strategy
Narrow allowlist (restart/scale) → cost/cleanup → coordinated signals; widen allowlist only with
governance approval after proven safety.

## N. Risk Analysis
Autonomy exceeds intended scope or acts on a financial path — **CRITICAL** (the reason for last-place ranking).

## O. Safer Alternative
Keep this permanently as *supervised* automation: hard Tier-0/1 allowlist, Tier-2 always
propose-only through the human gate (#27) + PNR preflight, global kill-switch, loop-breaker, and
mandatory alerting so humans never lose the loop. Do **not** pursue unbounded autonomy.
