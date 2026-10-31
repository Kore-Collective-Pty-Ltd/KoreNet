# Runbook Executor

Gated, audited execution API for KoreNet state-changing operations.

## Genesis rollout image repositories

The fixed-target `RB-MCP-GENESIS-ROLLOUT-001` accepts immutable
`korenetsacr.azurecr.io/genesis@sha256:...` and
`korenetsacr.azurecr.io/mcp/genesis@sha256:...` images for candidate and rollback.
No other registry/repository, mutable tag or Kubernetes target is added.
The legacy singular `imageRepository` specification field is retained for
compatibility; `imageRepositories` lists both accepted repositories.

The build verifier selects the ACR content client from the validated image's
exact repository before reading its manifest and layers. There is no repository
fallback or retagging requirement. Reviewed source-CI/tree/runtime proofs,
rollback snapshots, signatures, nonce protection, PNR and kill-switch checks
remain mandatory. This source allowlist change does not deploy a candidate or
establish missing provenance.

OCI indexes and Docker manifest lists require exactly one Linux AMD64 child.
The index digest and selected manifest digest/size are verified before runtime
inspection; ambiguous, nested or tampered declarations fail closed.

Monetary evaluation pins read-only state to the declared chain identity and a
rechecked head. M2's historical zero-supply baseline remains distinct from its
later supply observations. Reviewed `counterBypassedHoldings` and
`expectedCirculatingBaseUnits` declarations are validated without changing
balances; undeclared differences remain reconciliation blockers.

## Investec diagnostic image rollout

`RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001` is source-registered in both catalogs and
the existing asynchronous dispatcher. It remains disabled unless
`RUNBOOK_ENABLE_INVESTEC_PB_DIAGNOSTIC_ROLLOUT` is literally `true`. Publishing and
enabling an executor release is separate from this source registration; this
change neither deploys the executor nor runs the Investec rollout.

The isolated `runtime/InvestecDiagnosticOverlay.Dockerfile` uses an exact live
executor digest and the `InvestecDiagnostic` profile of the existing additive
registration preparer. It inserts only the reviewed factory import, two catalog
entries and asynchronous dispatcher. Reversing those insertions must recover
the original controller byte-for-byte. The shared Python helper hash is pinned;
neither the existing gates nor any unrelated dirty workspace module is replaced.
For a changed live base, the reviewed rebase profile independently compares the
six reused Python helper definitions and the fixed namespace against the prior
tested helper. The new live helper file itself remains unchanged; only a
compatibility receipt is added. Fresh parameters and a fresh operator signature
are required for the new baseline and candidate digest.
The overlay enables only this registration's feature flag. Its executor-image
publication still requires the existing governed executor-rollout runbook and
confirmation, followed by separate confirmation for the Investec runbook itself.
Recheck the live executor digest before publication; a changed base requires a
new reviewed overlay, not promotion over an unknown release.

The handler pins only `default/investec-pb`, its reviewed UID, two replicas,
existing service account and the tested candidate/rollback digests in
`config/releases/investec-pb-diagnostic.v1.json`. Signed parameters bind the full
spec, generation and packaged evidence hash. GitOps/Helm ownership, drift,
unrecognized parameters and altered execution intent fail closed. Existing
PNR, kill-switch, signed approval, nonce, confirmation and audit gates remain
unchanged.

Dry-run validates the baseline and owned pod digests without patching or making
bank calls. Execution changes only the container image, verifies both owned Ready
pods and their runtime digest, then makes correlated GET-only health, readiness
and account probes. Receipts retain only account counts or allowlisted provider
diagnostics; no account or raw provider payload is logged. Health/probe failures
restore the original spec only while the exact candidate spec and generation
still match; concurrent changes require reconciliation instead of an overwrite.
A structured OAuth rejection is successful diagnostic collection, not repaired
bank authorization. The receipt's `bankAccessValidated` must be true before
claiming recovery. No credentials, RBAC, allocations or financial state change.

## Genesis monetary verification

The master-sequence evaluator requires hash-bound monetary definitions containing
`genesisBlockHash` and reviewed role-mapping principals for `MONETARY_LAYER_V2`
and `KORE_TIMELOCK`. Retired/superseded definitions and an RPC serving another
genesis fail closed, even if the chain ID is also 7777. Contract reads are pinned
to one block whose hash is rechecked before emitting or sealing the verdict.

The controller address comes from the reviewed role mapping, not a retired
hardcoded deployment. Core deployment evidence must agree with the monetary
addresses and match runtime code at both historical block 5 and the pinned head.
This verifies deployment-window presence; it does not assert reserves were seeded
by block 5 or that ceremony evidence exists.

M1 accounting uses `totalMinted - totalBurned`, verifies the controller token
binding and checks both controller circulation and full token supply against
reserve capacity. Only the explicitly declared ceremonial supply is included
when comparing token supply with controller circulation. Other differences
produce a reconciliation blocker, never an automatic balance correction.
M0 supports explicit genesis seed and post-allocation reserve fields. M2 may
declare `supply.baselineBlockNumber` for historical supply; the canonical v2
definition binds its zero-supply genesis baseline to block 5 while reporting
current supply separately. Baseline changes need fresh reviewed evidence hashes.

M3/M4 instrument carriers accept the richer v2 metadata, but
`PENDING_INSTRUMENT_DEFINITION` remains incomplete and blocks a complete sequence
claim. Explicit signal layers remain non-minting. Unreviewed role changes,
timelock policy and direct-token issuance require owner reconciliation; this
evaluator never grants roles, changes timelock delay, mints, burns or migrates
SQL records. These source fixes are not deployed merely by updating this file.

## Authority-source convergence

For a reviewed converged release, configure
`KORENET_TRUSTED_AUTHORITY_REGISTRY_FILE` from the same `registry-json` Secret
projection as the sovereign signer and set `KORENET_AUTHORITY_REGISTRY_SHA256`
from the shared `mcp-approval-convergence` ConfigMap. File mode requires an
approved byte revision and never falls back to an old environment snapshot.
The companion merge proposal is
`../../deploy/k8s/mcp-runbook-executor/authority-convergence.deployment.proposal.yaml`.

Authority decisions are reloaded for verification and readiness rather than
cached at process startup. A missing file or mismatched revision fails closed.
Explicit legacy environment-only configurations still work but do not establish
cross-replica convergence. Registry rotation must update the approved revision
and converge all replicas through a governed release; sources do not become
live merely because a proposal or candidate image exists.

The fixed-target additive candidate preserves the live verification, approval,
nonce and PNR predicates. Its separately declared authority-convergence transform
changes only fresh registry loading and readiness validation; the build receipt
records that trust-source update and verifies preservation of original module
bytes. It neither mutates the authority registry nor grants a key or role.

## Shared ingress atomic-publication rollout

`RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001` is wired into both registration surfaces,
the asynchronous dispatcher and canonical build inputs. It is disabled unless
`RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT` is the literal `true`; the Python
adapter repeats that check. Source wiring is not live registration, approval,
an RBAC grant or proof that a generated NGINX configuration loaded successfully.

Before enabling, review the shared-ingress blast radius, current deployment
UID/generation, immutable target and rollback digest, every owned Ready pod,
and existing permissions for deployments, ReplicaSets, pods, pod logs and the
read-only health proxy. Missing permissions require owner review; do not expand
RBAC as an incidental rollout step. Keep the descriptor disabled in candidate
images until that review is complete. Promotion and callback repair are separate
runbooks and require separate signed final payloads.

For a reviewed live baseline, `runtime/prepareIngressAtomicRegistration.cjs`
extracts only the new descriptor import, the two descriptor references and the
new asynchronous dispatch branch from compiled repository source. It requires
the exact live controller hash and verifies that removing those insertions
recovers every original byte. This allows a disabled-registration candidate
without replacing unrelated production dispatchers with a full local rebuild.
It does not enable the adapter or add permissions. Unknown baselines fail closed.

## SQL-only production and CRM OAuth release

The canonical and merged images exclude PostgreSQL Node and Python drivers.
The manifest and lockfile must agree, and Python SQL-driver verification runs
after the native ODBC libraries are installed. Legacy-source readers require
separately reviewed isolated tooling; removing drivers does not migrate scripts.

CRM migration 005 is packaged with the executor and advertised in both catalogs
as optional `migration005Sha256`. It runs only with explicit
`executionIntentObject.includeOauthEphemera=true` and the exact packaged hash.
Existing requests retain migrations 002 and 004 only. No build applies SQL or
authorizes a rollout, and rollback preserves the additive OAuth table and records.

The PowerShell stager requires a new context directory and never deletes
existing or other builds. It copies only Dockerfile-required historical evidence
files and the reviewed signoff directory rather than the full archive.

## Merged live/repository candidate

`Dockerfile.merged` builds a candidate from the exact live image digest and the
current repository source, without claiming the unknown original live Git revision.
`runtime/mergeLiveController.cjs` validates the live controller's reviewed SHA-256,
parses both controllers, and recovers the four live-only runbook constants,
registrations and dispatcher bodies into generated TypeScript. It rejects an
unexpected live hash, unknown live-only symbols/functions/dispatchers, incomplete
implementations, compiled import aliases, or an attempted duplicate recovery.

The union preserves the live SWIFT signer repair, SWIFT canonical persistence
wiring, bank legacy-authority revocation and vault-mirror reconciliation paths.
Their registration expressions and bodies are retained; they still enter through
the repository's existing signature/nonce/PNR/kill-switch checks. Shared conflicts
use repository SQL Server persistence and bounded readiness, not legacy
PostgreSQL persistence. Recovered paths are engineering capabilities, not execution
permission or attestations that the old runbooks are production-certified.

The final image inherits live-only runtime assets and overlays the freshly
compiled merged controller, current script/specification assets, SQL schema and
locked dependencies. PostgreSQL Node/Python drivers are pruned/uninstalled from
the active runtime; historical source/assets in inherited layers are not a fallback.
`/app/provenance/source-union.json` binds source hashes, the dispatcher union and
the conflict policy. The original compiled controller and generated merged source
remain under `/app/provenance` for review.

Build from the repository root:

```powershell
docker build --build-arg REPOSITORY_REVISION=$(git rev-parse HEAD) `
  --file Tools\runbook-executor\Dockerfile.merged `
  --tag korenet-local/runbook-executor:merged .
```

The source revision label identifies the repository half, not the original live
source. Dirty-worktree changes must additionally be bound by the manifest's
repository source hash. This builds only; no signing, migration, deployment,
financial instruction, or permission change is performed. Merged source must pass
TypeScript compilation and offline merge/registration/asset tests before promotion.

For isolated merge tests, point `EXECUTOR_LIVE_CONTROLLER_FIXTURE` to an extracted
copy of the pinned live image's `/app/dist/index.js` and run
`node --test Tools\runbook-executor\runtime\mergeLiveController.test.cjs`.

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

Correlation, runbook and authority filters are escaped with the Azure Tables SDK
and applied server-side before the 1,000-record scan bound. The response limit
does not stop scanning early: records are sorted newest-first after scanning.
`scanComplete=false` (and `absenceIsNotEvidence=true`) means the query is not
exhaustive; zero matches cannot authorize a replay. Store read failures propagate
to the caller rather than being reported as empty results. Deploying this query
repair still requires the existing governed rollout and signed approval.

## Audit Events

### Fixed Bryan approval-table reader grant

`RB-BRYAN-APPROVAL-TABLE-READER-001` grants only the owner-approved human
principal the built-in Storage Table Data Reader role at the single
`koreconfigsa/RunbookApprovalNonces` table. It defaults to dry-run and is disabled
unless `RUNBOOK_ENABLE_BRYAN_APPROVAL_TABLE_READER=true`. It remains subject to
the shared signed approval, tenant, nonce, exact confirmation, PNR and kill-switch
checks. The intent binds the reviewed proposal hash and immutable target fields.

Execution requires the dry-run assignment snapshot hash, rechecks it before
one deterministic ARM PUT, and verifies the exact assignment and preservation
of other table-scoped assignments. Existing matching assignments are retained.
Conflicts, drift, pagination failures and role-definition changes fail closed.
No scope widening, permission updates, assignment deletion, secret access or
automatic mutation retries are supported. A failed or lost mutation response
returns `UNKNOWN_RECONCILE_BEFORE_RETRY` with the deterministic assignment ID.
Only assignment metadata is verified; Bryan's effective Table read access must
be checked separately after propagation. Deploying the adapter does not apply
the grant or establish an authorized execution transport.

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

All invocations reaching the shared dispatcher require SQL Server persistence.
The accepted approval and parameter hash are committed before dispatch, keyed by
the configured tenant and invocation correlation ID. A duplicate invocation never
dispatches again. Results and signed completion receipts are committed before a
success response is returned. An interrupted dispatch remains `DISPATCHING` or
`UNKNOWN`; neither authorizes a retry. `ACCEPTED` records a detached job handoff,
not completion of that job. Approval nonces remain in their existing Azure Table
store; this database does not replace signature, nonce, PNR or confirmation checks.

Required deployment configuration:

- `EXECUTOR_SQL_CONNECTION_STRING` or `KORENET_SQL_CONNECTION_STRING`: supply an
  approved secret reference with `Server` and `Database`. The executor-specific
  value takes precedence; an invalid override fails rather than falling back.
  Never log connection strings. PostgreSQL-only configuration is rejected.
- `EXECUTOR_SQL_DATABASE`: optional expected database name; otherwise derive it
  from the configured connection string. Always checked against `DB_NAME()`.
- SQL connections require encryption and certificate verification. Plaintext
  connections, trusted-server-certificate bypasses, partial credentials, invalid
  ports and connection timeouts outside 1-120 seconds are rejected. With no SQL
  user/password configured, the existing Azure default authentication is used.
- `EXECUTOR_TENANT_ID`: authorized tenant UUID; supplied runbook tenant IDs must match.

The current source calls `ensureExecutorSchema()` on `/readyz`, applying bundled
`runtime/executor-persistence.mssql.sql` to that exact database under a transaction,
advisory lock and recorded checksum before checking readiness. Deploying this
candidate therefore includes schema creation; review that effect and the database
identity's existing permissions in the rollout approval. A changed applied checksum
is rejected, and missing DDL permission blocks readiness rather than being bypassed.
No grants are provisioned by the preparation command. Backups, retention, encryption
at rest and access-controlled evidence reads must be provisioned before cutover.
`/readyz` returns 503 until
database configuration and schema checks pass. Database failures block dispatch;
there is no in-memory or local-file fallback.

Readiness responses have a 750 ms asynchronous dependency deadline, below the
existing one-second kubelet probe timeout. The response is 503 on missing
configuration, replay-store failure, persistence failure or deadline expiry;
it never reports ready on a timeout. Results are cached for at most five seconds
after completion and concurrent requests share one dependency check. A timed-out
SDK operation is not cancelled or restarted: the single-flight slot stays occupied
until that operation settles, and late success cannot promote the timed-out result.
Recovery needs a fresh successful probe. This deadline cannot preempt synchronous
event-loop blocking; the independent liveness sentinel is not dependency readiness.

Failures retain their correlation ID and failing stage. JSON logging and the
existing infrastructure EventBus/Teams alert path are invoked without delaying
the HTTP response; reporting failures are explicitly logged. This changes neither
approval/nonce validation nor execution-time persistence/PNR/kill-switch checks.
It bounds failure reporting latency; it does not repair missing database
configuration, provision a schema or establish SQL authorization. Existing schema
initialization behavior and its separately reviewed deployment effects are unchanged.

Before deploying this SQL-only candidate, bind the approved SQL secret in the
executor namespace. Both deployment variants now require `runbook-executor-sql`
and expected database `KoreNetProd`. The independent SQL-only CSI mount uses
`korenet-sql-connection-string` from Key Vault `koreconfigsa` through Workload
Identity; it does not depend on deferred governance-secret bootstrap. Provision
and verify that object, identity access and CSI synchronization before rollout.
No secret is optional on the SQL persistence path. Neither deployment variant
supplies a PostgreSQL connection binding. Any separately approved legacy migration
requires its own source access, not a runtime persistence fallback.
Preserve and reconcile existing run claims,
unresolved outcomes, artifacts and idempotency records before switching a populated
PostgreSQL store; this code change does not transfer or delete historical data.
Do not replay old invocations against an empty SQL store. Independent PostgreSQL
runbook adapters remain available until their separate migrations are approved;
the shared dispatcher never selects them as a persistence fallback.

`src/executorSqlCutoverVerification.ts` provides read-only reconciliation for
`runs`, `artifacts`, `operation_claims`, `evidence_exports` and
`historical_evidence`. It checks both database identities and schema versions,
compares complete tenant-scoped records, verifies outcome/evidence hashes and
rejects duplicate keys and timestamp precision loss. Reports contain counts and
status, not record contents or credentials. PostgreSQL timestamps are compared
in UTC with microsecond precision; SQL's seventh fractional digit must be zero.

Callers must supply parameterized readers on stable source/target transaction
snapshots after all executor writers are quiesced. Run verification for every
authorized tenant and independently validate the resulting evidence. `PASS`
means record parity only: it does not attest writer quiescence, backup recovery,
rollback readiness, approval or PNR. This module neither copies records nor
patches a deployment, and is not yet registered as an executable live cutover.

### Fixed-Domain Migration Candidate

`RB-PG-TO-SQL-MIGRATION-001` is bound in the source catalog and dispatcher.
Execution remains disabled unless the reviewed
`RUNBOOK_DISABLE_PG_TO_SQL_MIGRATION_001` setting is the literal `false`;
loading a new image or seeing the catalog entry is not an approval to enable it.
Shared signed approval, nonce, exact confirmation, tenant and PNR checks remain
required. The supported domains are the four existing mapped financial domains;
`ALL`, generated mappings, arbitrary targets and pending PCF/topology domains
are rejected.

Dedicated migration configuration requires `KORENET_PG_CONNECTION_STRING` and
`KORENET_SQL_CONNECTION_STRING` naming the fixed `korenet_fabric` source and
`KoreNetProd` target. Executor persistence credentials are not automatically
reused as migration credentials. The handler requires
`KORENET_SOVEREIGN_EVIDENCE_DIR=/var/lib/runbook-executor/evidence` and maps
the Python script's `KORENET_EVIDENCE_DIR` to that same approved path. Missing
or conflicting paths are rejected before subprocess launch; the script must
not fall back to the read-only image's evidence directory. Actual mounted
storage, write permissions, recovery and retention still require verification.

The Dockerfile bulk payload includes the fixed script, SQL helper and runbook
spec. A local staging check verified their SHA-256 values match the repository;
it did not build or deploy an image. Supplied backup/schema hashes are syntax
and context checked, not independent verification that the referenced artifacts
are authentic or complete. Review the immutable evidence before live approval.
Partial/excluded reconciliation cannot produce completion. An unresolved or
failed result does not prove a rollback; inspect SQL and evidence before retry.
No automatic retry, source deletion, authority flip or live migration is
performed by this candidate-validation step.

### DC10 orchestration candidate

`src/dc10CutoverCoordinator.ts` sequences validation, rollback staging, writer
freeze, final sync, financial reconciliation, authority compare-and-swap and
measured burn-in. Explicit rollback freezes writers, reverse-syncs SQL changes,
reconciles, restores PostgreSQL authority, then resumes writers. An uncertain
phase outcome stops the coordinator without retries or automatic unfreezing.

The HTTPS adapter requires an explicitly configured approved control-service URL
and caller authorization plus a signed approval envelope. No production URL is
assumed. This is a client contract, not a newly provisioned control service.
The service must validate the signed envelope and confirmation context, PNR and
kill-switch immediately before every mutation; enforce tenant isolation; hold
an exclusive lease; persist phase checkpoints and deduplicate phase requests;
verify evidence hashes against immutable records; and publish LICK-signed audit
events and Teams errors. It must bind phase operations to reviewed writer
controls, the existing migration script, a reviewed reverse-sync procedure and
the actual authority registry. Its burn-in response must represent elapsed
observation, not an intended duration. Lost responses require status/evidence
reconciliation before any retry. Rollback needs a separately authorized request
whose signed parameters bind rollback mode; cutover approval is not rollback
authorization. Caller-side tests do not attest these server implementations.

The coordinator is not bound into the executor dispatcher and DC10 remains
execution-disabled. Enabling it requires the implemented control service,
reviewed evidence bindings and governed deployment; it is not satisfied by
returning the expected boolean fields from a mock or unverified service.

### Concrete DC10 Backend Components

`dc10SqlWriterControl.ts` implements a durable SQL Server database-domain freeze
for the seven mapped target tables. The candidate
`runtime/dc10-writer-interlock.mssql.sql` installs DML triggers which lock
persistent domain state and reject writes when frozen. Freezing takes table
locks in a serializable transaction, drains earlier writers, verifies trigger
definitions and persists `frozen=1`. This freezes SQL target writers only; it
does not stop legacy PostgreSQL source writers during a forward migration.
It does not assert the later 60-second settle window was observed. Scope is
database-global per domain, not tenant-local; other tables are not covered.

Every freeze requires a nonempty, unique `writerPrincipals` inventory. The
controller impersonates each declared database user with a parameterized
`EXECUTE AS USER`, verifies effective permissions for each protected table and
the control state, and reverts impersonation on success or error. It rejects
ALTER/TRUNCATE capability, ownership/control, control-state mutations and
user-impersonation capability. Unknown permissions or unexpected identities
fail closed. The execution identity needs reviewed impersonation permissions;
declared users need metadata visibility sufficient to distinguish no permission
from an unknown object. Missing visibility is rejected, never assumed safe.
No permissions are granted or revoked by this controller.

Impersonation checks enumerate database users before switching identity and
use SQL Server's per-user `IMPERSONATE` permission. Inherent self-impersonation
is not elevation; permission to impersonate another user is rejected. Unknown
per-user results fail closed. Trigger-definition comparison normalizes SQL
Server's keyword padding when it stores `CREATE OR ALTER` as `CREATE`, but
does not relax the trigger body comparison.

The real-engine suite is
`src/dc10SqlWriterControl.integration.test.ts`. Supply temporary test credentials
via `EXECUTOR_TEST_SQL_CONFIG`, never a file or command-line literal, and run
Jest from `Tools/runbook-executor`. It accepts only `127.0.0.1`, a non-default
port and database `executor_test`; it refuses to replace an existing database.
It creates and removes its own test database and verifies restricted-user
mutation rejection, ALTER and other-user impersonation rejection, transaction
draining, persistent freeze state and disabled-trigger detection. Use a
disposable local SQL Server; production connections are not permitted. The
suite skips when test configuration is absent; a skipped suite is not evidence
of database-level validation. Installation uses one pinned connection across
GO batches. The observation test runs sixty real seconds and verifies that
another connection cannot alter the freeze marker while observation holds its
locks. These tests do not approve production installation, source-writer
quiescence or a live authority flip.

`observeFrozen` consumes a matching SQL freeze receipt and verifies database,
domains, generations, correlation and trigger coverage in a serializable
transaction. It holds shared table and control-state locks throughout a measured
60-300 second minimum window, requests evidence checks at five-second intervals
(query latency can lengthen intervals), and commits only after the monotonic
clock proves the minimum duration elapsed.
Cancellation, stale receipts, clock regression, changed triggers or connection
failures reject the observation and release its transaction; observation never
updates state or unfreezes writers. Its receipt attests only the covered SQL
tables and explicitly sets `postgresSourceQuiesced=false`. Locks can delay
privileged administrative work for the bounded observation interval. Production
callers must retain the existing audit, cancellation and authorization context;
this method is not an executor activation or a new public endpoint.

SQL DML triggers do not intercept TRUNCATE, disabled triggers or bulk paths that
omit trigger execution. Writer inventory completeness, callable privileged
modules, bulk operations and permission changes outside the transaction require
independent review. This permission check is not proof that every possible
writer or bypass path has been enumerated. A SQL target freeze cannot be used
as evidence that PostgreSQL source writes have stopped.

Installation starts new domains frozen and is a separately reviewed schema/control
change, not a readiness probe. SQL installation requires a GO-aware client
which stops on errors; it must never be run by startup/readiness. Grants,
database ownership and trigger execution privileges must be reviewed.
The controller is not a new public endpoint and does not grant authorization.
Neither installation nor freeze has been performed against production.

`dc10FinalSync.ts` calls the fixed existing DC8 migration script without a shell.
It accepts only complete reconciliation, rejects every exclusion/exception and
withholds raw subprocess output on failure. It never automatically retries an
unknown outcome and never treats a successful copy as financial reproof or a
live authority switch. The caller remains responsible for signed authorization,
PNR, audit/error routing, schema/backup evidence verification and writer freeze.

Reverse financial sync cannot safely invert the existing map: alternative source
columns, literal defaults, many-to-one enum mappings and surrogate-key remapping
lose information. It requires a reviewed reverse map and original-value/change
provenance for SQL-only records. No reverse implementation may guess those
values or manufacture identifiers. The coordinator still has no activated
control-service backend; missing integrations remain a deployment blocker.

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

## DEX Pool Seeding Specification

`config/runbooks/RB-DEX-LIQUIDITY-SEED-001.yaml` is a draft specification,
not an executable registration. Its `setupScript` creates empty pools and
configures trader access; it does not seed reserves. Do not invoke that script
as a substitute for a reviewed liquidity-seeding executor.

The specification regression tests validate YAML syntax, scalar instruction
lists, all three KoreChain pool addresses and the existing approval controls:

```powershell
node .\node_modules\jest\bin\jest.js --runInBand --runTestsByPath .\src\dexLiquiditySeedSpecification.test.ts
```

Valid YAML does not approve the draft or establish available funding. Before
execution, independently verify current source balances and asset units,
quote-asset custody, chain/contract identity, opening prices, per-pool amounts
and signed approval bindings. DC reserve schedules are not evidence of USD cash.
KoreExchange, KoreTradeX and Kraken funding need their own applicable reviewed
execution paths; the pool specification does not authorize exchange deposits.

If the live registry returns 503, inspect the executor's ready endpoints and
readiness logs before proposing recovery. A PostgreSQL readiness failure on an
older image is not resolved by running financial scripts or applying the current
SQL-only deployment without the persistence reconciliation and rollout approval
described above. Keep authentication, database readiness and execution gates
intact during recovery.

The `guarded-recovery` job in
`.github/workflows/runbook-executor-bootstrap-rollout.yml` is the independent
Lease-guarded executor rollout entrypoint. It requires an immutable image and
the separate Phase-0 bootstrap confirmation; pool-seeding confirmation is not
interchangeable. If Azure login fails with `AADSTS700213`, verify the workflow
ref against the identity's existing federated subject before retrying. Use an
already authorized ref and reviewed artifact; do not broaden federation or
substitute credentials to get past the failure.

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
