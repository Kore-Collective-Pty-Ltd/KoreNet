# Sentinel Recovery Build Checkpoint

Date: 2026-09-15
CorrelationId: 131dc9a3-5c52-44e6-a796-d6d7730056ce
Target: context `akskoreneet`, namespace `korenet`.
Status: candidate build evidence only; NOT DEPLOYED or functionally certified.

## Verified Build Evidence

- All three Git ZIP archives independently report source commit
  `fd32c0356c4bc9fc35e4a30379eff12cdb06b58d` in their archive comments.
- Isolated ledger-finality Release build: succeeded, zero warnings and errors.
- Isolated Sentinel worker Release build: succeeded, zero warnings and errors.
- Ledger-finality portable publish and local runtime-container build succeeded.
- Local image: `sentinel-ledger-finality:recovery-candidate-20260915`.
- Image identity:
  `sha256:e29e50f41991a5e3bb66d0de84aae44274435d80629bac21f5bb895c9355c70f`.
- Entrypoint: `dotnet Sentinel.LedgerFinality.dll`.
- Container and host SHA256 independently agree for the service DLL:
  `4eb43426a1417d49881c24a57ad4edd563b9a88848fbaee132ed292c3e1af7a5`.
- Container and host SHA256 independently agree for Linux libQuestPdfSkia.so:
  `c4157c5534de15f59210f9c02c755947e2ee60a144a08113729a8cee02ea5365`.
- Container inspection used no network, read-only filesystem, dropped capabilities,
  no-new-privileges, an unprivileged user and an overridden hash-only entrypoint.

## Reproduction Inputs

Local archives under the operator's temporary directory:
`sentinel-recovery-source.zip`, `sentinel-railsync-source.zip`,
`sentinel-worker-source.zip`.

Isolated source directory: `sentinel-recovery-build-20260915` under the same
temporary directory. These local temporary artifacts are not a durable backup.

Build commands: `dotnet build <project> -c Release -m:1 -nr:false` for
`Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj` and
`Sentinel/KoreNet.Sentinel.Worker/KoreNet.Sentinel.Worker.csproj`.

The local image used the existing
[runtime Dockerfile](../Sentinel.LedgerFinality/Dockerfile.runtime) and isolated
portable publish output. No registry push was performed.

## Failures And Limitations

- Earlier archive/extraction attempts never reached compilation. A bounded archive
  resolved preparation. Its initial omission of RailSync.Module caused missing-type
  errors; including that project resolved the ordinary build without source edits.
- The unmodified `linux-x64` publish failed NETSDK1152: RID-less and RID-specific
  RailSync.Module deps/runtimeconfig files collided. The follow-up below resolves
  this in an isolated candidate; the original portable image is not that repair.
- Native file presence and matching hashes do not establish runtime compatibility.
- Application startup was not exercised: ledger-finality initializes its database
  before running, and no approved isolated database fixture was supplied here.
- Worker compilation does not verify its Dockerfile's HTTP health probe. Its live
  Service Bus configuration failure remains unresolved.
- Persona, chat and CLI were not rebuilt in the initial checkpoint. Follow-up
  persona and CLI results appear below; chat still requires a KoreNet.API build.
- No credential access, database mutation, cluster scaling, Argo mutation or
  deployment was performed.

## Packaging Repair Follow-Up

- The initial Fabric.Data reference-scoped metadata suppression was rejected by CI:
  RID-less Sentinel.Module and Fabric.LedgerApi builds attempted to copy RailSync
  deps/runtimeconfig files that had not been generated (MSB3030). Earlier Linux-only
  checks missed this regression. That reference override has been removed.
- The corrected change is confined to ledger-finality's publish output list. It
  excludes exactly `RailSync.Module.deps.json` and `RailSync.Module.runtimeconfig.json`
  before duplicate checking. RailSync generates its normal outputs, its DLL and
  dependencies remain in ledger output, and standalone publishing is unchanged.
- A fresh candidate tree `20cab3282d93c32aa1ec9255b8665955b991c519`, based on
  `fd32c0356c4bc9fc35e4a30379eff12cdb06b58d`, successfully published ledger-finality
  for `linux-x64` with duplicate-file checking still enabled.
- The automated integration check publishes ledger, standalone RailSync, then ledger
  again without cleaning, with two MSBuild workers. It verifies required DLLs,
  Linux dependency manifests, standalone runtime metadata and the native library.
  It now also builds Sentinel.Module without a runtime identifier before publishing
  and verifies RailSync's standalone host manifests are absent from ledger output.
- Local reproduction of the three CI-failing projects after correction passed:
  Sentinel.Module.Tests (27), Sentinel.LedgerFinality.Tests (117), and
  Fabric.LedgerApi.Tests (17). The latter retains unrelated Swagger-version warnings.
  These runs used SDK 10.0.303 on Windows, not the CI runner's SDK 10.0.401 on Linux;
  a fresh remote CI result remains necessary before promotion.
- Persona's OpenAPI/Swagger references were aligned to its real validator dependency:
  `10.0.11` / `10.2.3`. Its full build then completed with zero warnings/errors;
  Linux publish also succeeded. The persona dependency manifest does not require
  Fabric.Data or RailSync; absence of those DLLs is not a missing dependency.
- CLI compiled with zero warnings/errors. It is a command-line executable, not an
  HTTP service; compiling it does not make its current Deployment design viable.
- Chat implementation was located in KoreNet.API's SentinelChatController and
  SentinelChatService. No dedicated chat project or build mapping was established.
- Generated locks for the nine restored project dependencies are retained in the
  isolated candidate, not copied over unrelated shared-worktree lockfiles.
- Local Linux image: `sentinel-ledger-finality:linux-repair-20260915`.
  Its ledger DLL SHA256 is
  `aab41ca91fe08f59317f9affa36278db62ec5098f447e14d3878c60a8df148ed`;
  `libQuestPdfSkia.so` matches the native hash above. Offline inspection reports
  .NET / ASP.NET Core 10.0.12; `ldd` reports resolved dependencies for that library.
- Native linkage checks are not application startup, database validation, Graph/Bus
  authentication, or functional certification. Concurrent production writers and
  unrelated mixed-reference application builds were not exhaustively tested.
  The local images above predate the ledger-only CI correction and must not be
  promoted as images of that corrected source.

Run the real packaging regression with `SENTINEL_PUBLISH_SOURCE` pointing to an
isolated candidate source tree and `DOTNET_EXE` pointing to the .NET SDK executable:
`python -m pytest tests/deployment/test_sentinel_publish_contract.py --noconftest -o addopts= -q`.
Without the explicit source path, only the structural checks run.

## Release Prerequisites

### Corrected Image Verification

PR #7365 merged as `2a21f1c7b93977d735e1c79ff106d589d6ac14f3`.
The inspected project and test files match correction commit
`f4c1a73dc36e369c7d7116c38e018c25d5510b7a`. Both Sentinel CI jobs in
run `34940431383` passed. Follow-up verification confirmed fail-closed run
`34940431396` and job `104287648809` completed successfully.

The corrected local image `sentinel-ledger-finality:ci-repair-f4c1a73` exists:
`sha256:24b289f5f27f7f3f015fd6c88d0d66fcc1c644bbafbecffb97cba1224866c66f`.
Offline, unprivileged, network-disabled inspection confirmed the expected entrypoint,
RailSync DLL presence, and absence of RailSync standalone deps/runtimeconfig manifests.
Independent publish-output and container hashes match:

- Ledger DLL: `d7f665c5b74878745898848aa6b1ac5a8854ac4687ce19325bca064b9dd6c6be`.
- RailSync DLL: `7f0a12fce13824549e958035987dd0e16aca9a74000834873d784bd30fde4b7a`.
- Linux native library: `c4157c5534de15f59210f9c02c755947e2ee60a144a08113729a8cee02ea5365`.

This image has no source-revision label. Matching file hashes are packaging evidence,
not signed image provenance or application-health evidence. No registry push,
application startup, or deployment was performed by this verification.

### Isolated Startup Verification

On 2026-09-15 the corrected image above was started against a new disposable
PostgreSQL 16 Alpine database. Docker network `sentinel-smoke-78e391c698` was
verified `internal=true`; no production data, credentials or host files were mounted.
Database trust authentication was confined to this temporary network with no
published database port. Application ran as UID 1000, read-only, with all
capabilities dropped and no-new-privileges. PostgreSQL ran as its postgres user
with tmpfs storage at a writable PGDATA subdirectory.

- Initial fixture failure: PostgreSQL could not chmod the mount root. Using
  a PGDATA subdirectory fixed the fixture; no application source changes were needed.
- Application start timestamp: `2026-09-15T07:43:29.230980667Z`.
- Database migrations completed and the application listened on ports 8080 and 50051.
- An in-container HTTP GET to `/health` returned `HTTP/1.1 200 OK` and `Healthy`.
- Captured background-worker database queries completed successfully.
- Read-only SQL independently reported seven migration-history rows and zero
  transaction rows. No synthetic payment or violation was submitted.
- Both test containers and the internal network were removed after verification.

This establishes startup and database-backed health against an empty local fixture,
not behavior with production records, Graph/Service Bus authentication, financial
correctness, or permission to execute automatic actions on a production ledger.

The registered `RB-SENTINEL-RECOVERY-001` requires service-specific immutable registry
images, authenticated dependency references, supported readiness evidence, fresh
target UID/spec baselines, attested Argo maintenance, and the existing signed
approval/confirmation/PNR execution controls. Prior live observations found Argo
controllers active; this receipt is not a fresh maintenance attestation.

Do not deploy the local image solely on this receipt. Complete production dependency
verification, image provenance/security review, registry publication and
the approved execution proposal first. A baseline restore is not proof of health.

## Recovery Startup Implementation (2026-09-18)

Owner approved implementation and local tests, not live deployment or arming.
The standalone ledger-finality host now accepts
`LedgerFinality__RecoveryStartup=true` (`LedgerFinality:RecoveryStartup` in
configuration). It reads the value once during startup. Missing or `false`
preserves existing normal startup; malformed or empty values stop startup.
Configuration reload cannot turn a running recovery host into an enforcing host.

Recovery startup omits enforcement service registrations and all three ledger
background workers, and does not call database migration/initialization. Only
the PostgreSQL context used by the connectivity health check is registered.
The legacy `AutoExecutionEnabled` and `NoApprovalRequired` settings do not
override this recovery branch.

- GET/HEAD `/health` and `/health/ready`: database connectivity diagnostics,
  returning 503 when unavailable. This does not certify schema compatibility,
  credential grants, operational enforcement, or settlement correctness.
- GET/HEAD `/health/live`: process liveness without database access.
- Every other path or method: 503 with `SENTINEL_RECOVERY_STARTUP` and a
  correlation ID, before any endpoint can execute.
- Recovery responses carry `X-Sentinel-Startup-Mode: recovery` and `no-store`.
- Startup mode and denied requests emit correlated JSON logs. Recovery adds no
  Service Bus/Teams sender or external audit writes; deployment must retain
  external log collection and alert routing.

Validation: host build passed with zero warnings/errors; 20 real-host integration
tests passed using `WebApplicationFactory` and throwing/counting database doubles.
Tests cover skipped startup database access, absent enforcement services/workers,
healthy/unhealthy connectivity, process-only liveness, request rejection, invalid
configuration, reload isolation, and unchanged normal database initialization.
The full ledger-finality test project passed 137 tests. No production data or
credentials were used, and normal-startup tests stop at a throwing database double
before any worker can start. The test lockfile includes the new ASP.NET testing
dependency and resolves current referenced-project OpenAPI/Swagger versions.

The earlier image in this receipt does NOT contain this mode. A new image,
source/security verification, and a reviewed rollout that explicitly supplies the
mode are still required. The current `RB-SENTINEL-RECOVERY-001` does not permit
adding this setting; do not bypass that contract or directly patch the deployment.
Removing recovery mode would reactivate existing migration/enforcement startup and
requires separate review and authorization, not an automatic post-health step.

### Packaged Recovery Verification

The isolated Linux recovery image was verified on 2026-09-18T06:29:49.6275580Z:

- Local tag: `sentinel-ledger-finality:recovery-startup-20260918`.
- Image ID: `sha256:7d1ce7562913e591396c8dcf05b12f0b8781d33098cbf89245c04cabd015f126`.
- Runtime base: `mcr.microsoft.com/dotnet/aspnet@sha256:6385dc0eaef704fad88d3f65c334e791a371bbe448f52ca39d83d2df49251e28`.
- Runtime user: `1000:1000`; entrypoint: `dotnet Sentinel.LedgerFinality.dll`.
- Published and packaged DLL SHA256: `2e8cf06d8bfc670ff578686b8471f126a4a1c1bc3df9df952f57af1565341cf9`.
- Workspace and staged Program SHA256: `c8689aa76ca292df30c3ef632125a7c3fdb56d29b37a2429bb4e5cb485ed8d50`.
- Workspace and staged DependencyInjection SHA256: `2991a2a5e5ae4e098423a19259c76eeeb69dbe0a43c605dd0b429a28fcd575b4`.

The test used a disposable PostgreSQL database on an internal-only Docker network,
with no published ports or production configuration. The application database role
had read-only transactions; application filesystem was read-only with dropped
capabilities and no-new-privileges. Both legacy automatic-execution flags remained
true while the explicit recovery-startup flag was enabled.

Health/readiness returned 200. Mutation requests, non-health GETs and POST to
liveness returned 503. Database catalogues were unchanged, with no ledger schema,
tables or migration history. After stopping PostgreSQL, readiness returned 503 in
**2.019028 seconds**, below the five-second verification limit; liveness stayed 200.
Recovery database health checks now have a two-second cancellation timeout, also
covered by a stalled-database host test. Normal-mode health settings are unchanged.
The earlier container check without this timeout failed on database unavailability;
that failure was repaired and the same scenario rerun successfully.

Fixture containers and network were removed and absence independently checked.
The smoke script and raw result remain in the local temporary staging directory
`sentinel-ledger-recovery-mode-1b05d20d39534bb38b01beded4596ee7`; durable result fields
are retained in the adjacent JSON proposal. This is not whole-image single-commit
provenance, a vulnerability scan, registry publication or production certification.
All live execution approvals remain pending.

### Local Runbook Extension (Version 1.3.0)

Owner approved implementing the ledger-only extension and blocking rollback to an
unverified baseline. Local dispatcher, registration and declaration now require
`recoveryStartup: true` for ledger-finality and reject the parameter for other
targets. The only additional environment edit is the explicit
`LedgerFinality__RecoveryStartup=true` value. Environment aliases and container
command/argument overrides are rejected rather than interpreted. Existing legacy
enforcement flags, replicas, identities, volumes and execution gates are preserved.

No baseline image recovery attestation mechanism exists. A recovery flag on the
old template alone is insufficient proof: after a failed ledger apply/verification,
the dispatcher refuses automatic restoration with
`BLOCKED_UNVERIFIED_RECOVERY_BASELINE`. It preserves concurrent changes and can
report `BASELINE_UNCHANGED` when apply did not mutate the template. Failed ledger
candidates require supervised remediation with Argo still suspended; no healthy
rollback is claimed. Other targets retain their exact-template rollback behavior.

Validation: 77 focused Jest tests and the narrow dispatcher TypeScript check pass.
The extension is local only, not packaged or deployed. The previously installed
executor digest does not contain this extension; construct any replacement from a
freshly verified runtime baseline to preserve concurrent connection and transport
fixes. Image publication, source/security attestation, governed maintenance and
separately signed live execution are still required.

### Compatible Executor Packaging

Fresh read-only deployment inspection found executor image
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:1606deaefd2161a551e1debfa32f708591d6bae884d011f671379a8ad2bec5f3`,
UID `c2705960-18cc-400a-bf96-2c920b5c08dc`, resourceVersion `1243352762`,
with two ready replicas. Its compiled dispatcher retained the connection adapter
but supported only ledger readiness bootstrap, superseding the earlier runtime
that had the approved Persona/worker extension. Historical installation evidence
is retained; it is not evidence of the current runtime's capabilities.

The local candidate `korenet-review/runbook-executor:sentinel-recovery-v130-1606de`
has image ID `sha256:6b59cb1a9c0e1cfc0fab8692ee5f942995ce829eba115d8c930183869db6da83`.
It overlays the approved v1.3.0 rules and restores the previously approved probes.
Exactly three application files differ from the observed immutable baseline:

- `/app/dist/sentinelRecoveryRunbook.js`: `e1bd68bb9f736d1e8f55cfd55b57ec0e3de6083f4dbcfc89b4b4712756a4f72d`.
- `/app/dist/index.js`: `58e1cfc1da99d721acd18eca10acd8c83ed10aa9f3e77d434c726620b6ff013c`.
- `/app/config/runbooks/RB-SENTINEL-RECOVERY-001.yaml`: `6c62cc89669ab690a75bb71b4a8294f590309233553ecdfa30ed90f357eaba20`.

All other application contents, modes, owners and symlinks match; complete runtime
configuration is unchanged. The connection-adapter block is byte-identical and
still rejects a wrong context. Reversing the single optional-parameter addition
restores the complete baseline index bytes. All 77 tests passed against the final
packaged dispatcher as UID 1000 on a read-only, network-disabled container.

The first packaging attempt changed ownership and mode of copied files. Explicit
`--chown=0:0 --chmod=0644` restored baseline attributes; the final full comparison
and packaged test suite passed. The superseded initial artifact is not the verified
candidate above. Staging is in the local temporary directory
`sentinel-recovery-v130-267e03da17a74ddca72168c9fe4b531d`.

No registry publication or rollout was performed. Source maps are inherited;
whole-runtime single-commit provenance, full executor server startup and a fresh
vulnerability scan remain unverified. Recheck live drift before proposing any
rollout, and retain separate signed execution and maintenance gates.

Fresh vulnerability scanning was attempted with Docker Scout 1.22.0 against the
local candidate. It exited before generating a SARIF report because Docker account
authentication was required. Status: `BLOCKED_AUTHENTICATION`, not a security pass.
Operator sign-in through Docker Desktop is required to resume that scanner; no
credentials were requested, read or handled by the assistant.

### Trivy Security Review

Docker Scout authentication was not required for the alternative cached Trivy
0.69.3 scanner. Trivy scanned an exported candidate archive without mounting the
Docker socket or production credentials. Its report timestamp is
`2026-09-18T07:10:49.439722457Z`, with SHA256
`d4933fea7989199393887a8a7971310ca68c8432348169ae56e2c1767ed27903`.
The reported image configuration digest
`sha256:bd957f453824977f344017cbb0ff23fb509617c14d0f7063f9f4befe90dcdf5e`
matches the exported candidate archive manifest. The raw report remains under
the executor staging directory at `security-reports/executor-trivy.json`.

Scan result: **COMPLETED_WITH_FINDINGS; security approval blocked**.
There are 743 package/CVE occurrences: 19 critical, 209 high, 315 medium,
192 low and 8 unknown, covering 377 distinct CVE IDs. These are scanner findings,
not independently demonstrated exploitability. The report lists fixes for 101
high/critical occurrences; others require further vendor and applicability review.

Affected targets include Debian 12.13 packages, Node dependencies, Helm, kubelogin
and Terraform. The critical Node finding is npm's bundled tar 6.2.1, for which
the scanner reports 7.5.19 as fixed. Other reported critical examples include
libgnutls30 and Terraform's embedded Go runtime and gRPC dependencies.
The dpkg inventory, npm tar metadata and three tool binaries are byte-identical
to the baseline. That demonstrates inherited runtime scope, not a waiver.

No publication or deployment occurred. Broader base-runtime dependency/tool
remediation and compatibility testing need separate scope approval before changing
this otherwise three-file overlay. Security approval remains false; Docker Scout
sign-in is no longer the blocker for obtaining a vulnerability report.