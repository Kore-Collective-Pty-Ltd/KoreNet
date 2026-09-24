# Rank 25 · #26 — Delegation Authority Framework

**TITLE:** Delegation Authority Framework
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.00

## A. Business Value
Lets an authority holder temporarily delegate specific approval/decision rights to a named
delegate within bounds — keeping deals moving during absence without weakening controls or
creating permanent over-grants.

## B. Technical Purpose
Model bounded, time-boxed, revocable delegation of specific authorities, honoured by the
Approval Matrix (#25) and PAA (#63), with SoD (#28) still enforced.

## C. Architecture Design
- **Control plane:** delegation registry.
- **Data plane:** approval resolution consults active delegations.
- **Governance:** delegation is itself gated.
- **Security:** delegate cannot exceed delegator's own authority.

```mermaid
C4Component
  title Delegation Framework
  Container(del,"Delegation Registry","","who->whom, scope, TTL")
  Container(am,"Approval Matrix (#25)","","resolve w/ delegations")
  Container(sod,"SoD (#28)","","still enforced")
  Rel(am,del,"active delegations")
  Rel(am,sod,"conflict check")
```

## D. Components
Delegation registry, scope validator (subset of delegator authority), expiry scheduler,
approval-resolution hook.

## E. APIs
```
POST /api/v1/delegations            # create (gated) {delegate, authorities, TTL}
POST /api/v1/delegations/{id}/revoke
GET  /api/v1/delegations/active?principal=..
```

## F. Event Contracts
`korenet.delegation.granted.v1`, `korenet.delegation.used.v1`, `korenet.delegation.revoked.v1`,
`korenet.delegation.expired.v1`.

## G. Data Models
```sql
CREATE TABLE governance.delegation (
  delegation_id UUID PRIMARY KEY, delegator_sub TEXT, delegate_sub TEXT,
  authorities TEXT[], scope JSONB, granted_at TIMESTAMPTZ, expires_at TIMESTAMPTZ,
  revoked_at TIMESTAMPTZ);
```

## H. Security Controls
Delegate authority ⊆ delegator authority (validated); no chained re-delegation by default;
auto-expiry.

## I. Governance Controls
Creating a delegation is gated (#25/#63); SoD (#28) still applies to delegate actions.

## J. Audit Controls
Grant/use/revoke/expiry anchored; delegated decisions marked as such in the audit trail.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** registry + scope-subset validation; single authority delegation.
**Phase 2 — Production:** approval-resolution hook (#25); expiry scheduler; SoD enforcement.
**Phase 3 — Scale:** multiple authorities; usage tracking; delegation dashboards.
**Phase 4 — Enterprise:** policy-bounded auto-delegation on OOO; tenant scoping.

## L. Test Strategy
Delegate cannot exceed delegator; expired delegation ignored; delegated action still SoD-checked;
revoke immediate.

## M. Rollout Strategy
Manual gated delegation → resolution integration → dashboards.

## N. Risk Analysis
Privilege creep via chained/over-broad delegation — **MEDIUM/HIGH**.

## O. Safer Alternative
No transitive delegation; scope must be explicit subset; short max TTL; high-authority
delegations require quorum to grant.
