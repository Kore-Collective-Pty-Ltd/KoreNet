# Rank 18 · #5 — Dynamic Risk Engine

**TITLE:** Dynamic Risk Engine
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.10

## A. Business Value
Computes a live, explainable risk score for actions/counterparties/agents that drives
adaptive controls — higher risk → more approvals, tighter limits, more scrutiny. Turns static
rules into context-aware governance, cutting both fraud loss and unnecessary friction.

## B. Technical Purpose
Aggregate signals (amount, corridor, counterparty risk #32, AML #33, agent trust #10,
anomaly #66) into a versioned risk score consumed by ABAC (#61), Approval Matrix (#25) and HITL (#27).

## C. Architecture Design
- **Control plane:** risk scoring service + feature store.
- **Data plane:** synchronous score on the decision path; async feature updates.
- **Governance:** risk bands drive quorum/limits.
- **Observability:** score distribution + drift metrics.

```mermaid
C4Component
  title Dynamic Risk Engine
  Container(re,"Risk Engine","","score = f(features)")
  ContainerDb(fs,"Feature Store","Redis+PG","live features")
  Container(cons,"Consumers","","ABAC #61 / #25 / #27")
  Rel(re,fs,"read features")
  Rel(cons,re,"score(context)")
```

## D. Components
Risk engine, feature store, model/rule registry (governed by #45), explanation generator (#44),
band configuration.

## E. APIs
```
POST /api/v1/risk/score        # context -> {score, band, contributingFactors}
GET  /api/v1/risk/factors/{id} # explanation
```

## F. Event Contracts
`korenet.risk.scored.v1`, `korenet.risk.band.breach.v1`.

## G. Data Models
```sql
CREATE TABLE risk.score (
  score_id UUID PRIMARY KEY, correlation_id UUID, subject TEXT, score NUMERIC,
  band TEXT, factors JSONB, model_version TEXT, scored_at TIMESTAMPTZ);
```

## H. Security Controls
Model/rule versions signed + registered (#45); features minimized (no raw PII in scores).

## I. Governance Controls
Band→control mapping is gated policy; score changes to model require approval + explainability.

## J. Audit Controls
Every score records model version + factors → replayable + explainable (#44); anchored.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** rule-based score from amount + corridor + sanctions/AML flags.
**Phase 2 — Production:** feature store; band→control wiring into #25/#61/#27.
**Phase 3 — Scale:** ML model (governed #45) with explanation; drift monitoring.
**Phase 4 — Enterprise:** counterparty (#32) + agent-trust (#10) + anomaly (#66) fusion; tenant models.

## L. Test Strategy
Deterministic score for fixed input; band breach raises quorum; explanation lists factors;
model-version pinning for replay.

## M. Rollout Strategy
Advisory scores → wired into approvals for non-money → money paths.

## N. Risk Analysis
Mis-scored low → under-controlled money movement — **HIGH**; model opacity — MEDIUM.

## O. Safer Alternative
Rule floor: regardless of model, hard limits + mandatory review above absolute thresholds;
model output can only *raise* controls, never lower the rule floor; full explainability required.
