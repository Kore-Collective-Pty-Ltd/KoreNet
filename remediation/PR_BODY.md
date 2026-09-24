PR Title: remediation: annotate verify=False occurrences and add remediation helpers (2025-09-19)

Branch: `remediation/annotate-verifyfalse-20250919`

Summary:
- Annotated `verify=False` occurrences across scripts with inline TLS warnings.
- Added remediation helpers and scripts: `scripts/create_pr_branch.ps1`, `scripts/verify_and_build.ps1`.
- Added JWKS validator, gRPC interceptor, proto scaffolding, and a sample refactor for `DeploymentConfigurationService`.

How to verify locally:
1. Checkout the branch: `git fetch && git checkout remediation/annotate-verifyfalse-20250919`
2. Run verification script (PowerShell):

```powershell
./scripts/verify_and_build.ps1
```

Notes for reviewers:
- This PR intentionally annotates insecure TLS bypasses with warnings; it does not convert them to production cert validation to avoid guessing cert paths.
- Follow-up PRs will: register `FabricGrpcClient` in DI, add proto compilation to csproj, and progressively refactor internal HTTP calls to gRPC.
