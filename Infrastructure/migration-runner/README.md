# KoreNet Migration Runner v7.7.7

Enhanced SQL Server migration runner with comprehensive orchestration capabilities.

## Features

### 🔍 Monitoring & Observability
- **Prometheus Metrics**: Exposes migration counters, duration histograms, and error tracking
  - `migration_scripts_total{status}` - Total migrations by status
  - `migration_duration_seconds{script_type}` - Migration execution duration
  - `migration_errors_total{error_type}` - Error counts by type
  - `active_migrations` - Current active migrations
  - `last_migration_timestamp` - Timestamp of last migration

- **Health Endpoints**:
  - `/health` - Overall health status with uptime
  - `/ready` - Readiness probe status
  - `/live` - Liveness probe status
  - `/metrics` - Prometheus metrics endpoint

### ✅ Validation Framework
- **Pre-Migration Checks**:
  - File existence and readability
  - SQL syntax validation
  - Dependency verification
  - Schema compatibility checks

- **Post-Migration Checks**:
  - Execution success verification
  - Schema integrity validation
  - Data consistency checks

### 🔗 Cross-Module Integration
- **RabbitMQ Events**: Publishes migration lifecycle events to `korenet.migrations` exchange
  - `migration.batch_started` - Batch execution started
  - `migration.migration_completed` - Individual migration completed
  - `migration.migration_failed` - Individual migration failed
  - `migration.batch_completed` - Batch execution completed

- **Redis Caching**: Caches migration state with 24h TTL for tracking and recovery
  - Key format: `migration:state:{migration_id}`

- **Teams Notifications**: Optional webhook notifications for batch status (configurable)

### 🎯 Deployment Strategy
- **Health Checks**: Kubernetes liveness and readiness probes for zero-downtime deployments
- **Rollback Support**: Framework prepared for integration with symbolic/rollback system
- **State Management**: Track migration history and state in Redis cache

## Configuration

All settings are externalized via ConfigMap and Secrets:

### ConfigMap (`migration-runner-config`)
```yaml
METRICS_PORT: "9090"           # Prometheus metrics port
HEALTH_PORT: "8080"            # Health check endpoints port
ENABLE_ROLLBACK: "true"        # Enable rollback support framework
DRY_RUN: "false"               # Dry-run mode (test without executing)
ENABLE_EF_MIGRATIONS: "true"   # Run dotnet ef orchestration before SQL/Python scripts
EF_MIGRATION_NAME: ""          # Optional migration name for `dotnet ef migrations add` (empty skips add)
# Azure Service Bus - replaces RabbitMQ
AZURE_SERVICEBUS_NAMESPACE: "korenet-sbus-alias.servicebus.windows.net"
AZURE_SERVICEBUS_PORT: "5671"
# Azure Cache for Redis
REDIS_HOST: "korenet-redis.redis.cache.windows.net"
REDIS_PORT: "6380"
REDIS_SSL: "true"
```

### Secrets (`migration-runner-sql`)
```yaml
database-connection-string: "Server=tcp:<host>,1433;Database=KoreNetProd;Authentication=Active Directory Service Principal;User Id=<sp-client-id>;Password=<sp-secret>;Encrypt=True"
TEAMS_WEBHOOK_URL: "https://hooks.teams.com/..." (optional, still read from korenet-secrets)
```

The migration runner uses a dedicated, runner-scoped `migration-runner-sql`
secret rather than the shared `korenet-secrets` database key. The shared key is
being converged toward workload identity for applications, while the cron runner
has no workload-identity binding. Hydrate the dedicated secret out-of-band from
approved service-principal material; never commit its value. This keeps the
runner fail-closed and avoids changing database authentication for unrelated
workloads.

## Image build context contract

The image build must use the **complete repository checkout** as the Docker
context. Do not use a hand-curated or filtered project closure: the runner
executes `dotnet ef database update` across many module projects, and those
projects carry transitive project references plus `Content`/`None` copy items
outside their immediate directories. A filtered closure that omits any of
those files fails only at runtime with generic `dotnet ef` output such as
`Build failed`.

Use ACR's remote-source build path (or an equivalently complete pushed source
context), with the Dockerfile path
`Infrastructure/migration-runner/Dockerfile`. The Dockerfile intentionally
contains `COPY . /app/korenet`; supplying anything less than the full repo root
breaks that contract.

A post-build smoke check must verify at minimum that these previously exposed
failure cases can run `dotnet build` inside the image:

- `BlockchainMonitor.Module/BlockchainMonitor.Module.csproj`
- `Escrow.Module/Escrow.Module.csproj`
- `src/KoreNet.Data/KoreNet.Data.csproj`
- `src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/KoreNet.Payments.SA.Infrastructure.csproj`

## Deployment

### Manual Deployment
```bash
# Apply all resources
kubectl apply -f deployment.yaml

# Verify deployment
kubectl get configmap,service,cronjob -n korenet-prod -l app=migration-runner

# Trigger manual run
kubectl create job migration-runner-manual-$(date +%s) --from=cronjob/migration-runner -n korenet-prod
```

### Automated Schedule
The CronJob runs daily at 2:00 AM UTC:
```yaml
schedule: "0 2 * * *"
```

## Monitoring

### Access Health Endpoints
```bash
# Port-forward to access health endpoints
kubectl port-forward -n korenet-prod svc/migration-runner 8080:8080

# Check health
curl http://localhost:8080/health
curl http://localhost:8080/ready
curl http://localhost:8080/live
curl http://localhost:8080/metrics
```

### Prometheus Integration
The ServiceMonitor automatically configures Prometheus to scrape metrics every 30 seconds:
```yaml
endpoints:
- port: metrics
  interval: 30s
  path: /metrics
```

**Note**: If the ServiceMonitor is not being picked up, verify the Prometheus Operator is installed and the API group matches your cluster (may be `monitoring.coreos.com/v1` or `azmonitoring.coreos.com/v1`).

## Migration Scripts

Raw `.sql` / `.py` bulk execution is currently **disabled by policy**: no repo
directory is approved in `SQL_MIGRATION_SOURCES`. The former inventory mixed
PostgreSQL DDL, Fabric-owned schema, arbitrary operations orchestrators, and
payment/card business mutations. Unordered execution of that inventory would
violate the production additive-only rail.

Those legacy paths remain explicitly visible in `SQL_SOURCES_DEFERRED` with
per-source reasons. A path may return to `SQL_MIGRATION_SOURCES` only after
dialect, ownership, ordering, idempotency, and additive-only review. EF Core is
therefore the authoritative SQL Server migration path for this runner.

## EF Core Orchestration

Before SQL/Python scripts run, the runner orchestrates `dotnet ef database update`
for each project in `EF_PROJECTS`. `FabricDbContext` and the legacy `PaymentFinalityDbContext` shim are deliberately
registered in `EF_PROJECTS_EXEMPT`: Fabric production schema/history drift is
substantial and unresolved, and PaymentFinality persistence is folded into the
shared fabric/finality store rather than independently owned. See
`docs/architecture/fabric-dbcontext-drift-remediation.md`. These exemptions are
explicit containment, not drift remediation.

This behavior is enabled by default via `ENABLE_EF_MIGRATIONS=true`.

## Logs

Migration logs are written to `/tmp/migration_log_{timestamp}.json` with:
- Start/end timestamps
- Total scripts processed
- Success/failure counts
- Pre/post validation results
- Individual script execution details

## Troubleshooting

### Check Recent Executions
```bash
# List recent jobs
kubectl get jobs -n korenet-prod -l app=migration-runner --sort-by=.metadata.creationTimestamp

# View logs from latest job
POD=$(kubectl get pods -n korenet-prod -l app=migration-runner --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1].metadata.name}')
kubectl logs -n korenet-prod $POD
```

### Common Issues

**RabbitMQ Connection Failed**
- Expected if RabbitMQ password not configured
- Runner continues with graceful degradation
- Set `RABBITMQ_PASSWORD` in secrets to enable

**Redis Connection Failed**
- Expected if Redis not accessible
- Runner continues with graceful degradation
- Verify `redis-master` service exists in cluster

**Teams Notifications Not Sent**
- Set `TEAMS_WEBHOOK_URL` in secrets to enable
- Optional feature, runner works without it

## Architecture

```
┌─────────────────────────────────────────────┐
│         Migration Runner Pod                │
├─────────────────────────────────────────────┤
│  ┌─────────────────────────────────────┐   │
│  │   MonitoringService                  │   │
│  │   - Prometheus metrics :9090         │   │
│  │   - Health endpoints :8080           │   │
│  └─────────────────────────────────────┘   │
│  ┌─────────────────────────────────────┐   │
│  │   MigrationValidator                 │   │
│  │   - Pre-migration checks             │   │
│  │   - Post-migration checks            │   │
│  └─────────────────────────────────────┘   │
│  ┌─────────────────────────────────────┐   │
│  │   MessageBusIntegration              │   │
│  │   - RabbitMQ event publishing        │   │
│  │   - Redis state caching              │   │
│  └─────────────────────────────────────┘   │
│  ┌─────────────────────────────────────┐   │
│  │   TeamsNotifier                      │   │
│  │   - Webhook notifications            │   │
│  └─────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
         │              │              │
         ▼              ▼              ▼
   SQL Server      RabbitMQ        Redis
   (required)      (optional)    (optional)
```

## Version History

### v7.7.7 (Current)
- Added Prometheus metrics tracking
- Added health check endpoints (/health, /ready, /live, /metrics)
- Added RabbitMQ event publishing for migration lifecycle
- Added Redis state caching for migration tracking
- Added optional Teams webhook notifications
- Added pre/post migration validation framework
- Added ServiceMonitor for Prometheus integration
- Added graceful degradation for optional services
- Enhanced logging and error handling
- Containerized deployment with Kubernetes CronJob

## Links

- Devin Session: https://app.devin.ai/sessions/281d4cbe6a04449a990be75d41c44d9c
- Requested by: @Bryankore (bryan@korechain.cloud)
