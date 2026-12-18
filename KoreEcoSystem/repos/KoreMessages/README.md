# KoreMessages

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KoreMessages.Core` - Domain models, interfaces, business logic
- `src/KoreMessages.Infrastructure` - External integrations, persistence
- `src/KoreMessages.Service` - Hosted service / background workers
- `tests/KoreMessages.UnitTests` - Unit tests
- `tests/KoreMessages.IntegrationTests` - Integration tests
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
