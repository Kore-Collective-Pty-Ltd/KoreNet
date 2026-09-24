# KoreNet.Config

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KoreNet.Config.Core` - Domain models, interfaces, business logic
- `src/KoreNet.Config.Infrastructure` - External integrations, persistence
- `src/KoreNet.Config.Service` - Hosted service / background workers
- `tests/KoreNet.Config.UnitTests` - Unit tests
- `tests/KoreNet.Config.IntegrationTests` - Integration tests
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
