# Rank 83 · #55 — Distributed Trace Explorer

**TITLE:** Distributed Trace Explorer
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.35

## A. Business Value
Interactive exploration of end-to-end distributed traces (built on #51/#53) — click any request
and see every hop, latency, error, and agent decision. Slashes debugging time for
cross-service/cross-agent flows.

## B. Technical Purpose
Query + visualize OTel traces stored in Azure Monitor with KoreNet-specific enrichment
(correlationId, agent decisions, gate events, causation #52 linkage).

## C. Architecture Design
- **Control plane:** trace query/enrichment.
- **Data plane:** reads trace store.
- **Observability:** dominant.

```mermaid
C4Component
  title Trace Explorer
  Container(mon,"Trace Store","Azure Monitor","OTel spans")
  Container(exp,"Explorer","","query + enrich + visualize")
  Container(caus,"Causation (#52)","","link")
  Rel(exp,mon,"query traces")
  Rel(exp,caus,"correlate")
```

## D. Components
Trace query API, KoreNet enrichment (agent decisions/gate events), waterfall visualization,
causation (#52) linkage, saved queries.

## E. APIs
```
GET /api/v1/traces/{traceId}
GET /api/v1/traces?correlationId=..&service=..&hasError=true
```

## F. Event Contracts
Consumes OTel traces; no new emit beyond query telemetry.

## G. Data Models
Traces in Azure Monitor; saved-query metadata in Postgres.

## H. Security Controls
Trace access ABAC-scoped; no raw prompts/PII in spans (enforced by #53).

## I. Governance Controls
Depends on correlation completeness (#51); broken traces flagged.

## J. Audit Controls
Trace exploration for incident RCA feeds post-incident review.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** trace query by correlationId; waterfall view.
**Phase 2 — Production:** KoreNet enrichment (decisions/gates); error filtering.
**Phase 3 — Scale:** causation linkage (#52); saved queries; cross-agent view.
**Phase 4 — Enterprise:** cross-region trace stitching; anomaly-highlighted traces.

## L. Test Strategy
Full trace retrieved across hops; enrichment shows agent decisions; error traces filterable;
access scoped.

## M. Rollout Strategy
Basic query → enrichment → causation.

## N. Risk Analysis
Sensitive data exposure via traces — **MEDIUM**.

## O. Safer Alternative
Relies on #53's hashing/scrubbing (no raw sensitive data in spans); ABAC on trace access;
data-freshness surfaced.
