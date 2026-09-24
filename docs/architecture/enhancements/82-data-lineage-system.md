# Rank 81 · #80 — Data Lineage System

**TITLE:** Data Lineage System
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.40

## A. Business Value
End-to-end lineage of data across stores, events, transforms, and reports — answering "where
did this number come from?" for any figure in a regulatory report or decision. Unifies event
lineage (#56) into a platform-wide data-lineage graph.

## B. Technical Purpose
Aggregate lineage from event flows (#56), ETL/Fabric jobs, and DB writes into a queryable
lineage graph with column-level detail and impact analysis.

## C. Architecture Design
- **Control plane:** lineage aggregator + graph.
- **Data plane:** lineage metadata from all data movements.
- **Compliance:** report figure traceability.

```mermaid
C4Component
  title Data Lineage
  Container(agg,"Lineage Aggregator","","events+ETL+DB")
  ContainerDb(g,"Lineage Graph","","column-level")
  Container(q,"Lineage Query","","trace/impact")
  Rel(agg,g,"edges")
  Rel(q,g,"traverse")
```

## D. Components
Lineage aggregator (event #56 + Fabric/ETL + DB triggers), column-level graph, trace/impact
query, report-figure linkage (#46).

## E. APIs
```
GET /api/v1/lineage/column/{ref}       # upstream sources of a value
GET /api/v1/lineage/report/{id}        # lineage behind a report figure
GET /api/v1/lineage/impact/{ref}       # downstream consumers
```

## F. Event Contracts
`korenet.lineage.captured.v1` (extends #56).

## G. Data Models
```sql
CREATE TABLE observability.data_lineage (
  edge_id UUID PRIMARY KEY, upstream_ref TEXT, downstream_ref TEXT, transform TEXT,
  column_map JSONB, job_ref TEXT, captured_at TIMESTAMPTZ);
```

## H. Security Controls
Lineage metadata classified; access ABAC-scoped.

## I. Governance Controls
Report figures (#46) must be lineage-traceable; PII flows fully lineaged before processing (#49/#50).

## J. Audit Controls
Lineage retained; report-figure provenance exportable via #43.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** integrate event lineage (#56) + DB write lineage.
**Phase 2 — Production:** Fabric/ETL job lineage; column-level; report linkage.
**Phase 3 — Scale:** platform-wide graph; impact analysis; coverage metric.
**Phase 4 — Enterprise:** automated PII-flow discovery; regulator lineage export.

## L. Test Strategy
Report figure traced to sources; column lineage correct; impact analysis complete; gaps explicit.

## M. Rollout Strategy
Events+DB → ETL → column-level.

## N. Risk Analysis
Incomplete lineage undermines report defensibility — **MEDIUM**.

## O. Safer Alternative
Automated capture from instrumentation (not manual); coverage metric with explicit gaps;
report figures blocked from filing if lineage incomplete (ties to #46/#42 fail-closed).
