# Rank 12 · #4 — Zero Trust Control Plane

**TITLE:** Zero Trust Control Plane
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.30

## A. Business Value
Removes implicit trust between fleet components — every call is authenticated, authorized,
encrypted, and logged, regardless of network position. Contains blast radius of any single
compromised agent or pod.

## B. Technical Purpose
Enforce mTLS + per-request authz (ABAC #61) + identity attestation (#7) on all
service-to-service and agent-to-service traffic, with continuous verification.

## C. Architecture Design
- **Control plane:** dominant — becomes the trust broker.
- **Data plane:** service mesh (mTLS) + PDP sidecars on every hop.
- **Security:** dominant.
- **Observability:** per-call authz decision + mTLS handshake metrics.

```mermaid
C4Component
  title Zero Trust Enforcement
  Container(mesh,"Service Mesh","mTLS v1.3","per-pod identity")
  Container(pdp,"OPA PDP","sidecar","per-request authz (#61)")
  Container(reg,"Identity Registry","","attestation (#7)")
  Rel(mesh,pdp,"authz each request")
  Rel(pdp,reg,"verify subject")
```

## D. Components
Service mesh (mTLS, SPIFFE-style workload identity), per-request authz sidecars,
attestation hooks, network policy (default-deny), continuous re-verification.

## E. APIs
No new business API; contract: every inbound request presents a valid client cert + JWT and
is authz-checked; every outbound call is mTLS.

## F. Event Contracts
`korenet.zt.access.denied.v1` → `korenet-vault-errors` (auth category).

## G. Data Models
Reuses `identity.agent` (#7) + `governance.policy_decision` (#21). Adds network-policy
config (declarative, in Git).

## H. Security Controls
Default-deny NetworkPolicy; mTLS v1.3 min; short-lived workload certs auto-rotated;
no `hostNetwork`, no privileged pods.

## I. Governance Controls
Mesh + network policy are GitOps-managed (#91); changes gated + reviewed.

## J. Audit Controls
Every allow/deny logged with correlationId; denied access alerts Sentinel.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** mTLS between two core services; default-deny NetworkPolicy in one namespace.
**Phase 2 — Production:** mesh-wide mTLS; per-request authz sidecars (reuse #21/#61).
**Phase 3 — Scale:** cert auto-rotation; continuous re-verification; all namespaces.
**Phase 4 — Enterprise:** cross-cluster / multi-region trust federation.

## L. Test Strategy
Non-mTLS call rejected; expired cert rejected; unauthorized service→service call denied;
NetworkPolicy blocks lateral movement (chaos test).

## M. Rollout Strategy
Permissive mTLS (allow plaintext) → strict mTLS → per-request authz enforce, namespace by namespace.

## N. Risk Analysis
Strict mTLS breaks legacy pods lacking certs — **HIGH** (outage risk).

## O. Safer Alternative
Permissive→strict staged migration per namespace; certificate readiness probe gates the
strict cutover; degrade-open with alert only on observability paths.
