# Rank 68 · #52 — Causation Graphs

**TITLE:** Causation Graphs
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.55

## A. Business Value
Visualizes the full cause→effect chain of events/actions (what triggered what) using
`correlationId`/`causationId` — turning "why did this happen?" from hours of log-grepping into
an instant graph. Critical for RCA, audit, and dispute resolution.

## B. Technical Purpose
Build a directed causation graph from event envelopes (`correlationId` groups, `causationId`
edges) enabling traversal, root-cause identification, and impact analysis.

## C. Architecture Design
- **Control plane:** graph builder + query.
- **Data plane:** consumes event stream / audit index (§5).
- **Observability:** dominant.
- **Compliance:** causal audit reconstruction.

```mermaid
C4Component
  title Causation Graph
  ContainerQueue(sb,"Events","","correlationId/causationId")
  Container(gb,"Graph Builder","","nodes+edges")
  ContainerDb(g,"Graph Store","PG/graph","causation DAG")
  Container(q,"Graph Query","","traverse/RCA")
  Rel(sb,gb,"ingest")
  Rel(gb,g,"persist")
  Rel(q,g,"query")
```

## D. Components
Graph builder (correlation/causation extraction), graph store, traversal/RCA query, impact
analysis, visualization feed.

## E. APIs
```
GET  /api/v1/causation/{correlationId}       # full graph
GET  /api/v1/causation/root/{eventId}        # root cause
GET  /api/v1/causation/impact/{eventId}      # downstream effects
```

## F. Event Contracts
Consumes all `korenet.*` events (envelope §3); no new emit beyond query telemetry.

## G. Data Models
```sql
CREATE TABLE observability.causation_node (
  event_id UUID PRIMARY KEY, correlation_id UUID, causation_id UUID, event_type TEXT,
  occurred_at TIMESTAMPTZ);
CREATE INDEX ix_caus_corr ON observability.causation_node(correlation_id);
CREATE INDEX ix_caus_cause ON observability.causation_node(causation_id);
```

## H. Security Controls
Graph metadata only (no sensitive payloads); access ABAC-scoped.

## I. Governance Controls
Depends on correlation completeness (#51) — gaps flagged as broken chains.

## J. Audit Controls
Causation graph is a first-class audit artifact; feeds Compliance Audit API (#43).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** build graph from audit index (§5) per correlationId.
**Phase 2 — Production:** causation edges; root-cause traversal.
**Phase 3 — Scale:** impact analysis; visualization; broken-chain detection.
**Phase 4 — Enterprise:** cross-service/region graphs; anomaly patterns in causation.

## L. Test Strategy
Graph reconstructs known chain; root-cause correct; impact lists downstream; missing causation
flagged (not silently omitted).

## M. Rollout Strategy
Per-correlation graph → RCA → impact analysis.

## N. Risk Analysis
Incomplete correlation data → misleading RCA — **MEDIUM**.

## O. Safer Alternative
Explicitly mark chain gaps (unknown parent) rather than inferring edges; depends on #51
enforcement so causation data is trustworthy.
