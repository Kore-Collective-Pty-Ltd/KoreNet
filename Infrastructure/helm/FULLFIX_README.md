# KoreNet Full-Fix Script Documentation

## Overview

The `fullfix.sh` script provides comprehensive validation, health checking, and auto-recovery for all KoreNet production infrastructure components. It serves as the primary tool for ensuring all critical services are operational and can automatically remediate common issues.

## Features

### Validation Capabilities

- **Endpoint Validation**: Checks all API endpoints and service URLs
- **Database Connectivity**: Validates PostgreSQL connections
- **Redis/RabbitMQ**: Verifies message queue infrastructure
- **Kubernetes Pod Health**: Monitors pod status across all namespaces
- **TLS Certificate Validation**: Ensures SSL/TLS certificates are present and valid
- **Blockchain Validators**: Tests connectivity to all blockchain RPC endpoints
- **Critical Services**: Validates deployment of required KoreNet services

### Auto-Recovery Features

- **Failed Pod Restart**: Automatically restarts pods in unhealthy states
- **Secret Creation**: Generates missing Kubernetes secrets from environment variables
- **TLS Certificate Provisioning**: Downloads and creates certificates from Azure Key Vault
- **Cluster Scaling**: Automatically scales AKS cluster if capacity is insufficient
- **Parallel Execution**: Uses parallel workers for efficient validation

### Critical Services Monitored

The script validates these essential KoreNet production services:

- korehq
- quest
- one.korenet
- korenow
- hummingbird
- korenation
- koreguard
- watchdog
- koredoctor
- sentinel
- apikoremesh
- globalmesh
- quantum-handshake

## Prerequisites

### Required Tools

The script requires the following tools to be installed:

- `kubectl` - Kubernetes CLI
- `helm` - Helm package manager
- `az` - Azure CLI
- `curl` - HTTP client
- `psql` - PostgreSQL client (optional)
- `redis-cli` - Redis client (optional)
- `jq` - JSON processor

The script will attempt to auto-install missing dependencies where possible.

### Required Credentials

#### Azure Authentication

One of the following authentication methods:

1. **Service Principal** (recommended for automation):
   ```bash
   export AZURE_CLIENT_ID="your-client-id"
   export AZURE_CLIENT_SECRET="your-client-secret"
   export AZURE_TENANT_ID="your-tenant-id"
   ```

2. **Interactive Login**: Script will prompt if credentials not found

#### Database Credentials

```bash
export DATABASE_PASSWORD="your-postgres-password"
```

#### TLS Certificate Password (if using encrypted PFX)

```bash
export TLS_PFX_PASSWORD="your-pfx-password"
```

## Configuration

### Environment Variables

All configuration can be customized via environment variables:

#### Azure Configuration

```bash
export RESOURCE_GROUP="korenetprod"          # Azure resource group
export AKS_CLUSTER="akskoreneet"             # AKS cluster name
export NAMESPACE="korenet"                   # Kubernetes namespace
export SUBSCRIPTION_ID="your-subscription"   # Azure subscription ID
```

#### Service Endpoints

```bash
export SERVICE_ENDPOINT="https://api.korenet.cloud"
export DB_ENDPOINT="Host=postgresql;Port=5432;Database=korenet_fabric;Username=korenet"
export REDIS_ENDPOINT="redis:6379"
export RABBITMQ_ENDPOINT="rabbitmq:5672"
```

#### Operational Settings

```bash
export LOG_FILE="./fullfix.log"              # Log file path
export MAX_RETRIES="5"                       # Retry attempts for health checks
export RETRY_INTERVAL="15"                   # Seconds between retries
export PARALLEL_WORKERS="10"                 # Parallel validation workers
```

#### TLS Configuration

```bash
export AZURE_KEYVAULT="koreconfigsa"         # Azure Key Vault name
export TLS_SECRET_NAME="wildcardcloudcert"        # Kubernetes TLS secret name
export WILDCARD_CLOUD_CERT="wildcardcloudcert"  # Key Vault certificate name
```

#### Alerting

```bash
export ALERT_WEBHOOK_URL="https://outlook.office.com/webhook/..."  # Teams/webhook URL
```

#### Application Secrets

```bash
export DATABASE_CONNECTION_STRING="Host=postgresql;..."
export JWT_SECRET_KEY="korenet-JWT-Secret-Key-2024-Production"
export ENCRYPTION_KEY="S29yZU5ldC1FbnRlcnByaXNlLUVuY3J5cHRpb24tS2V5LTIwMjQ="
export PAYLOCKX_API_KEY="plx_live_sk_production_key"
export RABBITMQ_PASSWORD="korenet-rabbitmq-password"
export REDIS_PASSWORD="korenet-redis-password"
export POSTGRES_PASSWORD="korenet-postgres-password"
```

## Usage

### Basic Usage

Run the script from the KoreNet repository root:

```bash
cd /home/ubuntu/repos/KoreNet
./Infrastructure/helm/fullfix.sh
```

### With Custom Configuration

```bash
export RESOURCE_GROUP="korenetprod"
export AKS_CLUSTER="akskoreneet"
export NAMESPACE="korenet"
export LOG_FILE="/var/log/korenet-fullfix.log"

./Infrastructure/helm/fullfix.sh
```

### With Service Principal Authentication

```bash
export AZURE_CLIENT_ID="12345678-1234-1234-1234-123456789012"
export AZURE_CLIENT_SECRET="your-secret"
export AZURE_TENANT_ID="87654321-4321-4321-4321-210987654321"

./Infrastructure/helm/fullfix.sh
```

### Running as a Cron Job

For automated monitoring, add to crontab:

```bash
# Run fullfix every 6 hours
0 */6 * * * cd /home/ubuntu/repos/KoreNet && ./Infrastructure/helm/fullfix.sh >> /var/log/korenet-fullfix-cron.log 2>&1
```

### Running in Background

```bash
nohup ./Infrastructure/helm/fullfix.sh > fullfix.log 2>&1 &
```

## Operation Flow

### Phase 1: Validation

The script performs comprehensive validation:

1. **Dependency Check**: Verifies all required tools are installed
2. **Azure Authentication**: Authenticates with Azure and connects to AKS cluster
3. **Database Validation**: Tests PostgreSQL connectivity
4. **Redis/RabbitMQ Check**: Validates message queue systems
5. **Pod Health Check**: Examines all pods in the target namespace
6. **TLS Certificate Check**: Validates SSL/TLS secrets exist
7. **Critical Services**: Ensures all required services are deployed
8. **Endpoint Validation**: Tests HTTP/HTTPS endpoints (parallel)
9. **Blockchain Validators**: Checks RPC endpoints for all chains

### Phase 2: Auto-Fix (if validation fails)

If issues are detected, the script automatically:

1. **Ensure Namespace**: Creates namespace if missing
2. **Scale Cluster**: Adds nodes if capacity is insufficient (minimum 10 nodes)
3. **Create Secrets**: Generates missing Kubernetes secrets
4. **Provision TLS**: Downloads certificates from Azure Key Vault
5. **Restart Failed Pods**: Deletes pods in failed states
6. **Wait for Stabilization**: Allows 30 seconds for recovery
7. **Validate Deployments**: Ensures all deployments become available

### Phase 3: Re-validation

After auto-fix, the script re-runs all validation checks to confirm issues are resolved.

## Exit Codes

- **0**: All systems operational, no issues detected
- **1**: Issues detected but resolved by auto-fix
- **2**: Critical issues that could not be auto-fixed
- **130**: Script interrupted by user (SIGINT/SIGTERM)

## Logging

All operations are logged to the specified log file (default: `./fullfix.log`).

Log entries include:

- Timestamp (YYYY-MM-DD HH:MM:SS format)
- Log level (INFO, SUCCESS, WARNING, ERROR)
- Operation details and results

Example log output:

```
2025-10-16 12:00:00 [INFO] KoreNet Full-Fix Script v77777.7.7
2025-10-16 12:00:01 [SUCCESS] All dependencies available
2025-10-16 12:00:02 [INFO] Authenticating with Azure...
2025-10-16 12:00:05 [SUCCESS] Azure authentication complete
2025-10-16 12:00:06 [INFO] Checking database connectivity...
2025-10-16 12:00:07 [SUCCESS] ✅ Database reachable
2025-10-16 12:00:08 [INFO] Checking Kubernetes pod health...
2025-10-16 12:00:10 [INFO] Pod status: 45/50 running, 5 failed
2025-10-16 12:00:11 [WARNING] Failed pods detected
2025-10-16 12:00:12 [INFO] Restarting failed pods...
```

## Alerting

When `ALERT_WEBHOOK_URL` is configured, the script sends alerts for:

- Critical validation failures
- Failed pods after restart attempts
- Persistent issues after auto-fix

Alerts are sent as JSON payloads:

```json
{
  "text": "[KoreNet FULLFIX ALERT] Description of issue"
}
```

Compatible with:
- Microsoft Teams incoming webhooks
- Custom webhook endpoints

## Troubleshooting

### Script fails with "kubectl: command not found"

Install kubectl:

```bash
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
```

### Authentication fails

Ensure Azure credentials are correctly set:

```bash
az account show  # Verify authentication
az aks get-credentials --resource-group korenetprod --name akskoreneet
kubectl get nodes  # Verify cluster access
```

### TLS certificate creation fails

Ensure you have permissions to access Azure Key Vault:

```bash
az keyvault secret show --vault-name koreconfigsa --name wildcardcloudcert
```

If access denied, request permissions from Azure admin.

### Database connectivity fails

1. Verify PostgreSQL pod is running:
   ```bash
   kubectl get pods -n korenet -l app=postgresql
   ```

2. Check database credentials:
   ```bash
   kubectl get secret korenet-secrets -n korenet -o yaml
   ```

3. Test direct connection:
   ```bash
   kubectl exec -n korenet <postgresql-pod> -- psql -U korenet -d korenet_fabric -c '\l'
   ```

### Endpoints return 404

1. Check ingress configuration:
   ```bash
   kubectl get ingress -n korenet
   ```

2. Verify DNS resolution:
   ```bash
   nslookup api.korenet.cloud
   ```

3. Check service status:
   ```bash
   kubectl get svc -n korenet
   ```

### Parallel validation hangs

Reduce parallel workers:

```bash
export PARALLEL_WORKERS="5"
./Infrastructure/helm/fullfix.sh
```

## Performance Tuning

### For Large Deployments

Increase parallel workers for faster validation:

```bash
export PARALLEL_WORKERS="20"
export MAX_RETRIES="3"
export RETRY_INTERVAL="10"
```

### For Resource-Constrained Environments

Reduce resource usage:

```bash
export PARALLEL_WORKERS="3"
export MAX_RETRIES="2"
```

### For Critical Production

Increase reliability checks:

```bash
export MAX_RETRIES="10"
export RETRY_INTERVAL="30"
```

## Integration with CI/CD

### GitHub Actions

```yaml
name: KoreNet Health Check

on:
  schedule:
    - cron: '0 */6 * * *'
  workflow_dispatch:

jobs:
  health-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Azure Login
        uses: azure/login@v1
        with:
          creds: ${{ secrets.AZURE_CREDENTIALS }}
      
      - name: Run Full-Fix
        env:
          AZURE_CLIENT_ID: ${{ secrets.AZURE_CLIENT_ID }}
          AZURE_CLIENT_SECRET: ${{ secrets.AZURE_CLIENT_SECRET }}
          AZURE_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
          ALERT_WEBHOOK_URL: ${{ secrets.TEAMS_WEBHOOK }}
        run: |
          ./Infrastructure/helm/fullfix.sh
```

### Azure DevOps Pipeline

```yaml
trigger: none

schedules:
- cron: "0 */6 * * *"
  displayName: Health Check Schedule
  branches:
    include:
    - main

pool:
  vmImage: 'ubuntu-latest'

steps:
- task: AzureCLI@2
  inputs:
    azureSubscription: 'KoreNet Production'
    scriptType: 'bash'
    scriptLocation: 'scriptPath'
    scriptPath: './Infrastructure/helm/fullfix.sh'
  env:
    ALERT_WEBHOOK_URL: $(TEAMS_WEBHOOK_URL)
```

## Best Practices

1. **Run Regularly**: Schedule fullfix to run every 4-6 hours in production
2. **Monitor Logs**: Review log files regularly for patterns
3. **Configure Alerts**: Set up webhook alerts for immediate notification
4. **Test Changes**: Run fullfix after infrastructure changes
5. **Keep Updated**: Pull latest version before critical operations
6. **Use Service Principal**: Automate with service principal credentials
7. **Backup Secrets**: Ensure secrets are backed up before modifications
8. **Document Customizations**: Record any custom configuration in version control

## Related Scripts

- `korenet-autonomous-monitor.sh` - Continuous 24/7 monitoring with auto-deployment
- `deploy-umbrella.sh` - Full KoreNet deployment script
- `smoke-tests.sh` - Post-deployment validation tests
- `validate_tokens_and_health.py` - Python-based health validation

## Support

For issues or questions:

- Review logs in the specified LOG_FILE
- Check Kubernetes events: `kubectl get events -n korenet --sort-by='.lastTimestamp'`
- Verify Azure resources: `az resource list --resource-group korenetprod`
- Contact KoreNet operations team

## Version History

- **v77777.7.7** (2025-10-16): Initial production release
  - Comprehensive validation suite
  - Auto-fix capabilities
  - Parallel execution support
  - Azure Key Vault integration
  - Critical service monitoring

## License

Internal use only - Kore Collective Pty Ltd
