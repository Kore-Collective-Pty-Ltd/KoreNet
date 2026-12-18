---
name: devbox-engineering
description: Diagnose Microsoft Dev Box, Windows App, remote desktop, identity and developer workstations.
---

# devbox-engineering
Confirm Dev Center/project/pool/box identity and authorized tenant. Compare browser and Windows App connection; correlate UTC timestamp, activity ID, error and client version with Dev Box health, Entra sign-in logs, network health and service incidents. Inspect provisioning, image, compliance, DNS and local client settings. Prefer non-destructive repair; restart only with workload impact approval. Do not reimage/delete or disable NLA/TLS/Conditional Access as a workaround. Initial test case: Windows App 0x3000064, extended 0x0; 2026-12-09 13:29:34 UTC; activity ID 3e228eca-d4f2-41d4-a149-7bd0eb430000. Root cause unverified. Validate actual reconnection.

## Authentication and execution contract
Preserve the registered Sovereign Gateway App binding and existing Entra OAuth configuration. No duplicate OAuth server. Discover actual authenticated tool schemas before use. Verify tenant, audience, scope, resource entitlement and correlation; use supported resource-specific delegated or workload identity, never forward a gateway token to another audience. On 401 distinguish token/issuer/audience/expiry; on 403 distinguish entitlement and policy; report blocked if unavailable. Never print credentials or tokens. Read-only first; changes require exact resource scope, reviewed plan, appropriate approval and rollback. Production changes require existing MQSGA/PNR gates where applicable, signed handoff and verified readback. Do not claim execution from a skill, catalogue or proposed command. No arbitrary remote shell, financial execution, or access-control bypass. Reconcile unknown outcomes before retrying.
