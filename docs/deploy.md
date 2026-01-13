# KoreNet AKS Deployment Guide

This document provides comprehensive instructions for deploying KoreNet to the existing Azure Kubernetes Service (AKS) cluster using Terraform and Helm.

## Prerequisites

Before deploying KoreNet, ensure you have the following:

### Tools Required
- Terraform >= 1.5.0
- Helm >= 3.12.0
- kubectl >= 1.28.0
- Azure CLI >= 2.50.0

### Azure Resources (Pre-existing)
The deployment binds to these existing Azure resources:

| Resource | Name | Region |
|----------|------|--------|
| AKS Cluster | akskoreneet | southafricanorth |
| Container Registry | korenetsaacr | southafricanorth |
| Key Vault (Secrets) | koreconfigsa | southafricanorth |
| Key Vault (Certs) | korenet-kv | southafricanorth |
| Application Insights | korenetai | southafricanorth |
| Service Bus | korenet | southafricanorth |
| Cosmos DB | korenetcosmos | southafricanorth |
| SQL Server | koresql0001.database.windows.net | southafricanorth |

### Authentication
Authenticate with Azure using service principal credentials:

```bash
az login --service-principal \
  --username $ARM_CLIENT_ID \
  --password $ARM_CLIENT_SECRET \
  --tenant $ARM_TENANT_ID

az account set --subscription $ARM_SUBSCRIPTION_ID
```

### AKS Credentials
Fetch AKS credentials:

```bash
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
```

## Directory Structure

```
infra/
├── terraform/
│   ├── main.tf                    # Root module
│   ├── variables.tf               # Input variables
│   ├── outputs.tf                 # Output values
│   ├── versions.tf                # Provider versions
│   └── modules/
│       ├── aks-binding/           # Binds to existing AKS
│       ├── helm-deploy/           # Helm release management
│       ├── keyvault-csi/          # Key Vault CSI driver
│       ├── mtls/                  # mTLS certificates
│       └── ingress/               # Ingress controller
└── helm/
    ├── korenet-core/              # Core services chart
    ├── bank-overlays/             # Bank integrations
    ├── keyvault-csi/              # CSI configuration
    ├── mtls/                      # mTLS configuration
    └── ingress-tls/               # Ingress TLS configuration
```

## Deployment Steps

### Step 1: Initialize Terraform

```bash
cd infra/terraform

terraform init \
  -backend-config="resource_group_name=korenetprod" \
  -backend-config="storage_account_name=korenetstate" \
  -backend-config="container_name=tfstate" \
  -backend-config="key=korenet-aks-deployment.tfstate"
```

### Step 2: Configure Variables

Create a `terraform.tfvars` file:

```hcl
resource_group_name = "korenetprod"
location            = "southafricanorth"
aks_cluster_name    = "akskoreneet"
acr_name            = "korenetsaacr"
keyvault_name       = "koreconfigsa"
appinsights_name    = "korenetai"
servicebus_name     = "korenet"
cosmos_name         = "korenetcosmos"
sql_server_name     = "koresql0001"
tls_secret_name     = "korenetcloud"
namespace           = "korenet"
environment         = "Production"
blockchain_mode     = "PRODUCTION"
image_tag           = "7.7.7"
```

### Step 3: Plan Deployment

```bash
terraform plan -out=tfplan
```

Review the plan to ensure:
- No new AKS cluster is being created
- Data sources correctly reference existing resources
- Helm releases are configured properly

### Step 4: Apply Deployment

```bash
terraform apply tfplan
```

This will:
1. Bind to existing Azure resources via data sources
2. Configure RBAC for AKS to access ACR and Key Vault
3. Deploy CSI Secrets Store driver
4. Deploy cert-manager and mTLS certificates
5. Deploy ingress-nginx controller
6. Deploy KoreNet core services
7. Deploy bank overlays

### Step 5: Verify Deployment

```bash
# Check all pods are running
kubectl get pods -n korenet

# Check ingress resources
kubectl get ingress -n korenet

# Check certificates
kubectl get certificates -n korenet

# Check services
kubectl get svc -n korenet
```

## Helm Charts

### Core Services (korenet-core)

Deploys the main KoreNet services:
- korenet-api (API Gateway)
- fabric-data (Data Layer with gRPC)
- treasury (Treasury Operations)
- sentinel (Monitoring & SLA)
- governance (Kill Switch & Risk Gates)
- compliance (Regulatory Compliance)
- koreid, korevalues, korepulse, lick, stablecoin

Deploy manually:
```bash
helm upgrade --install korenet-core ./infra/helm/korenet-core \
  -n korenet \
  --create-namespace \
  -f ./infra/helm/korenet-core/values.yaml
```

### Bank Overlays (bank-overlays)

Deploys bank integration services:
- kores2siban (S2S IBAN Gateway)
- swift-gateway (SWIFT MT103/PACS.008)
- rtgs-connector (SARB RTGS)
- ach-processor (ACH Batch Processing)

Supported banks: ABSA, FNB, Standard Bank, Capitec, Nedbank, Investec, Emirates NBD, HSBC, Barclays, Lloyds

Deploy manually:
```bash
helm upgrade --install bank-overlays ./infra/helm/bank-overlays \
  -n korenet \
  -f ./infra/helm/bank-overlays/values.yaml
```

### Key Vault CSI (keyvault-csi)

Configures Azure Key Vault CSI driver for secret injection:
- Application secrets from koreconfigsa
- TLS certificates from korenet-kv

Deploy manually:
```bash
helm upgrade --install keyvault-csi ./infra/helm/keyvault-csi \
  -n korenet \
  --set azure.tenantId=$ARM_TENANT_ID \
  --set azure.userAssignedIdentityID=$AKS_KUBELET_IDENTITY
```

### mTLS (mtls)

Configures mutual TLS for internal service communication:
- Self-signed CA issuer
- Service certificates for all core services
- Automatic certificate rotation

Deploy manually:
```bash
helm upgrade --install mtls ./infra/helm/mtls \
  -n korenet
```

### Ingress TLS (ingress-tls)

Configures ingress controller and TLS:
- NGINX ingress controller with autoscaling
- HTTP/2 and gRPC support
- TLS termination with Azure Key Vault certificates

Deploy manually:
```bash
helm upgrade --install ingress-tls ./infra/helm/ingress-tls \
  -n ingress-nginx \
  --create-namespace
```

## TLS Certificate Management

### Wildcard Certificates

KoreNet uses wildcard certificates from Azure Key Vault:
- `korenetcloud` - *.korenet.cloud
- `korenetvip` - *.korenet.vip

These are stored in the `korenet-kv` Key Vault and synced to Kubernetes via CSI driver.

### Certificate Rotation

Certificates are automatically rotated by:
1. CSI driver polling Key Vault every 2 minutes
2. cert-manager renewing mTLS certificates 30 days before expiry

## Service Endpoints

After deployment, services are available at:

| Service | URL | Protocol |
|---------|-----|----------|
| API Gateway | https://api.korenet.cloud | HTTP/2, gRPC |
| Fabric Data | https://fabric.korenet.cloud | gRPC |
| Treasury | https://koretreasury.korenet.cloud | HTTP |
| Sentinel | https://sentinel.korenet.cloud | HTTP |
| Governance | https://governance.korenet.cloud | HTTP |
| Compliance | https://compliance.korenet.cloud | HTTP |
| S2S IBAN | https://s2siban.korenet.cloud | gRPC |

## Troubleshooting

### Pods Not Starting

Check pod events:
```bash
kubectl describe pod <pod-name> -n korenet
```

Common issues:
- ImagePullBackOff: Check ACR credentials and image tag
- CrashLoopBackOff: Check application logs
- Pending: Check node resources and PVC status

### Certificate Issues

Check certificate status:
```bash
kubectl get certificates -n korenet
kubectl describe certificate <cert-name> -n korenet
```

### Ingress Not Working

Check ingress controller:
```bash
kubectl get pods -n ingress-nginx
kubectl logs -n ingress-nginx -l app.kubernetes.io/name=ingress-nginx
```

Check ingress resources:
```bash
kubectl describe ingress <ingress-name> -n korenet
```

### Key Vault Access Issues

Verify managed identity:
```bash
az aks show -g korenetprod -n akskoreneet --query identityProfile
```

Check CSI driver:
```bash
kubectl get pods -n kube-system -l app=secrets-store-csi-driver
kubectl logs -n kube-system -l app=secrets-store-csi-driver
```

## Rollback

To rollback a Helm release:
```bash
helm rollback <release-name> <revision> -n korenet
```

To destroy Terraform-managed resources:
```bash
terraform destroy
```

Note: This will NOT delete the existing AKS cluster or other pre-existing resources, only the resources created by Terraform (RBAC assignments, Helm releases, etc.).

## Security Considerations

1. All secrets are stored in Azure Key Vault, not in Kubernetes secrets directly
2. mTLS is enabled for all internal service communication
3. TLS 1.2+ is enforced for all external connections
4. RBAC is configured with least-privilege access
5. Network policies restrict pod-to-pod communication
6. All container images use specific version tags (7.7.7), no "latest" tags

## Monitoring

Application Insights is configured for:
- Request tracing
- Dependency tracking
- Exception logging
- Performance metrics

Access metrics via Azure Portal or query via:
```bash
az monitor app-insights query \
  --app korenetai \
  --analytics-query "requests | summarize count() by bin(timestamp, 1h)"
```

## Smoke Tests

After deployment, run the smoke test harness to verify end-to-end functionality:

### Running Smoke Tests

```bash
cd tests/smoke

# Make script executable
chmod +x smoke-test.sh

# Run against production
./smoke-test.sh --api-url https://api.korenet.cloud/api/v1 --bank-profile FNB

# Run for HSBC Germany
./smoke-test.sh --api-url https://api.korenet.cloud/api/v1 --bank-profile HSBC_DE

# Run in-cluster
kubectl run smoke-test --rm -it --image=curlimages/curl -- \
    /bin/sh -c "curl -sf https://api.korenet.cloud/health && echo 'Health check passed'"
```

### Smoke Test Coverage

The smoke tests validate:

1. **Genesis Seal (9.1)**: POST /genesis/seal creates genesis.anchor.json + genesis.anchor.pdf, verifier CLI returns MATCH
2. **Activation (9.2)**: Activation start/complete results in state == ACTIVE
3. **Posting (9.3)**: Credit entry creates ledger entry and updates balance
4. **Recognition (9.4)**: Pack generation for FNB and HSBC_DE produces PDF+CSV+MD artifacts
5. **Sentinel/Forensics (9.5)**: Non-posting condition triggers sentinel alert and forensics evidence bundle

### Expected Output

```
==============================================
SMOKE TEST SUMMARY
==============================================
Passed:  X
Failed:  0
Skipped: Y
==============================================
ALL TESTS PASSED
```

## Release Artifacts

After successful deployment, the following artifacts are available:

| Artifact | Location | Description |
|----------|----------|-------------|
| Core Package | /release/korenet-core.zip | Code + charts + terraform + configs |
| Bank Packs | /release/banks/<bank>/ops-pack-sample.zip | Sample operations packs per bank |
| Artifacts | /data/artifacts/ | Genesis anchors, recognition packs, forensics bundles |

### Generating Release Package

```bash
cd /home/ubuntu/repos/KoreNet

# Create release directory structure
mkdir -p release/banks/{fnb,capitec,absa,nedbank,standard,hsbc,barclays,lloyds,qnb,citi,bofa,jpm,abnamro}

# Package core release
zip -r release/korenet-core.zip \
    src/ \
    Infrastructure/helm/ \
    Infrastructure/terraform/ \
    config/ \
    tests/smoke/ \
    docs/deploy.md \
    -x "*.git*" -x "node_modules/*" -x "bin/*" -x "obj/*"

# Generate sample ops packs (requires running services)
for bank in fnb capitec absa nedbank standard hsbc barclays lloyds qnb citi bofa jpm abnamro; do
    curl -sf "https://api.korenet.cloud/api/v1/recognition/generate-pack?bankProfile=${bank^^}&packType=SAMPLE" \
        -o "release/banks/${bank}/ops-pack-sample.zip"
done
```

## Support

For deployment issues, contact:
- DevOps Team: devops@korenet.cloud
- Infrastructure: infra@korenet.cloud
- Escalation: bryan@korenet.cloud

---

**Kore Collective (Pty) Ltd**  
Registration: 2020/118214/07
