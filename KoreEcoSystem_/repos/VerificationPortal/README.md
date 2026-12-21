# VerificationPortal

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/VerificationPortal.Core` - Domain models, interfaces, business logic
- `src/VerificationPortal.Infrastructure` - External integrations, persistence
- `src/VerificationPortal.Service` - Hosted service / background workers
- `tests/VerificationPortal.UnitTests` - Unit tests
- `tests/VerificationPortal.IntegrationTests` - Integration tests
- `deploy/helm` - Helm chart for Kubernetes deployment
- `deploy/infra` - Bicep/Terraform infrastructure templates
- `.azuredevops` - Azure DevOps pipeline definitions

## Build

```bash
dotnet build
```

## Test

```bash
dotnet test
```
