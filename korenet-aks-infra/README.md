# KoreNet AKS Infrastructure - Terraform

This directory contains Terraform configuration for deploying the KoreNet production AKS infrastructure on Azure.

## Architecture

The infrastructure includes:
- **AKS Cluster**: Multi-node pool Kubernetes cluster with system, core, validator, and signer node pools
- **Virtual Network**: Dedicated VNet with subnet for AKS
- **Network Security Groups**: Security rules for cluster access
- **Azure DNS**: DNS zone management for korenet.cloud
- **Managed HSM**: Hardware Security Module for cryptographic key management
- **Log Analytics**: Monitoring and logging workspace

## Prerequisites

1. **Azure CLI**: Install and authenticate
   ```bash
   az login
   ```

2. **Terraform**: Version >= 1.4.0
   ```bash
   terraform version
   ```

3. **Azure Permissions**: Ensure you have Owner or Contributor role on the subscription

## Directory Structure

```
korenet-aks-infra/
├── providers.tf          # Provider configuration
├── versions.tf           # Terraform and provider versions
├── backend.tf            # Remote state configuration
├── main.tf               # Main infrastructure orchestration
├── variables.tf          # Input variables
├── outputs.tf            # Output values
├── production.tfvars     # Production environment values
├── terraform.tfvars.example  # Example configuration
└── modules/
    ├── aks/              # AKS cluster module
    ├── network/          # VNet and networking module
    ├── dns/              # DNS zone module
    └── managed-hsm/      # Managed HSM module
```

## Deployment Steps

### 1. Initialize Terraform

```bash
cd korenet-aks-infra
terraform init
```

### 2. Create Backend Storage (First Time Only)

```bash
# Create resource group for Terraform state
az group create --name tfstate-rg --location eastus

# Create storage account
az storage account create \
  --name korenetterraform \
  --resource-group tfstate-rg \
  --location eastus \
  --sku Standard_LRS

# Create container
az storage container create \
  --name tfstate \
  --account-name korenetterraform
```

### 3. Plan Deployment

```bash
terraform plan -var-file=production.tfvars -out=tfplan
```

### 4. Apply Configuration

```bash
terraform apply tfplan
```

### 5. Get AKS Credentials

```bash
az aks get-credentials \
  --resource-group korenetprod-prod \
  --name akskoreneet-prod \
  --admin
```

## Post-Deployment Steps

### 1. Activate Managed HSM

The Managed HSM requires manual activation:

```bash
# Download security domain
az keyvault security-domain download \
  --hsm-name mhsm-prod \
  --security-domain-type Standard \
  --quorum 2 \
  --output-file security_domain.json

# Follow Azure documentation for complete activation
```

### 2. Install cert-manager

```bash
helm repo add jetstack https://charts.jetstack.io
helm repo update

helm install cert-manager jetstack/cert-manager \
  --namespace cert-manager \
  --create-namespace \
  --set installCRDs=true
```

### 3. Install NGINX Ingress Controller

```bash
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo update

helm install ingress-nginx ingress-nginx/ingress-nginx \
  --namespace ingress-nginx \
  --create-namespace \
  --set controller.service.annotations."service\.beta\.kubernetes\.io/azure-load-balancer-health-probe-request-path"=/healthz
```

### 4. Configure External DNS (Optional)

```bash
# Install external-dns for automatic DNS record management
helm repo add bitnami https://charts.bitnami.com/bitnami
helm install external-dns bitnami/external-dns \
  --set provider=azure \
  --set azure.resourceGroup=korenetprod-prod \
  --set azure.tenantId=<TENANT_ID> \
  --set azure.subscriptionId=<SUBSCRIPTION_ID>
```

## Node Pool Configuration

| Pool Name   | VM Size           | Node Count | Purpose                    |
|-------------|-------------------|------------|----------------------------|
| systempool  | Standard_D4s_v3   | 3          | System pods and services   |
| core        | Standard_E8s_v3   | 5          | Core KoreNet services      |
| validators  | Standard_E16s_v3  | 7          | Blockchain validators      |
| signers     | Standard_D2s_v3   | 2          | Transaction signing (tainted) |

## Outputs

After deployment, Terraform provides:
- `aks_name`: AKS cluster name
- `aks_resource_group_name`: Resource group name
- `kube_config`: Kubernetes configuration (sensitive)
- `dns_zone_name`: DNS zone name
- `managed_hsm_url`: Managed HSM endpoint
- `vnet_name`: Virtual network name

## Updating Infrastructure

To modify the infrastructure:

1. Update variables in `production.tfvars`
2. Run `terraform plan -var-file=production.tfvars`
3. Review changes carefully
4. Run `terraform apply -var-file=production.tfvars`

## Destroying Infrastructure

**WARNING**: This will delete all resources including the AKS cluster and data.

```bash
terraform destroy -var-file=production.tfvars
```

## Troubleshooting

### State Lock Issues

If Terraform state is locked:

```bash
terraform force-unlock <LOCK_ID>
```

### AKS Access Issues

Verify credentials:

```bash
az aks get-credentials \
  --resource-group korenetprod-prod \
  --name akskoreneet-prod \
  --admin \
  --overwrite-existing
```

### DNS Issues

Check DNS zone nameservers:

```bash
az network dns zone show \
  --resource-group korenetprod-prod \
  --name korenet.cloud \
  --query nameServers
```

## Security Considerations

1. **API Server Access**: Configure `admin_authorized_ip_ranges` to restrict access
2. **Network Policies**: Implement Kubernetes network policies post-deployment
3. **RBAC**: Configure role-based access control
4. **Secrets Management**: Use Azure Key Vault for sensitive data
5. **Managed HSM**: Complete activation and configure access policies

## Maintenance

- **Kubernetes Version**: Update `kubernetes_version` in `modules/aks/main.tf` for upgrades
- **Node Pool Scaling**: Modify `node_count` in `production.tfvars` and apply
- **Monitoring**: Review Log Analytics workspace for cluster health

## Support

For issues or questions:
- Review Azure AKS documentation: https://docs.microsoft.com/en-us/azure/aks/
- Check Terraform Azure Provider docs: https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs
