# RegulatorPacks

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/RegulatorPacks.Core` - Domain models, interfaces, business logic
- `src/RegulatorPacks.Infrastructure` - External integrations, persistence
- `src/RegulatorPacks.Service` - Hosted service / background workers
- `tests/RegulatorPacks.UnitTests` - Unit tests
- `tests/RegulatorPacks.IntegrationTests` - Integration tests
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
