# Rank 69 · #56 — Event Lineage Graph

**TITLE:** Event Lineage Graph
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.55

## A. Business Value
Traces how data flows and transforms through events across the platform — where a value
originated, what transformed it, where it landed. Essential for data governance, GDPR data-flow
mapping, and impact analysis of schema changes.

## B. Technical Purpose
Capture lineage edges (source dataset → event → transform → sink) from producers/consumers and
schema mappings, building a queryable data-lineage graph feeding #80.

## C. Architecture Design
- **Control plane:** lineage collector + graph.
- **Data plane:** lineage metadata from event flows + transforms.
- **Compliance:** data-flow mapping.
- **Observability:** lineage graph.

```mermaid
C4Component
  title Event Lineage
  Container(col,"Lineage Collector","","source->event->sink")
  ContainerDb(g,"Lineage Graph","PG/graph","")
  Container(q,"Lineage Query","","trace field/dataset")
  Rel(col,g,"edges")
  Rel(q,g,"traverse")
```

## D. Components
Lineage collector (producer/consumer + transform instrumentation), lineage graph, field-level
trace query, schema-mapping capture (#84), sink registry.

## E. APIs
```
GET  /api/v1/lineage/dataset/{id}      # upstream/downstream
GET  /api/v1/lineage/field/{ref}       # field-level trace
```

## F. Event Contracts
`korenet.lineage.edge.captured.v1`.

## G. Data Models
```sql
CREATE TABLE observability.lineage_edge (
  edge_id UUID PRIMARY KEY, source_ref TEXT, via_event TEXT, transform TEXT, sink_ref TEXT,
  field_map JSONB, captured_at TIMESTAMPTZ);
```

## H. Security Controls
Lineage metadata classified (may reveal data structure); access ABAC-scoped.

## I. Governance Controls
Feeds data lineage (#80) + cross-border mapping (#50); schema-change impact via lineage.

## J. Audit Controls
Lineage retained for data-governance audit; GDPR data-flow map derivable.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** capture event source→sink edges from producer/consumer metadata.
**Phase 2 — Production:** transform capture; field-level mapping (#84); query.
**Phase 3 — Scale:** full graph across services; schema-change impact.
**Phase 4 — Enterprise:** GDPR data-flow map; automated PII-flow detection.

## L. Test Strategy
Known data flow reconstructed; field trace correct; schema change impact identified; classified
access enforced.

## M. Rollout Strategy
Source→sink → field-level → PII mapping.

## N. Risk Analysis
Incomplete lineage → false confidence in data-flow mapping — **MEDIUM**.

## O. Safer Alternative
Lineage captured automatically from instrumentation (not manual declarations) with coverage
metric; gaps explicit; PII flows require complete lineage before processing approval.
