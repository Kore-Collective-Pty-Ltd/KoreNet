# Inward Webhook Deployment Proposal

## Lane 7 SQL Server Candidate (Not Deployed)

Persistence now uses `ici.store.SqlServerStore` and `pyodbc==5.2.0`.
The service image installs Microsoft ODBC Driver 18 on Debian 12; the driver
and migration are packaged, but migrations are never run at application startup.
No real evidence, payments or bank traffic were submitted by this change.

Configuration mappings:

| Previous | SQL Server candidate |
|---|---|
| `ICI_PG_CONNECTION_STRING` | `ICI_SQL_CONNECTION_STRING` |
| `KORENET_PG_CONNECTION_STRING` fallback | `KORENET_SQL_CONNECTION_STRING` fallback |
| `ICI_PG_TIMEOUT_S` | `ICI_SQL_TIMEOUT_S` (positive seconds, default 15) |
| No tenant binding | `ICI_TENANT_ID` (required UUID for durable persistence) |
| Implicit in-memory fallback | `ICI_ALLOW_IN_MEMORY=true` (development only) |

Provide an approved connection-string reference with
`Driver={ODBC Driver 18 for SQL Server};Encrypt=yes;TrustServerCertificate=no`
and the approved database/authentication settings. This change creates no secret,
identity, SQL permission or deployment reference outside this service directory.
Old PostgreSQL variables are ignored, never reinterpreted as ODBC strings.

Static migration: `db/migrations/001_inward_evidence_sqlserver.sql`.
It uses guarded table creation, rerunnable triggers, one transaction and
`XACT_ABORT`; use a GO-aware operator tool with stop-on-error (e.g. sqlcmd `-b`).
Existing incompatible table shapes fail rather than being modified implicitly.
Only this service's evidence tables and append-only audit are created. The
existing `kore_control.autonomy_latch` is an external prerequisite and is not
created, armed or changed here. The confirmation write retains its latch check.

Keys are tenant scoped; statement entries have a composite tenant/header foreign
key. `UPDLOCK,HOLDLOCK` reads plus unique constraints serialize duplicate keys;
matching fingerprints append duplicate audit records, while changed-content
replays roll back. Statement headers, lines and audit commit together. No UPDATE,
DELETE, MERGE, payment-state mutation or automatic database retry is used.
Money/source dates remain strings (no SQL decimal conversion or rounding), raw
payload hashes are checked when payloads are present, and unknown/null outcomes
are not converted to credit confirmation. Fingerprints exclude only capture time
so identical redelivery can be recognized without modifying the original record.

Before release, operators must verify the target database, Driver 18/TLS and
approved identity, schema application and second-run behavior, latch compatibility,
least-privilege SELECT/INSERT grants, concurrent duplicate/replay behavior,
rollback after a failed line/audit write, and an approved data-transfer/reconciliation
plan for historical PostgreSQL evidence. No historical data was transferred.
Use a separate tenant-bound instance/channel for each tenant; this does not add
per-request tenant authentication, RLS or timestamp/nonce webhook replay protection.
Existing unauthenticated evidence reads remain a partner-release blocker.
Image build and live SQL Server execution are unverified.

Offline verification (2026-10-11, Python 3.13): run from this service directory
with `ICI_ALLOW_IN_MEMORY=true` for endpoint tests and no production credentials.

```powershell
python -m pytest -c pytest.ini --confcutdir=tests tests/test_service.py -k "sql or persistence_error" -q
python -m pytest -c pytest.ini --confcutdir=tests tests -q
```

Focused persistence tests: 13 passed. Full service tests: 129 passed, 2 failed.
The failures are the existing `test_capture_telemetry_excludes_bank_details`
bank.api cases (signed/unsigned): their expected metadata omits the existing
messageType/channel/entryCount fields. That telemetry code and those expectations
were not changed by this migration. No unrelated repair was made.
The fake driver verifies SQL parameter counts, tenant predicates, transaction
rollback/close, exact money/null/UNKNOWN values, and replay outcomes. The static
migration test checks structure only; it does not prove SQL Server compilation
or concurrent locking. Editor diagnostics report no errors in modified production
Python files and an unresolved pytest import in the editor's selected environment.

Status: HANDLER_REGISTERED_IN_LOCAL_SOURCE; EXECUTOR_RELEASE_PENDING.
Owner approved adding the scoped handler in this conversation. No image build,
executor deployment, ingestor deployment or payment execution was performed here.

## Verified Baseline

Read on 2026-09-12 using Kubernetes MCP with explicit context `akskoreneet`:

- Target: `default/inward-confirmation-ingestor`, container `ingestor`.
- Current image: `korenetsacr.azurecr.io/inward-confirmation-ingestor:20260814-bankapi`.
- Deployment generation and observed generation: 10.
- Desired, ready and available replicas: 2 each. This is replica status, not proof
  of database connectivity or bank delivery.
- Ingress: `inward-confirmation-ingestor`, host `inward-confirmations.korenet.cloud`.
- Existing paths: `/api/v1/inward` and `/api/v1/evidence`, both Prefix.
- The current prefix already covers the new camt052 route; no ingress widening needed.
- Candidate: seven locally modified source/test files plus WEBHOOK_HANDOVER.md.
- Offline verification: 107 tests passed using the service-local conftest boundary.

The live runbooks_listRegistered catalog read before implementation contained no ingestor-specific build or
rollout handler. `RB-DEPLOY-001` is APIM-only, `RB-OPERATIONAL-DEPLOYMENT-001`
is verification-only, and `RB-MCP-GOLIVE-SCOPE-ROLLOUT-001` targets mcp-golive,
not this service. None may be repurposed by substituting this deployment name.

## Approved Local Implementation

Identifier: `RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001`.
The handler and catalog/dispatcher entry are now implemented in executor source.
This does not assert registration in the currently running executor and is not
an execution confirmation request.

The implemented handler will:

1. Accept only an immutable digest in the inward-confirmation-ingestor ACR repository,
   with source revision and candidate test/build evidence attested by the signing operator.
2. Require the existing signed approval, exact confirmation, PNR and kill-switch checks.
3. Pin context, namespace, deployment and container to the baseline above; reject other targets.
4. Resolve and verify the current running digest for rollback. The current tag is not
   an immutable rollback attestation. Refuse concurrent image/configuration drift.
5. Update only the ingestor image, preserving all environment references, secrets,
   service account, replicas, volumes, ingress, Service and database contents.
6. Verify rollout, the new route and enforced HMAC without ingesting test evidence
   into production. An unsigned request must be rejected, never persisted.
7. Restore the exact reviewed rollback digest on failed rollout verification and
   publish correlated audit/error events with the existing executor notification flow.

No payment execution, R1 bank test, secret creation/rotation, ledger mutation,
bank message generation, automatic database migration or permission widening is
included. Handler registration was owner-approved; actual rollout retains its
separate execution confirmation. Audit/Teams routing stays in the existing executor path.

Source files:
[handler](../../Tools/runbook-executor/src/inwardIngestorRolloutRunbook.ts),
[tests](../../Tools/runbook-executor/src/inwardIngestorRolloutRunbook.test.ts),
[runbook specification](../../config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml).
Verification: 32 focused handler/registration tests passed, including neighboring
portal registration tests; full executor TypeScript typecheck passed. All these
tests are offline. They do not establish live cluster RBAC or HTTP reachability.

## Release and Invocation Inputs

The signed parameter object must contain:

- `image`: new immutable ingestor ACR digest.
- `rollbackImage`: current digest attested by all Ready pods owned by this Deployment.
- `expectedCurrentImage`: exact existing deployment image (tag or digest).
- `expectedDeploymentUid`: current Deployment UID.
- `expectedSpecSha256`: hash of the complete live Deployment spec using the exported
   `inwardDeploymentSpecSha256` helper. Object keys are sorted, arrays retain order.
- `sourceCommit`: 40-character source revision.
- `buildEvidenceSha256`: SHA-256 of the build evidence reviewed by the signing operator.
   The handler records this binding but does not independently verify OCI provenance.
- `rollbackOnFailure: true` and `execute: false` for the first server-side dry-run.
- `executionIntentObject` exactly as documented in the runbook specification.

The handler uses asynchronous commands and fixed `--context akskoreneet -n default`.
The executor must have that context mapped to the correct cluster and permission
to get/patch this Deployment, list pods and ReplicaSets, and watch rollout status.
This change creates no RBAC grants, kubeconfig, secrets or namespace-wide mutation
capability. Missing access fails closed. JSON Patch is image-only and tests UID,
resourceVersion and full spec to refuse concurrent changes.

Release sequence: build and deploy the reviewed executor through its existing
approved release workflow; verify the live catalog exposes this exact handler;
build the ingestor candidate and verify its digest/source evidence; refresh the
baseline and rollback attestation; obtain a signed dry-run request and its exact
confirmation; inspect the dry-run; then obtain a new signature and confirmation
bound to `execute: true`. Do not reuse the dry-run nonce/signature for live rollout.

Unsigned empty POST verification checks missing-signature rejection for pacs002,
camt052, camt053, camt054 and mt940. No signing secret is read and no evidence is
submitted. Configuration readiness does not prove bank, database or bus connectivity.

## Connection Repair Follow-Up

The approved dry-run retry with correlation `982f15df-0394-43f1-a310-143be593a452`
passed authorization and reached the handler but failed. Its exact failed stage
was not returned to the caller; do not attribute that failure conclusively to
one cause without the detailed audit record.

The deployed handler forces a named local kubeconfig context while the executor
Deployment has no explicit kubeconfig mount or setting. A local repair now uses
the existing in-cluster ServiceAccount pattern in korenet-copilot and retains the
named akskoreneet context outside a pod. Signed Deployment UID/spec checks remain
unchanged. The repair is not deployed. Verification: 27 handler tests and executor
typecheck passed. Sanitized Kubernetes failure codes are included in the result.

Read-only impersonated authorization checks on 2026-09-12 show that
`system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa` can list pods and
ReplicaSets in default, but cannot get, watch or patch the specific Deployment
`inward-confirmation-ingestor`. Publishing the connection repair alone will not
resolve this permission blocker. A separately approved, resource-name-scoped
Role/RoleBinding is required; no RBAC was changed by this investigation.

## Outstanding Release Inputs

- Governed executor release containing the implemented and tested registration.
- Reviewed source revision and immutable ingestor build digest.
- Attested rollback digest and refreshed live baseline immediately before rollout.
- Confirmation that current persistence migrations support all existing statement tables.
- Evidence-read access review: current ingress exposes `/api/v1/evidence`; the
  application reads are unauthenticated. This proposal does not silently change access.

No digest, signature, bank acknowledgement or deployment result is invented here.
Partner instructions and known delivery limitations remain in
[WEBHOOK_HANDOVER.md](WEBHOOK_HANDOVER.md).