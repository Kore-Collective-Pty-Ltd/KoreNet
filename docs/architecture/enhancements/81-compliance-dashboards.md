# Rank 80 · #59 — Compliance Dashboards

**TITLE:** Compliance Dashboards
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.45

## A. Business Value
Compliance-officer view of AML/sanctions/KYC throughput, open cases, control gaps (#88),
reporting status (#46), and SLA — real-time compliance situational awareness and regulator-ready
snapshots.

## B. Technical Purpose
Render compliance data hub (#42) + monitoring (#88) into dashboards with case queues, gap
tracking, and reporting status.

## C. Architecture Design
- **Control plane:** compliance dashboard layer.
- **Data plane:** reads compliance hub (#42) + monitoring (#88).
- **Compliance:** dominant surface.

```mermaid
C4Component
  title Compliance Dashboards
  Container(hub,"Compliance Hub (#42)","","facts")
  Container(mon,"Event Compliance (#88)","","gaps")
  Container(dash,"Compliance Dashboards","","cases/SLA/gaps/reporting")
  Rel(dash,hub,"read")
  Rel(dash,mon,"gaps")
```

## D. Components
Dashboard definitions, case-queue view, control-gap tracker (#88), reporting-status (#46),
SLA panels, screening throughput.

## E. APIs
```
GET /api/v1/dashboards/compliance
GET /api/v1/dashboards/compliance/cases
```

## F. Event Contracts
Consumes compliance-domain events + gaps; emits alert on SLA/gap breach.

## G. Data Models
Reads `compliance.*` (#42/#88/#46 stores); no new primary store.

## H. Security Controls
Officer-scoped (ABAC); PII minimized in views; case detail gated.

## I. Governance Controls
Control gaps (#88) surfaced prominently; reporting deadlines tracked (#46).

## J. Audit Controls
Dashboard access logged; snapshots retained for regulator interactions.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** screening throughput + open cases.
**Phase 2 — Production:** control-gap (#88) + reporting-status (#46) panels; SLA.
**Phase 3 — Scale:** drill-down to case/evidence (#38); alerts.
**Phase 4 — Enterprise:** per-jurisdiction views; regulator live snapshot.

## L. Test Strategy
Case counts accurate; gaps surfaced; reporting status correct; officer scoping enforced.

## M. Rollout Strategy
Throughput/cases → gaps/reporting → drill-down.

## N. Risk Analysis
Missed control gap not surfaced → undetected compliance failure — **MEDIUM/HIGH**.

## O. Safer Alternative
Gaps (#88) are the headline metric (absence-of-control is prominent, not buried); figures
traceable to hub facts; SLA breaches alert independently of dashboard viewing.
