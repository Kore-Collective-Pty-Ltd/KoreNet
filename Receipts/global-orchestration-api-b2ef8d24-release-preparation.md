# Global Orchestration API Release Preparation

Status: BUILD VERIFIED; NOT DEPLOYED; GLOBAL ORCHESTRATION NOT READY.

Latest follow-up: [PR #7340](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7340) merged as `fce141ed42233618e0fdc212aac70aee7844b26d`. The older image and dry-run packet below EXCLUDE those fixes and must not be used to represent deployment of the completed caller-repair release. See the latest release section at the end.

## Build Evidence

- Source: `b2ef8d24247019f5bb1bdcf50e6aa346f9ae211b`, merged [PR #7332](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7332).
- [Workflow 34845773598](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34845773598), build job `103987546114`, ACR run `df6cd`: successful. Deployment job skipped.
- Source tag: `korenetsacr.azurecr.io/korenet-api:20260914-b2ef8d242470`.
- Build log and independent registry manifest inspection agree on `sha256:3d91c472e8f71578c31ea3d913bd77b966c401358565beefeb72675f4c200dd1`.
- Image pulled and `dotnet --list-runtimes` passed with networking disabled, read-only filesystem, dropped capabilities and no application startup. Microsoft.NETCore.App and Microsoft.AspNetCore.App: `10.0.12`.
- This runtime check is not an API startup, integration, security-scan or migration test. Earlier focused caller tests passed before merge; they were not rerun here.

## Refreshed Rollback Baseline

Read through context `akskoreneet`, namespace `default` during this preparation:

- Deployment `korenet-korenet-api`, UID `865d11e1-2c4b-49db-a4f9-68f4edd46236`.
- Generation and observed generation `492`; ready replicas `2`, desired replicas `2`.
- Spec and both Ready pods attest `korenetsacr.azurecr.io/korenet-api@sha256:90610167a734813283eb2ac43a5137c7d5bbe8ebe69a1421f171581bdd1a6c50`.
- Pods: `korenet-korenet-api-58df7c49c6-cp598`, `korenet-korenet-api-58df7c49c6-klhvr`.
- Selector: `app.kubernetes.io/instance=korenet,app.kubernetes.io/name=korenet-api`.
- Both FNB account bindings already reference their identically named keys in `korenet-secrets`: `FNB__TreasuryAccountId`, `FNB__CorporateAccountId`. Only reference metadata was read, not secret values.
- Baseline is a snapshot, not a lock. Refresh before live signing/execution.

## Unsigned Dry Run

[Parameters](global-orchestration-api-b2ef8d24.dry-run.parameters.json) target `RB-DEFAULT-KORENET-API-ROLLOUT-001`. JSON and inspected adapter input invariants passed local validation.

`execute=false` prevents the adapter's deployment patch. Its intent requires `verificationOnly=false` even for this dry run. The dry-run branch reads the rollback pod and deployment baseline; it does not perform the live branch's server-side patch validation or application probes.

The live adapter additionally reconciles the two FNB account-secret references above. Their observed values already match. No live packet, approval signature, runbook invocation or production mutation was performed here.

The owner must provide fresh context-bound approval and the exact confirmation phrase. The executor must enforce authorization, PNR and kill-switch checks. A later live execution requires a separately signed `execute=true` packet; do not reuse the dry-run envelope.

## Remaining Scope

This image ships caller repairs only. It does not establish the missing internal topology/hydration routes, tenant-owned record sources, destination contracts, durable server idempotency or complete global migration safety. No global migration, topology or hydration mutation has been run. See the [governed proposal](../docs/operations/global-orchestration-governed-proposal-20260913.md) for the unresolved implementation requirements.

## Unreleased Endpoint Follow-up

The subsequent local repair in [topology](../Common.Fabric/Services/GlobalTopologyOrchestrator.cs) and [hydration](../Common.Fabric/Services/GlobalHydrationOrchestrator.cs) is NOT included in the image above or its dry-run packet.

- Default API address now includes the observed Service port: `http://korenet-api.korenet.svc.cluster.local:8080`.
- Each caller honors `BaseAddress` on its named `HttpClient` (`GlobalTopologyOrchestrator` or `GlobalHydrationOrchestrator`). Configuring that client through the host's existing `AddHttpClient` registration overrides the API address, including an optional path prefix. Other service, event and Graph endpoints are unchanged.
- Endpoint maps are instance-local; configuring a second caller cannot redirect the first caller.
- Base addresses containing user information, queries or fragments are rejected before any request, without including the supplied URL in the exception.
- The four routing regressions failed before the repair. All 58 tests in `GlobalOrchestratorFailureTests` passed after the repair, with zero failures or skips. TRX: `.tmp/global-endpoints-adadda76-results/global-endpoints-final.trx`.

This is a caller transport fix, not proof of the server routes or a complete migration implementation. It requires a new source-bound image and refreshed deployment packet before release; no production changes were made.

## Unreleased Migration Failure-path Repair

[MigrationOrchestrator](../Common.Fabric/Services/MigrationOrchestrator.cs) now stops full migration after a rejected phase, checks cancellation before starting and between phases, and propagates caller cancellation. An exception no longer starts the UV pipeline, quantum handshake, transaction lookup or variant-signing fallback. Failed results no longer assert enabled autonomy flags.

Failures emit correlated `MIGRATION_FAILED` evidence through `IAuditTrail`; audit failures propagate. This abstraction is log-only unless persistence is registered and does not prove Service Bus or Teams delivery. Those delivery requirements remain unresolved.

All 64 tests in `GlobalOrchestratorFailureTests` passed with zero failures/skips after this repair. TRX: `.tmp/global-endpoints-adadda76-results/global-migration-final.trx`. This follow-up also is not present in the image or dry-run packet above.

Full completion still requires approved source/destination mappings with tenant ownership, concrete server request/response and record-provenance contracts, durable idempotency/checkpoints, and verified error/notification delivery. Existing phase methods still derive counts and integrity claims from HTTP acknowledgments; these are not verified record-level migration evidence. No real migration or financial operation was executed during tests. Deployment requires a new source-bound image, refreshed baseline and separately approved runbook execution.

## Unreleased Integrity-response Repair

`ValidateMigrationIntegrityAsync` now requires a complete lower-camel-case JSON representation of the existing `MigrationIntegrityResult` record from every endpoint. This is a caller-side acceptance contract, not evidence that a server implements it. Empty, null, HTML, missing-field, duplicate-field, unknown-field and contradictory responses are rejected. Non-2xx responses, transport failures, invalid evidence and checked-count overflow propagate rather than becoming invented discrepancy or resolution totals.

Reported counts are summed with overflow checks. Completion and verification flags are combined across all reports; `VerifiedAt` retains the oldest source report timestamp rather than substituting the current time. These totals represent endpoint-reported counts, not deduplicated records. Cross-endpoint overlap, tenant identity, source freshness and provenance remain unverified. Other migration phases still infer results from HTTP acknowledgments and need their own approved evidence contracts.

Caller cancellation propagates, HTTP requests/responses and the concurrency semaphore are disposed, and failures carry correlated audit evidence. Audit persistence and bus/Teams delivery limitations above remain. Existing validation request semantics, including `AutoResolve=true`, are unchanged; this method is not a read-only production probe and was exercised only against test doubles.

Five of six initial integrity cases reproduced the old defect. All 75 caller regressions passed after the repair, including inconsistent counts/flags, malformed JSON, overflow, HTTP/transport errors and in-flight cancellation. TRX: `.tmp/global-endpoints-adadda76-results/global-integrity-final.trx`. No production calls, image rebuild or deployment occurred; the earlier image and approval packet exclude this change.

## Unreleased Ledger-response Repair

`MigrateLedgerDataAsync` now accepts a complete lower-camel-case JSON representation of the existing `LedgerMigrationResult` record. HTTP acknowledgment alone no longer increments migrated or voided record counts or asserts ledger integrity. Missing, duplicate, unknown and malformed fields, negative/fractional/string counts, default timestamps and successful-but-unverified reports are rejected. This is a caller-side requirement; no matching live server contract has been established.

The caller preserves valid partial report states, sums endpoint-reported counts with checked arithmetic, and retains the oldest reported migration timestamp. Counts are not deduplicated record-level evidence; endpoint coverage, provenance, tenant ownership and freshness remain unresolved. HTTP/transport errors and malformed reports throw rather than return zero or fabricated totals. An error does not prove the server performed no write, so no automatic retry was added.

Cancellation propagates before and during requests. Request, response and semaphore resources are disposed. Requests share a correlation ID and failures emit `LEDGER_MIGRATION_FAILED` through the existing audit abstraction; its persistence and delivery limitations remain unchanged. Request semantics, including `VoidLegacy=true`, are unchanged and were exercised only with test doubles.

All six initial ledger regressions reproduced the defect. All 88 caller regressions passed after repair, including both aggregate overflow paths, contradictory reports, cancellation, HTTP/transport failures, no retries and phase sequencing. TRX: `.tmp/global-endpoints-adadda76-results/global-ledger-final.trx`. Account, currency and activation response evidence remain outstanding. This change is local only and is excluded from the earlier image and dry-run packet.

## Merged Caller Repair Release

- PR: [#7340](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7340), merged `2026-09-14T14:48:10Z`.
- Tested branch commit: `0e9d3c1e83936ef381cad28ae3fe40d0e5c5e62b`.
- Merge commit: `fce141ed42233618e0fdc212aac70aee7844b26d`.
- All five merged files match the tested main-based snapshot byte-for-byte. Shared worktree HEAD and index were preserved during publication.
- All 109 focused caller tests passed with no failures/skips on the isolated candidate. Dependency-version warnings for OpenAPI/Swashbuckle remain. GitHub PR checks were still queued at merge, so this is not a claim that remote CI passed.
- Account, currency and activation response parsing is now included, along with the earlier ledger/integrity, cancellation, sequencing and endpoint fixes. Contract details and remaining limitations: [global migration response contracts](../docs/operations/global-migration-response-contracts.md).
- Automatic merged-source image workflow: [34858001642](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34858001642). Last observed status: QUEUED at job `104022467598` (`governance-gate / gate`), requiring `self-hosted, linux`, with no assigned runner. Repository runner listing was empty; organization-level runner availability was not established.
- No new image digest is available from that workflow yet. Do not use the old image, `latest`, an unrelated local image or a fabricated digest.
- Refreshed deployment baseline: `akskoreneet/default/korenet-korenet-api`, UID `865d11e1-2c4b-49db-a4f9-68f4edd46236`, generation/observed generation `494`, ready/desired `2/2`. Both Ready pods (`korenet-korenet-api-58df7c49c6-cdm86`, `korenet-korenet-api-58df7c49c6-p69qc`) attest the unchanged rollback digest `sha256:90610167a734813283eb2ac43a5137c7d5bbe8ebe69a1421f171581bdd1a6c50`.
- Deployment has NOT occurred. Remaining release steps: obtain the successful merged-source build digest, verify/smoke-test the image, refresh baseline and bindings, prepare a new unsigned packet, then obtain fresh owner approval and exact runbook confirmation. No confirmation or signing authority is implied by this receipt.

### Runner Discovery Blocker

On the next continuation, workflow `34858001642` remained queued at its first governance job. The merged reusable workflow specifies `[self-hosted, linux]`, consistent with the documented self-hosted runner posture. No workflow failure or image build result exists yet.

The read-only organization runner request (`GET /orgs/Kore-Collective-Pty-Ltd/actions/runners`) returned HTTP 403: organization administrator or runners/runner-groups permission is required. The current identity therefore cannot establish organization runner health, labels, group policy or repository access. No credentials were expanded, runners altered, workflows cancelled or policy exemptions added.

An authorized runner administrator needs to verify that an online runner with `self-hosted` and `linux` labels is permitted to serve this repository. This is a diagnostic request, not a finding that runners are offline or misconfigured. Once the existing workflow can run, continue its build; do not blindly duplicate it or substitute the superseded image.

### Queue Cleared; Tests Running

A subsequent read of workflow `34858001642` shows it is now `in_progress` on the same source commit `fce141ed42233618e0fdc212aac70aee7844b26d`. The governance job `104022467598` completed successfully, including OPA tests and format checks. Its optional Azure what-if/schema steps were skipped, not passed.

Test Suite job `104024401736` completed checkout, Python setup and dependency installation and is running its test step. No image build completion or digest has been reported yet. Runner queueing is no longer the current release blocker; the earlier organization-runner 403 remains a visibility limitation only. No runner permissions, labels or workflow policies were changed by this session. Deployment and migration execution have not occurred.

### Test Log Failure Despite Green Job

Subsequent workflow evidence shows Test Suite job `104024401736` marked `success` and ACR build job `104036127613` running for the same merged source. However, direct retrieval of the completed test-job log via `GET /repos/Kore-Collective-Pty-Ltd/KoreNet/actions/jobs/104024401736/logs` shows `Process completed with exit code 1` at `2026-09-14T15:24:25.2540106Z`. The workflow's `continue-on-error: true` masked the test-command failure in the overall job status. The broad suite must NOT be described as passing.

Observed failures include missing/invalid UETRs in Investec COV and LIFE bridge tests, a KoreBridge readiness evidence assertion mismatch, and a runbook-executor bootstrap workflow assertion. NCD test setup errors include `ModuleNotFoundError: No module named 'barcode'`. These files are outside the five-file PR #7340 change; whether the failures predate this merge has not been established. The independently verified 109 focused .NET caller tests remain separate evidence, not a replacement claim that broad CI passed.

The build was not cancelled or duplicated, and no workflow error tolerance was changed. Successful image creation alone will not resolve this release caveat. Broad CI failures need triage or explicit human release-risk disposition before production promotion, in addition to the existing immutable-image verification, fresh approval and runbook/PNR requirements. No deployment was performed.

### New Image Verified; Unsigned Dry Run Prepared

Workflow `34858001642` completed with overall `success` for merge `fce141ed42233618e0fdc212aac70aee7844b26d`; build job `104036127613` succeeded and deployment job `104047145053` was skipped. The test-command failure documented above remains unresolved despite the overall status.

- ACR run: `df6cw`.
- Source tag: `korenetsacr.azurecr.io/korenet-api:20260914-fce141ed4223`.
- Build-log push digest, independently matched using registry manifest inspection: `sha256:a19108b5705ec6e8074826507464bf87c4b71aab8679a5b64bbba6513d5ae567`.
- Pulled exact digest locally. Network-disabled, read-only, dropped-capability `dotnet --list-runtimes` passed: Microsoft.NETCore.App and Microsoft.AspNetCore.App `10.0.12`. This validates the runtime host only, not API startup, integration behavior or production readiness.
- Refreshed baseline remains generation/observed `494`, ready/desired `2/2`, deployment UID `865d11e1-2c4b-49db-a4f9-68f4edd46236`. Both Ready pods `korenet-korenet-api-58df7c49c6-cdm86` and `korenet-korenet-api-58df7c49c6-p69qc` still attest rollback digest `sha256:90610167a734813283eb2ac43a5137c7d5bbe8ebe69a1421f171581bdd1a6c50`.
- Both FNB account-secret references remain their identically named keys under `korenet-secrets`; reference metadata only was read.

The new [unsigned dry-run packet](global-orchestration-api-fce141ed.dry-run.parameters.json) binds the verified target and rollback images to this merge. It passed local exact-digest/source and adapter-input validation. It retains `execute=false` and explicitly marks release-risk disposition pending; no signature was minted and no executor call occurred. The `verificationOnly=false` intent remains the adapter's required deployment-intent shape, not authorization to mutate when `execute=false`.

Before invocation, the owner must authorize and sign this exact dry-run packet and supply `CONFIRM RUNBOOK EXECUTION: RB-DEFAULT-KORENET-API-ROLLOUT-001`. The executor's authorization, PNR and kill-switch checks remain mandatory. Live rollout requires separate fresh approval bound to live parameters, refreshed baseline/bindings, and resolution or explicit human disposition of the broad CI failure. Existing API port and request-contract limitations are documented in the merged response-contract note. No production deployment or migration execution has occurred in this session.

### Authorized Dry Run Completed

The owner supplied the exact confirmation and an RS256 envelope for correlation `90d09fcb-d7e4-4eb1-ba15-43c779fc22ba`. At local verification time `2026-09-14T16:25:57.284Z`, the envelope had not expired (`2026-09-14T16:27:58.631Z`). The saved packet's canonical SHA-256 matched the envelope: `d237886bb7c651440b3952f839dba525c822ea64d5c0b7a025fcf8befc3a2d86`. The chat-pasted parameter text lost a space in "No migration" and did not match; the unchanged saved packet, whose hash did match, was submitted.

The approved executor returned `COMPLETED`, exit code `0`, mode `DRY_RUN`, at `2026-09-14T16:26:53.127Z`. Its plan confirmed namespace `default`, deployment/container `korenet-korenet-api`, unchanged spec/rollback image `sha256:90610167a734813283eb2ac43a5137c7d5bbe8ebe69a1421f171581bdd1a6c50`, and target `sha256:a19108b5705ec6e8074826507464bf87c4b71aab8679a5b64bbba6513d5ae567` under repository `korenetsacr.azurecr.io/korenet-api`.

Executor receipt references:

- Approval accepted at `2026-09-14T16:26:47.844Z`; envelope SHA-256 `43c02eba0fe3c6b5509c135aca2181de2ca29d9dbf121a09b4dc2ee92f42f2ab`.
- Completion receipt timestamp `2026-09-14T16:26:53.128Z`; receipt SHA-256 `e9376b7e839b5eee11ab148923f328e4359925096c1745aac0ae1946cf89322f`.
- Both returned receipts use RS256 and signer key ID `https://koreconfigsa.vault.azure.net/keys/runbook-approval-receipt-signing/f476717c86df4644b00c0eee339805a1`. Receipt signatures were returned by the executor; independent cryptographic verification was not performed here.

This approval has been used and must not be reused. The executor explicitly requires `execute=true` and a fresh context-bound envelope for a later live rollout. The dry run did not apply a deployment patch, probe the candidate application or resolve the broad CI failures. No live rollout or migration execution occurred. Next: obtain the owner's explicit release-risk disposition (or resolve the failures), refresh deployment evidence, and prepare separately approved live parameters.

### CI Attribution After Dry Run

The owner was unavailable when asked to choose remediation or release-risk acceptance. No acceptance was inferred. Read-only attribution continued instead.

- Baseline: [API workflow 34855637558](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34855637558), source `96f8718ceaed6fa0f44f8c32b24302c066f85f40`, test job `104016898019`. Git ancestry confirmed this source predates the release merge.
- Comparison: release workflow `34858001642`, test job `104024401736`. Direct completed-job logs show exit code 1 in BOTH runs, despite successful job status. Both contain the missing `barcode` module error.
- Comparing the sets of `FAILED`/`ERROR` test identifiers from the complete logs found no baseline failures absent from the release and one additional identifier: `tests/bridges/test_korebridge_readiness_manifests.py::test_probe_endpoint_declares_process_only_evidence`.
- That test was introduced in ancestor commit `a6901e146a` (PR #7337). Its source expects the process-only `evidence_basis` field in `KoreBridge.Module/Program.cs`. Both test and implementation git blobs were independently confirmed unchanged between the first parent of PR #7340's merge and the merge itself.

This comparison attributes the additional assertion to an earlier change and establishes that the other failure identifiers already occurred in the baseline run. It does not independently reproduce every failure, establish equal failure causes for every identifier, or prove the release is regression-free. The 109 focused caller tests remain separate passing evidence. No unrelated bridge, NCD, CI workflow or approval-policy fixes were made under this release task.

Live promotion remains pending an explicit human disposition of the known broad-suite failures or separately scoped remediation, plus a fresh live approval. The completed dry-run approval remains consumed; no live parameters were signed or executed.

### Subsequent Readiness Investigation

The newer terminal correlation `65986abb-d86e-4475-9647-e16a0e521679` was inspected through a bounded, non-consuming peek of `korenet-infrastructure-errors` / `error-archiver` in `korenet-sbus-alias.servicebus.windows.net`. It belongs to `RB-EXECUTOR-API-CONNECTIVITY-DIAGNOSTIC-001`, NOT the API rollout runbook. Audit sequence `197454`, enqueued `2026-09-14T16:47:21.078Z`, reports target `http://korenet-api.default.svc.cluster.local:8080/health`, DNS `RESOLVED`, TCP connected, no HTTP status and `DEADLINE_EXCEEDED`. Sequence `197455` records runbook failure. This is historical diagnostic evidence, not a new execution by this session.

Read-only live inspection still shows deployment `default/korenet-korenet-api` at generation/observed `494`, ready/desired `2/2`, with the old `90610167...` digest. Current pods `korenet-korenet-api-58df7c49c6-cdm86` and `korenet-korenet-api-58df7c49c6-zk6jq` both report ready and zero restarts. The Service UID is `38ed7afd-d68f-400a-aef9-8e3c27547a43`; its selector matches these pods and port/targetPort are both 8080. EndpointSlice `korenet-api-8lpxw` reports both endpoints ready/serving on 8080. Container metadata declares port 8000, but the readiness probe and actual Service target use numeric 8080; this metadata discrepancy alone does not establish the failure cause.

Bounded public GETs with no redirect following or response-body reads produced:

| Route | Observation | Correlation |
| --- | --- | --- |
| `/health/live` | HTTP 200, 176 ms | `cee1f7ce-dbe6-4855-84a8-03f18ae922b8` |
| `/health` | No headers before 15-second client timeout, 15014 ms | `cee1f7ce-dbe6-4855-84a8-03f18ae922b8` |
| `/health/ready` | No headers before 25-second client timeout, 25013 ms | `c160cf88-1dd2-40dc-8994-3f24ba0e5b2d` |

Inspected source maps `/health/live` with no registered checks, `/health` with all checks, and `/health/ready` with readiness-tagged checks. PostgreSQL (when configured) and Redis are readiness-tagged. The custom `KoreNetHealthCheck` reads configuration only. These source facts support investigating dependency-health latency but do not prove which dependency is failing, exclude middleware/network effects, or establish source equivalence with the old running image.

The rollout adapter requires internal aggregate `/health` success; this gate was not replaced with liveness. The completed dry run did not exercise that HTTP gate. Before live promotion, diagnose and resolve the readiness behavior (with fresh executor-side evidence when available), in addition to the existing CI disposition and fresh live approval requirements. No workloads, secrets, health gates or networking were changed during this investigation.

### Redis Failure and Configuration Drift Identified

Bounded API log inspection now identifies Redis specifically as unhealthy. Sanitized log evidence from pod `korenet-korenet-api-58df7c49c6-cdm86` includes `2026-09-14T17:03:28.267599023Z`: `Health check redis`, `status Unhealthy`, `after 3981.2256ms`. The neighboring failure context contains `timed out`; the inspected context did not expose an authentication-specific exception. This establishes a failing Redis check, not the cause of that failure or that Redis alone explains every HTTP timeout. The initial log projection incorrectly labeled a pod prefix as a timestamp; the corrected extraction above uses the ISO timestamp.

Current deployment environment references (metadata only; no secret values read):

| Environment name | Secret reference |
| --- | --- |
| `REDIS_CONNECTION_STRING` | `korenet-secrets/redis-connection-string` |
| `ConnectionStrings__Redis` | `koreconfigsa/REDIS_CONNECTION_STRING` |
| `Redis__ConnectionString` | `koreconfigsa/REDIS_CONNECTION_STRING` |
| `CONNECTIONSTRINGS__REDIS` | `korenet-secrets/ConnectionStrings__Redis` |
| `REDIS_PASSWORD` | `korenet-secrets/redis-password` |

The two case variants of `ConnectionStrings__Redis` normalize to the same case-insensitive .NET configuration key but reference different secret locations. Their values were not compared, so differing credentials or a stale credential are not established. Current chart source explicitly maps its three Redis aliases to `korenet-secrets/REDIS_CONNECTION_STRING`, unlike this observed deployment. Chart/runtime drift is established for these references; chart ownership of the running deployment and the canonical credential source still need verification before changing bindings.

Azure Redis resource metadata was read for tenant `c44685be-fd01-4433-a3b6-c46d3e11b82c`, subscription `5ebb02ce-71f3-409b-91d3-e33bd7352b03`. Returned caches report provisioning `Succeeded`, TLS minimum 1.2, SSL port 6380 and non-SSL access disabled. Provisioning state is not a Redis PING/authentication result. No managed Redis hostname was found in the bounded API log extraction, so no particular cache was attributed to this workload from those logs.

No access keys or connection-string values were retrieved, compared, logged or rotated. No environment bindings, probes or workload state were modified. Safe remediation requires determining the authoritative Redis source, verifying the effective credential/endpoint through an approved diagnostic path, and then using an approved change to reconcile conflicting references if confirmed. The historical stale-credential incident is a hypothesis only, not current proof. Promotion remains blocked; the consumed dry-run envelope does not authorize remediation or rollout.

### Health Route Precedence Fixed and Merged

The existing `HealthResponseWriterTests` ruled out an unconditional writer stall in the tested local stack. The downloaded `a19108b5...` image reports packaged health libraries UI.Client 8.0.1, Redis 8.0.1 and NpgSql 8.0.2. That version inspection did not start the API or establish runtime request behavior.

A new loopback routing test using the actual `HealthController` application part reproduced a distinct source defect: GET `/api/health` selected `HealthController.Get`, not the explicitly mapped health-check endpoint. The test intercepted routing before controller activation, avoiding signing/visibility dependencies. Its pre-fix assertion failed with expected `none`, actual `Health`.

The one-line fix sets `[HttpGet(Order = 1)]` on the controller's root GET fallback, allowing the explicit health-check endpoint at default order 0 to win. The fallback route, other controller actions and authorization attributes remain. Neither `/health` nor `/health/ready` dependency predicates nor the runbook's aggregate-health gate changed. Existing controller BOM/mixed line endings were preserved; there was no unrelated formatting cleanup.

Eight local tests passed after recompilation: lowercase/case-variant/trailing-slash `/api/health`, aggregate/readiness 503s for a synthetic unhealthy dependency, empty/unhealthy JSON reports, and real HTTP headers. TRX: `.tmp/health-route-adadda76-results/health-route-final.trx`. These are local-project tests, not an isolated clean-main build or proof of the production timeout cause.

Publication:

- [PR #7352](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7352), merged `2026-09-14T17:43:03Z`.
- Branch commit `cfcd9d20454cc16bd41ec7788788548933f58030`; merge commit `5ca3a169caed2b1a3cdd55ddb8d0cc6da1a84ff4`.
- Exactly two files: `KoreNet.API/Controllers/HealthController.cs` and `KoreNet.API.Tests/HealthResponseWriterTests.cs`. Both merged SHA-256 hashes independently match the tested publication snapshot. Shared HEAD and index were preserved.
- Remote PR checks were pending at merge; no claim of remote CI success is made.
- Automatic source-bound image [workflow 34876435790](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34876435790) is queued for this merge. No image digest is yet established.

The earlier `a19108b5...` image and its consumed dry-run approval exclude this fix. A new verified image and fresh approvals are required to deploy it. Redis readiness failures, conflicting connection-string references and broad CI release-risk disposition remain separate unresolved issues. No live deployment, credential change or health-gate relaxation occurred.

### September 15: Readiness Recovered; Baseline Changed

Fresh read-only inspection at `2026-09-15T04:48:23.8073728Z` found the same deployment UID `865d11e1-2c4b-49db-a4f9-68f4edd46236`, now generation/observed `497`, ready/desired `2/2`, running `korenetsacr.azurecr.io/korenet-api@sha256:2e1bc15535fa891419c386066ef7d98dcadd88efaf788444d67c665d08b310b0`. This deployment change was not performed by this release continuation. The prior `90610167...` rollback baseline is obsolete.

Independent Kubernetes API pod-proxy `/health` reads returned:

- `korenet-korenet-api-69c5f87568-bcg5d`, at `04:48:26.4288246Z`: overall and Redis `Healthy`, Redis duration `00:00:00.0419211`.
- `korenet-korenet-api-69c5f87568-gdznc`, at `04:48:27.7418735Z`: overall and Redis `Healthy`, Redis duration `00:00:00.0348295`.

Both Ready container image IDs match the new spec digest. Public `/api/health`, `/health` and `/health/ready` each returned HTTP 200 at `04:53:05Z`, under correlation `6d693235-d2cc-450b-9f18-5ff8d44f507a`; redirects were disabled and bodies were not read. These observations no longer reproduce the previous readiness timeout. They do not establish continuous availability, executor-network-path recovery, recovery cause or canonical Redis binding ownership. The case-conflicting Redis references remain unchanged. FNB account references still point to the identically named keys in `korenet-secrets`.

ACR metadata for the new running digest lists tag `main-26b783fb56b7` and creation/update time `2026-09-14T18:34:53.7006923Z`. Git verifies that tagged source `26b783fb56b7a7355fa8794f4608682a540581d0` contains migration merge `fce141ed4223`, but not health-route merge `5ca3a169caed`; its controller lacks the route-order fix. The image has no source-revision OCI label. Registry tag plus Git ancestry is source-attribution evidence, not independently attested packaged-source equivalence. The adjacent `cd5821151f68` workflow produces a different digest and was not used as proof for the deployed image.

### Health-route Image Available

- Source: `5ca3a169caed2b1a3cdd55ddb8d0cc6da1a84ff4`, PR #7352, containing the earlier migration fixes.
- [Workflow 34876435790](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34876435790) completed; build job `104110438268` succeeded; deployment job `104117145321` was skipped.
- ACR build `df6d9`, source tag `20260914-5ca3a169caed`; build log and independent registry inspection agree on `sha256:eeb43750ed0a0d92b1ff4364f6e1125ed03a1d48a7cc075a952f75c07be59f5d`.
- The exact digest was pulled and its .NET host ran with no network and a read-only filesystem: Microsoft.NETCore.App and Microsoft.AspNetCore.App `10.0.12`. This is not an application startup or end-to-end integration test.
- Test job `104096284445` still logs failed Investec bridge UETR tests despite its successful job conclusion. Broad CI has not been cleared. The prior eight focused route/writer tests and 109 caller tests remain distinct evidence.

The new [unsigned dry-run packet](global-orchestration-api-5ca3a169.dry-run.parameters.json) binds this target to the currently attested `2e1bc155...` rollback image. `execute=false`; no approval envelope is present. Earlier packets remain unchanged as historical signed inputs and must not be reused for this target/baseline pair. Live parameters were not prepared, signed or executed. The next executor invocation requires fresh owner confirmation and a short-lived approval bound to this exact packet; live promotion separately requires release-risk disposition, refreshed evidence and fresh live approval.

### Refreshed Dry Run Completed September 15

The first supplied envelope for this packet expired at `05:10:23.238Z` before local verification at `05:15:47.643Z`; it was not submitted. The owner reconfirmed the exact runbook phrase and supplied a fresh envelope under correlation `48ecddbd-da9d-4b44-b596-50a52cb27d0b`.

At `2026-09-15T05:19:20.097Z`, the saved packet hash matched the new signed parameters hash `e57066bffc60f84f3a3c63c18f71478ad41dd91a90d2110867c1868a51b786fc`, with `execute=false` and expiry `05:22:20.085Z`. The unchanged packet was submitted once through the approved executor.

The executor returned `COMPLETED`, exit code `0`, mode `DRY_RUN`, at `2026-09-15T05:19:47.543Z`. Its plan confirmed namespace `default`, deployment/container `korenet-korenet-api`, spec/rollback digest `sha256:2e1bc15535fa891419c386066ef7d98dcadd88efaf788444d67c665d08b310b0`, and target digest `sha256:eeb43750ed0a0d92b1ff4364f6e1125ed03a1d48a7cc075a952f75c07be59f5d` in `korenetsacr.azurecr.io/korenet-api`.

- Approval accepted: `2026-09-15T05:19:43.636Z`; envelope SHA-256 `44d3a82e7e6ce4540fe8e0e13f4ae9091b05be6c0e5a5f617b23790f78d91c79`.
- Completion receipt: `2026-09-15T05:19:47.544Z`; receipt SHA-256 `837dfd8bf8f3fe9c988a3dab68fca8c6ca0085304929be934c75b42b76bd6160`.
- Executor returned RS256 signatures for both receipts, using receipt-signing key version `f476717c86df4644b00c0eee339805a1`. Independent cryptographic receipt verification was not performed here.

This approval is consumed and cannot be reused. No deployment patch or migration operation was performed by this dry run. It does not validate candidate application health or waive the known CI failures. Live promotion still requires an explicit release-risk disposition, refreshed baseline and separately signed `execute=true` parameters.

### Independent Refreshed Dry-run Reconciliation

The next continuation independently retrieved the retained audit events for correlation `48ecddbd-da9d-4b44-b596-50a52cb27d0b` using bounded, non-consuming Service Bus peeks from `korenet-infrastructure-errors` / `error-archiver` in `korenet-sbus-alias.servicebus.windows.net`.

- Sequence `197699`, enqueued `2026-09-15T05:19:46.378Z`: `RUNBOOK_EXECUTION_AUTHORIZED` for `RB-DEFAULT-KORENET-API-ROLLOUT-001`.
- Sequence `197700`, enqueued `2026-09-15T05:19:48.003Z`: `RUNBOOK_EXECUTION_COMPLETED`, result/script status `COMPLETED`, script exit code `0`, empty stderr, and a `RUNBOOK_COMPLETION_RECEIPT` with matching correlation and runbook.

This independently corroborates the recorded completion; it is not independent cryptographic verification of the receipt signature. The earlier chat reply omitted visible execution evidence, so the continuation reconciled retained records rather than repeating the operation. No approval was minted, reused or submitted, no messages were consumed, and no deployment was performed during reconciliation. Live release-risk acceptance and a fresh live parameter-bound signature remain outstanding.
