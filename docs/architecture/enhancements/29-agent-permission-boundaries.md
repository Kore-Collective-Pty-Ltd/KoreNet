# Rank 28 · #69 — Agent Permission Boundaries

**TITLE:** Agent Permission Boundaries (capability sandboxing)
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.00

## A. Business Value
Hard, enforced ceilings on what each agent can ever do — regardless of prompt, delegation, or
compromise. A compromised or misbehaving agent cannot exceed its declared capability envelope.
Contains blast radius across the 43-agent fleet.

## B. Technical Purpose
Define per-agent permission boundaries (max tool set, resource scopes, spend/rate ceilings,
data classifications) enforced at the PEP independent of dynamic authz — a non-elevatable floor.

## C. Architecture Design
- **Control plane:** boundary definitions (from Identity Registry #7).
- **Data plane:** boundary check precedes every action, cannot be overridden by delegation/JIT.
- **Security:** dominant.
- **Observability:** boundary-breach attempts tracked.

```mermaid
C4Component
  title Permission Boundaries
  Container(pep,"PEP","","action request")
  Container(bnd,"Boundary Check","","hard ceiling")
  Container(authz,"Dynamic Authz (#61)","","grant within boundary")
  Rel(pep,bnd,"1) within boundary?")
  Rel(pep,authz,"2) authorized now?")
  Note right of bnd: boundary deny is final\n(JIT/delegation cannot exceed)
```

## D. Components
Boundary registry (per agent), boundary evaluator (runs before dynamic authz), spend/rate
ceiling counters (Redis), breach alerting.

## E. APIs
```
GET  /api/v1/agents/{id}/boundary      # declared ceiling
POST /api/v1/agents/{id}/boundary      # gated change (rare, high quorum)
```

## F. Event Contracts
`korenet.agent.boundary.breach.attempt.v1` → `korenet-vault-errors` (HIGH) + Sentinel.

## G. Data Models
```sql
CREATE TABLE identity.agent_boundary (
  agent_id TEXT PRIMARY KEY, max_tools TEXT[], resource_scopes TEXT[],
  max_spend NUMERIC, max_rate_per_min INT, max_classification TEXT);
```

## H. Security Controls
Boundary is evaluated first and is non-elevatable — neither JIT (#62), delegation (#26), nor
dynamic authz can exceed it; spend/rate ceilings enforced atomically.

## I. Governance Controls
Boundary changes require high quorum (#25) + anchor; default boundary is minimal (deny-most).

## J. Audit Controls
Every breach attempt anchored + alerted; boundary changes fully evidenced.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** static tool-set boundary from Identity Registry (#7), enforced pre-authz.
**Phase 2 — Production:** resource-scope + classification ceilings; breach alerting.
**Phase 3 — Scale:** spend/rate ceilings (Redis counters); fleet-wide.
**Phase 4 — Enterprise:** tenant-scoped boundaries; risk-adaptive tightening (#5).

## L. Test Strategy
Action outside boundary denied even with valid JIT grant; spend ceiling stops over-limit;
boundary change requires quorum; breach alerts fire.

## M. Rollout Strategy
Tool-set boundary → resource/classification → spend/rate ceilings.

## N. Risk Analysis
Boundary too tight blocks legitimate work — **MEDIUM**; too loose defeats containment — HIGH.

## O. Safer Alternative
Start minimal and widen via gated change (deny-by-default); boundary evaluated independently
of (and before) all dynamic grant logic so a bug in authz cannot breach the ceiling.
