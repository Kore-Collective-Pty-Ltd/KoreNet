# Rank 78 · #57 — Control Plane Dashboards

**TITLE:** Control Plane Dashboards
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.45

## A. Business Value
A single operational view of the control plane — policy decisions, authz throughput, identity/
attestation status, gate activity, PNR arm-state — so operators see platform control health at
a glance and spot anomalies fast.

## B. Technical Purpose
Aggregate control-plane telemetry (from #21/#7/#25/#63 + PNR) into Grafana/Azure Workbook
dashboards with drill-down and alerting.

## C. Architecture Design
- **Control plane:** dashboard data layer.
- **Data plane:** reads metrics/telemetry.
- **Observability:** dominant.

```mermaid
C4Component
  title Control Plane Dashboards
  Container(otel,"Metrics (OTel/Monitor)","","control-plane telemetry")
  Container(dash,"Dashboards","Grafana/Workbooks","render")
  Rel(dash,otel,"query")
```

## D. Components
Metric collectors (policy decision rate/latency, authz throughput, attestation status, gate
counts, PNR state), dashboard definitions (as-code), alert rules.

## E. APIs
```
GET /api/v1/dashboards/controlplane/data    # aggregated metrics (or direct Grafana)
```

## F. Event Contracts
Consumes metrics/telemetry; emits `korenet.dashboard.alert.v1` on threshold.

## G. Data Models
Metrics in Azure Monitor / Prometheus; dashboard definitions in Git (as-code).

## H. Security Controls
Dashboard access ABAC-scoped; no sensitive payloads (metrics/aggregates only); read-only.

## I. Governance Controls
Dashboards-as-code (GitOps #91); PNR arm-state prominently surfaced.

## J. Audit Controls
Dashboard definition history in Git; alert history retained.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** policy-decision + authz + PNR state panels.
**Phase 2 — Production:** attestation + gate activity; alert rules; drill-down.
**Phase 3 — Scale:** dashboards-as-code; SLO panels; correlation to incidents.
**Phase 4 — Enterprise:** multi-region + per-tenant views.

## L. Test Strategy
Panels reflect real metrics; alerts fire on threshold; access scoped; definitions reproducible from Git.

## M. Rollout Strategy
Core panels → alerts → as-code.

## N. Risk Analysis
Misleading dashboard hides an issue — **MEDIUM**.

## O. Safer Alternative
Alerts driven by raw metrics (not dashboard state); dashboards-as-code so panels are reviewed;
show data-freshness on every panel.
