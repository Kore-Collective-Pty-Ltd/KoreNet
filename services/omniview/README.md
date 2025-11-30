# OmniView API v2

OmniView is the visibility layer for the KoreNet ecosystem, providing real-time transaction visibility, gap detection, and KRPT (Kore Repair Protocol) integration for automated visibility repair.

## Overview

This v2 refresh adds:

- Sentinel Operator Console compatibility
- SSI / IBAN mapping layer
- KoreID to SSI translator service
- Visibility Repair Engine v2 (repair-plan endpoint)
- Simple Python CLI tooling under `tools/` for analysis / data seeding
- KRPT Service Bus integration (stub ready for Azure Service Bus)

## Architecture

The solution consists of three projects:

- **OmniView.Core**: Core domain models, SSI/IBAN mapping, KoreID translator, repair engine
- **OmniView.Krpt**: KRPT trigger models and publisher with Service Bus integration
- **OmniView.Api**: ASP.NET Core Minimal API exposing REST endpoints

Target: .NET 9, VS2022.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check endpoint |
| GET | `/api/visibility?take=N` | Get recent visibility records |
| POST | `/api/visibility` | Add or update a visibility record |
| GET | `/api/visibility/repair-plan` | Get the current repair plan |
| POST | `/api/krpt/visibility-repair` | Raise KRPT visibility repair trigger |
| GET | `/api/ssi` | Get all settlement instructions |
| GET | `/api/ssi/from-koreid?koreId=X` | Translate KoreID to settlement instruction |

## Local Development

### Prerequisites

- .NET 9.0 SDK
- Docker (optional, for containerized development)

### Running Locally

```bash
cd services/omniview/src/OmniView.Api
dotnet restore
dotnet run
```

The API will be available at `http://localhost:5000`.

### Testing Endpoints

```bash
curl http://localhost:5000/health
curl "http://localhost:5000/api/visibility?take=10"
curl http://localhost:5000/api/visibility/repair-plan
curl http://localhost:5000/api/ssi
curl "http://localhost:5000/api/ssi/from-koreid?koreId=KORE-ZA-FNB-0001"
curl -X POST http://localhost:5000/api/krpt/visibility-repair
```

### Building the Docker Image

```bash
cd services/omniview
docker build -t omniview:local .
docker run -p 8080:8080 omniview:local
```

## CI/CD

The service uses GitHub Actions workflow at `.github/workflows/omniview-api-ci.yml`.

**Triggers:** Push to `main` or `devin/**` branches with changes in `services/omniview/**`

**Pipeline:** Build, test, push to ACR (`korenetsacr.azurecr.io/omniview:7.7.7`), deploy to AKS

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `ASPNETCORE_ENVIRONMENT` | Runtime environment | `Production` |
| `ASPNETCORE_URLS` | Listening URLs | `http://+:8080` |
| `KRPT_SERVICEBUS_CONNECTION` | Azure Service Bus connection string | (disabled) |
| `KRPT_SERVICEBUS_TOPIC` | Service Bus topic for KRPT triggers | `krpt-visibility-repair` |
| `SENTINEL_KRPT_ENDPOINT` | Sentinel KRPT ingestion endpoint URL | (disabled) |
| `SENTINEL_KRPT_INGEST_KEY` | API key for Sentinel KRPT ingestion | (optional) |

### Sentinel KRPT Forwarding

OmniView can optionally forward KRPT triggers to the Sentinel OmniView Console for real-time display and monitoring. When a KRPT trigger is raised via `POST /api/krpt/visibility-repair`, OmniView will:

1. Publish to Azure Service Bus (if `KRPT_SERVICEBUS_CONNECTION` is configured)
2. Forward to Sentinel (if `SENTINEL_KRPT_ENDPOINT` is configured)

To enable Sentinel forwarding:

```bash
export SENTINEL_KRPT_ENDPOINT="https://sentinel-omniview.korenet.cloud/api/krpt/ingest"
export SENTINEL_KRPT_INGEST_KEY="your-shared-api-key"  # Optional, for authentication
```

If `SENTINEL_KRPT_INGEST_KEY` is set, OmniView will include it as the `X-KRPT-INGEST-KEY` header when forwarding to Sentinel. This must match the key configured on the Sentinel side.

Forwarding failures are logged but do not fail the API call - the KRPT trigger is still returned to the caller.

## Kubernetes Deployment

Deployed via KoreNet umbrella Helm chart at `https://omniview.korenet.cloud`

```bash
helm upgrade --install omniview Infrastructure/helm/korenet-umbrella/charts/omniview --namespace default --set image.tag=7.7.7
```

## Related Services

- **Sentinel OmniView Console**: Blazor dashboard at `https://sentinel-omniview.korenet.cloud`
- **Fabric.Data**: Core data service providing gRPC endpoints
- **KorePulse**: Real-time monitoring service
