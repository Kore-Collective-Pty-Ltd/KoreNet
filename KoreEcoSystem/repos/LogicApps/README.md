# LogicApps

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/LogicApps.Core` - Domain models, interfaces, business logic
- `src/LogicApps.Infrastructure` - External integrations, persistence
- `src/LogicApps.Service` - Hosted service / background workers
- `tests/LogicApps.UnitTests` - Unit tests
- `tests/LogicApps.IntegrationTests` - Integration tests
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
