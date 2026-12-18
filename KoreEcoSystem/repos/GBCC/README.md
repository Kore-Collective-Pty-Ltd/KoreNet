# GBCC

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/GBCC.Core` - Domain models, interfaces, business logic
- `src/GBCC.Infrastructure` - External integrations, persistence
- `src/GBCC.Service` - Hosted service / background workers
- `tests/GBCC.UnitTests` - Unit tests
- `tests/GBCC.IntegrationTests` - Integration tests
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
