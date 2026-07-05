# Nostro Clearance Fix - South Africa (ZA)

**Version:** 1.0.0  
**Patch ID:** nostro-clearance-fix-1.0.0-SA  
**Region:** ZA (South Africa)  
**Created By:** koreops  
**Date:** 2025-10-15

## Overview

Automated Nostro reconciliation, FX auto-release, retry and monitoring system for South Africa. This deployment package provides comprehensive nostro account clearance automation with:

- **Nostro Reconciliation**: Two-way reconciliation between mirror ledger and nostro ledger every 5 minutes
- **FX Auto-Release**: Automatic FX queue monitoring and release for ZAR/USD/EUR currencies every 2 minutes
- **Stuck Transaction Retry**: Automated retry mechanism for stuck transactions every 15 minutes
- **SWIFT Routing**: Multi-route SWIFT message routing with failover (Standard Bank → ABSA → Singapore)
- **Compliance Integration**: AML/compliance checks via Watchdog service
- **Observability**: Full metrics, tracing, and logging via ELK stack and Jaeger

## Architecture

### Components

1. **nostro-reconcile-za** (CronJob)
   - Schedule: Every 5 minutes (`*/5 * * * *`)
   - Function: Reconciles mirror ledger with nostro ledger
   - Resources: 200m-500m CPU, 256Mi-512Mi RAM

2. **fx-auto-release-za** (CronJob)
   - Schedule: Every 2 minutes (`*/2 * * * *`)
   - Function: Monitors FX queue and auto-releases qualifying transactions
   - Resources: 150m-300m CPU, 192Mi-384Mi RAM

3. **nostro-stuck-retry** (CronJob)
   - Schedule: Every 15 minutes (`*/15 * * * *`)
   - Function: Retries stuck transactions with exponential backoff
   - Resources: 200m-400m CPU, 256Mi-512Mi RAM
   - Parallelism: 3 concurrent jobs

### Data Flow

```
┌─────────────────┐         ┌──────────────────┐         ┌─────────────────┐
│  Mirror Ledger  │────────▶│  Reconciliation  │────────▶│  Nostro Ledger  │
│   (Postgres)    │         │    Service       │         │   (API)         │
└─────────────────┘         └──────────────────┘         └─────────────────┘
                                     │
                                     ▼
                            ┌─────────────────┐
                            │  Audit Logs     │
                            │  (Immutable)    │
                            └─────────────────┘

┌─────────────────┐         ┌──────────────────┐         ┌─────────────────┐
│   FX Queue      │────────▶│   FX Monitor     │────────▶│  Auto Release   │
│   (Kafka)       │         │                  │         │  to Settlement  │
└─────────────────┘         └──────────────────┘         └─────────────────┘

┌─────────────────┐         ┌──────────────────┐         ┌─────────────────┐
│ Stuck Txns      │────────▶│  Retry Engine    │────────▶│  SWIFT Router   │
│ (Age >= 120s)   │         │ (Exponential BO) │         │  (Multi-route)  │
└─────────────────┘         └──────────────────┘         └─────────────────┘
```

## Prerequisites

Before deploying, ensure you have:

### Software Requirements
- **kubectl**: Kubernetes CLI tool (v1.28+)
- **Azure CLI**: For Azure authentication and Key Vault access (v2.50+)
- **bash**: Shell for running deployment scripts

### Azure Access
- Azure service principal or user account with access to:
  - Resource Group: `korenetprod`
  - AKS Cluster: `akskoreneet`
  - Key Vault: `koreconfigsa`

### Kubernetes Access
- Cluster: `akskoreneet` in resource group `korenetprod`
- Namespace: `korenet` (created automatically if missing)
- Permissions: Create/update CronJobs, Secrets, and Jobs

### Azure Key Vault Secrets

The following secrets must exist in `koreconfigsa` Key Vault (created automatically with placeholders if missing):

#### Required Secrets
- `NOSTRO-API-TOKEN`: API token for nostro ledger access (fallback: SENTINEL-BEARER)
- `KORE-LICK-HMAC-KEY`: LICK signature validation key
- `NOSTRO-RECON-DB-URI`: PostgreSQL connection string for reconciliation database

#### Optional Secrets (created as placeholders)
- `KAFKA-BOOTSTRAP-SERVERS`: Kafka bootstrap servers (default: kafka.korenet.cloud:9092)
- `KAFKA-SASL-USERNAME`: Kafka SASL username (default: nostro-fx-monitor)
- `KAFKA-SASL-PASSWORD`: Kafka SASL password (auto-generated)

#### Additional Secrets for Full Functionality
- `SWIFT-STANDARD-BANK-API-KEY`: Standard Bank SWIFT API key
- `SWIFT-ABSA-API-KEY`: ABSA SWIFT API key
- `SWIFT-DBS-SINGAPORE-API-KEY`: DBS Singapore SWIFT API key
- `AML-COMPLIANCE-TOKEN`: Watchdog AML service token
- `PAGERDUTY-NOSTRO-KEY`: PagerDuty integration key
- `TEAMS-WEBHOOK-NOSTRO`: Teams webhook URL for alerts

### Container Registry
- Registry: `korenetsacr.azurecr.io`
- Required Images:
  - `kore-ops/nostro-reconcile:1.0.0`
  - `kore-ops/fx-monitor:1.0.0`
  - `kore-ops/stuck-retry:1.0.0`
- Secret: `acr-credentials` (must exist in cluster)

## Deployment

### Quick Start

1. **Clone or extract the deployment package:**
   ```bash
   cd nostro-clearance-sa-deployment
   ```

2. **Authenticate with Azure:**
   ```bash
   az login
   ```

3. **Run the deployment script:**
   ```bash
   chmod +x deploy.sh
   ./deploy.sh
   ```

The script will:
- ✓ Check all prerequisites
- ✓ Configure AKS access
- ✓ Create namespace `korenet`
- ✓ Create Kubernetes secrets from Azure Key Vault
- ✓ Deploy all CronJobs
- ✓ Verify deployment

### Manual Deployment

If you prefer manual deployment:

1. **Configure AKS access:**
   ```bash
   az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
   ```

2. **Create namespace:**
   ```bash
   kubectl create namespace korenet --dry-run=client -o yaml | kubectl apply -f -
   ```

3. **Create secrets:**
   ```bash
   # Fetch secrets from Key Vault
   NOSTRO_API_TOKEN=$(az keyvault secret show --vault-name koreconfigsa --name NOSTRO-API-TOKEN --query value -o tsv)
   LICK_HMAC_KEY=$(az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query value -o tsv)
   RECON_DB_URI=$(az keyvault secret show --vault-name koreconfigsa --name NOSTRO-RECON-DB-URI --query value -o tsv)
   
   # Create nostro-secrets
   kubectl create secret generic nostro-secrets -n korenet \
     --from-literal=recon-db-uri="$RECON_DB_URI" \
     --from-literal=nostro-api-token="$NOSTRO_API_TOKEN" \
     --from-literal=lick-hmac-key="$LICK_HMAC_KEY" \
     --dry-run=client -o yaml | kubectl apply -f -
   
   # Create kafka-secrets
   KAFKA_BOOTSTRAP=$(az keyvault secret show --vault-name koreconfigsa --name KAFKA-BOOTSTRAP-SERVERS --query value -o tsv)
   KAFKA_USERNAME=$(az keyvault secret show --vault-name koreconfigsa --name KAFKA-SASL-USERNAME --query value -o tsv)
   KAFKA_PASSWORD=$(az keyvault secret show --vault-name koreconfigsa --name KAFKA-SASL-PASSWORD --query value -o tsv)
   
   kubectl create secret generic kafka-secrets -n korenet \
     --from-literal=bootstrap-servers="$KAFKA_BOOTSTRAP" \
     --from-literal=sasl-username="$KAFKA_USERNAME" \
     --from-literal=sasl-password="$KAFKA_PASSWORD" \
     --dry-run=client -o yaml | kubectl apply -f -
   ```

4. **Deploy CronJobs:**
   ```bash
   kubectl apply -f k8s/nostro-reconcile-cronjob.yaml
   kubectl apply -f k8s/fx-auto-release-cronjob.yaml
   kubectl apply -f k8s/stuck-retry-job.yaml
   ```

## Verification

### Check Deployment Status

```bash
# List all CronJobs
kubectl get cronjobs -n korenet -l app=nostro-clearance

# Check secrets
kubectl get secrets -n korenet | grep -E "nostro-secrets|kafka-secrets"

# View all nostro clearance resources
kubectl get all -n korenet -l app=nostro-clearance
```

### Monitor Logs

```bash
# Reconciliation logs
kubectl logs -f -n korenet -l component=reconciliation

# FX monitor logs
kubectl logs -f -n korenet -l component=fx-monitor

# Stuck retry logs
kubectl logs -f -n korenet -l component=stuck-retry
```

### Manual Job Triggers

```bash
# Trigger manual reconciliation
kubectl create job -n korenet --from=cronjob/nostro-reconcile-za manual-recon-$(date +%s)

# Trigger manual FX monitor
kubectl create job -n korenet --from=cronjob/fx-auto-release-za manual-fx-$(date +%s)

# Trigger manual stuck retry
kubectl create job -n korenet --from=cronjob/nostro-stuck-retry manual-retry-$(date +%s)
```

## Configuration

### Environment Variables

All configuration is managed through environment variables set in the CronJob manifests:

#### Reconciliation Service
- `RECON_DB_URI`: PostgreSQL connection string
- `NOSTRO_API_TOKEN`: API authentication token
- `LICK_HMAC_KEY`: LICK signature key
- `LOG_LEVEL`: Logging level (default: info)
- `REGION`: Region code (ZA)
- `FREQUENCY_SECONDS`: Sync frequency (300)
- `TOLERANCE_AMOUNT`: Reconciliation tolerance (0.01)
- `RECONCILE_MODE`: Reconciliation mode (two_way)

#### FX Monitor Service
- `KAFKA_BOOTSTRAP`: Kafka bootstrap servers
- `KAFKA_SASL_USERNAME`: Kafka username
- `KAFKA_SASL_PASSWORD`: Kafka password
- `KAFKA_TOPIC`: Kafka topic (fx.queue.za)
- `AUTO_RELEASE_THRESHOLD`: Release threshold (0.01)
- `MAX_AUTO_RELEASE_PER_RUN`: Max releases per run (200)
- `PRE_FUNDED_MINIMUM_ZAR`: Minimum ZAR balance (500000)

#### Stuck Retry Service
- `API_GATEWAY`: API gateway URL
- `API_TOKEN`: API authentication token
- `MAX_RETRIES`: Maximum retry attempts (5)
- `BATCH_SIZE`: Batch size (100)
- `CONCURRENCY`: Concurrent workers (5)
- `LOCATION`: Transaction location (SA_NOSTRO)
- `STATUS_FILTER`: Status filter (stuck,pending_confirm,awaiting_mirror)
- `AGE_SECONDS_GTE`: Minimum age for retry (120)
- `BACKOFF_SECONDS`: Backoff schedule (30,60,120,300,600)

## Observability

### Metrics

The system exposes the following Prometheus metrics:

- `nostro.settled_count`: Counter of settled transactions
- `nostro.stuck_count`: Gauge of stuck transactions
- `nostro.reconcile_latency_seconds`: Histogram of reconciliation latency
- `fx.auto_releases`: Counter of auto-released FX transactions
- `swift.message_sent`: Counter of SWIFT messages sent
- `compliance.holds`: Counter of compliance holds

### Tracing

Distributed tracing via Jaeger:
- Endpoint: `http://jaeger.korenet.cloud:14268/api/traces`
- Service Name: `nostro-clearance-za`
- Sampler: Probabilistic (10%)

### Logging

Centralized logging via ELK stack:
- Index Prefix: `kore-nostro-za`
- Elasticsearch: `https://elk.korenet.cloud:9200`
- Log Level: INFO (configurable)

### Alerts

Alert channels:
- **Teams**: `#ops-nostro-za`, `#compliance`, `#korenet-alerts`
- **PagerDuty**: Critical alerts (recon_failed, swift_route_failed)
- **Email**: bryan@korechain.cloud

Escalation policy:
1. 5 minutes: ops_on_call
2. 30 minutes: ops_lead_and_compliance_head
3. 60 minutes: executive_team

## Troubleshooting

### Common Issues

#### 1. ImagePullBackOff

**Symptom:** Pods stuck in `ImagePullBackOff` status

**Solution:**
```bash
# Check if acr-credentials exists
kubectl get secret acr-credentials -n korenet

# If missing, copy from default namespace
kubectl get secret acr-credentials -n default -o yaml | \
  sed 's/namespace: default/namespace: korenet/' | \
  kubectl apply -f -
```

#### 2. CrashLoopBackOff

**Symptom:** Pods continuously crashing

**Solution:**
```bash
# Check pod logs
kubectl logs -n korenet <pod-name>

# Common causes:
# - Missing database connection (check RECON_DB_URI)
# - Invalid API token (check NOSTRO-API-TOKEN)
# - Kafka connection issues (check KAFKA_BOOTSTRAP)
```

#### 3. Reconciliation Mismatches

**Symptom:** High number of reconciliation mismatches

**Solution:**
```bash
# Check audit logs
kubectl exec -it -n korenet <pod-name> -- psql $RECON_DB_URI \
  -c "SELECT * FROM nostro_audit_logs ORDER BY created_at DESC LIMIT 10;"

# Verify tolerance settings
# Increase TOLERANCE_AMOUNT if needed (default: 0.01)
```

#### 4. FX Queue Not Processing

**Symptom:** FX transactions not auto-releasing

**Solution:**
```bash
# Check Kafka connectivity
kubectl logs -n korenet -l component=fx-monitor | grep -i kafka

# Verify Kafka topic exists
# Topic: fx.queue.za

# Check pre-funded balance
# Minimum: ZAR 500,000
```

### Health Checks

```bash
# Check CronJob schedules
kubectl get cronjobs -n korenet -l app=nostro-clearance

# Check recent jobs
kubectl get jobs -n korenet -l app=nostro-clearance --sort-by=.metadata.creationTimestamp

# Check pod status
kubectl get pods -n korenet -l app=nostro-clearance

# View events
kubectl get events -n korenet --sort-by=.lastTimestamp | grep nostro
```

## Rollback

### Feature Flag Rollback

The system supports blue-green deployment with feature flags:

1. **Disable the feature:**
   ```bash
   curl -X POST https://config.korenet.cloud/v1/features/nostro_clearance_sa \
     -H "Authorization: Bearer $NOSTRO_API_TOKEN" \
     -d '{"enabled": false}'
   ```

2. **Scale down new CronJobs:**
   ```bash
   kubectl patch cronjob nostro-reconcile-za -n korenet -p '{"spec":{"suspend":true}}'
   kubectl patch cronjob fx-auto-release-za -n korenet -p '{"spec":{"suspend":true}}'
   kubectl patch cronjob nostro-stuck-retry -n korenet -p '{"spec":{"suspend":true}}'
   ```

3. **Verify no unauthorized settlements:**
   ```bash
   kubectl exec -it -n korenet <pod-name> -- psql $RECON_DB_URI \
     -c "SELECT count(*) FROM nostro_audit_logs WHERE created_at >= '<PATCH_START>';"
   ```

### Manual Rollback Script

A manual rollback script is available for emergency situations:

```bash
# Located in deployment package
./rollback.sh <snapshot_id>
```

The script will:
- Restore database from snapshot
- Restart reconciliation services
- Validate data integrity

## Security

### Secrets Management
- All secrets stored in Azure Key Vault (`koreconfigsa`)
- Kubernetes secrets created dynamically from Key Vault
- No plaintext credentials in repository or manifests

### Access Control
- RBAC enabled for namespace `korenet`
- MFA required for ops team access
- Service principal authentication for automated tasks

### Audit Trail
- Immutable audit table: `nostro_audit_logs`
- Retention: 10 years (3650 days)
- Blockchain anchoring for critical transactions

### Encryption
- At rest: AES-256
- In transit: TLS 1.3
- LICK validation for all critical operations

### Compliance
- PCI-DSS 4.0
- GDPR
- Basel-IV+
- POPIA (South Africa)

## Support

### Contacts
- **All Operations, Alerts, Compliance, and Executive**: bryan@korechain.cloud

### Teams Channels
- `#ops-nostro-za`: Operational updates
- `#compliance`: Compliance issues
- `#korenet-alerts`: All alerts

### On-Call Escalation
1. **Tier 1 (5 min)**: ops_on_call
2. **Tier 2 (30 min)**: ops_lead + compliance_head
3. **Tier 3 (60 min)**: executive_team

## Additional Resources

### Files in This Package
- `nostro-clearance-fix-sa-injected.json`: Full configuration with secret references
- `k8s/nostro-reconcile-cronjob.yaml`: Reconciliation CronJob manifest
- `k8s/fx-auto-release-cronjob.yaml`: FX monitor CronJob manifest
- `k8s/stuck-retry-job.yaml`: Stuck retry Job manifest
- `deploy.sh`: Automated deployment script
- `README.md`: This file

### Related Documentation
- KoreNet API Documentation: https://api.korenet.cloud/docs
- Sentinel Documentation: https://sentinelapi.korenet.cloud/docs
- Azure Key Vault Guide: https://docs.microsoft.com/azure/key-vault/

---

**Last Updated:** 2025-10-16  
**Version:** 1.0.0  
**Maintainer:** KoreOps Team
