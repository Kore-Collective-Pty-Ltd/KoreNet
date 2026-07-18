# KoreNet Operations Deployment Guide

## Overview

This guide covers the deployment of the production-ready KoreNet operations infrastructure, including the `korectl` CLI tool and comprehensive deployment automation.

## Components

### 1. korectl.py - Production CLI Tool

A Python-based CLI tool providing programmatic access to KoreNet settlement operations with military-grade security.

**Features:**
- **Dual Authentication**: JWT Bearer tokens + LICK HMAC-SHA256 signatures
- **Settlement Operations**: Resubmit, reconcile, status queries
- **Vault Management**: Emergency vault locking
- **ULL Integration**: Universal Ledger Layer synchronization
- **Escrow Integration**: Smart contract release triggers
- **Idempotency**: Safe retry mechanisms with unique keys
- **Audit Trail**: Comprehensive logging and tracing

**Commands:**
```bash
# Resubmit settlement transactions
python3 korectl.py resubmit \
  --file settlement.json \
  --koreids KORE-TXN-001,KORE-TXN-002 \
  --mode prod-dryrun \
  --idempotency-key test-$(date +%s)

# Reconcile settlement with external ACKs
python3 korectl.py reconcile \
  --file settlement.json \
  --external-acks acks.json

# Emergency vault lock
python3 korectl.py vault lock \
  --vault-id KV-MASTER-EUR-500B \
  --reason "Emergency rollback" \
  --koreids KORE-TXN-001,KORE-TXN-002

# Get transaction status
python3 korectl.py status --koreid KORE-TXN-001

# Sync with Universal Ledger Layer
python3 korectl.py sync-ull --settlement-id SETTLE-001

# Trigger escrow release
python3 korectl.py escrow-release \
  --settlement-id SETTLE-001 \
  --koreids KORE-TXN-001,KORE-TXN-002
```

### 2. deploy_operations.sh - Deployment Automation

Comprehensive Kubernetes deployment script that sets up the entire operations infrastructure.

**Features:**
- Automated Kubernetes resource creation
- ServiceAccount and RBAC configuration
- Monitoring integration (Prometheus ServiceMonitor/PodMonitor)
- ULL integration with job templates
- Escrow webhook service deployment
- Validation tests and health checks
- Auto-generated documentation

**Usage:**
```bash
# Deploy to staging
./deploy_operations.sh staging

# Deploy to production
./deploy_operations.sh production
```

### 3. kore_push_all.sh - Multi-KoreID Settlement Orchestration

The original 400+ line bash script for orchestrating multi-phase settlement workflows.

**Workflow:**
1. **Dry-Run Phase**: Validate transformations and outbound messages
2. **Live Push Phase**: Execute production settlements with ACK collection
3. **Reconciliation Phase**: Comprehensive reconciliation with external ACKs

## Prerequisites

### Required Tools
- `kubectl` - Kubernetes CLI
- `helm` - Kubernetes package manager
- `python3` - Python 3.8+
- `jq` - JSON processor
- `az` - Azure CLI (for AKS access)

### Required Secrets

The deployment requires a Kubernetes secret named `korenet-secrets` in the `korenet` namespace with the following keys:

```bash
kubectl create secret generic korenet-secrets -n korenet \
  --from-literal=jwt-secret-key="<JWT_SECRET>" \
  --from-literal=lick-hmac-key="<LICK_HMAC_KEY>"
```

**Where to find these secrets:**
- **JWT Secret**: Azure Key Vault `koreconfigsa` → secret `JWT-API-KEY`
- **LICK HMAC Key**: Azure Key Vault `koreconfigsa` → secret `KORE-LICK-HMAC-KEY`

**Fetch from Azure Key Vault:**
```bash
# Login to Azure
az login --service-principal \
  -u <CLIENT_ID> \
  -p <CLIENT_SECRET> \
  --tenant <TENANT_ID>

# Get JWT secret
JWT_SECRET=$(az keyvault secret show \
  --vault-name koreconfigsa \
  --name JWT-API-KEY \
  --query value -o tsv)

# Get LICK HMAC key
LICK_KEY=$(az keyvault secret show \
  --vault-name koreconfigsa \
  --name KORE-LICK-HMAC-KEY \
  --query value -o tsv)

# Create Kubernetes secret
kubectl create secret generic korenet-secrets -n korenet \
  --from-literal=jwt-secret-key="$JWT_SECRET" \
  --from-literal=lick-hmac-key="$LICK_KEY"
```

### AKS Cluster Access

```bash
# Install kubelogin for Azure AD authentication
curl -LO https://github.com/Azure/kubelogin/releases/download/v0.0.32/kubelogin-linux-amd64.zip
unzip kubelogin-linux-amd64.zip
sudo mv bin/linux_amd64/kubelogin /usr/local/bin/

# Get AKS credentials
az aks get-credentials \
  --resource-group korenetprod \
  --name akskoreneet \
  --overwrite-existing

# Convert kubeconfig for service principal
export AAD_SERVICE_PRINCIPAL_CLIENT_ID="<CLIENT_ID>"
export AAD_SERVICE_PRINCIPAL_CLIENT_SECRET="<CLIENT_SECRET>"
kubelogin convert-kubeconfig -l spn

# Test access
kubectl get pods -n korenet
```

## Deployment Steps

### Step 1: Configure AKS Access

Follow the prerequisites section to configure kubectl access to the AKS cluster.

### Step 2: Create Kubernetes Secrets

```bash
# Create korenet-secrets with JWT and LICK keys
kubectl create secret generic korenet-secrets -n korenet \
  --from-literal=jwt-secret-key="$JWT_SECRET" \
  --from-literal=lick-hmac-key="$LICK_KEY"

# Verify secret creation
kubectl get secret korenet-secrets -n korenet
```

### Step 3: Deploy to Staging

```bash
cd /path/to/KoreNet/scripts/operations
./deploy_operations.sh staging
```

**What this does:**
1. Creates `korenet-operations-scripts` ConfigMap with all scripts
2. Creates `korenet-operations` ServiceAccount with RBAC
3. Deploys `korenet-operations-cli` pod with Python environment
4. Configures Prometheus monitoring (ServiceMonitor, PodMonitor)
5. Creates ULL sync job template
6. Deploys escrow webhook service
7. Runs validation tests
8. Generates deployment documentation

### Step 4: Verify Staging Deployment

```bash
# Check pod status
kubectl get pods -n korenet -l app=korenet-operations

# View pod logs
kubectl logs -n korenet korenet-operations-cli

# Access operations CLI
kubectl exec -it korenet-operations-cli -n korenet -- /bin/bash

# Inside the pod, test korectl
cd /opt/korenet/scripts
python3 korectl.py --help
```

### Step 5: Test in Staging

```bash
# Copy test settlement file to pod
kubectl cp example_settlement.json korenet/korenet-operations-cli:/workspace/

# Execute dry-run test
kubectl exec korenet-operations-cli -n korenet -- \
  python3 /opt/korenet/scripts/korectl.py resubmit \
  --file /workspace/example_settlement.json \
  --koreids KORE-TXN-001 \
  --mode prod-dryrun \
  --idempotency-key test-$(date +%s)

# Check status
kubectl exec korenet-operations-cli -n korenet -- \
  python3 /opt/korenet/scripts/korectl.py status \
  --koreid KORE-TXN-001
```

### Step 6: Deploy to Production

After successful staging validation:

```bash
cd /path/to/KoreNet/scripts/operations
./deploy_operations.sh production
```

### Step 7: Production Validation

```bash
# Verify all components are running
kubectl get all -n korenet -l app=korenet-operations

# Check monitoring integration
kubectl get servicemonitor -n korenet korenet-operations
kubectl get podmonitor -n korenet korenet-operations

# Test escrow webhook
kubectl get service -n korenet korenet-escrow-webhook
kubectl get deployment -n korenet korenet-escrow-webhook
```

## Using the Operations Infrastructure

### Accessing the Operations CLI

```bash
# Interactive shell
kubectl exec -it korenet-operations-cli -n korenet -- /bin/bash

# Run single command
kubectl exec korenet-operations-cli -n korenet -- \
  python3 /opt/korenet/scripts/korectl.py status --koreid KORE-TXN-001
```

### Running Settlement Operations

```bash
# 1. Copy settlement file to pod
kubectl cp /local/path/settlement.json korenet/korenet-operations-cli:/workspace/

# 2. Run dry-run validation
kubectl exec korenet-operations-cli -n korenet -- \
  /opt/korenet/scripts/kore_push_all.sh /workspace/settlement.json

# 3. Review dry-run results
kubectl exec korenet-operations-cli -n korenet -- \
  ls -la /workspace/kore_push_*/

# 4. Execute live push (if dry-run successful)
# The script automatically proceeds to live push after dry-run validation

# 5. Retrieve results
kubectl cp korenet/korenet-operations-cli:/workspace/kore_push_<timestamp>/ ./results/
```

### Monitoring Operations

```bash
# View real-time logs
kubectl logs -n korenet korenet-operations-cli -f

# Check Prometheus metrics (if Prometheus is deployed)
kubectl port-forward -n korenet pod/korenet-operations-cli 9090:9090
# Access http://localhost:9090/metrics

# View escrow webhook logs
kubectl logs -n korenet deployment/korenet-escrow-webhook -f
```

## Environment Variables

### korectl.py

- `KORENET_API_URL`: KoreNet API base URL (default: `https://api.korenet.cloud/api/v1`)
- `KORENET_PROD_TOKEN`: JWT authentication token (from Kubernetes secret)
- `KORE_LICK_HMAC_KEY`: LICK HMAC authentication key (from Kubernetes secret)
- `KUBE_NAMESPACE`: Kubernetes namespace (default: `korenet`)

### kore_push_all.sh

- `KORECTL_BIN`: Path to korectl binary (default: `korectl`)
- `KUBE_NAMESPACE`: Kubernetes namespace (default: `korenet`)
- `KOREROUTER_DEPLOY`: KoreRouter deployment name (default: `deployment/korerouter-prod`)
- `KORENET_API_DEPLOY`: KoreNet API deployment name (default: `deployment/korenet-api-prod`)
- `CONNECTOR_DEPLOYS`: Connector deployments (default: `deployment/korenet-connector-swift deployment/korenet-connector-rtgs`)
- `VAULT_ID`: Vault ID for emergency lock operations
- `VAULT_LOCK_CMD`: Vault lock command (default: `korectl vault lock`)

## API Endpoints

The korectl tool integrates with the following KoreNet API endpoints:

- `POST /settlement/resubmit` - Resubmit settlement transactions
- `POST /settlement/reconcile` - Reconcile settlement with external ACKs
- `POST /vault/emergency-lock` - Emergency vault lock
- `GET /transaction/status/{koreid}` - Get transaction status
- `POST /settlement/create` - Create new settlement transaction
- `GET /vault/{vault_id}/balance` - Get vault balance
- `POST /ull/sync` - Sync with Universal Ledger Layer
- `POST /escrow/trigger-release` - Trigger escrow smart contract release

**Note**: Some of these endpoints may need to be implemented in the KoreNet API if they don't already exist. Check `KoreNet.API/Controllers/` for existing endpoints.

## Troubleshooting

### Pod Not Starting

```bash
# Check pod status
kubectl describe pod korenet-operations-cli -n korenet

# Check events
kubectl get events -n korenet --sort-by='.lastTimestamp'

# Check if secrets exist
kubectl get secret korenet-secrets -n korenet
```

### Authentication Failures

```bash
# Verify JWT token
kubectl exec korenet-operations-cli -n korenet -- \
  env | grep KORENET_PROD_TOKEN

# Verify LICK key
kubectl exec korenet-operations-cli -n korenet -- \
  env | grep KORE_LICK_HMAC_KEY

# Test API connectivity
kubectl exec korenet-operations-cli -n korenet -- \
  curl -s https://api.korenet.cloud/health
```

### Script Not Found

```bash
# Check ConfigMap
kubectl get configmap korenet-operations-scripts -n korenet -o yaml

# Check volume mounts
kubectl describe pod korenet-operations-cli -n korenet | grep -A 10 Mounts

# List scripts in pod
kubectl exec korenet-operations-cli -n korenet -- \
  ls -la /opt/korenet/scripts/
```

### API Endpoint Not Found (404)

If korectl returns 404 errors, the API endpoints may not exist yet. Check the actual KoreNet API controllers:

```bash
# List existing controllers
ls -la KoreNet.API/Controllers/

# Check SettlementController endpoints
grep -n "HttpPost\|HttpGet" KoreNet.API/Controllers/SettlementController.cs
```

You may need to:
1. Implement missing API endpoints in KoreNet.API
2. Update korectl.py to use existing endpoint paths
3. Deploy updated KoreNet API to the cluster

## Security Considerations

### LICK Authentication

LICK (Liquidity Integration Control Key) authentication uses HMAC-SHA256 signatures:

1. **Timestamp**: Unix timestamp in `x-lick-ts` header
2. **Signature**: HMAC-SHA256 of `body + timestamp` in `x-lick-sig` header
3. **Tracing**: Unique trace ID in `x-sentinel-trace` header
4. **Routing**: Route hint in `x-krpt-route` header
5. **Idempotency**: Unique key in `idempotency_key` header
6. **Audit**: Tags in `audit_tags` header

### JWT Authentication

JWT tokens include:
- **Issuer**: `korenet.cloud`
- **Audience**: `api.korenet.cloud`
- **Claims**: Enhanced permissions for vault operations, transfers, blockchain access
- **Algorithm**: HMAC-SHA256

### Secrets Management

- All secrets stored in Kubernetes secrets
- Secrets sourced from Azure Key Vault
- No secrets in code or ConfigMaps
- Service principal authentication for Azure access

## Integration Points

### Universal Ledger Layer (ULL)

The korectl tool integrates with ULL for:
- Settlement synchronization
- Cross-module broadcasting
- Audit trail recording
- Compliance verification

**Sync targets:**
- KoreNetwork
- KorePulse
- KoreGuard
- KoreRouter
- KoreSettlement

### Escrow Smart Contracts

The escrow webhook service listens for blockchain events and triggers:
- Fund release operations
- Settlement completion
- Vault synchronization
- Compliance recording

### Monitoring Stack

Integration with Prometheus for:
- Settlement operation metrics
- API call success/failure rates
- LICK authentication metrics
- Vault operation tracking
- Reconciliation statistics

## Production Readiness Checklist

- [ ] AKS cluster access configured
- [ ] Kubernetes secrets created with production values
- [ ] Staging deployment successful
- [ ] Dry-run tests passing
- [ ] API endpoints verified and accessible
- [ ] Monitoring integration confirmed
- [ ] Escrow webhook service operational
- [ ] ULL sync tested
- [ ] Emergency vault lock tested
- [ ] Reconciliation workflow validated
- [ ] Documentation reviewed
- [ ] Production deployment approved
- [ ] Rollback plan documented

## Support

For issues or questions:
- **Logs**: `kubectl logs -n korenet korenet-operations-cli`
- **Documentation**: `/opt/korenet/scripts/README.md` (in pod)
- **PR**: https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/1034
- **Session**: https://app.devin.ai/sessions/de327c8a1a924b9bbfb724fec5afb635
- **Contact**: bryan@korechain.cloud (@Bryankore)

## Next Steps

1. **Implement Missing API Endpoints**: Review `korectl.py` and implement any missing endpoints in `KoreNet.API/Controllers/`
2. **Build Escrow Webhook Image**: Build and push `korenetsacr.azurecr.io/korenet/escrow-webhook:7.7.7`
3. **Configure Production Secrets**: Update `korenet-secrets` with production JWT and LICK keys
4. **Deploy to Staging**: Run `./deploy_operations.sh staging`
5. **Validate Staging**: Test all korectl commands in staging environment
6. **Deploy to Production**: Run `./deploy_operations.sh production` after staging validation
7. **Monitor Operations**: Set up Grafana dashboards for operations metrics
8. **Document Runbooks**: Create operational runbooks for common scenarios

## Version History

- **v7.7.7** (2025-10-21): Initial production-ready implementation
  - korectl.py with full API integration
  - deploy_operations.sh automation
  - Monitoring integration
  - ULL sync capabilities
  - Escrow webhook service
  - Comprehensive documentation
