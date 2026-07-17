# KoreCorridors

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KoreCorridors.Core` - Domain models, interfaces, business logic
- `src/KoreCorridors.Infrastructure` - External integrations, persistence
- `src/KoreCorridors.Service` - Hosted service / background workers
- `tests/KoreCorridors.UnitTests` - Unit tests
- `tests/KoreCorridors.IntegrationTests` - Integration tests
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
