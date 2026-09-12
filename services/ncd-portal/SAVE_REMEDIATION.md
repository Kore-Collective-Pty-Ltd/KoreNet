# NCD Save Failure Remediation

Package: `NCD_SAVE_FAILURE_REMEDIATION` 1.0.0

## Latest Verified State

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
- Existing audit persistence and lifecycle publication are best-effort. Durable
  delivery, Teams receipt, production configuration, and rollout are unverified.
  Publication now follows persistence, but this patch does not claim distributed
  atomicity or automatic retry across those stores.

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