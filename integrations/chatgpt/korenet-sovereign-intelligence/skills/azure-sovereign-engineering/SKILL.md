---
name: azure-sovereign-engineering
description: Diagnose Azure infrastructure, Entra, identity, networking, observability, IaC and FinOps.
---

# azure-sovereign-engineering
Inventory subscription/resource group and resource IDs; check Azure Resource Health, activity logs, Monitor and KQL, DNS/private endpoints, ACR, AKS, Key Vault certificate metadata, managed identities, Functions and Logic Apps. Compare Bicep/Terraform plan against observed state; use scoped what-if and GitOps change review. Assess cost and budgets, backup and restore readiness without deleting resources. Record timestamps, correlation IDs, resource IDs and sanitized evidence.

## Authentication and execution contract
Preserve the registered Sovereign Gateway App binding and existing Entra OAuth configuration. No duplicate OAuth server. Discover actual authenticated tool schemas before use. Verify tenant, audience, scope, resource entitlement and correlation; use supported resource-specific delegated or workload identity, never forward a gateway token to another audience. On 401 distinguish token/issuer/audience/expiry; on 403 distinguish entitlement and policy; report blocked if unavailable. Never print credentials or tokens. Read-only first; changes require exact resource scope, reviewed plan, appropriate approval and rollback. Production changes require existing MQSGA/PNR gates where applicable, signed handoff and verified readback. Do not claim execution from a skill, catalogue or proposed command. No arbitrary remote shell, financial execution, or access-control bypass. Reconcile unknown outcomes before retrying.
