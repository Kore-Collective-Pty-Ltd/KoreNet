# Runbook Executor

Gated, audited execution API for KoreNet state-changing operations.

## Security Model

**Every state-changing operation in KoreNet MUST go through this executor.**

1. Agent proposes a runbook with `runbookId` and parameters.
1. Agent presents the required confirmation phrase to the human operator.
1. Human types the exact phrase:

  ```text
   CONFIRM RUNBOOK EXECUTION: <runbookId>
   ```

1. Executor validates the phrase (constant-time comparison).
1. On match: emits pre-execution audit event → dispatches runbook → emits post-execution event.
1. On mismatch: emits rejection audit event → returns security error.

**No exceptions. No workarounds.**

## Tool Interface

```typescript
runbooks.execute({
  runbookId: string,           // e.g. "RB-SETTLEMENT-RETRY-001"
  parameters: Record<string, unknown>,
  confirmationPhrase: string,  // MUST equal "CONFIRM RUNBOOK EXECUTION: <runbookId>"
  correlationId?: string,      // UUID v4; auto-generated if not provided
  severity?: "LOW"|"MEDIUM"|"HIGH"|"CRITICAL"  // default: HIGH
})
```

## Audit Events

Every call publishes to `korenet-infrastructure-errors` Service Bus topic:

| Event | Trigger |
| --- | --- |
| `RUNBOOK_EXECUTION_REJECTED` | Confirmation phrase mismatch |
| `RUNBOOK_EXECUTION_AUTHORIZED` | Phrase validated, before dispatch |
| `RUNBOOK_EXECUTION_COMPLETED` | After successful dispatch |
| `RUNBOOK_EXECUTION_FAILED` | On dispatch error |

## Environment Variables

| Variable | Required | Description |
| --- | --- | --- |
| `SERVICE_BUS_NAMESPACE_FQDN` | Yes | e.g. `sb-korenet-prod.servicebus.windows.net` |
| `HEALTH_PORT` | No | Health HTTP port (default: 8080) |
| `MCP_HTTP_ENABLED` | No | Set to `true` to expose Streamable HTTP MCP at `/mcp` |
| `MCP_HTTP_STATELESS` | No | Defaults to `true`; keeps `/mcp` safe across pod restarts and non-sticky ingress/load balancers. Set to `false` only when you require stateful MCP sessions and have sticky routing. |

## Implementing Runbooks

Replace the STUB section in `src/index.ts` with your runbook backend:

```typescript
// Wire to actual runbook backend
const result = await runbookBackend.execute(runbookId, parameters, corrId);
```

Runbook definitions must be stored in a secured registry (Azure App Configuration or Key Vault), not hardcoded.

## Local Dev

```bash
npm install
SERVICE_BUS_NAMESPACE_FQDN=sb-korenet-dev.servicebus.windows.net npm run dev
```

## Real MCP Invocation (Streamable HTTP)

Use the built-in invoker to execute `runbooks.execute` via a persistent MCP client session (avoids ad-hoc HTTP session issues):

```bash
npm run invoke:runbook -- --endpoint https://mcp-runbook-executor.korenet.cloud/mcp --runbook-id RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001 --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001" --correlation-id <uuid>
```

Optional: pass runbook parameters with `--parameters-json '{"key":"value"}'`.

Stripe + BaaS KoreOne settlement rail activation runbook:

```bash
npm run invoke:runbook -- --endpoint https://mcp-runbook-executor.korenet.cloud/mcp --runbook-id RB-STRIPE-BAAS-KOREONE-SETTLEMENT-001 --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-STRIPE-BAAS-KOREONE-SETTLEMENT-001" --parameters-json '{"tenant":"korenet-global","product":"koreone","provider":"stripe","enableStripeService":true,"enableStripeCardIssuing":true,"enableSettlementRail":true,"approvedExecution":true}' --correlation-id <uuid>
```

### Endpoint Resolution Order

The invoker is production-first and resolves endpoints in this order:

1. `--endpoint`
2. first positional endpoint
3. `RUNBOOK_MCP_PRODUCTION_ENDPOINT`
4. `RUNBOOK_MCP_ENDPOINT`
5. default `https://mcp-runbook-executor.korenet.cloud/mcp`

Fallback endpoint resolves from:

1. `--fallback-endpoint`
2. `RUNBOOK_MCP_FALLBACK_ENDPOINT`
3. automatic local fallback `http://localhost:9094/mcp` (only when using default production endpoint)
