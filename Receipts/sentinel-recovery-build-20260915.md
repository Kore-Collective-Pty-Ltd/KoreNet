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

The registered `RB-SENTINEL-RECOVERY-001` requires service-specific immutable registry
images, authenticated dependency references, supported readiness evidence, fresh
target UID/spec baselines, attested Argo maintenance, and the existing signed
approval/confirmation/PNR execution controls. Prior live observations found Argo
controllers active; this receipt is not a fresh maintenance attestation.

Do not deploy the local image solely on this receipt. Complete isolated startup and
dependency verification, image provenance/security review, registry publication and
the approved execution proposal first. A baseline restore is not proof of health.