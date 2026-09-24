# KoreNet.Shared

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KoreNet.Shared.Core` - Domain models, interfaces, business logic
- `src/KoreNet.Shared.Infrastructure` - External integrations, persistence
- `src/KoreNet.Shared.Service` - Hosted service / background workers
- `tests/KoreNet.Shared.UnitTests` - Unit tests
- `tests/KoreNet.Shared.IntegrationTests` - Integration tests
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
