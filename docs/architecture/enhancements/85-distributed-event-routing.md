# Rank 84 · #89 — Distributed Event Routing

**TITLE:** Distributed Event Routing
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.35

## A. Business Value
Intelligent, policy-driven routing of events to the right topics/consumers/regions — content-
and attribute-based routing, fan-out, and region-aware delivery — enabling scalable, decoupled
event distribution across the fleet and regions.

## B. Technical Purpose
A routing layer over Service Bus / Event Grid applying subscription filters, content-based
routing rules, and residency-aware regional delivery (#50).

## C. Architecture Design
- **Control plane:** routing rule engine.
- **Data plane:** event routing/fan-out.
- **Governance:** routing rules governed; residency enforced.

```mermaid
C4Component
  title Distributed Event Routing
  Container(rr,"Routing Rules","","content/attr filters")
  ContainerQueue(sb,"Service Bus/Event Grid","","topics")
  Container(reg,"Region router","","residency-aware (#50)")
  Rel(rr,sb,"subscription filters")
  Rel(rr,reg,"regional delivery")
```

## D. Components
Routing rule engine (SQL filters / content rules), fan-out manager, region router (#50),
rule governance, delivery monitor.

## E. APIs
```
POST /api/v1/routing/rules             # gated
GET  /api/v1/routing/rules
GET  /api/v1/routing/delivery/health
```

## F. Event Contracts
`korenet.routing.rule.changed.v1`, `korenet.routing.delivery.failed.v1`
→ `korenet-infrastructure-errors`.

## G. Data Models
```sql
CREATE TABLE eventing.routing_rule (
  rule_id UUID PRIMARY KEY, match JSONB, target_topics TEXT[], region_scope TEXT[],
  priority INT, active BOOLEAN);
```

## H. Security Controls
Routing cannot cross residency boundaries (#50); rules gated; no PII in routing keys.

## I. Governance Controls
Rules governed (#22); delivery failures surface (never silent drop → DLQ #86).

## J. Audit Controls
Rule changes anchored; delivery health tracked.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** attribute-based subscription filters.
**Phase 2 — Production:** content-based routing; fan-out; delivery monitor.
**Phase 3 — Scale:** region-aware routing (#50); rule governance.
**Phase 4 — Enterprise:** dynamic routing by load/cost (#90); cross-region mesh.

## L. Test Strategy
Filter routes correctly; residency boundary not crossed; failed delivery → DLQ; rule change
takes effect.

## M. Rollout Strategy
Attribute filters → content routing → regional.

## N. Risk Analysis
Misrouting sends sensitive event across residency boundary — **MEDIUM/HIGH**.

## O. Safer Alternative
Residency enforced in the router (deny cross-boundary); delivery failures always to DLQ (#86),
never dropped; rule changes simulated before activation.
