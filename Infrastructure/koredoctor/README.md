# KoreDoctor - Automated Kubernetes Cluster Healer

## Overview

KoreDoctor is an automated cluster healing system that detects and remediates common Kubernetes infrastructure issues:

- **Missing/Malformed Secrets**: Detects and creates/patches secrets with stored values or Key Vault integration
- **PVC Multi-Attach Issues**: Detects FailedAttachVolume events and recommends/applies fixes
- **Probe Failures**: Detects gRPC vs HTTP probe mismatches and fixes by upgrading probes or deploying HTTP adapter sidecars
- **vCPU Quota Exhaustion**: Detects pending pods due to resource constraints and can create nodepools automatically
- **Compliance Logging**: All actions logged to JSONL format for audit trails

## Architecture

- **koredoctor.py**: Main orchestrator script that performs detection and remediation
- **health_adapter.py**: HTTP health adapter sidecar for gRPC services without HTTP endpoints
- **CronJob**: Runs every 15 minutes to continuously monitor and heal the cluster
- **RBAC**: ServiceAccount with ClusterRole for required permissions

## Safety Model

- Default behavior is non-destructive
- PVC storage class conversion disabled by default (requires `KOREDOCTOR_AUTO_CONVERT_PVC_TO_RWX=true`)
- All actions logged to `/var/log/koredoctor/remediation_log.jsonl`
- Human approval prompts available for sensitive operations

## Deployment

### Prerequisites

1. AKS cluster access (`akskoreneet` in `korenetprod` resource group)
2. Azure Container Registry access (`korenetsacr.azurecr.io`)
3. kubectl configured with cluster context

### Quick Deploy

```bash
# Build and push images
cd Infrastructure/koredoctor/docker
docker build -t korenetsacr.azurecr.io/korenet/koredoctor:77777.7.7 -f Dockerfile.koredoctor .
docker build -t korenetsacr.azurecr.io/korenet/kore-health-adapter:77777.7.7 -f Dockerfile.adapter .
docker push korenetsacr.azurecr.io/korenet/koredoctor:77777.7.7
docker push korenetsacr.azurecr.io/korenet/kore-health-adapter:77777.7.7

# Deploy manifests
kubectl apply -f manifests/rbac.yaml
kubectl apply -f manifests/configmap.yaml
kubectl apply -f manifests/cronjob.yaml
```

### Configuration

Edit `manifests/configmap.yaml` to configure:
- Target namespaces
- Secret definitions and values
- RWX storage class for PVC conversions

Environment variables in `manifests/cronjob.yaml`:
- `KOREDOCTOR_AUTO_CONVERT_PVC_TO_RWX`: Enable automatic PVC conversion (default: false)
- `KOREDOCTOR_CLOUD`: Cloud provider (azure/gcp/aws/none)
- `AKS_RESOURCE_GROUP`: Azure resource group for nodepool operations
- `AKS_CLUSTER_NAME`: AKS cluster name
- `KOREDOCTOR_NODE_VM_SIZE`: VM size for auto-created nodepools
- `KOREDOCTOR_NODEPOOL_COUNT`: Number of nodes in auto-created nodepools

## Monitoring

View logs from CronJob executions:

```bash
# Get recent jobs
kubectl get jobs -n default -l app=koredoctor

# View logs from latest job
kubectl logs -n default -l app=koredoctor --tail=100

# Check remediation log from running job
kubectl exec -n default <koredoctor-pod> -- cat /var/log/koredoctor/remediation_log.jsonl
```

## Manual Execution

Run KoreDoctor manually for immediate healing:

```bash
# Create a one-shot Job
kubectl create job --from=cronjob/koredoctor koredoctor-manual-$(date +%s) -n default

# Watch the job
kubectl get jobs -n default -w
```

## Approval Workflows

For production environments, integrate approval gates for sensitive operations:

### A. PVC RWX Conversion Approval

```
KoreDoctor detected PVC multi-attach in namespace: default
PVC: <pvc-name>
Action: Convert storageClass to azurefile for RWX support
Risk: Underlying PV may require recreation. Backup recommended.
Approve? (YES/NO)
```

### B. Nodepool Creation Approval

```
KoreDoctor detected vCPU pressure in namespace: default
Action: Create AKS nodepool 'kore-relief' (2 nodes, Standard_D4s_v3)
Approve? (YES/NO)
```

### C. Health Adapter Sidecar Injection

```
KoreDoctor detected failing probes for deployments: [list]
Action: Inject kore-health-adapter sidecar for HTTP health endpoints
Approve? (YES/NO)
```

## Integration with Benjii Command Center

KoreDoctor logs are compatible with BPU (Blockchain Processing Unit) format and can be ingested by Benjii Command Center for:
- Real-time monitoring dashboards
- Alert notifications to Teams
- Approval workflow management
- Audit trail compliance reporting

## Security

- Uses Kubernetes ServiceAccount for in-cluster authentication
- Secrets stored in ConfigMap (for development) or Azure Key Vault (for production)
- All operations logged with timestamps for audit compliance
- Non-destructive defaults prevent accidental data loss

## Troubleshooting

### CronJob not running

```bash
kubectl describe cronjob koredoctor -n default
kubectl get events -n default | grep koredoctor
```

### Permission errors

Verify RBAC configuration:

```bash
kubectl auth can-i --list --as=system:serviceaccount:default:koredoctor
```

### Image pull errors

Ensure ACR access:

```bash
az acr login --name korenetsacr
kubectl create secret docker-registry acr-secret \
  --docker-server=korenetsacr.azurecr.io \
  --docker-username=<username> \
  --docker-password=<password> \
  -n default
```

Then add to CronJob spec:

```yaml
imagePullSecrets:
- name: acr-secret
```

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
