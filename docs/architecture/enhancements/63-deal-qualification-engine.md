# Rank 62 · #31 — Deal Qualification Engine

**TITLE:** Deal Qualification Engine
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.60

## A. Business Value
Automatically qualifies incoming deals against eligibility criteria (product fit, counterparty
limits #32, jurisdiction, risk appetite) before consuming expensive downstream due-diligence —
focuses effort on viable deals and rejects non-starters early.

## B. Technical Purpose
Evaluate a deal at the `Screening` state (#40) against qualification rules, producing
qualified/rejected/needs-info with reasons, gating entry to due diligence (#36).

## C. Architecture Design
- **Control plane:** qualification rule engine.
- **Data plane:** deal context → qualification verdict.
- **Governance:** criteria are policy.
- **Observability:** qualification funnel metrics.

```mermaid
C4Component
  title Deal Qualification
  Container(qe,"Qualification Engine","OPA","criteria eval")
  Container(cp,"Counterparty Risk (#32)","","limits")
  Container(sm,"Deal State (#40)","","Screening gate")
  Rel(qe,cp,"limit/exposure")
  Rel(sm,qe,"qualify?")
```

## D. Components
Qualification rule engine, criteria catalog, counterparty-limit check (#32), risk-appetite
config, funnel analytics.

## E. APIs
```
POST /api/v1/deals/{id}/qualify       # -> {verdict, reasons}
GET  /api/v1/qualification/criteria
```

## F. Event Contracts
`korenet.deal.qualified.v1`, `korenet.deal.disqualified.v1`.

## G. Data Models
```sql
CREATE TABLE deals.qualification (
  deal_id UUID PRIMARY KEY, verdict TEXT, reasons JSONB, ruleset_version TEXT, at TIMESTAMPTZ);
```

## H. Security Controls
Criteria versioned + signed; verdict inputs validated; exact-decimal amounts.

## I. Governance Controls
Disqualified deals cannot advance (#40); criteria changes gated; risk-appetite owned by risk function.

## J. Audit Controls
Verdicts + reasons anchored; funnel metrics for governance review.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** rule-based eligibility (product + jurisdiction + amount band).
**Phase 2 — Production:** counterparty limit/exposure check (#32); reasons; #40 gate.
**Phase 3 — Scale:** risk-appetite config; needs-info loop; funnel analytics.
**Phase 4 — Enterprise:** ML propensity scoring (governed #45); dynamic appetite (#5).

## L. Test Strategy
Ineligible deal disqualified with reasons; over-limit counterparty rejected; qualified advances;
ruleset pinned.

## M. Rollout Strategy
Advisory → gating entry to due diligence.

## N. Risk Analysis
Wrongly qualifying an ineligible/over-limit deal wastes DD or breaches appetite — **MEDIUM**.

## O. Safer Alternative
Hard limits (#32) checked authoritatively; unknown → needs-info (not auto-qualify); criteria
changes simulated (#30) before activation.
