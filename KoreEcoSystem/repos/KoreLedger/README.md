# KoreLedger

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KoreLedger.Core` - Domain models, interfaces, business logic
- `src/KoreLedger.Infrastructure` - External integrations, persistence
- `src/KoreLedger.Service` - Hosted service / background workers
- `tests/KoreLedger.UnitTests` - Unit tests
- `tests/KoreLedger.IntegrationTests` - Integration tests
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
