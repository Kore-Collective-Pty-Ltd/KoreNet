# Rank 04 · #51 — End-to-End Correlation Tracking

**TITLE:** Fleet-wide Correlation & Trace Propagation
**PRIORITY:** P0.
**TIER:** T0 · **Composite:** 4.50

## A. Business Value
Guarantees `correlationId` + W3C `traceparent` flow through every hop
(agent → orchestrator → runbook → bus → DB), enabling audit reconstruction and fast RCA.
Regulators can reconstruct any transaction end-to-end; MTTR drops sharply.

## B. Technical Purpose
Standardize propagation via OTel context and a `KoreCorrelation` middleware injected into
every service and MCP server.

## C. Architecture Design
- **Data plane:** middleware on ingress/egress; bus messages carry `correlationId` + `traceparent` as app-properties.
- **Governance:** enforces the doctrine's "correlationId in every call".
- **Compliance:** feeds the audit index (substrate §5) and completeness SLO.
- **Observability:** dominant — feeds Causation Graphs (#52), Trace Explorer (#55), Event Lineage (#56).

```mermaid
sequenceDiagram
  participant A as Agent
  participant O as Orchestrator
  participant R as Runbook Executor
  participant SB as Service Bus
  A->>O: traceparent + correlationId
  O->>R: propagate (same trace)
  R->>SB: msg app-property correlationId + traceparent
  Note over SB: consumer continues the same trace
```

## D. Components
`KoreCorrelation` ASP.NET middleware + Python ASGI middleware; Service Bus send/receive
interceptors; OTel Collector export to Azure Monitor / Application Insights.

## E. APIs
No new business API. Contract: **every** endpoint reads `X-Correlation-Id`
(generates a UUID v4 if absent) and echoes it in the response + all downstream calls.

## F. Event Contracts
Reinforces mandatory `correlationId` + `causationId` in the canonical envelope (substrate §3)
and Service Bus application properties.

## G. Data Models
Reuses `governance.audit_event.correlation_id` (substrate §5). Optional span-link table:
```sql
CREATE TABLE governance.trace_link (
  correlation_id UUID, trace_id TEXT, span_id TEXT, parent_span_id TEXT,
  service TEXT, occurred_at TIMESTAMPTZ);
```

## H. Security Controls
`correlationId` is an opaque UUID (no PII); missing on a money path → reject.

## I. Governance Controls
CI lint fails the build if a service template omits the correlation middleware.

## J. Audit Controls
"Correlation completeness" metric feeds Compliance Monitoring (#88); gaps alert.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** ship `KoreCorrelation` middleware (NuGet + Python pkg); apply to 2 core services.
**Phase 2 — Production:** all .NET services; bus interceptors set/read app-properties.
**Phase 3 — Scale:** all MCP + Python services; OTel Collector → Azure Monitor; completeness SLO dashboard.
**Phase 4 — Enterprise:** cross-region trace stitching.

## L. Test Strategy
Integration test asserting a single trace across 4 hops; missing-header rejection test;
bus round-trip preserves id.

## M. Rollout Strategy
Incremental adoption via shared base image + CI enforcement.

## N. Risk Analysis
Inconsistent adoption → broken traces — **LOW** blast radius.

## O. Safer Alternative
Enforce via shared base image/template + CI lint that fails build if middleware missing.
