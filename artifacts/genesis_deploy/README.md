# Genesis Execute Deployment

**Run ID:** GENESIS-EXECUTE-20251229-001  
**Mode:** EXECUTE (dryRun: false, execute: true)  
**Approved By:** bryan@korenet.cloud  
**Approval Phrase:** GENESIS_EXECUTE_CONFIRMED_BRYAN  
**Generated:** 2025-12-29T16:02:00Z

## Overview

This deployment package contains the Kubernetes manifests and deployment script for executing the Genesis reconciliation, repair, and resend workflow. The human acknowledgment gate has been passed with Bryan's approval.

## Prerequisites

1. Azure CLI installed and configured
2. kubectl installed
3. Access to AKS cluster `akskoreneet` in resource group `korenetprod`
4. Access to Azure Key Vault `koreconfigsa` for secrets
5. Access to Azure Key Vault `korenet-kv` for TLS certificates

## Deployment

### Quick Deploy

```bash
cd artifacts/genesis_deploy
chmod +x deploy_genesis.sh
./deploy_genesis.sh
```

### Manual Deploy

```bash
# 1. Get AKS credentials
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing

# 2. Apply ConfigMaps
kubectl apply -f manifests/genesis-krpt-configmap.yaml
kubectl apply -f manifests/genesis-sentinel-configmap.yaml

# 3. Apply Deployments
kubectl apply -f manifests/genesis-reconcile-deployment.yaml
kubectl apply -f manifests/sentinel-krpt-api-deployment.yaml

# 4. Verify deployments
kubectl get pods -l component=genesis-execute
```

## Manifests

| File | Description |
|------|-------------|
| `genesis-krpt-configmap.yaml` | KRPT trigger definitions in EXECUTE mode |
| `genesis-sentinel-configmap.yaml` | Sentinel workflow configuration |
| `genesis-reconcile-deployment.yaml` | Genesis Reconcile service deployment |
| `sentinel-krpt-api-deployment.yaml` | Sentinel KRPT API deployment |
| `genesis-secrets.yaml` | Secret template (values from Key Vault) |

## Trigger Sequence

The Genesis execution follows this 5-trigger sequence:

1. **RECONCILE** (KRPT-GENESIS-RECONCILE-001)
   - Reconciles transactions between KoreLedger and CoreLedger
   - Identifies inconsistencies and classifies transactions

2. **REPAIR** (KRPT-GENESIS-REPAIR-001)
   - Executes repair actions for identified issues
   - Handles REPOST, RESEND, and OPS_CONFIRM actions

3. **RESEND** (KRPT-GENESIS-RESEND-001)
   - Resends transactions requiring re-submission
   - Uses idempotent replay payloads with preserved references

4. **REBROADCAST** (KRPT-GENESIS-REBROADCAST-001)
   - Rebroadcasts to ULL and downstream systems
   - Ensures all 10 ULL broadcast targets receive updates

5. **CONFIRM_ACKS** (KRPT-GENESIS-CONFIRM-001)
   - Confirms acknowledgments from banks and systems
   - Validates UETR alive status, Common Ledger Commit, Vault release

## Endpoints

| Service | URL |
|---------|-----|
| Genesis Reconcile | https://genesis-reconcile.korenet.cloud |
| Sentinel KRPT API | https://sentinel-krpt.korenet.cloud |

## Triggering Execution

After deployment, trigger the Genesis execution via the Sentinel KRPT API:

```bash
curl -X POST https://sentinel-krpt.korenet.cloud/api/genesis/execute \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <JWT_TOKEN>' \
  -H 'x-lick-sig: <LICK_SIGNATURE>' \
  -H 'x-lick-ts: <TIMESTAMP>' \
  -H 'x-lick-variant: LICK.V3' \
  -d '{
    "runId": "GENESIS-EXECUTE-20251229-001",
    "actor": "bryan@korenet.cloud",
    "phrase": "GENESIS_EXECUTE_CONFIRMED_BRYAN"
  }'
```

## Abort/Rollback

To abort the Genesis execution:

```bash
curl -X POST https://sentinel-krpt.korenet.cloud/api/genesis/abort \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <JWT_TOKEN>' \
  -d '{
    "runId": "GENESIS-EXECUTE-20251229-001",
    "phrase": "GENESIS_ABORT_CONFIRMED_BRYAN"
  }'
```

To rollback:

```bash
curl -X POST https://sentinel-krpt.korenet.cloud/api/genesis/rollback \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <JWT_TOKEN>' \
  -d '{
    "runId": "GENESIS-EXECUTE-20251229-001",
    "phrase": "GENESIS_ROLLBACK_CONFIRMED_BRYAN",
    "strategy": "ATOMIC_BATCH_ROLLBACK"
  }'
```

## Monitoring

Check deployment status:
```bash
kubectl get pods -l component=genesis-execute
kubectl logs -l app=genesis-reconcile -f
kubectl logs -l app=sentinel-krpt-api -f
```

Check trigger status via API:
```bash
curl https://sentinel-krpt.korenet.cloud/api/genesis/status/GENESIS-EXECUTE-20251229-001
```

## GFO Protocol

The Genesis execution follows the GFO (Global Forced Operation) protocol with 16 required operations:

- Operations 1-13: Standard reconciliation, repair, resend, rebroadcast, confirm
- Operation 14: FINAL_RECONCILE
- Operation 15: AUDIT_SEAL
- Operation 16: COMPLETION_CERTIFICATE (lock-in commit)

## Preserved Accounts

The following accounts are preserved and excluded from reconciliation:

- Vault_BOC_CBDC_Reserve (700M DCCNY capacity)
- Investec Nostro 50023258486 (IVESZAJJXXX) for ZAR operations
- BOC_VALE_LIQUIDITY_BRIDGE (per-currency preservation)
- Vault_BOC_Institutional (CNY >= 100B)

## Support

For issues or questions:
- Email: ops@korenet.cloud
- Teams: #korenet-ops
- Emergency: bryan@korenet.cloud
