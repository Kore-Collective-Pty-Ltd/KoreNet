# Rank 79 · #58 — Governance Dashboards

**TITLE:** Governance Dashboards
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.45

## A. Business Value
Leadership + governance-committee view of governance posture — scorecards (#29), approval SLAs,
SoD violations, policy coverage, exemptions, delegation activity — enabling oversight and
board-level reporting on control effectiveness.

## B. Technical Purpose
Render governance scorecards (#29) + governance-event trends into role-appropriate dashboards
with period comparison and export.

## C. Architecture Design
- **Control plane:** governance dashboard layer.
- **Data plane:** reads scorecards + governance events.
- **Governance:** dominant reporting surface.

```mermaid
C4Component
  title Governance Dashboards
  Container(sc,"Scorecards (#29)","","KPIs")
  Container(dash,"Gov Dashboards","","board/committee views")
  Rel(dash,sc,"read KPIs + trends")
```

## D. Components
Dashboard definitions, scorecard feed (#29), governance-event aggregations, period comparison,
export (board pack).

## E. APIs
```
GET /api/v1/dashboards/governance?period=..&audience=board|committee|ops
POST /api/v1/dashboards/governance/export     # board pack (gated)
```

## F. Event Contracts
Consumes scorecard + governance events; emits `korenet.dashboard.export.v1`.

## G. Data Models
Reads `governance.scorecard` (#29) + governance-event aggregates; export index reused from #43.

## H. Security Controls
Audience-scoped views (ABAC); board pack export gated; aggregates only (no PII).

## I. Governance Controls
Metrics from authoritative sources (#29); export approved before distribution.

## J. Audit Controls
Board pack exports anchored; dashboard definitions in Git.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** committee view of core scorecard KPIs.
**Phase 2 — Production:** trends + period comparison; audience scoping.
**Phase 3 — Scale:** board pack export; governance-event drill-down.
**Phase 4 — Enterprise:** per-domain/tenant governance views; regulator packs.

## L. Test Strategy
KPIs match #29; audience scoping enforced; export gated + accurate; trends correct.

## M. Rollout Strategy
Committee → board → regulator.

## N. Risk Analysis
Board decisions on inaccurate/incomplete metrics — **MEDIUM/HIGH**.

## O. Safer Alternative
All figures traceable to source data (#29/audit index); include completeness/freshness caveats;
export requires governance sign-off.
