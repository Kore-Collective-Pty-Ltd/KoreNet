# Rank 39 · #48 — Legal Hold Management

**TITLE:** Legal Hold Management
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.80

## A. Business Value
Preserves data relevant to litigation, investigation, or regulatory inquiry — overriding
retention/deletion — with defensible, auditable custody. Prevents spoliation sanctions.

## B. Technical Purpose
Place scoped, versioned holds on data sets that suppress deletion (in #47) and record chain of
custody, until lawfully released.

## C. Architecture Design
- **Control plane:** hold registry + scope resolver.
- **Data plane:** hold flag consulted by retention (#47) + evidence (#41).
- **Compliance:** dominant.
- **Security:** hold placement/release gated + privileged.

```mermaid
C4Component
  title Legal Hold
  Container(hr,"Hold Registry","","scope, custodian, status")
  Container(ret,"Retention (#47)","","checks holds")
  Container(evd,"Evidence (#41)","","legal_hold flag")
  Rel(ret,hr,"held?")
  Rel(evd,hr,"held?")
```

## D. Components
Hold registry, scope resolver (matches data to holds), custody log, placement/release workflow
(gated, legal authority), notification to custodians.

## E. APIs
```
POST /api/v1/holds                    # place (gated, legal authority)
POST /api/v1/holds/{id}/release       # release (gated + justification)
GET  /api/v1/holds?dataRef=..         # holds affecting a data item
```

## F. Event Contracts
`korenet.legalhold.placed.v1`, `korenet.legalhold.released.v1`,
`korenet.legalhold.custody.event.v1`.

## G. Data Models
```sql
CREATE TABLE compliance.legal_hold (
  hold_id UUID PRIMARY KEY, matter_ref TEXT, scope JSONB, custodian_sub TEXT,
  state TEXT CHECK (state IN ('active','released')), placed_by TEXT, placed_at TIMESTAMPTZ,
  released_by TEXT, released_at TIMESTAMPTZ);
```

## H. Security Controls
Placement/release restricted to legal-authority role (ABAC #61) + gated; scope immutable while active.

## I. Governance Controls
Release requires justification + quorum; retention (#47) always defers to active hold.

## J. Audit Controls
Placement/release/custody events anchored; chain-of-custody report exportable via #43.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** hold registry + scope match; retention defers to holds.
**Phase 2 — Production:** gated placement/release; custody log; custodian notification.
**Phase 3 — Scale:** cross-store scope resolution; custody reporting (#43).
**Phase 4 — Enterprise:** e-discovery export; matter management integration.

## L. Test Strategy
Held data not deleted by #47; release requires legal role + quorum; scope match correct;
custody chain complete.

## M. Rollout Strategy
Registry + retention deferral → gated workflow → e-discovery.

## N. Risk Analysis
Premature release → spoliation; missed scope → data destroyed — **HIGH/CRITICAL**.

## O. Safer Alternative
Over-inclusive scope preferred (hold more, not less); release two-key + legal sign-off;
retention deletion always re-checks live hold status immediately before executing.
