# LICK.KoreNet

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/LICK.KoreNet.Core` - Domain models, interfaces, business logic
- `src/LICK.KoreNet.Infrastructure` - External integrations, persistence
- `src/LICK.KoreNet.Service` - Hosted service / background workers
- `tests/LICK.KoreNet.UnitTests` - Unit tests
- `tests/LICK.KoreNet.IntegrationTests` - Integration tests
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
