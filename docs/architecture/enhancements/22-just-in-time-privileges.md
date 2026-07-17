# Rank 21 · #62 — Just-In-Time Privileges

**TITLE:** Just-In-Time (JIT) Privilege Elevation
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.05

## A. Business Value
Eliminates standing privilege — access is granted only for a bounded window, for a specific
task, after approval, and auto-revoked. Shrinks the attack surface and satisfies
least-privilege audit requirements.

## B. Technical Purpose
Issue time-boxed, scoped role bindings (Azure RBAC / KV access / tool grants) on demand,
tied to PAA (#63) and auto-expiring.

## C. Architecture Design
- **Control plane:** JIT broker.
- **Data plane:** temporary role assignments issued + revoked.
- **Security:** dominant.
- **Observability:** active-elevation inventory + expiry tracking.

```mermaid
sequenceDiagram
  participant U as Requester
  participant JIT as JIT Broker
  participant PAA as #63
  participant AAD as Entra RBAC / KV
  U->>JIT: request(role, scope, duration, justification)
  JIT->>PAA: approval
  PAA-->>JIT: approved
  JIT->>AAD: create scoped assignment (TTL)
  Note over JIT,AAD: timer auto-revokes at expiry
```

## D. Components
JIT broker, elevation catalog, Entra/KV binding issuer + revoker, expiry scheduler,
active-elevation inventory.

## E. APIs
```
POST /api/v1/jit/requests             # request elevation
POST /api/v1/jit/requests/{id}/grant  # after PAA approval -> issue binding
GET  /api/v1/jit/active               # current elevations + expiry
POST /api/v1/jit/revoke/{id}          # early revoke
```

## F. Event Contracts
`korenet.jit.granted.v1`, `korenet.jit.expired.v1`, `korenet.jit.revoked.v1`.

## G. Data Models
```sql
CREATE TABLE security.jit_elevation (
  elevation_id UUID PRIMARY KEY, requester_sub TEXT, role TEXT, scope TEXT,
  justification TEXT, granted_at TIMESTAMPTZ, expires_at TIMESTAMPTZ, revoked_at TIMESTAMPTZ);
```

## H. Security Controls
Bindings scoped to minimum resource; auto-revoke guaranteed even if service restarts
(reconciler re-checks expiry); no permanent elevation via JIT.

## I. Governance Controls
Elevation catalog is gated policy; high-privilege roles require quorum (#25).

## J. Audit Controls
Every grant/expiry/revoke anchored (#70); dangling-elevation detector alerts.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** JIT for KV secret-reader role, single approver, fixed TTL.
**Phase 2 — Production:** PAA (#63) integration; Entra scoped assignments; auto-revoke scheduler.
**Phase 3 — Scale:** elevation catalog; reconciler for orphaned bindings; tool-grant JIT (#7).
**Phase 4 — Enterprise:** risk-adaptive TTL (#5); break-glass with higher quorum.

## L. Test Strategy
Binding auto-revoked at TTL; reconciler catches orphan after crash; unapproved request → no
binding; scope cannot exceed catalog.

## M. Rollout Strategy
KV reader → deploy roles → payment-adjacent roles.

## N. Risk Analysis
Failed revocation leaves standing privilege — **HIGH**.

## O. Safer Alternative
Independent reconciler continuously enforces expiry (defense-in-depth vs the timer);
short default TTL; deny renewal-stacking without fresh approval.
