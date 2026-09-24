# Rank 94 · #78 — Context Consistency Checks

**TITLE:** Context Consistency Checks
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.05

## A. Business Value
Detects contradictions/staleness in the context an agent is about to act on (conflicting memory
entries, outdated reference data, mismatched facts) — preventing decisions made on inconsistent
information. Reliability for AI-driven actions.

## B. Technical Purpose
Validate assembled agent context for internal consistency + freshness before a decision,
flagging conflicts and blocking high-consequence actions on inconsistent context.

## C. Architecture Design
- **Control plane:** consistency checker.
- **Data plane:** validates context pre-decision.
- **Reliability/Compliance:** decision integrity.

```mermaid
sequenceDiagram
  participant Agent
  participant CC as Consistency Checker
  participant Mem as Memory (#71)
  Agent->>CC: validate(context)
  CC->>Mem: cross-check facts + freshness
  alt consistent
    CC-->>Agent: OK
  else conflict/stale
    CC-->>Agent: FLAG (block money action; require resolution)
  end
```

## D. Components
Consistency checker, conflict detector (fact contradiction), freshness validator, resolution
prompt, decision gate for high-consequence actions.

## E. APIs
```
POST /api/v1/context/validate          # context -> {consistent, conflicts, staleness}
```

## F. Event Contracts
`korenet.context.inconsistent.v1`, `korenet.context.stale.v1`.

## G. Data Models
```sql
CREATE TABLE knowledge.consistency_check (
  check_id UUID PRIMARY KEY, correlation_id UUID, conflicts JSONB, stale_refs JSONB,
  verdict TEXT, at TIMESTAMPTZ);
```

## H. Security Controls
Uses provenance (#74) for authority-based conflict resolution; no fabricated reconciliation.

## I. Governance Controls
High-consequence/money actions blocked on inconsistent context (fail-closed); conflicts require
resolution (higher-authority source wins, else escalate).

## J. Audit Controls
Consistency verdicts anchored; conflicts + resolutions logged.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** freshness check on reference data in context.
**Phase 2 — Production:** fact-conflict detection; block money actions on inconsistency.
**Phase 3 — Scale:** authority-based resolution (#74); resolution prompts.
**Phase 4 — Enterprise:** semantic consistency; multi-source reconciliation.

## L. Test Strategy
Conflicting facts flagged; stale reference caught; money action blocked on inconsistency;
higher-authority source resolves.

## M. Rollout Strategy
Freshness → conflict detection → resolution.

## N. Risk Analysis
Decision on inconsistent context → wrong outcome — **MEDIUM/HIGH**.

## O. Safer Alternative
Fail-closed on unresolved conflict for money/compliance actions (escalate, don't guess);
authority-based resolution via provenance (#74), never arbitrary pick.
