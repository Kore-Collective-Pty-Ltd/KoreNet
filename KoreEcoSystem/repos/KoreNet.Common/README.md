# KoreNet.Common

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KoreNet.Common.Core` - Domain models, interfaces, business logic
- `src/KoreNet.Common.Infrastructure` - External integrations, persistence
- `src/KoreNet.Common.Service` - Hosted service / background workers
- `tests/KoreNet.Common.UnitTests` - Unit tests
- `tests/KoreNet.Common.IntegrationTests` - Integration tests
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
