# Rank 61 · #93 — Infrastructure Policy Enforcement

**TITLE:** Infrastructure Policy Enforcement
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.60

## A. Business Value
Guarantees no non-compliant infrastructure is ever provisioned or admitted — non-root
containers, resource limits, no privileged/hostNetwork, encrypted storage, required tags. The
doctrine's K8s + Bicep rules enforced automatically, not by review discipline.

## B. Technical Purpose
Enforce infra policy at two layers: pre-deploy (OPA/conftest + Azure Policy in CI/what-if) and
admission (Gatekeeper/Azure Policy add-on) — fail-closed on violations.

## C. Architecture Design
- **Control plane:** policy definitions (Rego + Azure Policy).
- **Data plane:** CI + admission enforcement.
- **Security:** dominant.
- **Governance:** infra doctrine codified.

```mermaid
C4Component
  title Infra Policy Enforcement
  Container(ci,"CI conftest + what-if","","pre-deploy")
  Container(adm,"Admission (Gatekeeper/AzPolicy)","","runtime")
  Container(pol,"Policies","Rego/AzPolicy","doctrine rules")
  Rel(ci,pol,"evaluate")
  Rel(adm,pol,"evaluate")
```

## D. Components
Infra policy set (non-root, RO-rootfs, limits, no-privileged, no-hostNetwork, encryption,
tags), conftest CI step (§6), admission controller, Azure Policy assignments, exemption workflow.

## E. APIs
```
# Policy-as-config. Runtime:
GET /api/v1/infrapolicy/violations
POST /api/v1/infrapolicy/exemptions   # gated, time-boxed
```

## F. Event Contracts
`korenet.infrapolicy.violation.v1` → `korenet-infrastructure-errors`;
`korenet.infrapolicy.admission.denied.v1`.

## G. Data Models
```sql
CREATE TABLE ops.infra_exemption (
  exemption_id UUID PRIMARY KEY, policy TEXT, target TEXT, justification TEXT,
  approved_by TEXT, expires_at TIMESTAMPTZ);
```

## H. Security Controls
Admission denies violating workloads at the cluster (defense beyond CI); exemptions time-boxed +
gated + rare.

## I. Governance Controls
Policies are governance-as-code (#22); exemption requires quorum + expiry; no permanent exemptions.

## J. Audit Controls
Violations + admissions denials + exemptions anchored; exemption expiry enforced.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** conftest CI checks for non-root + limits + no-privileged on manifests.
**Phase 2 — Production:** admission controller enforcing same; Azure Policy for infra.
**Phase 3 — Scale:** encryption/tag/network policies; exemption workflow.
**Phase 4 — Enterprise:** full CIS/AKS baseline; continuous compliance scoring.

## L. Test Strategy
Privileged pod rejected at admission; missing limits blocked in CI; exemption expires;
compliant workload passes.

## M. Rollout Strategy
CI warn → CI block → admission enforce.

## N. Risk Analysis
Admission enforcement blocks a needed emergency workload — **MEDIUM**.

## O. Safer Alternative
Time-boxed, gated exemption path (never disable policy globally); CI-block before admission-block
so violations caught earlier; audit-mode Azure Policy first to size impact.
