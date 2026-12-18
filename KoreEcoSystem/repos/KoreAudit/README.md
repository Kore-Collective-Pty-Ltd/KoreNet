# KoreAudit

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/KoreAudit.Core` - Domain models, interfaces, business logic
- `src/KoreAudit.Infrastructure` - External integrations, persistence
- `src/KoreAudit.Service` - Hosted service / background workers
- `tests/KoreAudit.UnitTests` - Unit tests
- `tests/KoreAudit.IntegrationTests` - Integration tests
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
