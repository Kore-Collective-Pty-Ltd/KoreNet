# Rank 37 · #32 — Counterparty Risk Engine

**TITLE:** Counterparty Risk Engine
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.85

## A. Business Value
Continuous, explainable risk assessment of every counterparty (creditworthiness, exposure,
jurisdiction, adverse media, historical behaviour) — informs deal qualification, limits, and
pricing. Reduces default and concentration risk.

## B. Technical Purpose
Aggregate counterparty signals into a versioned risk profile + exposure position feeding the
Dynamic Risk Engine (#5), deal qualification (#31), and limit enforcement.

## C. Architecture Design
- **Control plane:** counterparty risk service + profile store.
- **Data plane:** signal ingestion → profile; exposure aggregation.
- **Compliance:** feeds obligations + limits.
- **Observability:** exposure concentration dashboards.

```mermaid
C4Component
  title Counterparty Risk
  Container(cre,"CP Risk Engine","","profile + exposure")
  ContainerDb(prof,"Profile Store","PG","rating, limits, exposure")
  Container(sig,"Signals","","credit/media/behaviour/jurisdiction")
  Rel(sig,cre,"ingest")
  Rel(cre,prof,"update")
```

## D. Components
Risk engine, profile store, signal connectors (credit, adverse-media, internal history),
exposure aggregator, limit checker.

## E. APIs
```
GET  /api/v1/counterparties/{id}/risk       # profile + rating + exposure
POST /api/v1/counterparties/{id}/reassess
GET  /api/v1/counterparties/{id}/limits
```

## F. Event Contracts
`korenet.counterparty.reassessed.v1`, `korenet.counterparty.limit.breach.v1`.

## G. Data Models
```sql
CREATE TABLE risk.counterparty_profile (
  counterparty_id TEXT PRIMARY KEY, rating TEXT, exposure NUMERIC(38,4), limit_amount NUMERIC(38,4),
  jurisdiction TEXT, factors JSONB, model_version TEXT, updated_at TIMESTAMPTZ);
```

## H. Security Controls
Signal sources authenticated; profile classified; exposure computed with exact decimal.

## I. Governance Controls
Limit breach blocks new exposure (fail-closed); rating model governed (#45).

## J. Audit Controls
Reassessments + breaches anchored; profile history retained for audit.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** static rating + manual limits; exposure aggregation.
**Phase 2 — Production:** signal connectors; automated reassessment; limit enforcement in #31.
**Phase 3 — Scale:** adverse-media + behavioural signals; concentration analytics; feed #5.
**Phase 4 — Enterprise:** ML rating (governed #45); portfolio stress via digital twin (#99).

## L. Test Strategy
Exposure over limit blocks new deal; reassessment updates rating; exact-decimal exposure;
model version pinned.

## M. Rollout Strategy
Manual ratings/limits → signal-driven → ML rating.

## N. Risk Analysis
Stale/underestimated exposure → concentration risk — **HIGH**.

## O. Safer Alternative
Exposure computed authoritatively from settled+pending positions (not estimates); limits hard
fail-closed; model can only tighten, never loosen, hard limits.
