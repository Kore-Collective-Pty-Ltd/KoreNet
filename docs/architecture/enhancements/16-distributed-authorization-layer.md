# Rank 15 · #3 — Distributed Authorization Layer

**TITLE:** Distributed Authorization Layer (DAL)
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.15

## A. Business Value
Consistent, low-latency authorization at every service edge without a central bottleneck —
scales the Policy-as-Code (#21) + ABAC (#61) decisions across the whole fleet with local
enforcement and global consistency.

## B. Technical Purpose
Distribute PDP evaluation to sidecars, keep policy + attribute data eventually consistent via
signed bundle + snapshot distribution, and expose a uniform PEP SDK.

## C. Architecture Design
- **Control plane:** bundle/snapshot distribution (from #1/#7).
- **Data plane:** per-service PEP → local PDP; Redis decision cache.
- **Security:** enforcement everywhere, deny-by-default.
- **Observability:** decision latency + cache-hit metrics per service.

```mermaid
C4Component
  title Distributed Authorization
  Container(pep,"PEP SDK","lib","in every service")
  Container(pdp,"PDP","sidecar","local eval")
  Container(dist,"Distribution","CDN/OCI","bundles + attr snapshots")
  ContainerDb(cache,"Redis","","decision cache")
  Rel(pep,pdp,"authz")
  Rel(pdp,dist,"pull bundle + snapshot")
  Rel(pdp,cache,"cache decision")
```

## D. Components
PEP SDK (.NET/Python/TS), PDP sidecar, distribution channel, decision cache, consistency
monitor (bundle/snapshot staleness).

## E. APIs
```
authorize(subject, action, resource, env) -> {allow, obligations}   # SDK
GET /health/authz    # bundle digest, snapshot version, staleness
```

## F. Event Contracts
Reuses `korenet.policy.decision.v1` (#21); adds `korenet.authz.staleness.exceeded.v1`
→ `korenet-infrastructure-errors`.

## G. Data Models
No new store; consumes policy bundle (#21) + identity/attribute snapshots (#7/#61).

## H. Security Controls
Signed bundles + snapshots; deny-by-default; staleness cap → fail-closed on money paths.

## I. Governance Controls
Uniform SDK guarantees no service hand-rolls authz; SDK adoption enforced in CI.

## J. Audit Controls
Every decision logged locally + forwarded to the audit index (§5).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** PEP SDK + PDP sidecar for 2 services.
**Phase 2 — Production:** distribution channel + snapshot sync; Redis cache.
**Phase 3 — Scale:** fleet-wide SDK adoption; consistency monitor.
**Phase 4 — Enterprise:** multi-region snapshot mirrors; regional data-residency for attributes.

## L. Test Strategy
Decision parity across services for identical input; stale snapshot → money-path deny;
cache invalidation on bundle change.

## M. Rollout Strategy
Two services → fleet, gated on SDK adoption CI check.

## N. Risk Analysis
Snapshot divergence → inconsistent decisions — **MEDIUM/HIGH**.

## O. Safer Alternative
Version-pinned snapshots with monotonic version check; reject decisions on version mismatch
for money paths; degrade-open (with alert) only for observability.
