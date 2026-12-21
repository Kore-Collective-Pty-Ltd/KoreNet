# Rank 74 · #96 — Multi-Region Resilience

**TITLE:** Multi-Region Resilience
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.50

## A. Business Value
Keeps the sovereign financial stack available through a regional outage — active-active or
active-passive across Azure regions with data replication, failover, and consistency
guarantees. Meets financial-services availability + continuity mandates.

## B. Technical Purpose
Multi-region topology for AKS + data (Postgres Geo, Service Bus Geo-DR, KV replication #65)
with health-based failover, honouring data residency (#50).

## C. Architecture Design
- **Control plane:** failover orchestrator + health.
- **Data plane:** cross-region replication + traffic routing (Front Door).
- **Reliability:** dominant.
- **Compliance:** residency-aware replication (#50).

```mermaid
C4Component
  title Multi-Region Resilience
  Container(fd,"Front Door","","traffic + health routing")
  Container(rA,"Region A (AKS+data)","","primary")
  Container(rB,"Region B (AKS+data)","","secondary")
  Container(fo,"Failover Orchestrator","","gated promotion")
  Rel(fd,rA,"route")
  Rel(fd,rB,"route on failover")
  Rel(fo,rB,"promote (gated)")
```

## D. Components
Front Door routing, Postgres Geo-replication + failover group, Service Bus Geo-DR, KV federation
(#65), failover orchestrator, consistency/split-brain guard, residency guard (#50).

## E. APIs
```
GET  /api/v1/resilience/regions/health
POST /api/v1/resilience/failover        # gated (runbook) region promotion
```

## F. Event Contracts
`korenet.resilience.failover.initiated.v1`, `korenet.resilience.failover.completed.v1`
→ `korenet-infrastructure-errors` on issues.

## G. Data Models
```sql
CREATE TABLE ops.region_status (
  region TEXT PRIMARY KEY, role TEXT CHECK (role IN ('primary','secondary')),
  health TEXT, replication_lag_s NUMERIC, updated_at TIMESTAMPTZ);
```

## H. Security Controls
Replication residency-bounded (#50); failover promotion gated (#27) to prevent split-brain;
secrets federated (#65).

## I. Governance Controls
Failover is a gated runbook (money-adjacent); split-brain prevention mandatory; RPO/RTO targets policy.

## J. Audit Controls
Failover events anchored; replication lag monitored (breach → alert); DR test records.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** active-passive with Postgres Geo + manual gated failover for one service.
**Phase 2 — Production:** Service Bus Geo-DR; Front Door health routing; split-brain guard.
**Phase 3 — Scale:** stateful failover for all services; KV federation (#65); DR drills.
**Phase 4 — Enterprise:** active-active with conflict resolution; residency-partitioned regions.

## L. Test Strategy
Region-A kill → traffic to B within RTO; replication lag within RPO; failover gated;
split-brain prevented; residency respected.

## M. Rollout Strategy
Active-passive one service → all services → active-active.

## N. Risk Analysis
Split-brain → divergent financial state / double-processing — **CRITICAL**.

## O. Safer Alternative
Failover gated + fenced (old primary demoted before new promoted); prefer active-passive for
money-stateful services; consistency (correctness) over availability on settlement paths.
