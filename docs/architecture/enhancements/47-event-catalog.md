# Rank 46 · #82 — Event Catalog

**TITLE:** Event Catalog (discoverable event documentation)
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.75

## A. Business Value
A searchable catalog of every event type, its schema, producers, consumers, and semantics —
so teams discover and reuse events instead of inventing duplicates, and impact of a change is
instantly visible. Foundation for event governance (#81).

## B. Technical Purpose
Auto-populate a catalog from the Schema Registry (#84) + runtime producer/consumer telemetry,
rendering documentation and dependency graphs.

## C. Architecture Design
- **Control plane:** catalog service.
- **Data plane:** read from schema registry + telemetry.
- **Observability:** producer/consumer topology.
- **Governance:** feeds event governance + change-impact.

```mermaid
C4Component
  title Event Catalog
  Container(cat,"Catalog Service","","browse/search")
  Container(sr,"Schema Registry (#84)","","schemas")
  Container(tel,"Runtime Telemetry","","producers/consumers")
  Rel(cat,sr,"schemas")
  Rel(cat,tel,"topology")
```

## D. Components
Catalog service, schema importer (#84), producer/consumer discovery (from correlation
telemetry), doc renderer, dependency-graph builder.

## E. APIs
```
GET  /api/v1/catalog/events                 # list + search
GET  /api/v1/catalog/events/{type}          # schema + producers + consumers
GET  /api/v1/catalog/events/{type}/impact   # downstream consumers (change impact)
```

## F. Event Contracts
`korenet.catalog.event.registered.v1`; consumes schema-registry + telemetry events.

## G. Data Models
```sql
CREATE TABLE eventing.catalog_entry (
  event_type TEXT PRIMARY KEY, latest_version INT, domain TEXT, description TEXT,
  producers TEXT[], consumers TEXT[], updated_at TIMESTAMPTZ);
```

## H. Security Controls
Catalog read ABAC-scoped (some event types classified); no payload data, only metadata/schema.

## I. Governance Controls
New event type must appear in catalog (via #84 registration); undocumented events flagged.

## J. Audit Controls
Catalog change history retained; consumer topology used for change-impact review.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** import schemas from #84; browse/search UI.
**Phase 2 — Production:** producer/consumer discovery from telemetry; docs.
**Phase 3 — Scale:** dependency graph + change-impact; domain grouping (#83).
**Phase 4 — Enterprise:** self-service portal; ownership + SLAs per event.

## L. Test Strategy
Every registered schema appears; consumer topology accurate; impact query lists downstream;
undocumented event flagged.

## M. Rollout Strategy
Schema import → topology discovery → portal.

## N. Risk Analysis
Stale topology misleads change-impact — **MEDIUM**.

## O. Safer Alternative
Topology derived from live telemetry (not manual entry) with freshness indicator; change-impact
review mandatory before breaking-schema changes (enforced in #84 CI).
