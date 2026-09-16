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