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
| GET | `/api/repairbot/plan` | Get the latest RepairBot batch/plan snapshot |
| GET | `/api/repairbot/jobs` | Get all repair jobs |
| GET | `/api/repairbot/jobs/{id}` | Get a specific repair job by ID |
| POST | `/api/repairbot/jobs/{id}/approve` | Approve a repair job for execution |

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
| `KRPT_SERVICEBUS_CONNECTION` | Azure Service Bus connection string (from Key Vault) | (disabled) |
| `KRPT_SERVICEBUS_ENTITY` | Service Bus queue or topic name for KRPT triggers | `krpt-omniview-visibility` |
| `KRPT_SERVICEBUS_MODE` | Publishing mode: "queue" or "topic" | `queue` |

### KRPT Service Bus Integration

OmniView supports publishing KRPT visibility repair triggers to Azure Service Bus for downstream processing. The integration uses a pluggable abstraction with three modes:

**1. No-Op Mode (Default)**: When no Service Bus configuration is provided, KRPT triggers are raised but not published externally. This is the default for local development.

**2. Service Bus Mode**: When `KRPT_SERVICEBUS_CONNECTION` is configured, triggers are published to the specified queue or topic.

**3. Log-Only Mode**: When `KRPT_SERVICEBUS_ENTITY` is set to `LOG_ONLY` (without a connection string), triggers are logged at INFO level for testing and validation.

#### Enabling Service Bus Publishing

For production deployments, configure the following environment variables:

```bash
# Required: Service Bus connection string from Azure Key Vault
KRPT_SERVICEBUS_CONNECTION="Endpoint=sb://korenet.servicebus.windows.net/;SharedAccessKeyName=...;SharedAccessKey=..."

# Required: Queue or topic name
KRPT_SERVICEBUS_ENTITY="krpt-omniview-visibility"

# Optional: Publishing mode (default: "queue")
KRPT_SERVICEBUS_MODE="queue"
```

#### Kubernetes Secret Setup

Create a Kubernetes secret for the Service Bus connection string:

```bash
kubectl create secret generic krpt-servicebus-secret \
  --namespace korenet \
  --from-literal=connection-string="Endpoint=sb://korenet.servicebus.windows.net/;SharedAccessKeyName=...;SharedAccessKey=..."
```

Then enable Service Bus in Helm values:

```yaml
krptServiceBus:
  enabled: true
  secretName: "krpt-servicebus-secret"
  entityName: "krpt-omniview-visibility"
  mode: "queue"
```

#### Testing with Log-Only Mode

To validate KRPT trigger JSON shape and frequency without hitting Service Bus:

```bash
# Set entity to LOG_ONLY (no connection string needed)
KRPT_SERVICEBUS_ENTITY="LOG_ONLY"
```

This logs the full trigger payload at INFO level for inspection.

### KRPT KoreChain Anchoring

OmniView anchors KRPT visibility repair triggers to KoreChain as operational events. Each trigger's payload is hashed (SHA-256) and submitted to the KoreChain gateway for on-chain anchoring.

#### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `KORECHAIN_GATEWAY_URL` | KoreChain gateway HTTP endpoint | (disabled) |
| `KORECHAIN_GATEWAY_TOKEN` | Bearer token for gateway authentication (from Key Vault) | (optional) |

#### Enabling KoreChain Anchoring

For production deployments, configure the following environment variables:

```bash
# Required: KoreChain gateway URL
KORECHAIN_GATEWAY_URL="https://chain.korenet.cloud"

# Optional: Bearer token for authentication (from Azure Key Vault)
KORECHAIN_GATEWAY_TOKEN="your-jwt-api-key"
```

#### Gateway Endpoint

The anchor submits to `POST {KORECHAIN_GATEWAY_URL}/api/anchor/krpt-event` with the following JSON payload:

```json
{
  "eventName": "krpt.visibility.repair.v2",
  "severity": "info",
  "raisedAtUtc": "2025-01-01T00:00:00Z",
  "sourceSystem": "OmniView",
  "payloadHash": "sha256-hex-hash-of-payload",
  "koreLedgerRef": "optional-ledger-reference-id"
}
```

#### Anchoring Behavior

The KoreChain anchor is best-effort and will not fail the API call if anchoring fails. Failures are logged but do not propagate to the caller. When `KORECHAIN_GATEWAY_URL` is not configured, a no-op anchor is used (default for local development).

## Kubernetes Deployment

Deployed via KoreNet umbrella Helm chart at `https://omniview.korenet.cloud`

```bash
helm upgrade --install omniview Infrastructure/helm/korenet-umbrella/charts/omniview --namespace default --set image.tag=7.7.7
```

## Related Services

- **Sentinel OmniView Console**: Blazor dashboard at `https://sentinel-omniview.korenet.cloud`
- **Fabric.Data**: Core data service providing gRPC endpoints
- **KorePulse**: Real-time monitoring service
