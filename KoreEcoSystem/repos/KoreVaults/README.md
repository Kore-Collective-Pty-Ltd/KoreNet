# KoreVaults

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KoreVaults.Core` - Domain models, interfaces, business logic
- `src/KoreVaults.Infrastructure` - External integrations, persistence
- `src/KoreVaults.Service` - Hosted service / background workers
- `tests/KoreVaults.UnitTests` - Unit tests
- `tests/KoreVaults.IntegrationTests` - Integration tests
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
