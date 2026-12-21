# Scripts

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/Scripts.Core` - Domain models, interfaces, business logic
- `src/Scripts.Infrastructure` - External integrations, persistence
- `src/Scripts.Service` - Hosted service / background workers
- `tests/Scripts.UnitTests` - Unit tests
- `tests/Scripts.IntegrationTests` - Integration tests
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
