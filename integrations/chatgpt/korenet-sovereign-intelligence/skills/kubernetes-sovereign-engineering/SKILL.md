---
name: kubernetes-sovereign-engineering
description: Diagnose AKS, Kubernetes, Helm, GitOps and supernode workloads.
---

# kubernetes-sovereign-engineering
Use existing kubernetes-azure-engineering skill as baseline. Validate cluster/context/namespace; inspect events, pods, workloads, endpoints, probes, HPA, resource pressure, ingress, network policies, service mesh, cert-manager, workload identity and image digests. Compare Helm ownership and desired state; render/lint, server dry-run if authorized, canary, rollout status and rollback. Never reveal Secret values. Preserve GitOps ownership and SQL/Fabric persistence constraints.

## Authentication and execution contract
Preserve the registered Sovereign Gateway App binding and existing Entra OAuth configuration. No duplicate OAuth server. Discover actual authenticated tool schemas before use. Verify tenant, audience, scope, resource entitlement and correlation; use supported resource-specific delegated or workload identity, never forward a gateway token to another audience. On 401 distinguish token/issuer/audience/expiry; on 403 distinguish entitlement and policy; report blocked if unavailable. Never print credentials or tokens. Read-only first; changes require exact resource scope, reviewed plan, appropriate approval and rollback. Production changes require existing MQSGA/PNR gates where applicable, signed handoff and verified readback. Do not claim execution from a skill, catalogue or proposed command. No arbitrary remote shell, financial execution, or access-control bypass. Reconcile unknown outcomes before retrying.
