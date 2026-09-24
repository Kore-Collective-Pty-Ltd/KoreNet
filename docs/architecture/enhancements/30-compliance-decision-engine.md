# Rank 29 · #23 — Compliance Decision Engine

**TITLE:** Compliance Decision Engine
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.95

## A. Business Value
Centralizes "is this action compliant?" into one explainable, versioned engine that maps
actions to obligations (AML/sanctions/KYC/jurisdiction) and returns a compliant/non-compliant
verdict with reasons — consistent compliance judgment across every pipeline.

## B. Technical Purpose
Evaluate an action against the applicable regulatory obligations (from Regulatory Mapping #24)
via Policy-as-Code (#21), aggregating sub-checks (#33/#34/#37/#50) into one verdict.

## C. Architecture Design
- **Control plane:** decision engine (Rego package + orchestration).
- **Data plane:** synchronous verdict on the deal/action path.
- **Compliance:** dominant.
- **Observability:** verdict distribution + obligation-hit rates.

```mermaid
C4Component
  title Compliance Decision Engine
  Container(cde,"Decision Engine","OPA + orchestration","verdict + reasons")
  Container(map,"Reg Mapping (#24)","","applicable obligations")
  Container(subs,"Sub-checks","","AML/Sanctions/KYC/X-border")
  Rel(cde,map,"obligations")
  Rel(cde,subs,"aggregate results")
```

## D. Components
Decision engine, obligation resolver (#24), sub-check aggregator, explanation generator (#44),
verdict cache.

## E. APIs
```
POST /api/v1/compliance/decide     # action+context -> {verdict, obligations, reasons}
GET  /api/v1/compliance/decisions/{id}
```

## F. Event Contracts
`korenet.compliance.decided.v1`, `korenet.compliance.violation.v1` → compliance topic.

## G. Data Models
```sql
CREATE TABLE compliance.decision (
  decision_id UUID PRIMARY KEY, correlation_id UUID, action TEXT, verdict TEXT,
  obligations JSONB, reasons JSONB, ruleset_version TEXT, decided_at TIMESTAMPTZ);
```

## H. Security Controls
Ruleset versioned + signed; verdict inputs classified; deny-by-default on unknown obligation.

## I. Governance Controls
Non-compliant → hard block (fail-closed); ruleset changes gated + explainable.

## J. Audit Controls
Verdict + reasons + ruleset version anchored → replayable; feeds evidence fabric (#41).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** aggregate sanctions+AML into a single verdict for payments.
**Phase 2 — Production:** obligation resolver (#24); explanation; block gate.
**Phase 3 — Scale:** KYC + cross-border obligations; verdict cache; all deal types.
**Phase 4 — Enterprise:** jurisdiction-specific rulesets; simulation (#30) before ruleset change.

## L. Test Strategy
Known non-compliant → block + reasons; compliant → pass; ruleset version pinned; unknown
obligation → deny.

## M. Rollout Strategy
Advisory verdict → enforcing on money paths per obligation set.

## N. Risk Analysis
Missing an applicable obligation → non-compliant action allowed — **HIGH**.

## O. Safer Alternative
Obligation resolver fails closed (unknown jurisdiction → most-restrictive set); ruleset
changes require simulation diff + quorum.
