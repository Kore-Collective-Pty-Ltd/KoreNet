# Remediation PR Summary

This branch contains remediation annotations and safety checks to address:

- Removal/prevention of merge conflict markers (pre-commit + cleanup scripts added).
- Migration guidance to use internal gRPC Fabric for inter-service calls (sample refactor applied to `DeploymentConfigurationService`).
- Centralized JWT/JWKS validation scaffolding (validator + gRPC interceptor added).
- CI guard workflow to detect conflict markers and disallowed internal-HTTP usage (added to `.github/workflows/ci-guard.yml`).
- Annotations and security warnings added to multiple operational Python scripts that call `api.korenet.cloud` and/or disable TLS verification.

Files edited and added (high-level):

- Added files:
  - `.githooks/pre-commit`
  - `.githooks/pre-commit.ps1`
  - `scripts/fix-merge-conflicts.ps1`
  - `.github/workflows/ci-guard.yml`
  - `src/Common/Security/Jwt/JwksTokenValidator.cs`
  - `src/KoreNet.Fabric/Security/JwtValidationInterceptor.cs`
  - `protos/korefabric.proto`
  - `src/KoreNet.Fabric/Services/KoreFabricService.cs`
  - `Common.Fabric/Clients/IFabricClient.cs`
  - `Common.Fabric/Clients/FabricGrpcClient.cs`
  - `remediation/internal_http_scan.md`

- Modified files (examples):
  - `Common.Fabric/Services/DeploymentConfigurationService.cs` (refactored to use `IFabricClient`)
  - `KoreNet.Data/DependencyInjection.cs` (TODO added)
  - `KoreNet.API/Controllers/BitcoinController.cs` (TODO added)
  - `KoreNet.StripeWebhook/Program.cs` (TODO added)
  - Multiple `.github/KoreNet/*.py` scripts (security TODOs and inline comments about `verify=False`)

NOTE: This is a focused, incremental remediation: only one service was refactored to call the Fabric gRPC client as a proof-of-concept. Further per-file refactors are tracked in `remediation/internal_http_scan.md` and should be completed in small PRs.

How to review and create a PR locally

1. Run the merge-cleanup script (creates a backup branch and .merge_backups directory):

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\scripts\fix-merge-conflicts.ps1
```

2. Restore, build and run tests (requires .NET SDK 9.0.100 as pinned in `global.json`):

```powershell
dotnet restore
dotnet build --no-restore
dotnet test --no-build
```

3. Create the remediation branch and push (or use the helper script below):

```powershell
.\scripts\create_pr_branch.ps1 -BranchName fix/remediations-$(Get-Date -Format yyyyMMdd-HHmm)
```

4. Open a PR from the new branch to `main` with this PR summary.

Security notes

- Several diagnostics scripts still include `verify=False` to disable TLS validation; these have been annotated but must be fixed before running in production.
- Replace hard-coded or vault-embedded symmetric JWT secrets with JWKS-based asymmetric signing and rotate keys regularly.

If you want, I can also:
- Add DI registration for `FabricGrpcClient` to the main `Program.cs` files (I kept that out of this PR to avoid accidental breaking changes).
- Create follow-up PRs to convert other prioritized files from `remediation/internal_http_scan.md`.
