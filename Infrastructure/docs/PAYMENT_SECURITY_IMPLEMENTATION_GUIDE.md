# KoreNet Payment Security Implementation Guide

## Overview

This guide documents the implementation of Layer 7 Security Locks from the KORENET-PAYMENT-ENDPOINT-FULLFIX-V3 patch, adapted for containerized KoreNet deployment on Azure Kubernetes Service (AKS).

## Components Implemented

### 1. Container Image Signing with Cosign

**Purpose**: Ensure container image integrity and authenticity

**Tool**: Cosign v3.0.2

**Installation**:
```bash
curl -Lo /tmp/cosign https://github.com/sigstore/cosign/releases/latest/download/cosign-linux-amd64
chmod +x /tmp/cosign
sudo mv /tmp/cosign /usr/local/bin/cosign
```

**Key Generation**:
```bash
# Generate key pair (password-less for automation)
mkdir -p ~/.cosign
COSIGN_PASSWORD="" cosign generate-key-pair --output-key-prefix ~/.cosign/cosign
```

**Signing Images**:
```bash
# Login to ACR
az acr login --name korenetsacr

# Sign KoreNet API image
COSIGN_PASSWORD="" cosign sign --key ~/.cosign/cosign.key \
  korenetsacr.azurecr.io/api:4.5.2 --yes

# Sign other images
for image in fabric-data stripe-webhook koredoctor korepulse koreid; do
  COSIGN_PASSWORD="" cosign sign --key ~/.cosign/cosign.key \
    korenetsacr.azurecr.io/$image:4.5.2 --yes
done
```

**Verifying Signatures**:
```bash
# Verify single image
cosign verify --key ~/.cosign/cosign.pub \
  korenetsacr.azurecr.io/api:4.5.2

# Verify all KoreNet images
for image in api fabric-data stripe-webhook koredoctor korepulse koreid; do
  echo "Verifying: $image"
  cosign verify --key ~/.cosign/cosign.pub \
    korenetsacr.azurecr.io/$image:4.5.2 || echo "FAILED: $image"
done
```

**Key Distribution**:
- **Private Key** (`~/.cosign/cosign.key`): Store in Azure Key Vault `koreconfigsa` as secret `COSIGN_PRIVATE_KEY`
- **Public Key** (`~/.cosign/cosign.pub`): Distribute to deployment pipelines for verification

---

### 2. Kubernetes Audit Policies

**Purpose**: Monitor and log all payment-related operations at the Kubernetes API level

**File**: `Infrastructure/kubernetes/payment-audit-policy.yaml`

**Key Features**:
- **RequestResponse Level Logging**: Full audit trail for ConfigMaps, Secrets, Deployments
- **Metadata Logging**: Service and endpoint changes
- **Request Logging**: Pod exec/attach operations
- **Namespace Scope**: Focuses on `korenet` and `default` namespaces

**Implementation Requirements**:

This requires cluster administrator access to configure the Kubernetes API server.

**For Managed AKS**:
```bash
# Enable Azure Policy for AKS
az aks enable-addons --resource-group korenetprod \
  --name akskoreneet --addons azure-policy

# Configure diagnostic settings to capture audit logs
az monitor diagnostic-settings create \
  --name korenet-audit-logs \
  --resource /subscriptions/<SUB_ID>/resourceGroups/korenetprod/providers/Microsoft.ContainerService/managedClusters/akskoreneet \
  --logs '[{"category":"kube-audit","enabled":true}]' \
  --workspace <LOG_ANALYTICS_WORKSPACE_ID>
```

**For Self-Managed Kubernetes**:
1. Copy `payment-audit-policy.yaml` to control plane: `/etc/kubernetes/audit-policy.yaml`
2. Update `/etc/kubernetes/manifests/kube-apiserver.yaml`:
   ```yaml
   spec:
     containers:
     - command:
       - kube-apiserver
       - --audit-policy-file=/etc/kubernetes/audit-policy.yaml
       - --audit-log-path=/var/log/kubernetes/audit.log
       - --audit-log-maxage=30
       - --audit-log-maxbackup=10
       - --audit-log-maxsize=100
   ```
3. Restart API server (automatic with static pod manifest changes)

**Query Audit Logs**:
```bash
# For AKS with Log Analytics
az monitor log-analytics query \
  --workspace <WORKSPACE_ID> \
  --analytics-query "AzureDiagnostics | where Category == 'kube-audit' | where ObjectRef contains 'payment'"

# For self-managed
grep payment /var/log/kubernetes/audit.log | jq
```

---

### 3. Payment Integrity Monitoring

**Purpose**: Continuous validation of payment endpoint availability and health

**File**: `Infrastructure/kubernetes/payment-integrity-cronjob.yaml`

**Components**:
- **ConfigMap**: `payment-integrity-script` - Bash script for endpoint checking
- **CronJob**: `payment-integrity-monitor` - Runs every 10 minutes
- **RBAC**: ServiceAccount, Role, RoleBinding for cluster access

**Monitored Endpoints**:
- `/api/v1/payment/execute`
- `/api/v1/payment/refund`
- `/api/v1/payment/status`
- `/api/v1/payment/settlement`
- `/api/v1/payment/reconciliation`

**Deployment**:
```bash
kubectl apply -f Infrastructure/kubernetes/payment-integrity-cronjob.yaml
```

**Monitoring**:
```bash
# Check CronJob status
kubectl get cronjob -n korenet payment-integrity-monitor

# View recent job runs
kubectl get jobs -n korenet -l app=payment-integrity

# Check logs from latest run
kubectl logs -n korenet -l app=payment-integrity --tail=50

# Force immediate execution (for testing)
kubectl create job --from=cronjob/payment-integrity-monitor \
  manual-test-$(date +%s) -n korenet
```

**Expected Output**:
```
[2025-10-16 12:00:00] INFO: Payment Integrity Check started
[2025-10-16 12:00:01] INFO: ✓ All payment endpoints healthy (5/5)
[2025-10-16 12:00:01] INFO: ✓ Payment Execution Service health check passed
[2025-10-16 12:00:01] INFO: Payment integrity check completed successfully
```

**Failure Alerts**:
The CronJob will fail if any endpoint is unavailable. Configure alerting:

```bash
# Add Prometheus ServiceMonitor for job failures
kubectl apply -f - <<EOF
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: payment-integrity-monitor
  namespace: korenet
spec:
  selector:
    matchLabels:
      app: payment-integrity
  endpoints:
  - port: metrics
EOF
```

---

### 4. Security Lock Job

**Purpose**: Apply security hardening to payment service configurations

**File**: `Infrastructure/kubernetes/payment-security-lock-job.yaml`

**Components**:
- **ConfigMap**: `security-lock-script` - Bash script for security enforcement
- **Job**: `payment-security-lock-init` - One-time initialization
- **RBAC**: ServiceAccount with cluster-wide read access for security validation

**Security Measures Applied**:
1. **ConfigMap Labeling**: Marks all payment-related ConfigMaps with `security-locked=true`
2. **RBAC Verification**: Validates payment service authorization policies
3. **NetworkPolicy Check**: Ensures network isolation policies exist
4. **Configuration Checksums**: Generates SHA256 checksums stored as namespace annotations

**Deployment**:
```bash
kubectl apply -f Infrastructure/kubernetes/payment-security-lock-job.yaml

# Monitor job completion
kubectl wait --for=condition=Complete --timeout=120s \
  -n korenet job/payment-security-lock-init

# View job logs
kubectl logs -n korenet job/payment-security-lock-init
```

**Verification**:
```bash
# Check security labels
kubectl get configmap -n korenet -l security-locked=true

# Check configuration checksum
kubectl get namespace korenet -o jsonpath='{.metadata.annotations.payment-config-checksum}'
```

---

## Automated Deployment

**Master Script**: `Infrastructure/scripts/deploy-payment-security.sh`

**Usage**:
```bash
cd /home/ubuntu/repos/KoreNet
./Infrastructure/scripts/deploy-payment-security.sh
```

**What It Does**:
1. Verifies prerequisites (kubectl, cosign, cluster access)
2. Creates/validates `korenet` namespace
3. Deploys audit policy configuration
4. Deploys payment integrity CronJob
5. Deploys security lock job
6. Signs container images with cosign (if Azure credentials available)
7. Runs verification checks
8. Prints deployment summary

**Environment Variables**:
- `KORENET_NAMESPACE`: Target namespace (default: `korenet`)
- `ACR_NAME`: Azure Container Registry name (default: `korenetsacr`)
- `AZURE_CLIENT_ID`: Service principal client ID (for ACR authentication)
- `AZURE_CLIENT_SECRET`: Service principal client secret
- `KORENET_VERSION`: Image version tag (default: `4.5.2`)

**Example with Authentication**:
```bash
export AZURE_CLIENT_ID="<service-principal-id>"
export AZURE_CLIENT_SECRET="<service-principal-secret>"
export KORENET_VERSION="4.5.2"

./Infrastructure/scripts/deploy-payment-security.sh
```

---

## Integration with CI/CD

### GitHub Actions Workflow

Add to `.github/workflows/security-signing.yml`:

```yaml
name: Sign and Verify Container Images

on:
  workflow_run:
    workflows: ["Build and Push"]
    types: [completed]

jobs:
  sign-images:
    runs-on: ubuntu-latest
    if: ${{ github.event.workflow_run.conclusion == 'success' }}
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      
      - name: Install Cosign
        uses: sigstore/cosign-installer@v3
      
      - name: Azure Login
        uses: azure/login@v2
        with:
          creds: ${{ secrets.AZURE_CREDENTIALS }}
      
      - name: ACR Login
        run: az acr login --name korenetsacr
      
      - name: Fetch Cosign Keys from Key Vault
        run: |
          az keyvault secret show --vault-name koreconfigsa --name COSIGN-PRIVATE-KEY \
            --query value -o tsv > /tmp/cosign.key
          az keyvault secret show --vault-name koreconfigsa --name COSIGN-PUBLIC-KEY \
            --query value -o tsv > /tmp/cosign.pub
      
      - name: Sign All Images
        env:
          COSIGN_PASSWORD: ""
        run: |
          for image in api fabric-data stripe-webhook koredoctor korepulse koreid; do
            cosign sign --key /tmp/cosign.key \
              korenetsacr.azurecr.io/$image:${{ github.sha }} --yes
          done
      
      - name: Verify Signatures
        run: |
          for image in api fabric-data stripe-webhook koredoctor korepulse koreid; do
            cosign verify --key /tmp/cosign.pub \
              korenetsacr.azurecr.io/$image:${{ github.sha }}
          done
```

---

## Comparison with Traditional Deployment

| Traditional (`/srv/payment-svc`) | Containerized (KoreNet AKS) |
|----------------------------------|------------------------------|
| `chattr +i` file immutability | ConfigMap `security-locked` labels + admission controllers |
| `auditctl` kernel-level auditing | Kubernetes Audit Policies + Azure Monitor |
| File checksum validation | Container image signing with Cosign |
| Systemd service monitoring | Kubernetes CronJob health checks |
| Filesystem permissions | RBAC + NetworkPolicies |
| JAR signing with `cosign` | Container image signing with `cosign` |

---

## Monitoring and Alerting

### Prometheus Metrics

Payment integrity CronJob failures are tracked via `kube_job_status_failed` metric:

```promql
# Alert on integrity check failures
kube_job_status_failed{namespace="korenet",job_name=~"payment-integrity-monitor.*"} > 0
```

### Azure Monitor Queries

```kusto
// Payment endpoint failures
AzureDiagnostics
| where Category == "kube-audit"
| where ObjectRef contains "payment"
| where ResponseStatus >= 400

// Security lock verification
ContainerLog
| where PodName startswith "payment-security-lock"
| where LogEntry contains "ERROR"
```

---

## Troubleshooting

### Cosign Signing Fails

**Problem**: `Error: signing <image>: getting remote image: GET https://korenetsacr.azurecr.io/...`

**Solution**:
```bash
# Re-authenticate to ACR
az acr login --name korenetsacr

# Verify image exists
az acr repository show --name korenetsacr --image api:4.5.2
```

### Integrity Check Fails

**Problem**: CronJob reports `MISSING:` endpoints

**Solution**:
```bash
# Check API pod status
kubectl get pods -n korenet -l app=korenet-api

# Verify service endpoints
kubectl get endpoints -n korenet korenet-api

# Check ingress configuration
kubectl get ingress -n korenet

# Test endpoint manually from within cluster
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- \
  curl -v http://korenet-api.korenet.svc.cluster.local:8080/api/v1/payment/health
```

### Security Lock Job Fails

**Problem**: Job shows `ImagePullBackOff`

**Solution**:
```bash
# Verify ServiceAccount has imagePullSecrets
kubectl get serviceaccount payment-security-sa -n korenet -o yaml

# Check ACR integration
kubectl get secret -n korenet | grep acr

# Re-create ACR secret if needed
kubectl create secret docker-registry acr-secret \
  --docker-server=korenetsacr.azurecr.io \
  --docker-username=$AZURE_CLIENT_ID \
  --docker-password=$AZURE_CLIENT_SECRET \
  -n korenet
```

---

## Security Best Practices

1. **Key Management**:
   - Store cosign private key in Azure Key Vault `koreconfigsa`
   - Rotate keys quarterly
   - Use separate keys per environment (dev/staging/prod)

2. **RBAC Principle of Least Privilege**:
   - CronJob ServiceAccount only has `get/list` on services/endpoints
   - Security Job ServiceAccount has limited `patch` on ConfigMaps
   - No cluster-admin permissions granted

3. **Network Segmentation**:
   - Deploy NetworkPolicies to isolate payment services
   - Restrict ingress to payment endpoints via IP allowlisting

4. **Audit Log Retention**:
   - Configure 30-day retention for Kubernetes audit logs
   - Export logs to Azure Log Analytics for long-term storage

5. **Alerting**:
   - Configure PagerDuty/Teams alerts for CronJob failures
   - Alert on unauthorized ConfigMap modifications
   - Monitor for unsigned container image deployments

---

## Compliance Mapping

| KORENET-PAYMENT-ENDPOINT-FULLFIX-V3 Layer | Implementation |
|-------------------------------------------|----------------|
| Layer 7: Security Lock | ✅ Security Lock Job (ConfigMap labels, checksums) |
| Artifact Signing | ✅ Cosign container image signing |
| Audit Rules | ✅ Kubernetes Audit Policies |
| Observability & Alerts | ✅ Payment Integrity CronJob |
| Tamper Protection | ✅ Image signatures + RBAC + NetworkPolicies |

---

## Next Steps

1. **Deploy to Production**:
   ```bash
   export AZURE_CLIENT_ID="<prod-sp-id>"
   export AZURE_CLIENT_SECRET="<prod-sp-secret>"
   ./Infrastructure/scripts/deploy-payment-security.sh
   ```

2. **Configure Azure Monitor Alerts**:
   - Create Action Group for payment integrity failures
   - Set up Log Analytics workspace queries

3. **Implement Admission Controllers**:
   - Deploy OPA/Gatekeeper policies to enforce signed images
   - Require `security-locked` label on production ConfigMaps

4. **Document Incident Response**:
   - Create runbook for payment endpoint outages
   - Define escalation path for security lock violations

---

## References

- [Cosign Documentation](https://docs.sigstore.dev/cosign/overview/)
- [Kubernetes Audit Documentation](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
- [Azure AKS Security Best Practices](https://learn.microsoft.com/en-us/azure/aks/security-best-practices)
- [KORENET-PAYMENT-ENDPOINT-FULLFIX-V3 Specification](../PAYMENT_ENDPOINT_RESTORATION_REPORT.md)

---

**Document Version**: 1.0  
**Last Updated**: 2025-10-16  
**Author**: KoreNet DevOps Team  
**Status**: Production Ready
