# NCD Save Failure Remediation

Package: `NCD_SAVE_FAILURE_REMEDIATION` 1.0.0

## Latest Verified State

The resolved main-based candidate (base
`f24194d218b21e6ce379511e10ccb47b2bcacd5d`) passed all three NCD test files:
126 passed, zero failures, errors, or skips, independently checked in the JUnit
report. This includes the 17 import-based tests previously excluded. The candidate
HTML fixture now uses pytest-managed storage instead of a fixed `/data` path.

The initial complete run had 15 harness failures because Windows reports
`executable=None` in subprocess audit events. The runner now recognizes the exact
resolved Node executable and only its `-e` / `--check` test modes. Python outbound
socket operations and shell commands remain rejected; inherited credentials are
cleared and runtime paths are temporary. This is test-process isolation, not an
OS-level sandbox or evidence that arbitrary Node code has no network access.
No application validation or authorization gate was removed. The tested candidate
is still unpublished and undeployed; provider verification remains outstanding.

Authenticated browser inspection at `https://ncd.korenet.cloud/` on
2026-09-12 at 19:44:32.528 UTC confirmed the registry page and save handler load.
Inspection read function definitions only; no save, identifier override, mapping
proposal, approval, or provider-verification request was submitted.

The deployed main save failure branch displays missing requirements and a
correlation ID. Its identifier-override branch still falls back to
`Identifier override failed: Unknown error`. Search, override, and save responses
still use direct `.json()` parsing. `ncdSaveResponse`, `renderEvidenceMapping`,
and `submitEvidenceMapping` are absent from the live page. This directly confirms
the application release gap; it does not test a real failed save or establish
the correctness of displayed financial/compliance values.

The executor rollout has independently converged on digest
`sha256:81bd3f72e6410a7171063286799b23eb3654b2cb35578b96d0e3dd38462fdfd0`:
both observed pods used that image, and the rollout reported complete. NCD was
also observed at two ready/updated replicas with matching StatefulSet revisions.
No duplicate rollout was submitted with the supplied approval.

The NCD application remains on source-tagged image
`ebc6d32615e98e1e249eadc4e3394e3de9f8f68b`. Its corresponding source contains the
initial structured response hook, but not `api_evidence_mapping`,
`save_input_errors` call-site validation, or `ncdSaveResponse`. Infrastructure
recovery therefore does not establish deployment of the later application work.
Source-tag comparison is not an inspection of the application's image filesystem.

Additional local mapping hardening rejects malformed persisted mappings rather
than silently resetting them, invalid stored versions, absent proposer identity,
invalid source identifiers, and empty authenticated actor identity. All 29
focused mapping transition, HTTP-boundary and UI tests passed. These changes are
not deployed. Provider retrieval and artifact verification remain outstanding.

The following deployment and dry-run sections retain historical observations;
their earlier readiness and registration blockers are not the latest state.

## Accepted Dry Run Failure

The dry run with correlation `a50ae9e4-747c-4114-bf77-f675cd4c00e8`
was authorized on 2026-09-12 at 16:14:10 UTC, then returned FAILED. Approval
provenance confirms the signature was accepted; its nonce must not be reused.
The supplied parameters had `execute:false`. The returned error and pod logs
did not identify the underlying failing command.

Local follow-up fixes:
- Use the named `akskoreneet` context outside Kubernetes. Inside Kubernetes,
  require both service endpoint variables and the `korenet-copilot` mounted
  namespace, then use isolated in-cluster configuration instead of a workstation
  kubeconfig, following the neighboring Card Manager repair implementation.
- Classify command failures without exposing stderr: missing context, forbidden,
  authentication, connection, or generic command failure. Invalid workload JSON
  and schema have distinct codes. The public failure now retains this sanitized
  diagnostic and the failed stage.
- All 43 focused NCD repair/rollout tests and the executor typecheck passed.

The context mismatch is a code-backed hypothesis, not a confirmed explanation
of the original live failure. No further runbook was executed. Release the fixed
executor before obtaining a fresh approval and retrying the same dry-run scope.

## Executor Image Packaging

The executor Dockerfile now explicitly includes both NCD runbook contracts:
`rb-ncd-sidecar-port-repair-001.yaml` and
`rb-ncd-portal-statefulset-rollout-001.yaml`. Both staging paths include them:
the Python stager derives inputs from Dockerfile COPY directives, and the
PowerShell stager lists them explicitly. The full source directory compiles to
`dist`, which is copied into the final runtime image.

A final-runtime Docker build check requires non-empty contracts and compiled
NCD modules, then loads both modules and checks their IDs and dispatch exports.
It does not import the server entry point or execute either runbook.

Whole-Dockerfile staging parity also identified and repaired five missing
PowerShell inputs already required by the image: the Matilda onboarding script,
its two contracts and welcome ZIP, and the Bob rollout contract.

Local verification passed: 41 executor packaging/rollout/layer-limit tests,
nine staging tests, TypeScript compilation, compiled NCD module loading, and
PowerShell AST syntax checks. No new container image was built, pushed, or
inspected during this packaging change; ACR image contents remain unverified.
The candidate source commit must include these changes before building.

The executor image packages deployment runbooks, not the NCD application or
Core Banking binaries. Those changes require their respective service images;
shipping the executor alone does not deploy the application remediation.

## Deployment Check: 2026-09-12

Read-only checks against context `akskoreneet`, namespace `default` found the
`ncd-portal` StatefulSet at 1/2 ready. Pod `ncd-portal-0` was 2/2 Running;
`ncd-portal-1` was 1/2 CrashLoopBackOff. Previous logs from its
`african-ai-sidecar` show Gunicorn failing to bind `0.0.0.0:8080`
at 07:18:56-07:19:01 UTC. The observed app image was
`korenetsacr.azurecr.io/korenet/ncd-portal:ebc6d32615e98e1e249eadc4e3394e3de9f8f68b`.

The live `runbooks_listRegistered` response included
`RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001` as registered/executable, but did not
include `RB-NCD-SIDECAR-PORT-REPAIR-001`. The application rollout changes only
the application image and cannot repair the sidecar command/probe.

Local repair implementation:
[ncdSidecarRepairRunbook.ts](../../Tools/runbook-executor/src/ncdSidecarRepairRunbook.ts).
The sidecar repair and application rollout suites passed together: 37 tests.
The focused Python NCD regression command also passed on the current worktree.
Neither result establishes a built, published, or deployed release candidate.

Release prerequisites:

1. Build and release the executor version containing the tested sidecar repair,
  then verify that the live executor advertises that runbook.
2. Re-read the app image and bind a fresh operator-signed approval to the repair
  parameters below. The exact human confirmation is
  `CONFIRM RUNBOOK EXECUTION: RB-NCD-SIDECAR-PORT-REPAIR-001`.
3. Execute through the governed executor with passing PNR preflight and verify
  both pods, unchanged application image, and converged StatefulSet revisions.
4. Complete provider retrieval/verification and the remaining acceptance criteria
  before describing the full remediation package as ready for deployment.

Observed-baseline repair parameters (not an approval and not executed):

```json
{
  "execute": true,
  "expectedApplicationImage": "korenetsacr.azurecr.io/korenet/ncd-portal:ebc6d32615e98e1e249eadc4e3394e3de9f8f68b",
  "executionIntentObject": {
   "runbookId": "RB-NCD-SIDECAR-PORT-REPAIR-001",
   "requestedAction": "REPAIR_NCD_SIDECAR_PORT",
   "movesMoney": false
  }
}
```

No production state was changed during these checks. The local manifest has
concurrent modifications and was not applied.

## Implemented Locally

- Instrument and deposit save UI renders backend messages, missing requirements,
  and correlation IDs. Identifier override failures use the same formatter.
- Non-JSON HTTP errors display the HTTP status and available correlation header.
- Instrument update, identifier repair/override, and issuance failures return
  `success:false`, `status:BLOCKED`, `code`, `message`, `missing`, and
  `correlationId`. Server failures use `NCD-SAVE-001`; validation failures use
  `NCD-VAL-001`. Success retains existing response fields and adds `status:SUCCESS`.
- Registry persistence preserves typed protected-asset validation failures.
- Invalid submitted fields are rejected together before registry access: empty
  issuer/bank/jurisdiction text, malformed BIC/currency, non-finite amounts,
  out-of-range rates, and fractional or out-of-range terms. Amount strings retain
  their exact values; terms are never silently truncated. Partial legacy repairs
  do not acquire unrelated missing-field requirements.
- Global identifier publication follows protected-asset validation and persistence.
  A rejected save does not publish its candidate. A post-commit publication failure
  remains a successful save with a visible `NCD-SYNC-001` warning and correlated
  `NCD.SyncFailed` audit/error routing, so users are not told to repeat a committed save.
- Shared funding validation rejects NaN and infinity even outside the save route.
- Save outcome logs carry correlation/causation IDs, timestamp, instrument ID,
  hashed actor identity, redacted submitted-field metadata, validation results,
  HTTP status, and uncaught exception type. Raw payload values are not added to
  these new events.
- `NCD.SaveFailed`, `NCD.ValidationFailed`, and `NCD.Saved` use the existing audit
  and lifecycle publishers. Available observability routes errors to compliance
  or infrastructure error topics. Missing observability is explicitly logged.

## Human Evidence Mapping

Local freshness enforcement: the single-record save invalidates an APPROVED or
PENDING_REVIEW mapping if its KoreID, ISIN, amount, or currency binding no longer
matches. It persists `STALE` / `UNVERIFIED`, advances the mapping version once,
retains the original binding and review history, and records
`evidenceMappingInvalidated` in validation/audit results. Unrelated edits retain
approval. An isolated test executes the actual local persistence function and
checks both the saved record and prior revision. This does not establish provider
verification or deployment. Registry saves now also invalidate mappings for
records already changed by that request, before either local or PostgreSQL
persistence, including explicit bulk saves. They do not sweep unrelated stale
records. Tests cover all four registry persistence combinations and preserve
the pre-edit revision for local single-record saves. Direct writes outside these
portal persistence helpers are not covered by this assertion.

The instrument edit dialog now includes connector, provider transaction, and
settlement-record ID fields with submit/approve/reject actions. The corresponding
`GET/POST /api/instruments/{ncd_id}/evidence-mapping` route requires an M365 human
session in the KoreNet tenant with admin, superadmin, or ncd_admin role. Service
keys and other authentication methods cannot propose or review mappings.

Proposals bind the current KoreID, ISIN, amount, and currency. Reviews require a
different authenticated subject, an unchanged instrument binding, and the exact
current mapping version. Replacements require a new review. Persistence uses the
existing single-record revision and optimistic-concurrency mechanism. Mapping
read/write and rejected requests use the correlated audit/error response path.

An approved mapping remains `verification_status: UNVERIFIED`. It records the
human-reviewed association only; it does not authenticate artifacts, confirm
funding, create settlement records, or satisfy registry readiness. Provider
retrieval and verification are still outstanding. No live mappings were written.

## Unchanged Controls

ISIN/CUSIP/CINS and protected-asset validation remain enforced. Existing legacy
identifier repair exceptions remain unchanged. Euroclear validation still uses
the external confirmations supplied through `custody_registration_guard`.
Neither an internal reference nor a UI checkbox becomes external evidence.

## Outstanding Acceptance Criteria

### Quantum Audit Evidence Boundary

New NCD quantum audits use assessment version 2 and scope
`LOCAL_INTEGRITY_ONLY`. A SHA-256 digest binds the complete JSON instrument
snapshot without changing identifiers, amounts, or other source values.
Non-finite numeric values are rejected. Per-target HMACs and the composite seal
report local integrity only; the complete seals are retained for verification.

`targets_locally_sealed` and `local_integrity_complete` distinguish this local
result from external delivery. `targets_verified` remains zero, each target's
`delivery_status` is `NOT_VERIFIED`, and `audit_complete` remains false because
this function performs no external delivery verification. These are classical
hashes/HMACs, not a claim of post-quantum cryptography or depository acceptance.
Existing stored audits are historical records and are not rewritten by this
change. Version 1 delivery labels must not be treated as verified acknowledgments.

### OmegaFinal Evidence Assessment Integration

The existing tenant-authenticated evidence-mapping GET and POST responses now
include a versioned, read-only `assessment`. It checks mapping presence/version,
current instrument binding, source-ID syntax, approval status, and distinct
recorded maker/checker identities. It does not retrieve or authenticate provider
artifacts. `reviewReadyForVerification` means these local review checks passed;
`providerVerification` remains `NOT_PERFORMED` and `registryReadiness` remains
`NOT_DETERMINED`, even when an editable stored label says `VERIFIED`.

Mapping responses are not cacheable. Existing mapping audit/lifecycle events
include only allow-listed assessment metadata, not source IDs, amounts or the
instrument binding. The shared control-center catalogue discovers this existing
route and recognizes NCD's `/ready` endpoint. Discovery proves route registration,
not downstream reachability or delivery to Teams, Copilot, or Fabric.

The mapping panel never presents stored provider-verification labels as verified
evidence. It retrieves the assessment when opened and displays a retrieval failure
explicitly. Late read/write responses cannot overwrite a different instrument's
panel. After a mapping action it displays the returned local assessment only
for the matching mapping version. All three JavaScript copies are covered by
executable rendering, asynchronous response, and version-binding tests.

These changes are local, not a deployment attestation. The final local regression
run passed 154 tests with no exclusions. The shared-control-center adapter test
now uses an explicit catalogue fixture instead of a changing production count.
The assessment also reuses existing amount/currency and ISIN validation to reject
malformed instrument bindings; it does not normalize or repair source values.
No provider-backed verification or real instrument mutation was performed.

### Audit And Publication Outcomes

The local audit writer reports `persisted: true/false`; file-write failures no
longer return an apparently successful result. Failures log sanitized correlated
metadata, attempt event publication, and route infrastructure alerts through the
existing observer. Alert-routing failures are logged without exposing exception
messages or changing the outcome of an already-committed instrument save.

Lifecycle publication now waits for broker acknowledgment instead of starting a
daemon thread. SDK retries are bounded, the sender socket timeout is five seconds,
and each send has a ten-second timeout. This is not a ten-second request deadline:
multiple publications and connection/authentication work can add latency.
Missing configuration and rejected sends return `published: false`, log sanitized
metadata, and attempt infrastructure alert routing. Event envelopes carry
correlation, causation, timestamp, type and message identifiers while preserving
legacy consumer fields.

Save-response audit and publication failures add `NCD-AUDIT-001` and
`NCD-EVENT-001` warnings respectively. The UI displays these with the correlation
ID without changing `success: true` or inviting duplicate submission. Tests cover
broker acceptance/rejection, missing configuration, audit-write failures and
secondary alert failures using isolated files and mocked SDK calls.

This is acknowledged publication, not a transactional outbox. There is no atomic
commit spanning registry, audit and broker, no persisted replay queue, and no
consumer-delivery or Teams-receipt guarantee. A timeout can leave broker acceptance
uncertain; manually resubmitting the instrument is not a safe replay mechanism.

### Remaining Source And Delivery Requirements

- Full issuance-readiness validation of all seven requested fields is not implemented;
  the new ingress checks validate submitted edits, not the existence of funding or
  settlement records.
- Automatic funding-evidence and settlement linking is blocked on an approved
  read-only lookup contract. Searches of the portal, shared custody integration,
  NCD API, and nearby persistence paths did not establish that contract.
  Editable `deposit_*` fields alone do not prove an external funding receipt or
  an existing settlement. The similarly named National Currency Deposit API is
  not an instrument evidence source.
- A concrete candidate, `corebanking_getTransactionArtifacts`, requires connector ID
  and transaction ID. The human mapping workflow now records those identifiers,
  but no provider-backed mappings were supplied or verified during this task.
  The gateway's synthetic fallback has been removed locally: unavailable provider
  health, posting status, artifacts, and nostro reads now return correlated
  `503 BLOCKED` responses rather than constructed confirmations or zero balances.
  Read responses are checked against route-specific DTO shapes and requested IDs;
  malformed JSON, HTML, ambiguous fields, and missing required values are rejected.
  Genuine empty provider lists remain empty lists, not proof of funding. Actual
  institutional catalog account/balance/transaction reads remain supported.
  Caller cancellation propagates without falling back; provider timeouts remain
  unavailable. See
  [ConnectorObApiGatewayService.cs](../../CoreBanking.Connectors.Module/Services/ConnectorObApiGatewayService.cs).
  These changes have local mocked-provider test coverage only; no live provider
  or deployment was tested. Read validation does not authenticate artifact content
  or establish that a transaction funds a particular NCD.
  A provider-backed, tenant-authorized mapping and verifiable artifact contract
  are required before enabling automatic linking.
- The source must define tenant scope, exact instrument identity, evidence and
  settlement identifiers, verified status/provenance, amount/currency matching,
  ambiguity handling, and authorization. Do not infer a join from amount/name.
- The complete requested registry-readiness gate and `NCD.RegistryBlocked` /
  `NCD.RegistryReady` events remain pending that source integration.
- No settlement creation, money movement, or financial evidence fabrication was
  implemented or performed.
- Audit storage is a local append file, not an immutable or cross-replica ledger.
  Lifecycle sends now report acknowledgment, but durable replay, Teams receipt,
  production configuration and rollout remain unverified. Publication follows
  persistence; there is no distributed atomicity or replay across those stores.

## OMEGA_FULL Follow-up: Local Candidate

The following additions are implemented locally and have not been published or
deployed. They preserve the existing human RBAC/BPM and agent/runbook boundaries.

- Shared profile flags now respect an explicitly disabled primary setting instead
  of falling through to an enabled alias or default. Blank/unset primary settings
  still consult their aliases. Existing defaults remain unchanged.
- The product-fabric runtime and offline verifier accept canonical `OMEGA_FULL`
  as well as legacy `OMEGAFINAL`. The runtime rejects unsupported modes and reports
  `operatingMode=OMEGA_FULL` with `modeEvidenceScope=CONFIGURATION_ONLY`. The source
  contract and its governance/execution settings are not rewritten. This is a
  compatible name for the existing fabric contract, not a new authority grant,
  external-delivery attestation or assertion that all integrations are active.
- `GET /api/download/<filename>?existing_only=true` serves an existing file without
  cleanup, regeneration or registry writes. It returns a non-cacheable response
  marked `X-NCD-Document-Source: existing-file`. A missing file returns
  `404 NCD-DOC-NOT-FOUND`, scoped to the serving replica; this does not prove the
  document is absent from another replica or external store. Invalid option values
  are rejected. Omitting the option preserves the existing download behavior.
  The existing authentication boundary is unchanged.

The combined shared-profile, control-center, product-fabric and NCD regression
selection passed **385 tests** after formatting. This includes executable tests
for flag precedence, runtime/offline mode acceptance and rejection, governance
preservation, exact document bytes and absence of cleanup/regeneration calls.
These tests use local fixtures; they are not authenticated production checks.

Still outstanding:

- Provider-backed funding/settlement linkage needs approved connector and
  transaction mappings plus an artifact/provenance verification contract. No
  mapping or receipt is inferred from an amount, name or editable status flag.
- Original R60bn and Chase documents and authenticated portal access are required
  for document-specific put/call and post-deploy workflow verification.
- Durable change-notification replay is now implemented in the local candidate
  described below. Production migration, consumer adoption and activation remain
  pending; legacy lifecycle publication is not automatically made transactional.
- End-to-end delivery receipts for Teams, Copilot, Fabric and other configured
  surfaces remain unverified. Catalogue presence is not delivery evidence.
- These additions need an isolated release review, build and separately confirmed
  rollout. The earlier completed NCD rollout did not include this follow-up.

## Durable NCD Change Feed: Local Candidate (2026-09-23)

The PostgreSQL store now supports an opt-in transactional outbox in
`korenet_infrastructure/persistence/ncd_event_outbox.py`. Successful single-record
insert, update (including revision capture), and delete stage a
`NCD.RegistryChanged` notification using the same cursor and transaction. If
staging fails, the instrument change and revision roll back together. No
production database was modified during implementation.

The event contains an immutable message ID, tenant, correlation/causation IDs,
UTC timestamp, operation, NCD/KoreID identity and a SHA-256 snapshot digest. It
does not include amounts, account details, document content or the complete
instrument. The digest is local integrity evidence, not bank or depository
attestation. This is a new change-notification feed on `ncd-instruments`, not a
replacement for the portal's existing `INSTRUMENT_ISSUED` or `NCD.Saved` messages.
Existing subscribers must explicitly adopt this event contract. No historic
notifications are backfilled or replayed automatically.

The bounded relay uses PostgreSQL `FOR UPDATE SKIP LOCKED`, a committed lease
token, a 120-second lease, capped exponential retry delay and at most five
attempts. It acknowledges the outbox row only after broker acknowledgment and
only while it still owns the unexpired lease. A crash or ambiguous send may
redeliver the same message ID. Expired final-attempt leases become visible dead
letters rather than being retried forever. It never replays an instrument save,
approval, payment or settlement. Ordering across multiple workers is not promised.

Consumers can use `consume_once(connect, consumer_id, payload, handler)` to insert
an inbox record and apply their database projection with the supplied cursor in
one transaction. A duplicate is ignored only when its payload hash matches;
conflicting content is rejected. Failed handler writes and deduplication records
roll back together. Exactly-once effects apply only to writes on that transaction:
external HTTP, Teams, Fabric and other side effects need their own idempotent
delivery adapter/outbox. Consumers acknowledge their broker message only after
this transaction commits, and must abandon/dead-letter failures appropriately.

### Configuration And Activation

1. Build and review a new immutable NCD image containing this follow-up. The
  previously deployed image does not contain it. Keep outbox mode disabled
  while verifying the existing authoritative PostgreSQL registry and tenant.
2. Through an approved migration path, provision the outbox and inbox DDL using
  the module's `--provision` mode in the configured dashboard database. This
  mode performs DDL and is not a read-only check; it was run only against the
  disposable test database here. No production migration was submitted.
3. Configure `NCD_EVENT_OUTBOX_ENABLED=true` and the actual UUID in
  `NCD_EVENT_TENANT_ID` on the portal. An explicitly conflicting instrument
  tenant is rejected. File-store fallback and whole-registry replacement are
  refused in this mode, because they cannot provide this transaction contract.
  Provision/seed the existing registry before activation. No new tenant grant
  or authority is introduced by these settings.
4. Configure the relay's `KORENET_PG_CONNECTION_STRING` through the existing
  approved secret reference, `KORENET_DASHBOARD_DB` to the same database,
  `NCD_EVENT_SERVICEBUS_NAMESPACE` to the approved Service Bus hostname, and
  the same tenant/enable settings. Delivery uses `DefaultAzureCredential`;
  provision least-privilege Data Sender access on the lifecycle/error topics
  through the existing identity approval process, not inline credentials.
5. `python -m korenet_infrastructure.persistence.ncd_event_outbox --render-job`
  renders a suspended CronJob. It additionally requires `NCD_OUTBOX_IMAGE`
  (NCD image digest), `NCD_OUTBOX_NAMESPACE`, `NCD_OUTBOX_SERVICE_ACCOUNT`,
  `NCD_OUTBOX_DB_SECRET_NAME` and `NCD_OUTBOX_DB_SECRET_KEY`. It does not apply
  anything or connect to PostgreSQL/Service Bus. The spec uses non-root UID1002,
  a read-only filesystem, dropped capabilities, resource limits, a 90-second
  job deadline, no job retries and `concurrencyPolicy=Forbid`. The deadline is
  shorter than the lease; interrupted work is recovered by later runs.
6. Review and deploy the suspended schedule through the governed deployment path.
  Verify consumer handling/deduplication and existing infrastructure-error topic
  routing to Teams, then authorize activation. No schedule was applied here.
  The command without mode flags runs one bounded relay batch; it is not a daemon.
7. `--status` performs a tenant-filtered read-only query returning queue counts,
  oldest timestamps and expired leases. It explicitly reports
  `consumerDeliveryVerified=false`: broker acknowledgment is not downstream
  delivery evidence. Dead-lettered rows are retained; there is no automatic
  requeue or purge. Recover them only after diagnosing the failure and reviewing
  the original immutable message ID and consumer deduplication state.

Delivery failures emit sanitized correlated JSON and attempt publication to
`korenet-infrastructure-errors`. Error-routing failures are also logged and return
a failing worker exit; exception messages and credentials are not exposed. The
worker cannot guarantee alert delivery during a broker outage. Monitor its job
failures and queue status independently. Teams receipt remains unverified.

### Validation

The combined NCD/shared-contract suite passed **444 tests**. The outbox suite
passed **59 tests** against a disposable localhost-only PostgreSQL16 database,
then passed again in a clean environment with only pytest and psycopg2-binary.
The JUnit report independently confirmed zero failures, errors or skips. Tests
cover atomic rollback, revision preservation, concurrent leasing, retry identity,
lease loss, dead-letter exhaustion, tenant isolation, transactional consumer
deduplication, sanitized alerts, non-submitting job rendering and read-only status.
Broker calls are mocked; no production event or instrument was submitted.

The portal requirements now explicitly include `azure-identity>=1.17.0,<2` for
the relay's managed-identity adapter. Mocked-SDK tests cover acknowledgment,
resource cleanup on success/failure, stable message IDs, allowlisted topics and
rejection of malformed namespaces or envelope metadata before credentials are
created. Dependency and Dockerfile changes trigger the focused CI workflow.

A local-only validation image layered these candidate modules and requirements
onto the previously verified NCD runtime. Its offline smoke check passed as
UID1002 with networking disabled, read-only filesystem and dropped capabilities:
Azure Identity 1.17.1 and Service Bus 7.14.3 imported, real SDK message construction
worked, and suspended job rendering succeeded. No credentials were instantiated
and the portal application was not started. This overlay is not a clean-source
release build, was not pushed, and is not production deployment evidence.

`.github/workflows/ncd-outbox-ci.yml` runs this suite with an isolated PostgreSQL
service and rejects skipped tests. The workflow YAML was parsed and its boundaries
validated locally; the workflow has not been published or run on GitHub yet.

Still external/unverified: provider-backed funding and settlement artifacts,
original-document terms and signatures, authenticated browser acceptance,
downstream delivery receipts, live identity grants and migration/rollout. No
claim of full OmegaFinal operational or financial readiness follows from these
local tests.

## Focused Verification

The latest side-effect-free local regression selection passed 106 tests covering
mapping transitions, persistence, save API behavior, and UI helpers. Identifier
lookup HTTP failures, malformed responses, and BLOCKED results stop the actual
save handler before any override or update request in all three script copies.
Response parsing requires both HTTP success and boolean `success:true`, and
rejects contradictory `status:BLOCKED` responses. It also
preserves main's authoritative `failedChecks` output in the validators and uses
that list in the frontend when `missing` is absent. An explicitly empty failure
list does not reintroduce waived legacy identifier checks; older responses without
the list retain the boolean fallback. The validator-to-response regression checks
that missing evidence, not unchanged legacy identifiers, is reported as blocking.
The suite also
parses every inline script from the evaluated Python portal HTML literal using
`node --check`, without importing the application or running startup migrations.
This is not an authenticated browser test, provider verification, or evidence
that the local application changes are present in a deployed image.

Run the isolated tests without importing portal startup migrations:

```powershell
python -m pytest tests/test_ncd_single_instrument_isolation.py tests/test_ncd_rollback_api.py tests/test_ncd_portal_html.py -q -k "test_ncd_single_instrument_isolation or mapping or save_error_formatter or registry_save_preserves or complete_embedded or failed_identifier_search or invalid_input_is or pre_save_validation or save_failures_have_contract or malformed_save or guard_failure_returns or database_failure_is or save_success_preserves or rejected_save_never or publication_follows_commit or index_failure_reports"
```

The HTTP tests execute the actual route functions with isolated Flask state and
mocked persistence/integrations. Frontend tests execute the actual error helpers
in Node. They do not replace authenticated browser or deployed-service checks.

Core Banking gateway regression command (46 tests passed locally):

```powershell
& 'C:/Program Files/dotnet/dotnet.exe' test KORS.GoLive.Module.Tests/KORS.GoLive.Module.Tests.csproj --filter FullyQualifiedName~CoreBankingConnectorRegistrationTests --no-restore --nologo -v minimal
```

The gateway changes cover GET responses only. Posting execution was not changed
or exercised. Unavailable responses are structurally logged by the gateway;
MCP callers route failures through the existing error publisher. Direct-call
EventBus delivery and Teams notifications remain unverified.
