# Rank 70 · #88 — Event Compliance Monitoring

**TITLE:** Event Compliance Monitoring
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.55

## A. Business Value
Continuously verifies that required compliance events actually occurred (e.g. every settlement
has a screening + approval + evidence event) — detecting silent control failures the moment a
mandated event is missing. Realizes the Q.U.E.S.T. diagnostics discipline.

## B. Technical Purpose
Define expected event patterns per workflow and continuously reconcile actual event streams
against them, emitting PASS/FAIL with missing-event detection.

## C. Architecture Design
- **Control plane:** compliance monitor + expectation rules.
- **Data plane:** consumes event streams; reconciles.
- **Compliance:** dominant.
- **Observability:** control-completeness metrics.

```mermaid
sequenceDiagram
  participant SB as Event streams
  participant Mon as Compliance Monitor
  participant Rules as Expectation rules
  SB->>Mon: events (by correlationId)
  Mon->>Rules: expected pattern for workflow
  alt all present
    Mon-->>Mon: PASS
  else missing mandated event
    Mon-->>SB: korenet.compliance.control.gap.v1 (HIGH)
  end
```

## D. Components
Compliance monitor, expectation rule set (per workflow type), reconciliation engine, missing/
stale-event detector, PASS/FAIL emitter, silence detector (EventBus).

## E. APIs
```
GET  /api/v1/eventcompliance/status
GET  /api/v1/eventcompliance/gaps
POST /api/v1/eventcompliance/rules      # gated
```

## F. Event Contracts
`korenet.compliance.control.pass.v1`, `korenet.compliance.control.gap.v1`
→ `korenet-compliance-errors`.

## G. Data Models
```sql
CREATE TABLE compliance.control_check (
  check_id UUID PRIMARY KEY, workflow_type TEXT, correlation_id UUID, expected JSONB,
  observed JSONB, verdict TEXT, at TIMESTAMPTZ);
```

## H. Security Controls
Rules gated + versioned; monitor read-only over streams.

## I. Governance Controls
Control gap = fail-closed signal (blocks/holds the dependent action where wired); silence
(no events) itself an alert (EventBus silence detection).

## J. Audit Controls
Every check anchored; gaps tracked to resolution; completeness feeds scorecards (#29).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** expectation rules for settlement workflow (screening+approval+evidence present).
**Phase 2 — Production:** missing/stale detection; PASS/FAIL emit; gap alerts.
**Phase 3 — Scale:** all regulated workflows; EventBus silence detection; dashboards (#59).
**Phase 4 — Enterprise:** predictive gap detection; auto-hold on gap for money workflows.

## L. Test Strategy
Missing mandated event → gap + alert; complete workflow → PASS; silence detected; stale event
flagged.

## M. Rollout Strategy
Settlement workflow → all regulated workflows.

## N. Risk Analysis
Undetected control gap = silent compliance failure — **HIGH**.

## O. Safer Alternative
Absence-of-event treated as failure (not "no news is good news"); silence detection with
max-interval so a dead producer is caught; gaps on money workflows can auto-hold.
