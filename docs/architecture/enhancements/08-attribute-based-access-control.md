# Rank 07 · #61 — Attribute-Based Access Control (ABAC)

**TITLE:** Attribute-Based Access Control Layer
**PRIORITY:** P0.
**TIER:** T0 · **Composite:** 4.35

## A. Business Value
Fine-grained, context-aware access decisions (subject × action × resource × environment)
that RBAC alone cannot express — e.g. "agent X may read settlement totals for corridor Y
only during an armed window from an in-cluster identity". Reduces over-privilege.

## B. Technical Purpose
Evaluate access as a policy function of attributes sourced from the Agent Identity Registry
(#7), request context, resource tags, and environment (PNR arm-state, time, region), served
through the Policy-as-Code Engine (#21).

## C. Architecture Design
- **Control plane:** ABAC policy set within the OPA bundle; attribute providers.
- **Data plane:** every service authz call passes attributes to the local PDP.
- **Security:** dominant — least-privilege enforcement.
- **Compliance:** decisions carry the attribute snapshot for audit.

```mermaid
C4Component
  title ABAC Decision Flow
  Container(svc,"Service","","PEP")
  Container(pdp,"OPA PDP","sidecar","ABAC policy")
  Container(reg,"Identity Registry","","subject attrs (#7)")
  Container(pnr,"PNR","","env: arm-state")
  Rel(svc,pdp,"authz(subject,action,resource,env)")
  Rel(pdp,reg,"subject attrs (cached)")
  Rel(pdp,pnr,"env attrs (cached)")
```

## D. Components
ABAC Rego policy package, attribute providers (identity, resource-tag, environment/PNR),
attribute cache with max-staleness, PEP helper library.

## E. APIs
```
POST /v1/data/korenet/abac/allow   # OPA data API (localhost)
GET  /api/v1/abac/attributes/{subjectId}   # attribute inspection (audit)
```

## F. Event Contracts
Reuses `korenet.policy.decision.v1` (#21) with `policyPath = korenet/abac/allow` and an
`attributes` block.

## G. Data Models
```sql
CREATE TABLE identity.resource_tag (
  resource_urn TEXT PRIMARY KEY, tags JSONB NOT NULL, owner_sub TEXT, classification TEXT);
```
Subject attributes come from `identity.agent` / `identity.agent_tool_grant` (#7).

## H. Security Controls
Deny-by-default; environment attributes (arm-state) fetched fail-closed for money paths;
attribute staleness bound enforced.

## I. Governance Controls
ABAC policies versioned + gated like all Policy-as-Code; classification tags govern data access.

## J. Audit Controls
Decision log records the full attribute snapshot hash → deterministic replay.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** ABAC Rego package + identity attribute provider; enforce on one sensitive read (settlement totals).
**Phase 2 — Production:** resource-tag + environment (PNR) providers; enforce on all reads.
**Phase 3 — Scale:** attribute caching; extend to write authorization (alongside runbook gate).
**Phase 4 — Enterprise:** tenant + corridor attribute dimensions; classification-driven data zones (#76).

## L. Test Strategy
Matrix of subject/action/resource/env combos with expected allow/deny; stale-attribute →
money-path deny; missing attribute → deny.

## M. Rollout Strategy
Shadow (log allow/deny) → enforce reads → enforce writes.

## N. Risk Analysis
Attribute provider outage → broad denial — **MEDIUM/HIGH**.

## O. Safer Alternative
Cached signed attribute snapshots with max-staleness; degrade-open with alert on read-only
observability, fail-closed on money/settlement.
