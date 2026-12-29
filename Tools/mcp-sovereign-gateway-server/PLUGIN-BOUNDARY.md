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

This change makes permission state observable and implements a default-off signed operational execution route. It neither creates an Entra scope nor activates the route in production. Authorized identity/executor administrators must provision and independently verify the bindings.

### Disabled-by-default implementation

The gateway exposes `executor.execute` over MCP and REST, with a strict request envelope, independent verified delegated Execute scope, exact server-owned entitlement, and cryptographically checked signed approval. Only the two existing Bob Argo operational runbooks are admitted; the actual registry, PNR, nonce/replay, receipt and audit gates remain downstream. No generic tool call or arbitrary URL is accepted. The gateway sends only to Bob's new `bob_executeGatewayOperations`; that handler requires a separately configured exact workload app/client and service-principal OID plus the Entra application role `KoreNet.Bob.Execute`. The dedicated gateway principal is denied the existing legacy Bob execution tool. Responses after uncertain handoff must be reconciled with executor audit; no automatic retry.

Deployment owner checklist (all settings default absent/disabled):
- Entra admin: register and consent the delegated `KoreNet.Execute` scope and Bob application role; restrict assignments and verify issuer, audience and client bindings. Set `KORENET_EXECUTE_SCOPE_REGISTERED=true` only after verification. Existing default OAuth scopes remain Read/Write.
- Gateway: separately provision `KORENET_BOB_EXECUTE_CLIENT_ID`, `KORENET_BOB_EXECUTE_FEDERATED_TOKEN_FILE`, `KORENET_BOB_EXECUTE_ENTRA_AUDIENCE`, `KORENET_BOB_EXECUTE_CERT_FILE`, `KORENET_BOB_EXECUTE_KEY_FILE`, `KORENET_BOB_EXECUTE_CA_FILE`; keep the read identity/cert separate. Each setting is a reference or public ID, never key contents. Restrict ingress and workload federation to the reviewed binding.
- Gateway: mount a server-owned read-only `KORENET_BOB_EXECUTE_POLICY_FILE` containing version 1 and a grants array: exact tenant, operator OID, delegated client ID, runbook ID, correlation ID, canonical parameter digest, signing authority ID/role/source, trusted public verification key, and expiry. No user-supplied policy or default grants. The independently approved release operator and signing owner must provision each grant; a gateway token or chat confirmation cannot grant itself entitlement.
- Bob: provision `BOB_GATEWAY_EXECUTION_CLIENT_ID` and `BOB_GATEWAY_EXECUTION_PRINCIPAL_OID`, verified against the distinct gateway workload and the dedicated application role. Verify per-request identity and deny the gateway principal on legacy execution.
- Verify current release, exact approved runbook coverage, immutable rollback, PNR and independent release approvals. Only after CI, security review, staged cross-service caller isolation and signed rejection/receipt testing, enable `BOB_GATEWAY_EXECUTION_ENABLED=true` then `KORENET_BOB_EXECUTE_ENABLED=true`. The flags do not themselves prove operational readiness; keep them false if any control is missing.
- Reconnect the authorized client with explicitly requested Execute scope, confirm live tool discovery, and use a valid independently signed non-financial operation. Verify deployment/receipt and source correlation independently before reporting completion. Never use real payment or arbitrary production mutation as a test.

### ChatGPT Entra edge activation

The ChatGPT-facing edge adds an independent, closed-by-default `OPERATIONAL_EXECUTION` tier that cannot classify any other tool. It never forwards executor.execute with the installation bearer. For a single request, it preserves the original nested signed correlation and obtains a user-bound OBO token for the canonical HTTPS gateway, explicitly requesting `KoreNet.Execute`.

The Entra administrator must approve the edge application's delegated permission to the gateway Execute scope and validate consent, subject binding and OBO token audience. Set `EXECUTION_GATEWAY_CLIENT_ID` to the verified gateway app ID. Keep `CHATGPT_OPERATIONAL_EXECUTION_ENABLED` false and the edge policy tier unexposed until reviewed deployment and staged caller-bound integration tests pass. Enable both only in a separately approved policy/deployment revision after gateway and Bob execution bindings, signed exact grants, PNR and rollback verification. The edge scope is not an operator grant; the gateway separately verifies the Entra user/client, scope, exact entitlement and signed request. No financial or generic proxy tier is opened.

Current production executor activity is not established by CI or a healthy readiness probe. A verified receipt for an authorized non-financial runbook remains mandatory.
