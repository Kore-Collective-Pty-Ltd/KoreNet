# Federated Benjii Prime MCP adapter

Initial read-only transport for incident #9415. Benjii Prime remains the single authority. This branch is not production-ready.

Federation acceptance gates:
- Register the adapter in the authoritative Sovereign Gateway catalogue and fleet registry; set FLEET_MCP_BENJII_PRIME_URL to the verified internal MCP endpoint.
- Use approved workload identity and validated Entra/KoreID principal propagation. The initial static adapter bearer token is a development transport control only, not sufficient federation authentication.
- Preserve Q.U.E.S.T. and LICK enforcement for any future write tools. No financial or irreversible tools in this slice.
- Verify Agent Mail recipient-bound acknowledgement, EventBus correlation, idempotency and Fabric mirroring before enabling mission writes.
- Use Azure SQL for governed reads; no new PostgreSQL dependency.
- Validate network policy, immutable image digest, authenticated MCP initialize/tools/list/tools/call, rejection of unauthorized callers, upstream error handling and exact-head CI.
- External federation requires independently verified peer identity and approved scopes.
- Deploy only through the signed production rollout; do not treat this document as evidence of deployment or acceptance.
