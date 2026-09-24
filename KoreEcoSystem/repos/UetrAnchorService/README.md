# UetrAnchorService

Part of the KORS (Kore Ecosystem) platform.

## Structure

- `src/UetrAnchorService.Core` - Domain models, interfaces, business logic
- `src/UetrAnchorService.Infrastructure` - External integrations, persistence
- `src/UetrAnchorService.Service` - Hosted service / background workers
- `tests/UetrAnchorService.UnitTests` - Unit tests
- `tests/UetrAnchorService.IntegrationTests` - Integration tests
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
