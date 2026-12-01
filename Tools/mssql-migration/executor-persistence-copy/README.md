# Executor Persistence Copy Contract

This is **isolated one-time migration tooling**, not a production executor
component. Its source reader exists solely to extract any outstanding historical
records from the legacy database into SQL Server. It is excluded from the
executor TypeScript project, production dependency manifest and image contexts.
No fallback or continuing PostgreSQL persistence is provided. Nothing here is
automatically dispatched or deployed.

Install/test this directory independently only when validating a reviewed
historical migration. Normal executor builds and tests need no PostgreSQL driver:

```powershell
npm --prefix Tools\mssql-migration\executor-persistence-copy ci --ignore-scripts
npm --prefix Tools\mssql-migration\executor-persistence-copy run typecheck
npm --prefix Tools\mssql-migration\executor-persistence-copy test
```

The isolated MCP dispatcher registers `RB-EXECUTOR-HISTORY-SQL-COPY-001` through
`runbooks_listRegistered` and `runbooks_execute`. It plans by default and disables
live copy unless `EXECUTOR_COPY_ENABLED` is the literal `true`. No registration in
the serving executor, editor tool grants, infrastructure deployment, production data
continuity, nonce continuity or authority cutover is attested by this implementation.

## Isolated Dispatcher

Build and start from this directory with `npm run build` and `npm start`. The host
uses MCP stdio, not an unauthenticated HTTP endpoint. An approved operator client
must explicitly connect to it; no editor MCP configuration or authority registry
is modified automatically. Node 22 or newer is required. Stop the host after the
reviewed one-time operation; it is not a continuing persistence service.

The read-only tool catalog starts without migration configuration, credentials or
review artifacts. Catalog registration is not proof of live-copy readiness:
it reports `NOT_EVALUATED` and never claims execution is ready.

Required live-copy host settings are `EXECUTOR_TENANT_ID`,
`SERVICEBUS_FULLY_QUALIFIED_NAMESPACE`, `TEAMS_TEAM_ID`, `TEAMS_CHANNEL_ID`,
`EXECUTOR_COPY_REVIEW_ROOT`, `EXECUTOR_COPY_SOURCE_USER` (legacy alias:
`EXECUTOR_COPY_SOURCE_ENTRA_USER`),
`KORENET_APPROVAL_NONCE_TABLE_ENDPOINT`, `KORENET_APPROVAL_NONCE_TABLE_NAME`,
`KORENET_APPROVAL_RECEIPT_KEY_ID`, `KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON`
and `PNR_PREFLIGHT_URL`. Use the existing reviewed nonce endpoint/table and trusted
authority registry; do not create an empty replacement replay store. The receipt
key must be a versioned Key Vault key URL. These references are not credentials.
Use existing managed identity/approved Entra authentication, never inline secrets.
The source database user needs independently verified legacy-source read permission.

The host selects Azure SQL's default Entra authentication. The source supports two
explicit modes: `EXECUTOR_COPY_SOURCE_AUTH=entra` (default) obtains a PostgreSQL
token through `DefaultAzureCredential`; `mounted-password` reads the existing
credential at `/mnt/executor-copy-source/password` only when the guarded source
connection opens. It neither fetches Key Vault secrets directly nor prints,
normalizes or rewrites the mounted password. Use the measured source server's
authentication mode; do not enable Entra authentication or create a role merely
to satisfy this tool. The only Key Vault operation is the existing approval
acceptance-receipt signing service; it never signs an operator approval envelope.
Service Bus audit and Graph Teams alert permissions must already exist. The host
does not grant them. Configuration/startup failures are sanitized structured stderr
events; successful startup alone does not establish remote permissions or readiness.

## Packaging And Host Preparation

The Dockerfile uses the repository root as build context and packages only the
isolated migration modules plus the existing shared approval/PNR modules. Its
default command is `--catalog`, runs as a non-root user, and leaves execution
disabled. Build from a sealed source snapshot and retain the input hashes; do not
describe a workspace-snapshot image as a clean committed-source release.

The MCP client entrypoint forwards the configured environment to its stdio child.
It has only two modes, neither of which creates approval or freeze evidence:

```powershell
node Tools/mssql-migration/executor-persistence-copy/runtime/invoke.cjs --catalog
node Tools/mssql-migration/executor-persistence-copy/runtime/invoke.cjs --request C:/approved/reviewed-request.json
```

The second mode forwards the reviewed JSON invocation unchanged, including signed
timestamp strings. It does not add `execute`, enable the host, or fill missing
confirmation/approval fields. Transport/commit uncertainty is not an automatic
retry instruction. In the container, mount the existing request/review files
read-only and use an absolute path for `--request`.

Run the host preparation helper on an approved operator workstation with existing
read-only `kubectl` access to context `akskoreneet`:

```powershell
node Tools/mssql-migration/executor-persistence-copy/runtime/prepare-host.cjs --check
node Tools/mssql-migration/executor-persistence-copy/runtime/prepare-host.cjs <immutable-acr-image> <reviewed-source-entra-user> <existing-review-configmap>
```

`--check` reports catalog startup and live-copy prerequisites separately. Only a
missing immutable image blocks catalog Job preparation; missing source identity,
approval configuration or review artifacts remain explicit live-copy prerequisites,
not claims that Kore itself is blocked. The helper reads only
the current executor Deployment, `mcp-common-config`, and `mcp-graph-config` in
`korenet-copilot`. It preserves whitelisted existing authority/nonce/PNR bindings,
maps `SERVICE_BUS_NAMESPACE_FQDN` by ConfigMap reference, and reuses Graph's
existing Teams references. It never copies unrelated financial enablement flags
or exports inline token/authority-registry values. Source identity and reviewed
artifact names are required operator inputs, never derived or fabricated.

With an immutable image, output is an **unapplied catalog-only Job**, not an
execution authorization or readiness certificate. It uses the existing service
account, read-only filesystem, optional read-only review mount, non-root security context, dropped
capabilities, resource limits, a deadline and `backoffLimit: 0`. It neither creates
the referenced review ConfigMap nor changes RBAC or applies the Job. Source and
target permissions, identity suitability, review-artifact existence, egress policy,
and any additional CSI requirements still require independent validation. Apply
only through the approved deployment path. A separate reviewed invocation is
needed for actual copy; never turn the catalog Job into an implicit migration.

`runbooks_execute` accepts `{ runbookId, execute, request, review,
confirmationPhrase, approvalEnvelope }`. Omit `execute` or set it to `false` for
read-only planning. Live copy requires the exact phrase:

```text
CONFIRM RUNBOOK EXECUTION: RB-EXECUTOR-HISTORY-SQL-COPY-001
```

The existing RS256 approval must bind this runbook, the request correlation ID,
and `hashApprovalParameters({ execute: true, request, review })`. Include all
validated request defaults when preparing the signed parameters. `review` retains
the separate `copyRequestSha256` binding described below. The original envelope's
timestamp strings must not be changed after signing. No approval is minted here.

The reviewed freeze reference is a JSON filename, not an arbitrary path. Its file
must reside directly in the approved review root and contain exactly: `tenantId`,
`requestParametersSha256` (`hashApprovalParameters(request)`), `reviewedBy`
(the approving authority ID), `validUntilUtc`, `sourceWritersStopped: true`,
`targetWritersStopped: true`, all four fields from `COPY_IDENTITY`,
`nonceTableEndpoint` and `nonceTableName`. The file's raw SHA-256 must match
`review.writerFreezeEvidenceSha256`; validity is capped at one hour. Symlinks
outside the review root, oversized files, changed contents, wrong scope and expired
reviews are rejected. The file is a signed-request-bound operator attestation,
not an automatically measured writer freeze. Do not generate it without the
actual independent writer review and coordinated freeze evidence.

Initial dispatch checks exact confirmation, tenant, PNR/kill-switch, reviewed
freeze, current authorities and the existing durable nonce store, then publishes
authorization before any database adapter opens. The same gates are checked again
immediately before commit, without spending the nonce a second time. PNR disable
escapes are forbidden. Exceptions and blocked/unknown copy outcomes use structured
Service Bus infrastructure-error and Teams alert routing; audit failure never
becomes successful migration evidence. An ambiguous commit is never auto-retried.

## Writer Observations And Freeze Review

Collect SQL-side observations from the existing authenticated operator session:

```powershell
node Tools/mssql-migration/executor-persistence-copy/runtime/observe-target.cjs --output C:/approved/target-writer-observation.json
```

This executes only static, parameterized SELECTs against the exact `KoreNetProd`
target. The create-once report records actual server/database identity, session
visibility permission, schema/checksum, tenant row/phase counts, unresolved runbook
groups, other sessions and executor-table locks. It contains no credentials or
connection strings. It is a non-atomic observation, never an attestation that
writers have stopped. Empty sessions/locks, idle replicas or a successful query
must not become `sourceWritersStopped` or `targetWritersStopped` claims. The
collector always emits `freezeVerified: false` and cannot produce the dispatcher's
strict reviewed freeze artifact.

Reconcile non-terminal `DISPATCHING`, `ACCEPTED` and `UNKNOWN` runs against their
actual outcomes using approved recovery workflows. Do not update phases directly,
assume completion, or replay ambiguous operations merely to pass cutover checks.
Coordinate the reviewed source and target writer freeze separately, verify no
remaining in-flight/out-of-band writers, and retain source-linked evidence before
issuing a fresh signed copy request. An executor dispatch freeze alone does not
prove database-wide quiescence.

For a password-only legacy source, the host preparation helper accepts:

```powershell
node Tools/mssql-migration/executor-persistence-copy/runtime/prepare-host.cjs --mounted-password <immutable-acr-image> <reviewed-source-user> <existing-review-configmap> <existing-password-secret> <password-key>
```

Only existing Secret names/keys are supplied, never their values. The helper emits
an unapplied read-only credential-mount proposal under `liveExecution`, not a new
Secret or an applied mount. Catalog-only inspection deliberately does not mount
the legacy password. Review and attach that proposal only to the separately
authorized execution host. The fixed source endpoint, TLS verification, read-only
source transaction and all signed approval/PNR/nonce checks remain unchanged.

## Historical Rollout Archive Review

Recover external observations for accepted executor self-rollouts without updating
their phases or replaying them:

```powershell
node Tools/mssql-migration/executor-persistence-copy/runtime/recover-rollout-evidence.cjs --output C:/approved/rollout-archive-review.json
```

The collector reads only accepted `RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03`
records for the fixed tenant in `KoreNetProd`. It verifies each original outcome
SHA-256 before extracting its legacy Job/image references. It then queries the
AKS-configured Log Analytics workspace `6a1f4113-41c9-4893-a0fa-82f0becb4cca`,
filtering both log and pod-inventory sources to the exact cluster, namespace,
original Job prefix and bounded original execution window. No credential strings
or raw log messages are included in the report.

`REVIEWABLE_COMPLETION_EVIDENCE_NOT_APPLIED` requires a matching archived
`rollout verified` image and independently observed terminal pod success with
matching pod identity. Failed pods, contrary image markers, ambiguous pod UIDs,
missing rows or out-of-window data do not become successful reconciliation.
Partial archive responses are rejected. Original hash binding is not an operator
signature, and archive observations are not a database-update authorization.

The create-once packet preserves sanitized archive rows, source query hashes,
original SQL integrity hashes and per-request assessments. All results require
operator review; `phaseChanged`, `executionReplayed` and `signed` remain false.
The observed workspace default retention is 30 days; missing older data does not
prove failure or disprove another archive. Independently revalidate original
SQL hashes and evidence before any separately governed history reconciliation.
This command cannot freeze writers, close an execution, submit a runbook, or
create a signed migration request.

## Boundary

Only `executor_persistence.runs`, `artifacts`, `operation_claims`, `evidence_exports`,
and `historical_evidence`, scoped to one explicit tenant, are copied. No other
domain tables, nonce store, migration history, schema, or configuration is modified.
The source endpoint is fixed to
`korenetprog.postgres.database.azure.com/korenet_fabric`; the target is fixed to
`korenet-sql-san-prod.database.windows.net/KoreNetProd`.

Source connection configuration must use that host/database, TLS verification and
port 5432; connection-string, stream and session-options overrides are rejected.
The PostgreSQL transaction queries the actual database, schema version, server
address and port. The target verifies actual `DB_NAME()`, `SERVERPROPERTY`, schema
version and the caller-bound existing `executor-persistence-v1` migration checksum.
TLS binds each connection to the configured fixed endpoint. No credentials are read
from environment variables or secret services by these modules.

## API

`planExecutorCopyWithDrivers(config, request)` is the default real-driver entrypoint.
It opens a PostgreSQL read-only repeatable-read transaction and a SQL serializable
read transaction. It only selects metadata/rows, validates them and rolls back both.
Planning does not acquire an application lock, insert rows or commit.

`bindGovernedExecutorCopyWithDrivers<DispatchContext>(host)` returns an execution
handler `(context, request, review)`. The host supplies `config`, `authorize` and
`authorizeCommit`. Driver instances are private and constructed only after initial
authorization. The core's equivalent dependency-injection seam is
`bindGovernedExecutorPersistenceCopy`; `planExecutorPersistenceCopy` accepts testable
transaction adapters. Neither binding installs or replaces any shared execution gate.

Request fields: `tenantId`, `correlationId`, `causationId`,
`expectedTargetSchemaSha256`; optional `maxRowsPerTable` (default 1000, cap 10000),
`maxBytes` (default 16 MiB, cap 64 MiB across normalized source and target rows),
`maxDurationMs` (default 60000, cap 300000). Per-query/connect timeouts are 15 seconds;
lock waits are capped at 10 seconds. Duration checks use a monotonic clock between
operations; an in-flight SDK request may run until its own timeout before cleanup.
Aggregated per-table byte/count checks run before bounded row materialization.

Review fields: `signedRequestSha256`, `approvalReference`,
`writerFreezeReviewReference`, `writerFreezeEvidenceSha256`. Compute the digest with
`copyRequestSha256(validatedRequest, reviewWithoutSignedRequestSha256)` before the
existing external approval workflow. It covers fixed endpoints, all validated
request fields and all review references. This helper hashes a request; it does NOT
sign it, verify approval, review writers, or mint readiness evidence.

The host MUST resolve the actual signed approval and writer-review artifacts and
verify that they bind this digest, tenant, identity, scope and lifetime. A reference
or digest alone is not an authorization or freeze. Initial authorization must run
inside the approved dispatcher after its existing exact confirmation phrase,
RS256 authority, PNR, kill-switch, tenant and replay controls. `authorizeCommit`
rechecks continued authorization/freeze/kill-switch immediately before commit using
the accepted dispatch capability; do not consume a one-use approval nonce twice.
An arbitrary callback returning success is NOT an approved live integration.

`emit` must use the host's correlated audit and mapped error/Teams routing. The host
owns validation/authorization rejections before adapters open. Returned outcomes
contain identifiers, counts and hashes, not rows, credentials or driver error text.
Precommit audit delivery failure prevents commit. Final audit/cleanup failures and
ambiguous commit failures produce `UNKNOWN`, never automatic retry or readiness.

## Copy Semantics

Execution uses a SQL serializable transaction and the cooperative
`executor-persistence-schema` transaction-owned exclusive application lock, matching
the existing schema-migration lock resource. This lock does not prove other writers
are frozen. Both stores' writers, schema writers and out-of-band writers need explicit
human-reviewed quiescence evidence; PostgreSQL repeatable-read cannot attest them.

All five source/target snapshots are validated before the first insert: exact column
sets, types/nullability, tenant, bounded text, GUIDs, hashes, JSON syntax, terminal
phases, keys, alternate idempotency keys and parent references. SQL metadata checks
verify column sizes, datetime precision, primary/unique/foreign keys, trusted enabled
constraints and absence of enabled triggers. Key preflight uses SQL `OPENJSON` and
the verified database collation to detect SQL-only uniqueness collisions. Unsupported
schemas/collations fail closed; no schema migration runs as a side effect.

Existing target rows must be an exact subset of source rows. Identical replay skips
inserts. Conflicts, target extras, unresolved `DISPATCHING`/`ACCEPTED`/`UNKNOWN` runs,
or duplicates block the entire copy. Only parameterized `INSERT` is permitted.
Raw outcome JSON and digest, receipt JSON text (including large numeric literals),
GUIDs, operation references, binary artifacts and bundles are preserved. Receipt
text comparison is deliberately stricter than semantic JSON equality.

UTC timestamps are selected as text, validated to calendar/microsecond precision,
and inserted as string parameters using explicit `CONVERT(datetime2(6), @value, 127)`.
No timestamp traverses JavaScript `Date` or `sql.DateTime2`. A nonzero seventh SQL
fraction digit is rejected. Fresh source and target reads reprove every row/key/hash
before commit. Every failure attempts target rollback and source rollback/close.

## Deployment Prerequisites And Order

1. Review/build the isolated MCP dispatcher and verify its host configuration,
   existing identity permissions, audit routes and approved operator-client binding.
   Its source is wired, but no production host is deployed or enabled by this change.
   Keep the serving executor SQL-only and preserve concurrent rollout work.
2. Package the declared `pg`, its TypeScript declarations and `mssql` dependencies.
   The PostgreSQL client only reads the migration source; it does not change the
   executor's SQL-only active persistence factory. Use a separately approved migration
   host: dispatching this copy through the source executor creates a non-terminal
   migration run in that same store, which correctly blocks its own copy. Do not
   exempt that run, omit it, or mark it complete before the copy commits.
3. Independently approve/deploy the SQL schema using its separate governed migration;
   obtain its checksum, full five-table inventory, permissions and restore evidence.
   Source needs CONNECT/SELECT/metadata access; planning target needs CONNECT/SELECT
   and metadata visibility. Governed copy additionally needs INSERT only on the five
   tables and transaction application-lock permission. No DDL/UPDATE/DELETE or RBAC
   changes are implemented here; an operator must verify effective least privilege.
4. Freeze/review all writers on both stores, resolve non-terminal runs, review source
   and target identity/schema/count/byte evidence, then sign the bound request through
   the established authority path. Do not treat a boolean as writer-freeze proof.
5. Only then may the isolated approved dispatcher invoke the bound handler. On `UNKNOWN`,
   reconcile independently before any replay. Successful identical replay is supported
   only after the previous outcome is known.
6. Independently run cutover verification and establish nonce/replay continuity in its
   actual store. Review runtime/schema/image/config compatibility and rollback safety
   before a separately governed authority/deployment change. Copy success is NOT an
   authority flip, nonce-replay proof, or blanket production readiness.

## Offline Validation

From the repository root, using this independent package:

```powershell
npm --prefix Tools\mssql-migration\executor-persistence-copy run typecheck
npm --prefix Tools\mssql-migration\executor-persistence-copy test
```

Driver tests use SDK spies, not database engines. Actual PostgreSQL/Azure SQL catalog
shapes, TLS/authentication, SQL syntax/collation/locking, permissions, concurrency,
triggers, continuity and failure recovery still require separately authorized
integration validation. No production query or write was performed for these tests.