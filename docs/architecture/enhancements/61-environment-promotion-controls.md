# Rank 60 · #92 — Environment Promotion Controls

**TITLE:** Environment Promotion Controls
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.60

## A. Business Value
Enforces that artifacts/config move only forward through dev→staging→prod, each promotion
validated and gated — no untested change skips to prod, no prod-only snowflakes. Predictable,
auditable path to production.

## B. Technical Purpose
Model environments as an ordered promotion chain with per-stage entry criteria (tests passed,
soak time, approvals), enforced by the release pipeline (#94) + GitOps (#91).

## C. Architecture Design
- **Control plane:** promotion controller + criteria.
- **Data plane:** artifact/config promotion between env overlays.
- **Governance:** promotion gated per stage.
- **Observability:** promotion lead time + stage pass rates.

```mermaid
stateDiagram-v2
  [*] --> Dev
  Dev --> Staging: tests+scan pass
  Staging --> Prod: soak + approval (#25)
  Prod --> [*]
  note right of Prod: no skip-level promotion allowed
```

## D. Components
Promotion controller, per-stage entry criteria, soak-time monitor, approval gate (#25),
promotion ledger, skip-prevention enforcement.

## E. APIs
```
POST /api/v1/promote/{artifact}?to=staging|prod   # gated, criteria-checked
GET  /api/v1/promote/{artifact}/status
```

## F. Event Contracts
`korenet.promotion.requested.v1`, `korenet.promotion.completed.v1`,
`korenet.promotion.blocked.v1`.

## G. Data Models
```sql
CREATE TABLE ops.promotion (
  artifact TEXT, from_env TEXT, to_env TEXT, criteria_results JSONB, approved_by TEXT,
  promoted_at TIMESTAMPTZ, PRIMARY KEY(artifact, to_env, promoted_at));
```

## H. Security Controls
Same signed artifact promoted (no rebuild between envs); prod entry gated + protected.

## I. Governance Controls
Entry criteria are policy; no skip-level promotion; prod requires soak + approval.

## J. Audit Controls
Promotion ledger anchored; lead-time + pass-rate metrics for delivery governance.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** ordered chain + criteria check for dev→staging.
**Phase 2 — Production:** staging→prod with soak + approval; skip-prevention.
**Phase 3 — Scale:** all services; promotion ledger + metrics.
**Phase 4 — Enterprise:** multi-region promotion waves; automated soak analysis.

## L. Test Strategy
Skip-level promotion blocked; criteria-fail blocks; prod needs approval; same digest promoted
(no rebuild).

## M. Rollout Strategy
dev→staging → staging→prod → multi-region waves.

## N. Risk Analysis
Untested change reaches prod via skip/rebuild — **HIGH**.

## O. Safer Alternative
Promote the exact signed digest (never rebuild per env); hard skip-prevention; prod entry
criteria include soak time so regressions surface before approval.
