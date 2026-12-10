---
name: engineering-control-centre
description: Route General Benjii engineering requests to Azure, Kubernetes, Dev Box and governed execution skills.
---

# engineering-control-centre
Show menu: Azure / Kubernetes / Dev Box / Execution / Sentinel / CI-CD. Route to corresponding dedicated skill, and existing KQL, Azure Functions, Logic Apps, production-executor and master-sovereign-intelligence skills. Show per-service connection, authenticated tool catalogue, entitlement, readiness, approval and receipt independently. Use existing gateway and direct service connections only as configured; if tools absent report next action. Suggested prompts: diagnose Dev Box activity ID; audit AKS rollout; inspect Azure identity; validate executor readiness; plan governed remediation. No automatic live grants.

## Authentication and execution contract
Preserve the registered Sovereign Gateway App binding and existing Entra OAuth configuration. No duplicate OAuth server. Discover actual authenticated tool schemas before use. Verify tenant, audience, scope, resource entitlement and correlation; use supported resource-specific delegated or workload identity, never forward a gateway token to another audience. On 401 distinguish token/issuer/audience/expiry; on 403 distinguish entitlement and policy; report blocked if unavailable. Never print credentials or tokens. Read-only first; changes require exact resource scope, reviewed plan, appropriate approval and rollback. Production changes require existing MQSGA/PNR gates where applicable, signed handoff and verified readback. Do not claim execution from a skill, catalogue or proposed command. No arbitrary remote shell, financial execution, or access-control bypass. Reconcile unknown outcomes before retrying.

## Ecosystem links
For Entra, Azure SQL and Key Vault use the dedicated engineering workflows. For Devin and dynamic tool selection use devin-engineering and tool-hub-discovery. Read ../ecosystem-control-centre/SKILL.md to route application-domain requests, Missions/Campaigns, QUEST, K-ALEF and MQSGA; engineering access does not imply application or financial authority.
