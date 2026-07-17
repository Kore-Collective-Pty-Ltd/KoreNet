# Rank 65 · #29 — Governance Scorecards

**TITLE:** Governance Scorecards
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.55

## A. Business Value
Quantifies governance health as tracked KPIs (policy coverage, approval SLA, SoD violations,
audit completeness, exemption count) — turning governance from a qualitative claim into
measurable, trend-able metrics for leadership + regulators.

## B. Technical Purpose
Compute periodic scorecards from governance data (policy #21, approvals #25, SoD #28, audit §5,
exemptions), with targets, trends, and drill-down.

## C. Architecture Design
- **Control plane:** scorecard computation.
- **Data plane:** reads governance stores.
- **Governance:** dominant (measures itself).
- **Observability:** KPI dashboards (#58).

```mermaid
C4Component
  title Governance Scorecards
  Container(sc,"Scorecard Engine","","KPI computation")
  Container(src,"Gov data","","#21/#25/#28/#5-audit")
  Container(dash,"Gov Dashboard (#58)","","render")
  Rel(sc,src,"aggregate")
  Rel(dash,sc,"read")
```

## D. Components
Scorecard engine, KPI definitions + targets, trend calculator, drill-down, dashboard feed (#58).

## E. APIs
```
GET  /api/v1/scorecards/governance?period=..    # KPIs + targets + trend
GET  /api/v1/scorecards/governance/{kpi}/drill
```

## F. Event Contracts
`korenet.scorecard.computed.v1`, `korenet.scorecard.target.breach.v1`.

## G. Data Models
```sql
CREATE TABLE governance.scorecard (
  period TEXT, kpi TEXT, value NUMERIC, target NUMERIC, trend TEXT,
  computed_at TIMESTAMPTZ, PRIMARY KEY(period, kpi));
```

## H. Security Controls
Read-only aggregation; no raw PII in KPIs; dashboard access ABAC-scoped.

## I. Governance Controls
KPI definitions + targets governed; target breach triggers review; exemption count tracked.

## J. Audit Controls
Scorecard snapshots retained (immutable per period) for trend integrity.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** compute policy coverage + approval SLA + SoD violations.
**Phase 2 — Production:** audit completeness + exemption KPIs; targets + trend.
**Phase 3 — Scale:** drill-down; dashboard (#58); breach alerts.
**Phase 4 — Enterprise:** per-tenant/domain scorecards; regulator-facing views.

## L. Test Strategy
KPIs computed correctly from source; target breach flagged; trend accurate; snapshot immutable.

## M. Rollout Strategy
Core KPIs → full set → per-domain.

## N. Risk Analysis
Vanity metrics mask real gaps — **MEDIUM**.

## O. Safer Alternative
KPIs derived from authoritative event/audit data (not self-reported); include leading-indicator
KPIs (e.g. audit gaps) not just lagging; targets reviewed by an independent function.
