# KoreNet Ledger Watcher - Deployment & Operations Guide

## Overview

The KoreNet Ledger Watcher is a production-ready Node.js service that automatically performs dual posting of finalized settlements to both customer-facing core banking balance (retail ledger) and General Ledger (GL) for accounting and compliance.

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Livinci API   │    │ KoreNet Ledger  │    │  KoreNet API    │
│   (Discovery)   │────│    Watcher      │────│ (GL Posting)    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                               │
                               ├── KoreVault Security API
                               ├── Azure Key Vault (Secrets)
                               ├── Prometheus (Metrics)
                               └── AlertManager (Alerts)
```

## Quick Start

### 1. Prerequisites

```bash
# Node.js 18+ and npm 8+
node --version  # Should be 18.0.0 or higher
npm --version   # Should be 8.0.0 or higher

# Azure CLI (for Key Vault access)
az --version

# kubectl (for Kubernetes deployment)
kubectl version
```

### 2. Local Development Setup

```bash
# Install dependencies
npm install

# Create environment file
cp .env.example .env.production

# Edit environment variables
nano .env.production
```

### 3. Environment Configuration

Create `.env.production` with the following:

```bash
# Service Configuration
NODE_ENV=production
POLL_INTERVAL_MS=30000
MAX_CONCURRENT=8
HIGH_VALUE_THRESHOLD_USD=10000
PORT=9100

# API Endpoints
KORENET_API_ENDPOINT=https://korenet.internal.api
LIVINCI_PENDING_URL=https://api.korenet.cloud/v1/settlement/pending_for_post
KOREVAULT_SECURITY_ENDPOINT=https://korevault.security.api

# Azure Key Vault
AZURE_KEY_VAULT_URI=https://koreconfigsa.vault.azure.net/

# API Authentication (from Azure Key Vault)
KORENET_API_KEY=${KORENET_API_KEY}
BRYAN_SIGNATURE_KEY=${BRYAN_SIGNATURE_KEY}
BENJII_SIGNATURE_KEY=${BENJII_SIGNATURE_KEY}

# Monitoring & Alerting
ALERT_WEBHOOK=https://alertmgr.internal/alerts
TEAMS_WEBHOOK=${TEAMS_WEBHOOK}

# Retry Configuration
RETRY_MAX=5
RETRY_INITIAL_MS=1000
RETRY_MAX_DELAY_MS=60000
```

### 4. Run Locally

```bash
# Development mode with auto-reload
npm run ledger-watcher:dev

# Production mode
npm run ledger-watcher:start

# View metrics
curl http://localhost:9100/metrics

# Health check
curl http://localhost:9100/health
```

## Kubernetes Production Deployment

### 1. Azure Resources Setup

```bash
# Create Azure Managed Identity for workload identity
az identity create \
  --name korenet-ledger-watcher-identity \
  --resource-group korenet-prod-rg \
  --location westus2

# Get the client ID for workload identity
IDENTITY_CLIENT_ID=$(az identity show \
  --name korenet-ledger-watcher-identity \
  --resource-group korenet-prod-rg \
  --query clientId -o tsv)

# Grant Key Vault access
az keyvault set-policy \
  --name koreconfigsa \
  --object-id $(az identity show --name korenet-ledger-watcher-identity --resource-group korenet-prod-rg --query principalId -o tsv) \
  --secret-permissions get list
```

### 2. Store Secrets in Azure Key Vault

```bash
# Store API keys and signatures in Key Vault
az keyvault secret set --vault-name koreconfigsa --name korenet-api-key --value "your-korenet-api-key"
az keyvault secret set --vault-name koreconfigsa --name bryan-signature-key --value "bryan-base64-signature-key"
az keyvault secret set --vault-name koreconfigsa --name benjii-signature-key --value "benjii-base64-signature-key"
az keyvault secret set --vault-name koreconfigsa --name teams-webhook-url --value "your-teams-webhook-url"
```

### 3. Update Kubernetes Deployment

Edit `k8s-ledger-watcher-complete.yaml` and update:

```yaml
# Update the Azure Workload Identity client ID
metadata:
  annotations:
    azure.workload.identity/client-id: "YOUR_IDENTITY_CLIENT_ID"
    azure.workload.identity/tenant-id: "YOUR_TENANT_ID"
```

### 4. Deploy to Kubernetes

```bash
# Deploy the complete stack
kubectl apply -f k8s-ledger-watcher-complete.yaml

# Deploy Prometheus alerts
kubectl apply -f prometheus-alerts-ledger-watcher.yaml

# Check pod status
kubectl get pods -n korenet-ledger-watcher

# View logs
kubectl logs -f deployment/korenet-ledger-watcher -n korenet-ledger-watcher

# Port forward for local testing
kubectl port-forward svc/korenet-ledger-watcher 9100:9100 -n korenet-ledger-watcher
```

### 5. Verify Deployment

```bash
# Check service status
kubectl get svc -n korenet-ledger-watcher

# Test health endpoint
curl http://localhost:9100/health

# Check metrics
curl http://localhost:9100/metrics | grep korenet_

# View configuration
curl http://localhost:9100/config
```

## Monitoring & Observability

### 1. Grafana Dashboard Setup

```bash
# Import the dashboard
curl -X POST \
  http://grafana.internal/api/dashboards/db \
  -H "Authorization: Bearer $GRAFANA_API_KEY" \
  -H "Content-Type: application/json" \
  -d @grafana-dashboard-ledger-watcher.json
```

### 2. Key Metrics to Monitor

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| `korenet_tx_discovered_total` | Transactions discovered | - |
| `korenet_tx_posted_total` | Successfully posted transactions | - |
| `korenet_tx_failed_total` | Failed transactions | > 10% failure rate |
| `korenet_pending_tx_count` | Pending transactions backlog | > 100 transactions |
| `korenet_tx_processing_duration_seconds` | Processing latency | 95th percentile > 60s |
| `korenet_api_response_time_seconds` | API response times | 95th percentile > 5s |
| `up{job="korenet-ledger-watcher"}` | Service availability | 0 (down) |

### 3. Alert Rules

The system includes comprehensive alerting:

- **Critical Alerts**: Service down, high failure rate, dual auth failures
- **Warning Alerts**: Processing delays, high retry rate, resource usage
- **Info Alerts**: High volume, service restarts, API slowness

## Operational Procedures

### 1. Dual Authorization Management

For transactions exceeding `HIGH_VALUE_THRESHOLD_USD` ($10,000 by default):

```bash
# Verify dual auth keys are present
kubectl exec -it deployment/korenet-ledger-watcher -n korenet-ledger-watcher -- \
  printenv | grep -E "(BRYAN|BENJII)_SIGNATURE_KEY"

# Rotate signature keys
az keyvault secret set --vault-name koreconfigsa --name bryan-signature-key --value "new-bryan-key"
az keyvault secret set --vault-name koreconfigsa --name benjii-signature-key --value "new-benjii-key"

# Restart service to pick up new keys
kubectl rollout restart deployment/korenet-ledger-watcher -n korenet-ledger-watcher
```

### 2. Scaling Operations

```bash
# Manual scaling
kubectl scale deployment korenet-ledger-watcher --replicas=4 -n korenet-ledger-watcher

# Check HPA status
kubectl get hpa -n korenet-ledger-watcher

# View scaling events
kubectl describe hpa korenet-ledger-watcher -n korenet-ledger-watcher
```

### 3. Configuration Updates

```bash
# Update configuration
kubectl edit configmap korenet-ledger-config -n korenet-ledger-watcher

# Apply configuration changes
kubectl rollout restart deployment/korenet-ledger-watcher -n korenet-ledger-watcher

# Verify new configuration
kubectl exec -it deployment/korenet-ledger-watcher -n korenet-ledger-watcher -- \
  curl localhost:9100/config
```

### 4. Log Analysis

```bash
# View recent logs
kubectl logs --tail=100 deployment/korenet-ledger-watcher -n korenet-ledger-watcher

# Follow logs in real-time
kubectl logs -f deployment/korenet-ledger-watcher -n korenet-ledger-watcher

# Search for specific transaction
kubectl logs deployment/korenet-ledger-watcher -n korenet-ledger-watcher | grep "TX_ID_HERE"

# Export audit logs
kubectl exec -it deployment/korenet-ledger-watcher -n korenet-ledger-watcher -- \
  cat /var/log/korenet/ledger-watcher-audit.log
```

## Troubleshooting

### 1. Common Issues

#### Service Won't Start
```bash
# Check pod events
kubectl describe pod -l app.kubernetes.io/name=korenet-ledger-watcher -n korenet-ledger-watcher

# Check secrets mounting
kubectl exec -it deployment/korenet-ledger-watcher -n korenet-ledger-watcher -- \
  ls -la /mnt/secrets-store/
```

#### High Failure Rate
```bash
# Check API connectivity
kubectl exec -it deployment/korenet-ledger-watcher -n korenet-ledger-watcher -- \
  curl -v https://korenet.internal.api/health

# Verify authentication
kubectl logs deployment/korenet-ledger-watcher -n korenet-ledger-watcher | grep -i auth
```

#### Processing Delays
```bash
# Check resource usage
kubectl top pods -n korenet-ledger-watcher

# Analyze processing metrics
curl http://localhost:9100/metrics | grep processing_duration
```

### 2. Emergency Procedures

#### Stop Processing (Emergency)
```bash
# Scale down to zero replicas
kubectl scale deployment korenet-ledger-watcher --replicas=0 -n korenet-ledger-watcher
```

#### Reset Service State
```bash
# Delete and recreate pods
kubectl delete pods -l app.kubernetes.io/name=korenet-ledger-watcher -n korenet-ledger-watcher

# Full service restart
kubectl rollout restart deployment/korenet-ledger-watcher -n korenet-ledger-watcher
```

#### Disaster Recovery
```bash
# Backup current configuration
kubectl get configmap korenet-ledger-config -n korenet-ledger-watcher -o yaml > backup-config.yaml

# Restore from backup
kubectl apply -f backup-config.yaml
```

## Security Considerations

### 1. Network Security
- Service runs in isolated namespace with NetworkPolicy
- Only allows egress to required endpoints (443, 80, 53)
- Ingress restricted to monitoring systems only

### 2. Container Security
- Runs as non-root user (UID 10001)
- Read-only root filesystem
- No privileged escalation
- Drops all capabilities

### 3. Secret Management
- All secrets stored in Azure Key Vault
- Secrets mounted via CSI driver (not environment variables)
- Automatic secret rotation supported

### 4. Audit Trail
- All transactions logged with cryptographic hash
- Dual authorization signatures verified and logged
- Audit logs preserved in persistent storage

## Performance Tuning

### 1. Throughput Optimization
```bash
# Increase concurrent processing
kubectl patch configmap korenet-ledger-config -n korenet-ledger-watcher \
  --patch '{"data":{"MAX_CONCURRENT":"16"}}'

# Reduce polling interval for high-volume
kubectl patch configmap korenet-ledger-config -n korenet-ledger-watcher \
  --patch '{"data":{"POLL_INTERVAL_MS":"15000"}}'
```

### 2. Resource Allocation
```yaml
# Update deployment resources
resources:
  requests:
    memory: "512Mi"
    cpu: "500m"
  limits:
    memory: "2Gi"
    cpu: "2000m"
```

### 3. Auto-scaling Configuration
```yaml
# Optimize HPA settings
spec:
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Pods
      pods:
        metric:
          name: korenet_pending_tx_count
        target:
          type: AverageValue
          averageValue: "25"  # More aggressive scaling
```

## Maintenance

### 1. Regular Tasks
- **Daily**: Check dashboard and alert status
- **Weekly**: Review error logs and performance metrics
- **Monthly**: Audit signature key rotation
- **Quarterly**: Performance review and capacity planning

### 2. Updates and Patches
```bash
# Update container image
kubectl set image deployment/korenet-ledger-watcher \
  ledger-watcher=korenet/ledger-watcher:v1.1.0 \
  -n korenet-ledger-watcher

# Rolling update with zero downtime
kubectl rollout status deployment/korenet-ledger-watcher -n korenet-ledger-watcher
```

### 3. Backup and Restore
```bash
# Backup all configurations
kubectl get namespace korenet-ledger-watcher -o yaml > backup-namespace.yaml
kubectl get all,configmap,secret,servicemonitor -n korenet-ledger-watcher -o yaml > backup-resources.yaml

# Restore from backup
kubectl apply -f backup-namespace.yaml
kubectl apply -f backup-resources.yaml
```

## Support and Contacts

- **Oncall Engineering**: sre-oncall@korenet.internal
- **Financial Operations**: finops@korenet.internal  
- **Security Team**: security@korenet.internal
- **Runbook**: https://runbooks.korenet.internal/ledger-watcher/
- **Dashboard**: https://grafana.korenet.internal/d/ledger-watcher
- **Alerts**: https://alertmanager.korenet.internal/#/alerts?filter={service="korenet-ledger-watcher"}