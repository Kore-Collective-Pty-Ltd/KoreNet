# KORS

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KORS.Core` - Domain models, interfaces, business logic
- `src/KORS.Infrastructure` - External integrations, persistence
- `src/KORS.Service` - Hosted service / background workers
- `tests/KORS.UnitTests` - Unit tests
- `tests/KORS.IntegrationTests` - Integration tests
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
