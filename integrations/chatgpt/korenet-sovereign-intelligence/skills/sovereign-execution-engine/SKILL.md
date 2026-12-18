---
name: sovereign-execution-engine
description: Coordinate governed Azure, Kubernetes, Dev Box and CI/CD execution with existing executor and signed runbooks.
---

# sovereign-execution-engine
Use production-executor skill first; check executor.requirements and executor.readiness only when exposed. Discover reviewed resource-scoped tools. Prepare PowerShell/Bash/az/kubectl/Helm commands as operator-reviewed plans, not arbitrary remote execution. Use approved GitHub Actions and runbook interfaces, immutable digest, idempotency key, preflight, dry-run, scoped approval, checkpoint, rollback and receipt. Distinguish transport readiness, entitlement, signed approval, execution and verification. Existing Bob readiness is read-only; do not invent write endpoints. General Benjii coordinates verified agents; durable missions require a real worker and checkpoint store.

## Authentication and execution contract
Preserve the registered Sovereign Gateway App binding and existing Entra OAuth configuration. No duplicate OAuth server. Discover actual authenticated tool schemas before use. Verify tenant, audience, scope, resource entitlement and correlation; use supported resource-specific delegated or workload identity, never forward a gateway token to another audience. On 401 distinguish token/issuer/audience/expiry; on 403 distinguish entitlement and policy; report blocked if unavailable. Never print credentials or tokens. Read-only first; changes require exact resource scope, reviewed plan, appropriate approval and rollback. Production changes require existing MQSGA/PNR gates where applicable, signed handoff and verified readback. Do not claim execution from a skill, catalogue or proposed command. No arbitrary remote shell, financial execution, or access-control bypass. Reconcile unknown outcomes before retrying.
