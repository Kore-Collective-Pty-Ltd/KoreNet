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

### Executor Database Persistence

All invocations reaching the shared dispatcher require PostgreSQL persistence.
The accepted approval and parameter hash are committed before dispatch, keyed by
the configured tenant and invocation correlation ID. A duplicate invocation never
dispatches again. Results and signed completion receipts are committed before a
success response is returned. An interrupted dispatch remains `DISPATCHING` or
`UNKNOWN`; neither authorizes a retry. `ACCEPTED` records a detached job handoff,
not completion of that job. Approval nonces remain in their existing Azure Table
store; this database does not replace signature, nonce, PNR or confirmation checks.

Required deployment configuration:

- `KORENET_PG_CONNECTION_STRING`: reuse the executor's existing approved secret
  reference. `EXECUTOR_PG_CONNECTION_STRING` optionally selects a dedicated URI;
  an explicitly invalid override fails rather than falling back. Never log either.
- `EXECUTOR_PG_DATABASE`: optional expected database name; otherwise derive it from
  the configured URI. Always checked against `current_database()`. A new database
  or additional credential is not required. Only TLS-enforcing `sslmode` query
  options are accepted, with certificate verification enforced by the client.
- `EXECUTOR_TENANT_ID`: authorized tenant UUID; supplied runbook tenant IDs must match.
- `EXECUTOR_PG_CA_PEM`: optional trusted CA certificate for verified TLS. Certificate
  verification is always enabled; no plaintext production fallback is supported.

The current source calls `ensureExecutorSchema()` on `/readyz`, applying bundled
`runtime/executor-persistence.sql` to that exact database under a transaction,
advisory lock and recorded checksum before checking readiness. Deploying this
candidate therefore includes schema creation; review that effect and the database
identity's existing permissions in the rollout approval. A changed applied checksum
is rejected, and missing DDL permission blocks readiness rather than being bypassed.
No grants are provisioned by the preparation command. Backups, retention, encryption
at rest and access-controlled evidence reads must be provisioned before cutover.
`/readyz` returns 503 until
database configuration and schema checks pass. Database failures block dispatch;
there is no in-memory or local-file fallback.

R1 uses atomic database uniqueness on both reference and idempotency ID, and stores
the bank response as an integrity-checked artifact. Its reviewed binding file is
still read-only configuration, not mutable execution state.

### Thorium variable-destination entry point

`runbooks_execute` with `runbookId: RB-FNB-THORIUM-EFT-001` accepts destination
details (including optional `destination.bank`) and a positive decimal-string ZAR amount. The source is fixed to
`THORIUM QA` / `FNB_QA_ACCOUNT_ID` (suffix 9385), using the selected QA credential
set for real-money instructions. It does not reuse or widen the fixed R1 trial.
Source code registration is not proof of live deployment.

Request shape (synthetic example only; supply real values through protected input):

```json
{
  "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
  "destination": { "name": "TEST RECIPIENT", "accountNumber": "22222222", "branchCode": "250655" },
  "amount": "12.34",
  "currency": "ZAR",
  "sourceAccountSha256": "<SHA-256 of the exact configured source account string>",
  "executionDate": "<YYYY-MM-DD>",
  "creationDateTime": "<current UTC timestamp>",
  "reference": "<unique reference>",
  "idempotencyId": "<UUID>",
  "causationId": "<UUID>",
  "execute": false,
  "executionIntentObject": { "runbookId": "RB-FNB-THORIUM-EFT-001", "requestedAction": "FNB_THORIUM_EFT" }
}
```

The signed approval binds all request fields, including destination and amount.
For interbank testing, set `destination.bank` to `Standard Bank` and supply the
recipient's Standard Bank account and branch explicitly. Do not reuse the FNB
account solely because the account-holder name matches. The bank name is signed
metadata and is included in the binding hash when supplied; it is not added as
an undocumented field to the bank API payload. Routing remains the supplied
account number and `creditorAgent.branchId`. The application does not verify
bank/branch ownership from the bank-name label. Existing callers may omit `bank`.
Use the existing `invoke:runbook` command with a protected parameters file and
approval-envelope file. Actual submission additionally requires
`RUNBOOK_DISABLE_FNB_THORIUM_EFT=false`, `FNB_THORIUM_ALLOW_SEND=true`,
`execute=true`, exact operator confirmation and the existing server-side gates.
The R1 enablement variable does not enable this entry point. Amounts that cannot
be serialized exactly are rejected, never rounded. Requests default to no bank
calls; attempted submissions remain UNKNOWN until bank-originated response,
camt or statement evidence supports a stronger outcome. No automatic retries.

### Fixed R1 preparation

The approved single-Secret read grant has a dedicated installer:
`RB-FNB-R1-BINDING-RBAC-APPLY-001`. It takes `sourceSha`, `manifestSha256`,
`execute` (default false), and `executionIntentObject` containing the same
`runbookId`, `requestedAction: APPLY_FNB_R1_BINDING_READ_RBAC`, and
`financialExecution: false`. The signed executor request dispatches
`.github/workflows/fnb-r1-binding-rbac-apply.yml` under the existing GitHub App.
The separate OIDC workflow rechecks source/hash and PNR before creating only the
approved Role/RoleBinding. It refuses conflicting objects and verifies `get` on
the named binding Secret plus denials for list/create/update and another Secret.
It neither reads Secret contents nor restarts the executor. `ACCEPTED` means
workflow dispatched, not permissions installed; inspect its correlated receipt.

Publish the workflow, installer, specification and reviewed RBAC together on main,
then deploy the executor registration before invocation. This documentation is
not evidence that those publication or deployment steps have happened. Existing
OIDC identity permissions and workflow audit configuration must be verified.
The workflow needs `SERVICE_BUS_NAMESPACE_FQDN` as a repository variable and
`TEAMS_WEBHOOK_URL` as a repository secret. No new credentials or RBAC for the
executor to administer itself are introduced. Exact-scope objects created before
a later failure are retained for reconciliation rather than blindly deleted.

The owner selected QA on 2026-09-14. The prepared deployment therefore uses
`FNB_QA_*`, not the LIVE credential references described below. Its
`fnb-r1-qa-secretproviderclass.yaml` projects `fnb-qa-client-id` and
`fnb-qa-client-secret` from `koreconfigsa` via Workload Identity into
`runbook-executor-fnb-r1-qa`. The separate `runbook-executor-fnb-r1` secret
supplies only the reviewed `binding.json`, with `environment: QA`. Use
`--environment QA` for this selected configuration. Optional QA scope/auth-code
objects are not created or guessed. Manifests alone do not provision the live
projection; deployment and verified identity access remain required.

After building, run `node dist/prepareFnbR1Eft.js --help`. The command reads a
protected binding file and emits only validated approval parameters to stdout:

```powershell
node dist/prepareFnbR1Eft.js --binding $bindingPath --environment QA --reference $reference --idempotency-id $idempotencyId --causation-id $causationId --execute false
```

The binding must contain the operator-reviewed full source and beneficiary accounts,
names, six-digit creditor branch, initiating-party BIC, execution date, expiry,
tenant and environment accepted by `src/fnbR1EftRunbook.ts`. The command never
generates or guesses bank routing, changes the binding, signs an approval, makes
network requests or submits a payment. It hashes the exact file bytes and uses the
same validator as the runtime. Keep the file outside source control and mount the
identical bytes read-only at `FNB_R1_BINDING_PATH` in every executor replica.

Before execution using the selected QA credentials, the governed deployment must supply
`RUNBOOK_DISABLE_FNB_R1_EFT=false`, `FNB_R1_ALLOW_SEND=true`, the binding mount,
and approved secret references for `FNB_QA_CLIENT_ID` and `FNB_QA_CLIENT_SECRET`.
Optional scope/auth-code references remain environment-specific; QA credentials
are never substituted for LIVE. Neither enablement flag is set by this command.
The deployment manifest references `runbook-executor-fnb-r1-qa` for the
`client-id`, `client-secret` and `account-id` keys, and optional `scope` and
`auth-code` keys. The separate `runbook-executor-fnb-r1` secret contains only
`binding.json`. Provision the approved QA CSI projection and protected binding
before activation. This is a configuration contract, not
an assertion that the secret or its bank credentials exist. The binding mount is
read-only and contains only `binding.json`; missing required keys prevent startup.
Verify the live registry entry, database readiness and historical evidence retention.

`RB-FNB-R1-ACTIVATION-001` connects the activation builder to the governed
executor. It is source-registered; this does not attest a live deployment. It
requires a valid binding and QA SecretProviderClass, exact binding
SHA-256, canonical JSON SHA-256 of `provider.spec`, deployment UID/resource
version, immutable worker image and `executionIntentObject` containing
`requestedAction: ACTIVATE_FNB_R1_CONFIGURATION` and `financialExecution: false`.
The intent's `runbookId` must match. It defaults to read-only preflight.
With explicit `bootstrapMissing: true`, it can create a missing immutable
binding Secret from `preparedBindingJson` and the packaged QA projection. Both
are server-dry-run first and read back before activation. Existing mismatches
are rejected without overwrite. Successfully created resources are retained
on later failure for inspection and exact-match retry, not silently deleted.

Use `prepareFnbR1Eft --provisioning-out` to prepare a protected request file;
`--help` lists its required snapshot, image, binding and projection inputs.
The output file contains account data: keep it outside source control, restrict
its filesystem ACL, and submit through the authenticated executor interface
without printing its contents. File mode 0600 does not replace Windows ACLs.
The command prints only hashes, never signs or executes. Separate dry-run and
execution requests require separately bound short-lived approvals.

After separately confirmed execution, a fixed-identity Job patches the executor
and verifies rollout health. Failure restores the old pod template only while
the applied template remains unchanged. Job acceptance is not completion.
Terminal results are logged, published to EventBus and sent to Teams. The Job
never creates bank credentials or calls a bank endpoint. It strips prepared
binding bytes from helper Job parameters and result output.
Preserve current-pod evidence before replacing pods. Do not apply the full dirty
deployment manifest as a shortcut for this scoped activation.

Prepare a new request with `--execute true` only for the reviewed live instruction.
Its creation timestamp must remain within five minutes at execution. The dry-run
and live parameter objects each need their own short-lived signed approval and
nonce through the existing signing workflow. The executor still requires exact
operator confirmation, execution intent and passing PNR preflight. Do not change
reference or idempotency ID to retry an ambiguous submission; obtain bank inquiry
evidence first. An HTTP response alone does not establish debit or beneficiary credit.

Historical exports from `Scripts/operations/export_executor_evidence.py` are
validated by `validateEvidenceExport` and imported by `importExecutorEvidence`
in `src/executorEvidenceImport.ts`. The importer requires the externally recorded
bundle SHA-256, expected deployment UID, authorized tenant and actual database
name. It never exports from pods or attests quiescence itself. It stores the exact
export bytes in `evidence_exports` and each file copy with its original pod UID,
path and hash in `historical_evidence`, not as a fabricated completed execution.
Conflicting source copies abort the transaction. Exact re-imports are idempotent;
post-commit reads verify every file. An importer identity needs schema USAGE and
SELECT/INSERT on those two tables only; it does not need execution-table writes.
Apply the updated schema through the approved migration process before importing.
The importer is a library for that approved process, not an ungated live command.

This does not automatically redirect legacy scripts' filesystem writes. Preserve
and export existing pod-local evidence before replacing pods, import it through
the approved migration process, and retain the original recovery bundle. Legacy
writers/readers must be migrated before removing
their filesystem dependency. Do not treat a successful journal deployment as
proof that historical files have been imported or that detached jobs completed.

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
