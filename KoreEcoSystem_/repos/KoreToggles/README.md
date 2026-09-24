# KoreToggles

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KoreToggles.Core` - Domain models, interfaces, business logic
- `src/KoreToggles.Infrastructure` - External integrations, persistence
- `src/KoreToggles.Service` - Hosted service / background workers
- `tests/KoreToggles.UnitTests` - Unit tests
- `tests/KoreToggles.IntegrationTests` - Integration tests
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
