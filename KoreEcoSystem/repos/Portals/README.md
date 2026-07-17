# Portals

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/Portals.Core` - Domain models, interfaces, business logic
- `src/Portals.Infrastructure` - External integrations, persistence
- `src/Portals.Service` - Hosted service / background workers
- `tests/Portals.UnitTests` - Unit tests
- `tests/Portals.IntegrationTests` - Integration tests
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
