# Benjii Prime Control-Plane SDK (`benjii-controlplane`)

Interface-first, clean-architecture TypeScript SDK for governed multi-agent
orchestration across the KoreNet fleet. This is the **Phase 0 vertical slice** of
the Top-50 enhancement blueprint (see
[`docs/benjii-prime-top50-enhancements-blueprint.md`](../../docs/benjii-prime-top50-enhancements-blueprint.md)).

## What is implemented (compilable + tested)

| Layer | Module | Enforces |
|---|---|---|
| `core/contracts` | correlation, events, agent, errors, factory | correlationId/causationId envelope; closed event-type registry; `Result<T>` fail-closed |
| `core/ports` | hexagonal interfaces | dependency inversion; app depends only on ports |
| `application/services` | `QueryFleetService`, `RouteToAgentService` | queryFleet→getAgentStatus→routeToAgent ordering; failover; error events |
| `security` | `LickSigner` | HMAC-SHA256 seal + freshness + tamper rejection |
| `infrastructure` | `ErrorPublisher`, `SqlMcpReadClient`, `FabricProxyWriteClient` | reads-only-via-sql-mcp; writes-only-via-fabric-proxy-mcp (LICK-sealed); mapped error topics |

## Non-negotiables baked in

- `correlationId` on every context + envelope; `causationId` propagated on caused messages.
- `RouteToAgentService` calls `getAgentStatus` **before** delegating and refuses
  to route to a non-`healthy` agent (fail-closed with an error event).
- `SqlMcpReadClient` (sql-mcp, `MCP_SQL_URL`) rejects any non-`SELECT`/`WITH`
  statement and fails closed on tool errors, malformed or truncated results.
- `FabricProxyWriteClient` requires a `LickSeal` and returns `{ok:false}` (never
  fabricated success) when the proxy is unreachable.
- Errors route to `korenet-{category}-errors`; the structured log is the durable
  fallback so failures are never silently dropped.

## Develop

```bash
npm install
npm run typecheck   # tsc --noEmit (strict, exactOptionalPropertyTypes, noUncheckedIndexedAccess)
npm test            # jest (governance + LICK)
npm run build       # emit dist/
```

Concrete Azure/MCP/Graph adapters are wired at the composition root; endpoints,
tokens, and HMAC keys come from Key Vault / Workload Identity — never inline.
