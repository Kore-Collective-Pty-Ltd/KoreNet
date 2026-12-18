# ESSL Azure Deployment Guide

## Prerequisites

- Azure CLI installed and authenticated
- Terraform >= 1.5.0
- kubectl configured for AKS
- Helm 3.x
- Docker (for building images)

## Infrastructure Provisioning (Terraform)

### 1. Initialize Terraform

```bash
cd ESSL/infra/terraform
terraform init
```

### 2. Configure Variables

Create `terraform.tfvars`:
```hcl
prefix              = "essl"
resource_group_name = "korenetprod"
location            = "southafricanorth"
aks_cluster_name    = "akskoreneet"
acr_name            = "korenetsacr"
pg_admin_username   = "esslpgadmin"
pg_admin_password   = "<secure-password>"
```

### 3. Plan and Apply

```bash
terraform plan -out=tfplan
terraform apply tfplan
```

### 4. Get Outputs

```bash
terraform output -json > outputs.json
```

## Container Images

### Build and Push (All in Parallel)

```bash
az acr login --name korenetsacr

# Build all images in parallel (8 at a time)
for svc in api-gateway graph-service ingestion-service simulation-service scoring-service; do
  docker build -t korenetsacr.azurecr.io/essl/$svc:1.0.0 -f ESSL/services/$svc/Dockerfile ESSL/ &
done
wait

# Build UI
docker build -t korenetsacr.azurecr.io/essl/ui:1.0.0 -f ESSL/ui/Dockerfile ESSL/ui/ &
wait

# Push all images in parallel
for svc in api-gateway graph-service ingestion-service simulation-service scoring-service ui; do
  docker push korenetsacr.azurecr.io/essl/$svc:1.0.0 &
done
wait
```

## Kubernetes Deployment (Helm)

### 1. Configure kubectl

```bash
az aks get-credentials --resource-group korenetprod --name akskoreneet
```

### 2. Store Secrets in Key Vault

```bash
az keyvault secret set --vault-name korenet-kv --name essl-postgres-password --value "<password>"
az keyvault secret set --vault-name korenet-kv --name essl-neo4j-password --value "<password>"
az keyvault secret set --vault-name korenet-kv --name essl-redis-password --value "<password>"
az keyvault secret set --vault-name korenet-kv --name essl-jwt-secret --value "<secret>"
az keyvault secret set --vault-name korenet-kv --name essl-eventhubs-connection --value "<connection-string>"
```

### 3. Deploy with Helm

```bash
cd ESSL/infra/helm
chmod +x deploy-essl.sh
./deploy-essl.sh
```

Or manually:
```bash
helm upgrade --install essl ./essl-umbrella \
  --namespace korenet --create-namespace \
  -f essl-umbrella/values.yaml \
  --set global.imageTag=1.0.0 \
  --timeout 600s --atomic
```

### 4. Verify

```bash
kubectl get pods -n korenet
kubectl get svc -n korenet
kubectl get ingress -n korenet
```

## Azure Pipelines CI/CD

### Variable Groups

Create an Azure DevOps variable group `essl-variables` linked to Key Vault:
- POSTGRES_PASSWORD
- NEO4J_PASSWORD
- REDIS_PASSWORD
- JWT_SECRET

### Pipeline Setup

1. Create a new pipeline pointing to `ESSL/azure-pipelines.yml`
2. Configure service connections for ACR and AKS
3. Create the `essl-production` environment for deployment approvals

### Branch Policies

Recommended branch policies for `main`:
- Require at least 1 reviewer
- Require build validation (the ESSL pipeline)
- Require linked work items
- Restrict push to main (use PRs only)

## DNS Configuration

Configure DNS records:
- `essl-api.korenet.cloud` -> AKS ingress IP
- `essl.korenet.cloud` -> AKS ingress IP

## Monitoring

- Application Insights: Connected via OpenTelemetry in production
- Log Analytics: Container logs and AKS metrics
- Prometheus: `/metrics` endpoint on each service
- Health checks: `/health` endpoint on each service

## Rollback

```bash
# View release history
helm history essl -n korenet

# Rollback to previous version
helm rollback essl <revision> -n korenet

# If stuck, uninstall and redeploy
helm uninstall essl -n korenet
./deploy-essl.sh
```
