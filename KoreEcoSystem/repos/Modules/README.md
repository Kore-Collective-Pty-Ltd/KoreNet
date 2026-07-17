# Modules

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/Modules.Core` - Domain models, interfaces, business logic
- `src/Modules.Infrastructure` - External integrations, persistence
- `src/Modules.Service` - Hosted service / background workers
- `tests/Modules.UnitTests` - Unit tests
- `tests/Modules.IntegrationTests` - Integration tests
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
