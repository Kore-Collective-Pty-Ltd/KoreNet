# Omega Omega Prime Infinity++ Portal (KoreNet)

This module provides a consolidated visibility and oversight portal for KoreNet,
focused on answering a single question: **did the funds actually land as visible,
spendable balance on the customer ledger?**

## Projects

- `OmegaOmega.KoreNet.Portal` – Blazor Server UI and composition root.
- `OmegaOmega.KoreNet.Core` – domain models, enums, interfaces, options.
- `OmegaOmega.KoreNet.Infrastructure` – concrete services, currently using in-process data structures.
- `OmegaOmega.KoreNet.Tests` – xUnit tests.

## Key Features

- **Role-based personas** – Regulator, BankOps, Sovereign, Admin.
- **Global Visibility Matrix** – transaction states across banks and rails.
- **Infinity++ Dashboard** – vault and rail KPIs and drilldowns.
- **KRPT / Triggers panel** – ready for integration with Sentinel and LICK trigger flows.
- **Health endpoint** – `/health` for Kubernetes probes.

## Local Development

```bash
dotnet restore
dotnet build OmegaOmega.KoreNet.sln
dotnet run --project src/OmegaOmega.KoreNet.Portal/OmegaOmega.KoreNet.Portal.csproj
```

Portal default URL: `https://localhost:5001` or `http://localhost:5000` depending on Kestrel configuration.

### Docker

```bash
cd deploy/docker
docker-compose up --build
```

Portal will be exposed on `http://localhost:8080`.

## Kubernetes Deployment (Helm)

Example:

```bash
helm upgrade --install omegaomega-korenet-portal deploy/k8s/helm/omegaomega-korenet-portal \
  --namespace korenet \
  --create-namespace \
  --set image.repository=korenetsaacr.azurecr.io/omegaomega-korenet-portal \
  --set image.tag=latest
```

Adjust `values.yaml` or `--set` overrides for:

- `ingress.hosts[0].host`
- `replicaCount`
- Resource limits.

## Integration Notes

This implementation replaces the legacy `OmegaPortal.Module` as the authoritative Omega portal for KoreNet.

### Migration from Legacy Omega Portal

The following legacy components were archived to `archive/legacy-omega-portal/`:

- `OmegaPortal.Module/` - The previous BFF-style portal implementation
- `Infrastructure/helm/korenet-umbrella/charts/omegaportal/` - The previous Helm chart

### KoreNet Solution Integration

The OmegaOmega portal is integrated into the main KoreNet solution (`KoreNet.Solution.sln`) with the following projects:

- `OmegaOmega.KoreNet.Core` - Core domain models and interfaces
- `OmegaOmega.KoreNet.Infrastructure` - Service implementations
- `OmegaOmega.KoreNet.Portal` - Blazor Server UI
- `OmegaOmega.KoreNet.Tests` - xUnit tests

### Helm Deployment

The production Helm chart is located at:
`Infrastructure/helm/korenet-umbrella/charts/omegaomega-korenet-portal/`

Production deployment:
```bash
helm upgrade --install omegaomega-korenet-portal \
  Infrastructure/helm/korenet-umbrella/charts/omegaomega-korenet-portal \
  --namespace korenet \
  --set image.repository=korenetsacr.azurecr.io/omegaomega-korenet-portal \
  --set image.tag=7.7.7
```

### CI/CD

The GitHub Actions workflow is at `.github/workflows/omegaomega-korenet-portal.yml` and triggers on:
- Push to `main` or `develop` branches (with path filters)
- Pull requests to `main` or `develop` branches
- Manual workflow dispatch

### Production Configuration

- **Ingress Host**: `omega-portal.korenet.cloud`
- **TLS Secret**: `korenetcloud` (from Azure Key Vault korenet-kv)
- **Container Image**: `korenetsacr.azurecr.io/omegaomega-korenet-portal:7.7.7`
- **Health Endpoint**: `/health`
- **Namespace**: `korenet`

### Future KoreNet Shared Library Integration

The portal is designed to integrate with KoreNet shared libraries when available:

- `KoreNet.Common` / `KoreNet.Shared` - Base DTOs and enums
- `KoreNet.Config` - Environment-specific settings
- `KoreNet.Auth` - Authentication provider integration

Currently, the portal uses in-memory services (`InMemoryVisibilityService`, etc.) that can be replaced with real implementations backed by Fabric.Data gRPC services.

## `appsettings.json` keys

`appsettings.json` is strict JSON (no `//` comments), so repository scanners can parse it.

| Key | Meaning |
|---|---|
| `Omega:SqlServer`, `Omega:SqlDatabase` | MSSQL persistence via Workload Identity (primary path) |
| `Omega:SqlConnectionString` | SAS fallback for environments without managed identity |
| `Omega:HealthProbes` | Config-driven endpoint health evidence: catalogueId -> health URL |
| `Omega:RepoRoot` | Repo root for the discovery feed (verifies DiscoveredImplementations on disk) |
| `Entra:TenantId`, `Entra:Audience` | When both are set, JWT bearer + RequireAuthorization activate on writes |
