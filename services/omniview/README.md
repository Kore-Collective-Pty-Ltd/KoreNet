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

### RepairBot Configuration

The RepairBot is an automated background service that periodically queries visibility gaps and creates repair batches with optional human approval gating.

| Variable | Description | Default |
|----------|-------------|---------|
| `REPAIRBOT_ENABLED` | Enable the RepairBot background service | `false` |
| `RepairBot:Enabled` | Enable the RepairBot (config file) | `false` |
| `RepairBot:IntervalSeconds` | Interval between repair cycles in seconds | `300` |
| `RepairBot:AutoCreateJobs` | Automatically create repair jobs from batches | `true` |
| `RepairBot:PublishKrptTriggers` | Publish KRPT triggers for batches | `true` |
| `RepairBot:MinimumSeverityForJobs` | Minimum severity to create jobs: "info", "warn", "critical" | `info` |

#### Enabling RepairBot

For production deployments, set the environment variable:

```bash
REPAIRBOT_ENABLED=true
```

Or configure in appsettings:

```json
{
  "RepairBot": {
    "Enabled": true,
    "IntervalSeconds": 300,
    "AutoCreateJobs": true,
    "PublishKrptTriggers": true,
    "MinimumSeverityForJobs": "warn"
  }
}
```

#### RepairBot Workflow

The RepairBot operates on a fixed interval (default 5 minutes) and performs the following:

1. Calls `IVisibilityRepairEngine.BuildRepairPlanAsync()` to detect visibility gaps
2. Groups actions by severity (critical, warn, info)
3. Creates a `RepairBotBatch` with severity summary and counts
4. Optionally publishes a KRPT trigger (`krpt.visibility.repairbot.v1`) to Service Bus
5. Optionally creates a `RepairJob` in Pending status for human approval

#### Repair Jobs API

Repair jobs support a human approval workflow:

```bash
# Get all repair jobs
curl http://localhost:5000/api/repairbot/jobs

# Get a specific job
curl http://localhost:5000/api/repairbot/jobs/{job-id}

# Approve a job for execution
curl -X POST http://localhost:5000/api/repairbot/jobs/{job-id}/approve \
  -H "Content-Type: application/json" \
  -d '{"approvedBy": "operator@korenet.cloud"}'
```

Job statuses: `Pending` -> `Approved` -> `Executed` (or `Failed`)

## Kubernetes Deployment

Deployed via KoreNet umbrella Helm chart at `https://omniview.korenet.cloud`

```bash
helm upgrade --install omniview Infrastructure/helm/korenet-umbrella/charts/omniview --namespace default --set image.tag=7.7.7
```

## Related Services

- **Sentinel OmniView Console**: Blazor dashboard at `https://sentinel-omniview.korenet.cloud`
- **Fabric.Data**: Core data service providing gRPC endpoints
- **KorePulse**: Real-time monitoring service
