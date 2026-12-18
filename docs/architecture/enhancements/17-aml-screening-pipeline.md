# Rank 16 · #33 — AML Screening Pipeline

**TITLE:** Anti-Money-Laundering (AML) Screening Pipeline
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.15

## A. Business Value
Automated, auditable AML risk screening on every counterparty and transaction — satisfies
FATF 40, SARB, FCA obligations; blocks prohibited flows before settlement; produces
SAR/STR-ready evidence. Reduces regulatory exposure and manual review load.

## B. Technical Purpose
Event-driven screening that scores parties/transactions against typologies (structuring,
layering, velocity), watchlists, and behavioural baselines, emitting a gated decision.

## C. Architecture Design
- **Control plane:** screening orchestrator.
- **Data plane:** transaction/party events → scoring → decision + case.
- **Compliance:** dominant.
- **Security:** results classified; PII minimized.
- **Observability:** screening latency, hit-rate, false-positive rate.

```mermaid
sequenceDiagram
  participant Deal as Deal Pipeline
  participant AML as AML Pipeline
  participant WL as Watchlist/Sanctions (#34)
  participant Case as Case Mgmt
  Deal->>AML: screen(party, txn, correlationId)
  AML->>WL: match(party)
  AML-->>AML: typology + behavioural scoring
  alt clear
    AML-->>Deal: CLEARED (evidenced)
  else risk
    AML->>Case: open case (HITL #27)
    AML-->>Deal: HOLD
  end
```

## D. Components
Screening orchestrator, typology rule engine, behavioural scorer, watchlist connector (#34),
case management, SAR/STR evidence generator.

## E. APIs
```
POST /api/v1/aml/screen              # party+txn -> {score, decision, caseId?}
GET  /api/v1/aml/cases/{id}
POST /api/v1/aml/cases/{id}/disposition   # analyst decision (gated, HITL)
```

## F. Event Contracts
`korenet.aml.screened.v1`, `korenet.aml.hold.v1`, `korenet.aml.case.opened.v1`,
`korenet.aml.sar.filed.v1` → compliance topic.

## G. Data Models
```sql
CREATE TABLE compliance.aml_screening (
  screening_id UUID PRIMARY KEY, correlation_id UUID, party_ref TEXT, txn_ref TEXT,
  score NUMERIC, decision TEXT CHECK (decision IN ('CLEARED','HOLD','ESCALATED')),
  typologies JSONB, screened_at TIMESTAMPTZ);
CREATE TABLE compliance.aml_case (
  case_id UUID PRIMARY KEY, screening_id UUID, state TEXT, analyst_sub TEXT,
  disposition TEXT, opened_at TIMESTAMPTZ, closed_at TIMESTAMPTZ);
```

## H. Security Controls
PII fields tokenized/classified; case access ABAC-gated; watchlist data encrypted at rest.

## I. Governance Controls
HOLD is fail-closed (no settlement proceeds on HOLD); disposition requires analyst + SoD.

## J. Audit Controls
Every screening + disposition anchored (#70) → evidence fabric (#41); SAR filing evidenced.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** watchlist match + basic threshold scoring on party screening.
**Phase 2 — Production:** typology rules (structuring/velocity); case management + HITL.
**Phase 3 — Scale:** behavioural baselines; ML risk model (governed via #45); SAR generator.
**Phase 4 — Enterprise:** cross-corridor typologies; regulator-specific reporting (#46).

## L. Test Strategy
Known-bad party → HOLD; clean party → CLEARED; structuring pattern detected; disposition
requires distinct analyst; settlement blocked while HOLD.

## M. Rollout Strategy
Shadow scoring (log, don't block) → advisory HOLD → enforcing HOLD on money paths.

## N. Risk Analysis
False negative lets illicit flow settle — **CRITICAL**; false positive stalls legit deal — MEDIUM.

## O. Safer Alternative
Fail-closed: screening system unavailable → HOLD (never auto-clear); tunable thresholds with
mandatory human review above risk band; model changes governed by #45.
