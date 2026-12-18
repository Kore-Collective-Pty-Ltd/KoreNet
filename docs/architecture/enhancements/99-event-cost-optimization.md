# Rank 98 · #90 — Event Cost Optimization

**TITLE:** Event Cost Optimization
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 2.95

## A. Business Value
Reduces the cost of the event fabric (Service Bus/Event Grid/Event Hub operations, storage,
egress) via batching, tiering, retention tuning, and dead-topic pruning — without weakening
governance, audit, or delivery guarantees.

## B. Technical Purpose
Analyze event-fabric usage/cost (via #98) and apply safe optimizations (batching, right-sizing
tiers, archive tiering, pruning unused subscriptions) governed so audit/compliance events are
never dropped or under-retained.

## C. Architecture Design
- **Control plane:** event cost analyzer + optimizer.
- **Data plane:** applies config optimizations.
- **Governance:** optimizations cannot reduce compliance retention/delivery.

```mermaid
C4Component
  title Event Cost Optimization
  Container(an,"Event Cost Analyzer","","usage + cost (#98)")
  Container(opt,"Optimizer","","batch/tier/prune (gated)")
  Container(gov,"Event Gov (#81)","","retention/delivery floor")
  Rel(an,opt,"opportunities")
  Rel(opt,gov,"must respect floors")
```

## D. Components
Event cost analyzer, optimization recommender (batching/tiering/retention/prune), safe-apply
executor (gated), compliance-floor guard (#81/#47).

## E. APIs
```
GET  /api/v1/eventcost/opportunities
POST /api/v1/eventcost/apply/{id}       # gated; guarded by compliance floors
```

## F. Event Contracts
`korenet.eventcost.optimized.v1`, `korenet.eventcost.blocked_by_floor.v1`.

## G. Data Models
```sql
CREATE TABLE ops.event_cost_opportunity (
  opp_id UUID PRIMARY KEY, kind TEXT, target TEXT, est_savings NUMERIC(38,4),
  risk TEXT, applied BOOLEAN, at TIMESTAMPTZ);
```

## H. Security Controls
Optimizations gated; compliance/audit topics exempt from lossy optimization; retention floors (#47) enforced.

## I. Governance Controls
Cannot reduce delivery guarantees or retention below policy (#81/#47); pruning requires proof of
zero consumers + retention satisfied.

## J. Audit Controls
Optimizations anchored; savings tracked; floor-blocks logged.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** usage analysis + opportunity report (no auto-apply).
**Phase 2 — Production:** batching + tier right-sizing (gated); floor guard.
**Phase 3 — Scale:** retention tuning within policy; dead-subscription pruning.
**Phase 4 — Enterprise:** dynamic cost-aware routing (#89); archive tiering.

## L. Test Strategy
Optimization never drops audit/compliance events; retention floor enforced; prune only zero-
consumer topics; savings realized.

## M. Rollout Strategy
Report-only → batching/tiering → pruning.

## N. Risk Analysis
Cost optimization drops or under-retains a compliance event — **HIGH**.

## O. Safer Alternative
Compliance/audit topics hard-excluded from lossy optimization; retention floors (#47) + delivery
guarantees are inviolable; pruning requires proven zero consumers via catalog (#82).
