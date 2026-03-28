# Sentinel Genesis Reconcile Trigger - Deployment Checklist

## Overview

This document provides the deployment checklist and instructions for the Sentinel Genesis Reconcile Trigger system. This system enables reconciliation of transactions across CoreLedger and KoreLedger with strict safety gates, audit trails, and multiple trigger entrypoints.

## Prerequisites

Before deploying, ensure the following prerequisites are met:

1. **Azure Resources**
   - Azure Service Bus namespace exists (korenet)
   - Azure Key Vault exists (koreconfigsa)
   - Azure Blob Storage account exists for audit trails
   - Azure Container Registry access (korenetsacr.azurecr.io)

2. **Kubernetes Cluster**
   - AKS cluster (akskoreneet) is accessible
   - kubectl configured with correct context
   - Helm 3.x installed
   - ingress-nginx controller deployed

3. **Secrets Configuration**
   - All required secrets are stored in Azure Key Vault

## Deployment Steps

### Step 1: Create Service Bus Topic and Subscription

```bash
az servicebus topic create \
  --resource-group korenetprod \
  --namespace-name korenet \
  --name korenet.genesis.reconcile

az servicebus subscription create \
  --resource-group korenetprod \
  --namespace-name korenet \
  --topic-name korenet.genesis.reconcile \
  --name sentinel.genesis.reconcile.worker
```

### Step 2: Create Storage Container for Audits

```bash
az storage container create \
  --account-name korenetstorage \
  --name gbcc-audit \
  --auth-mode login
```

### Step 3: Configure Key Vault Secrets

```bash
az keyvault secret set --vault-name koreconfigsa --name genesis-endpoint-url --value "<GENESIS_API_URL>"
az keyvault secret set --vault-name koreconfigsa --name genesis-auth-token --value "<GENESIS_AUTH_TOKEN>"
az keyvault secret set --vault-name koreconfigsa --name coreledger-endpoint --value "<CORELEDGER_API_URL>"
az keyvault secret set --vault-name koreconfigsa --name koreledger-endpoint --value "<KORELEDGER_API_URL>"
az keyvault secret set --vault-name koreconfigsa --name ops-webhook-url --value "<OPS_WEBHOOK_URL>"
az keyvault secret set --vault-name koreconfigsa --name genesis-kill-switch-key --value "<KILL_SWITCH_KEY>"
az keyvault secret set --vault-name koreconfigsa --name genesis-servicebus-connection --value "<SERVICEBUS_CONNECTION_STRING>"
az keyvault secret set --vault-name koreconfigsa --name genesis-storage-connection --value "<STORAGE_CONNECTION_STRING>"
```

### Step 4: Create Kubernetes Secrets

```bash
kubectl create secret generic genesis-reconcile-secrets \
  --namespace korenet \
  --from-literal=genesis-endpoint-url="$(az keyvault secret show --vault-name koreconfigsa --name genesis-endpoint-url --query value -o tsv)" \
  --from-literal=genesis-auth-token="$(az keyvault secret show --vault-name koreconfigsa --name genesis-auth-token --query value -o tsv)" \
  --from-literal=coreledger-endpoint="$(az keyvault secret show --vault-name koreconfigsa --name coreledger-endpoint --query value -o tsv)" \
  --from-literal=koreledger-endpoint="$(az keyvault secret show --vault-name koreconfigsa --name koreledger-endpoint --query value -o tsv)" \
  --from-literal=servicebus-connection="$(az keyvault secret show --vault-name koreconfigsa --name genesis-servicebus-connection --query value -o tsv)" \
  --from-literal=storage-connection="$(az keyvault secret show --vault-name koreconfigsa --name genesis-storage-connection --query value -o tsv)" \
  --from-literal=kill-switch-key="$(az keyvault secret show --vault-name koreconfigsa --name genesis-kill-switch-key --query value -o tsv)" \
  --from-literal=ops-webhook-url="$(az keyvault secret show --vault-name koreconfigsa --name ops-webhook-url --query value -o tsv)" \
  --from-literal=webhook-secret="$(openssl rand -hex 32)"
```

### Step 5: Build and Push Container Image

```bash
cd /home/ubuntu/repos/KoreNet
docker build -t korenetsacr.azurecr.io/genesis-reconcile:77777.7.7 -f Common.Fabric/Genesis/Reconcile/Dockerfile .
docker push korenetsacr.azurecr.io/genesis-reconcile:77777.7.7
```

### Step 6: Deploy Helm Chart

```bash
cd Infrastructure/helm/korenet-umbrella

helm upgrade --install genesis-reconcile charts/genesis-reconcile \
  --namespace korenet \
  --set image.tag=77777.7.7 \
  --set ingress.tls[0].secretName=korenetcloud \
  --atomic \
  --timeout 10m
```

### Step 7: Verify Deployment

```bash
kubectl get pods -n korenet -l app.kubernetes.io/name=genesis-reconcile
kubectl get svc -n korenet -l app.kubernetes.io/name=genesis-reconcile
kubectl get ingress -n korenet -l app.kubernetes.io/name=genesis-reconcile

curl -s https://genesis-reconcile.korenet.cloud/health | jq
```

## Configuration Reference

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| GENESIS_MODE | Operation mode | RECONCILE |
| RESEND_POLICY | Resend policy | INCOMPLETE_ONLY |
| NO_RECREDIT | Prevent new credits | true |
| PRESERVE_REFS | Preserve UETR/refs | true |
| OPS_NOTIFY | Enable ops notifications | true |
| IDEMPOTENCY_REQUIRED | Require idempotency keys | true |
| HUMAN_ACK_REQUIRED | Require human ACK for EXECUTE | true |
| MAX_BATCH_SIZE | Maximum batch size | 250 |
| MAX_RETRIES | Maximum retry attempts | 5 |
| SERVICE_BUS_TOPIC | Service Bus topic name | korenet.genesis.reconcile |
| SERVICE_BUS_SUBSCRIPTION | Service Bus subscription | sentinel.genesis.reconcile.worker |
| AUDIT_STORAGE_PATH | Audit storage path | gbcc_audit/genesis_runs |

### Safety Rules (Enforced in Code)

1. **NO_RECREDIT**: Never create new credits or re-post settled items
2. **INCOMPLETE_ONLY**: Only re-emit incomplete workflow steps
3. **PRESERVE_REFS**: Always preserve UETR, internal refs, and hashes
4. **IDEMPOTENCY**: Every action has a unique idempotency key
5. **KILL_SWITCH**: Checked before any execution step
6. **HUMAN_ACK**: Required for EXECUTE mode (not for DRY_RUN)

## Audit Trail

All audit artifacts are stored under:
```
gbcc_audit/genesis_runs/<run_id>/
├── run_header.json
├── reconcile_plan.json
├── dry_run_report.md
├── exceptions.csv
├── execution_results.jsonl
└── completion_certificate.json
```

## Troubleshooting

### Common Issues

1. **Kill Switch Enabled**
   - Check Key Vault secret `genesis-kill-switch-{environment}`
   - Disable by setting value to "false"

2. **Service Bus Connection Failed**
   - Verify connection string in Key Vault
   - Check Service Bus namespace firewall rules

3. **Human ACK Timeout**
   - ACK requests expire after 24 hours
   - Re-run the trigger to generate a new ACK request

4. **Job Dead-Lettered**
   - Check dead-letter queue for failed messages
   - Review execution_results.jsonl for error details

### Health Check Endpoints

- `/health` - Liveness probe
- `/health/ready` - Readiness probe
- `/api/genesis/reconcile/health` - Service health

## Support

For issues or questions, contact:
- Email: ops@korenet.cloud
- Teams: KoreNet Ops Channel
