# Sentinel

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/Sentinel.Core` - Domain models, interfaces, business logic
- `src/Sentinel.Infrastructure` - External integrations, persistence
- `src/Sentinel.Service` - Hosted service / background workers
- `tests/Sentinel.UnitTests` - Unit tests
- `tests/Sentinel.IntegrationTests` - Integration tests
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
