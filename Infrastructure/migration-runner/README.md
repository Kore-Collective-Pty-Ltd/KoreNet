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
AZURE_SERVICEBUS_NAMESPACE: "korenet-servicebus.servicebus.windows.net"
AZURE_SERVICEBUS_PORT: "5671"
# Azure Cache for Redis
REDIS_HOST: "korenet-redis.redis.cache.windows.net"
REDIS_PORT: "6380"
REDIS_SSL: "true"
```

### Secrets (`korenet-secrets`)
```yaml
DATABASE_CONNECTION_STRING: "Server=tcp:<host>,1433;Database=korenet;User Id=...;Password=...;Encrypt=True"
RABBITMQ_PASSWORD: "..." (optional)
TEAMS_WEBHOOK_URL: "https://hooks.teams.com/..." (optional)
```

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

The runner processes migration scripts from `/app/korenet` directory (baked into container):
- `ops/scripts/*.sh`
- `db/migrations/*.sql`
- `symbolic/migrations/*.sql`
- `Fabric.Data/Migrations/*.sql`
- `deploy_ull_schema.sql`

Supported script types:
- `.sql` - T-SQL scripts executed via pymssql (batches split on GO)
- `.py` - Python scripts executed via `python3`

## EF Core Orchestration

Before SQL/Python scripts run, the runner can orchestrate EF Core for `Fabric.Data`:
- `dotnet ef migrations add <EF_MIGRATION_NAME>` (only when `EF_MIGRATION_NAME` is non-empty)
- `dotnet ef database update`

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
