# Runbook Executor

Gated, audited execution API for KoreNet state-changing operations.

## Ledger Freeze Registration

`RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001` is catalog-registered as
`PENDING_IMPLEMENTATION`, hard-disabled and non-executable. Its
[specification](../../config/runbooks/RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001.yaml)
and [pinned SQL](ledger-freeze.sql) are packaged as inert assets, not executed
on startup. This registration does not publish or dispatch the candidate
migration runtime. It does not grant authority, change ledger state, or prove
Azure acceptance. No environment switch can enable this entry.

Execution integration requires a separately reviewed change after authoritative
evidence wiring, an approved RS256 issuer binding, Azure acceptance, role
separation, recovery and quiescence review. Image publication and governed
rollout are separate from local catalog registration; live registration must
be verified from the deployed executor catalog.

## Security Model

**Every state-changing operation in KoreNet MUST go through this executor.**

1. Agent proposes a runbook with `runbookId`, parameters and correlation ID.
1. An enabled trusted authority signs a short-lived RS256 approval envelope bound to the runbook, correlation ID and canonical parameter hash.
1. The executor verifies authority, role, source channel, signature, lifetime and context, then atomically persists the accepted approval with durable nonce consumption.
1. Agent presents the required confirmation phrase to the human operator.
1. Human types the exact phrase:

  ```text
   CONFIRM RUNBOOK EXECUTION: <runbookId>
   ```

1. Executor validates the phrase using a constant-time comparison, evaluates the change freeze and performs PNR preflight.
1. On match: emits pre-execution audit event → dispatches runbook → emits post-execution event.
1. On mismatch: emits rejection audit event → returns security error.

**No exceptions. No workarounds.**

## Tool Interface

```typescript
runbooks_execute({
  runbookId: string,           // e.g. "RB-SETTLEMENT-RETRY-001"
  parameters: Record<string, unknown>,
  confirmationPhrase: string,  // MUST equal "CONFIRM RUNBOOK EXECUTION: <runbookId>"
  correlationId?: string,      // UUID v4; auto-generated if not provided
  severity?: "LOW"|"MEDIUM"|"HIGH"|"CRITICAL", // default: HIGH
  approvalEnvelope: {
    version: 1,
    algorithm: "RS256",
    authorityId: string,
    authorityRole: string,
    sourceChannel: string,
    runbookId: string,
    correlationId: string,
    parametersSha256: string,
    nonce: string,
    issuedAt: string,
    expiresAt: string,
    signature: string
  }
})

runbooks_getAuthorityProvenance({
  requestCorrelationId: string,    // UUID for the read and its audit event
  approvalCorrelationId?: string,
  runbookId?: string,
  authorityId?: string,
  limit?: number                   // 1..100, default 50
})
```

`runbooks_getAuthorityProvenance` is read-only. It returns bounded accepted-approval records with integrity status and cannot approve or execute a runbook. Records contain irreversible nonce/parameter/envelope hashes, not the raw nonce or parameter payload.

## Audit Events

Every call publishes to `korenet-infrastructure-errors` Service Bus topic:

| Event | Trigger |
| --- | --- |
| `RUNBOOK_EXECUTION_REJECTED` | Confirmation phrase mismatch |
| `RUNBOOK_EXECUTION_AUTHORIZED` | Phrase validated, before dispatch |
| `RUNBOOK_EXECUTION_COMPLETED` | After successful dispatch |
| `RUNBOOK_EXECUTION_FAILED` | On dispatch error |
| `AUTHORITY_PROVENANCE_QUERIED` | Successful bounded provenance read |
| `AUTHORITY_PROVENANCE_QUERY_FAILED` | Provenance read failure |

## Environment Variables

| Variable | Required | Description |
| --- | --- | --- |
| `SERVICE_BUS_NAMESPACE_FQDN` | Yes | e.g. `sb-korenet-prod.servicebus.windows.net` |
| `KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON` | Yes | Enabled authority IDs, roles, channels, algorithms and RS256 public keys. Source through governed configuration; do not embed private keys. |
| `KORENET_APPROVAL_NONCE_TABLE_ENDPOINT` | Yes | Azure Table HTTPS endpoint used for atomic nonce consumption and accepted-approval provenance. |
| `KORENET_APPROVAL_NONCE_TABLE_NAME` | Yes | Azure Table name for approval provenance records. |
| `KORENET_APPROVAL_RECEIPT_KEY_ID` | Yes | Versioned Azure Key Vault RSA key URL used through Workload Identity to sign `APPROVAL_ACCEPTANCE_RECEIPT` records. The Phase 0 Bicep output `receiptSigningKeyId` supplies this non-secret value. |
| `HEALTH_PORT` | No | Health HTTP port (default: 8080) |
| `MCP_HTTP_ENABLED` | No | Set to `true` to expose Streamable HTTP MCP at `/mcp` |
| `MCP_HTTP_STATELESS` | No | Defaults to `true`; keeps `/mcp` safe across pod restarts and non-sticky ingress/load balancers. Set to `false` only when you require stateful MCP sessions and have sticky routing. |

## Implementing Runbooks

Register new runbooks through the existing dispatcher and preserve every gate: signed approval, durable replay protection, confirmation phrase, change freeze, PNR preflight, execution-intent policy and audit events. Runbook-specific secrets must come from Key Vault through Workload Identity and must never be embedded in source or manifests.

### Vector Zulu proposal preflight

`RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1` retains its legacy adapter ID but is verification-only. It confirms that the durable proposal remains `PENDING_APPROVAL`, validates complete beneficiary and rail instructions, and returns `VERIFIED_PENDING_RAIL_ADAPTER`. It never calls a payment, settlement, ledger, blockchain, or bank execution API.

Required parameters are `transferId`, `uetr`, decimal-string `amount`, `currency`, `expectedStatus`, `expectedMovementStatus`, `beneficiaryInstruction`, `railInstruction`, and a context-bound `executionIntentObject` with:

```json
{
  "runbookId": "RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1",
  "transferId": "VZ-PROP-...",
  "requestedAction": "VERIFY_PROPOSAL_AND_INSTRUCTIONS",
  "verificationOnly": true
}
```

The RS256 approval envelope must be generated after the complete parameter object is finalized because its `parametersSha256` binds the exact canonical parameters. The beneficiary account reference is never emitted in the result; only its SHA-256 fingerprint enters audit evidence. Actual movement requires a separately registered rail-specific adapter and a separate Tier-2 approval.

The Phase 0 infrastructure template creates a dedicated non-exportable 3072-bit RSA receipt key and grants the executor identity key-scoped `Key Vault Crypto User`. Deployment automation must place the template's versioned `receiptSigningKeyId` output in the required `runbook-executor-crypto-config` ConfigMap key `approval-receipt-key-id`. The URI is not secret; the private key never leaves Key Vault. Missing configuration prevents pod startup, and receipt-signing failure rejects approval before nonce consumption.

## Local Dev

```bash
npm install
SERVICE_BUS_NAMESPACE_FQDN=sb-korenet-dev.servicebus.windows.net npm run dev
```

## Real MCP Invocation (Streamable HTTP)

Use the built-in invoker to execute `runbooks_execute` via a persistent MCP client session (avoids ad-hoc HTTP session issues):

```bash
npm run invoke:runbook -- --endpoint https://mcp-runbook-executor.korenet.cloud/mcp --runbook-id RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001 --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001" --correlation-id <uuid> --approval-envelope-file <approved-envelope.json>
```

Optional: pass runbook parameters with `--parameters-json '{"key":"value"}'`.

Stripe + BaaS KoreOne settlement rail activation runbook:

```bash
npm run invoke:runbook -- --endpoint https://mcp-runbook-executor.korenet.cloud/mcp --runbook-id RB-STRIPE-BAAS-KOREONE-SETTLEMENT-001 --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-STRIPE-BAAS-KOREONE-SETTLEMENT-001" --parameters-json '{"tenant":"korenet-global","product":"koreone","provider":"stripe","enableStripeService":true,"enableStripeCardIssuing":true,"enableSettlementRail":true,"approvedExecution":true}' --correlation-id <uuid> --approval-envelope-file <approved-envelope.json>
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
