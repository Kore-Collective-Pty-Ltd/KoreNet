# Sovereign Gateway plugin boundary

The standalone Sovereign Gateway owns the canonical MCP endpoint `https://mcp-sovereign.korenet.cloud/mcp`. Sovereign Intelligence, Node Desk/USETTL, Omega777 GO LIVE and other clients consume it; they do not own its runtime or authorization policy.

## Migration contract

- Preserve Entra OAuth, existing scopes, KorePassport entitlement checks, signed approvals and server-side authorization. Never assume that a client app binding transfers an authenticated session.
- Keep existing consumer MCP declarations until host-level discovery and independent authentication are verified for each consumer. Remove redundant aliases only after testing; retain rollback releases.
- KoreRouter selects permitted routes, KoreOrchestrator coordinates workflows, KoreID/KorePassport verifies identity and entitlements. Node Desk applies explicit settlement combination policy; no fallback bypasses that policy.
- Preserve existing USETTL registry staging and deployment gates.

## Acceptance gates (not yet verified by this document)

1. Standalone plugin discovery and authenticated MCP initialize/tools/list.
2. Independent consumer app binding and OAuth tests, including expired token and denied entitlement.
3. Tool inventory comparison and read-only Fabric/executor checks before and after alias removal.
4. Node Desk combination-policy positive and negative tests; no financial execution during validation.
5. CI, reviewed merge, deployment and post-deployment verification. Roll back on regression.

This document defines the migration boundary; it does not assert that plugin publication, alias removal or production deployment has occurred.

## Explicit Read / Write / Execute rollout contract

- Read: existing delegated `KoreNet.Read` scope; each endpoint still applies its resource policy.
- Write: existing delegated `KoreNet.Write` scope; preserve per-operation entitlements, confirmation, idempotency and audit requirements.
- Execute: **not enabled in the current gateway**. Proposed separate delegated `KoreNet.Execute` permission is not evidence of an existing Entra registration. Do not publish or request this scope by default before the Entra administrator provisions and verifies it, restricts delegated consent to the approved client/operators, and reviews permission assignments. The gateway must independently verify the signed delegated identity and runbook/resource entitlement; a shared bearer, read credential, service role, scope string, or operator chat message is insufficient.
- Provision an independent gateway-owned execution identity and mTLS binding restricted to the approved Bob execution contract. Do not upgrade or reuse the readiness identity/certificate. Bob/executor owners must verify downstream caller binding, registry and signed immutable approval (runbook, parameters, nonce, correlation, expiry), applicable PNR and independent release gates, bounded operation, durable audit/idempotency and rollback. No generic proxy or arbitrary command execution.
- Initially restrict execution to separately reviewed non-financial operational runbooks already registered by Bob. Fleet activation and infrastructure deployment require an exact authorized runbook; registry presence alone does not establish that these tasks are covered. No financial execution via this change.
- Require CI, independently approved deployment, host tool discovery and positive/negative entitlement tests before enabling execution. Reconcile the original correlation against authenticated audit and resource state; do not retry an unknown outcome.
- `executor.requirements` reports exact validated caller scope presence and explicit execution state without returning raw claims or inferring a live entitlement. All three mode names are informational until their respective runtime checks pass.

This change makes permission state observable; it neither creates an Entra scope nor activates a production execution route. The authorized identity and executor administrators must do those separately.
