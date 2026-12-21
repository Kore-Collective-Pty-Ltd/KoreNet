# CoreBankingAdapters

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/CoreBankingAdapters.Core` - Domain models, interfaces, business logic
- `src/CoreBankingAdapters.Infrastructure` - External integrations, persistence
- `src/CoreBankingAdapters.Service` - Hosted service / background workers
- `tests/CoreBankingAdapters.UnitTests` - Unit tests
- `tests/CoreBankingAdapters.IntegrationTests` - Integration tests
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
