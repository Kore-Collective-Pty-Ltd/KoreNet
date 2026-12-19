#!/bin/bash

# KoreNet Blockchain Production Deployment
# This script deploys the production blockchain infrastructure to Azure

set -e  # Exit on any error

# Configuration
RESOURCE_GROUP="rg-korenet-blockchain-prod"
LOCATION="australiaeast"
DEPLOYMENT_NAME="korenet-blockchain-$(date +%Y%m%d-%H%M%S)"
BICEP_TEMPLATE="./infra/blockchain-production.bicep"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() { echo -e "${BLUE}ℹ️  $1${NC}"; }
log_success() { echo -e "${GREEN}✅ $1${NC}"; }
log_warning() { echo -e "${YELLOW}⚠️  $1${NC}"; }
log_error() { echo -e "${RED}❌ $1${NC}"; }

log_info "🚀 Starting KoreNet Production Blockchain Infrastructure Deployment"
log_info "================================================================="

# Check Azure CLI authentication
log_info "Verifying Azure CLI authentication..."
if ! az account show >/dev/null 2>&1; then
    log_error "Azure CLI not authenticated. Please run 'az login'"
    exit 1
fi

CURRENT_ACCOUNT=$(az account show --query "{name:name, id:id}" -o json)
ACCOUNT_NAME=$(echo $CURRENT_ACCOUNT | jq -r '.name')
SUBSCRIPTION_ID=$(echo $CURRENT_ACCOUNT | jq -r '.id')
log_success "Authenticated as: $ACCOUNT_NAME (Subscription: $SUBSCRIPTION_ID)"

# Create resource group if it doesn't exist
log_info "Checking resource group: $RESOURCE_GROUP"
if ! az group show --name "$RESOURCE_GROUP" >/dev/null 2>&1; then
    log_info "Creating resource group: $RESOURCE_GROUP in $LOCATION"
    az group create --name "$RESOURCE_GROUP" --location "$LOCATION"
    log_success "Resource group created successfully"
else
    log_success "Resource group already exists"
fi

# Generate secure passwords
log_info "Generating secure passwords..."
<<<<<<< origin/main
POSTGRES_PASSWORD=$(openssl rand -base64 24 | tr -d "+/=")
=======
SQL_ADMIN_PASSWORD=$(openssl rand -base64 24 | tr -d "+/=")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
KUBERNETES_SP_SECRET=$(openssl rand -base64 32 | tr -d "+/=")
log_success "Passwords generated successfully"

# Validate Bicep template
log_info "Validating Bicep template..."
if [ ! -f "$BICEP_TEMPLATE" ]; then
    log_error "Bicep template not found at: $BICEP_TEMPLATE"
    exit 1
fi

az deployment group validate \
    --resource-group "$RESOURCE_GROUP" \
    --template-file "$BICEP_TEMPLATE" \
    --parameters environmentName="production" \
    --parameters location="$LOCATION" \
<<<<<<< origin/main
    --parameters postgreSQLAdminPassword="$POSTGRES_PASSWORD" \
=======
    --parameters sqlAdminPassword="$SQL_ADMIN_PASSWORD" \
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    --parameters kubernetesServicePrincipalSecret="$KUBERNETES_SP_SECRET"

if [ $? -ne 0 ]; then
    log_error "Bicep template validation failed"
    exit 1
fi
log_success "Bicep template validation passed"

# Preview deployment
log_info "Previewing deployment changes..."
az deployment group what-if \
    --resource-group "$RESOURCE_GROUP" \
    --template-file "$BICEP_TEMPLATE" \
    --parameters environmentName="production" \
    --parameters location="$LOCATION" \
<<<<<<< origin/main
    --parameters postgreSQLAdminPassword="$POSTGRES_PASSWORD" \
=======
    --parameters sqlAdminPassword="$SQL_ADMIN_PASSWORD" \
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    --parameters kubernetesServicePrincipalSecret="$KUBERNETES_SP_SECRET"

if [ $? -ne 0 ]; then
    log_error "Deployment preview failed"
    exit 1
fi

# Confirm deployment
log_warning "This will deploy production blockchain infrastructure to Azure"
echo -n "Do you want to continue? (y/N): "
read -r confirmation
if [[ ! "$confirmation" =~ ^[Yy]$ ]]; then
    log_info "Deployment cancelled by user"
    exit 0
fi

# Deploy infrastructure
log_info "🚀 Deploying blockchain infrastructure..."
log_info "This may take 15-20 minutes for full deployment..."

az deployment group create \
    --resource-group "$RESOURCE_GROUP" \
    --name "$DEPLOYMENT_NAME" \
    --template-file "$BICEP_TEMPLATE" \
    --parameters environmentName="production" \
    --parameters location="$LOCATION" \
<<<<<<< origin/main
    --parameters postgreSQLAdminPassword="$POSTGRES_PASSWORD" \
=======
    --parameters sqlAdminPassword="$SQL_ADMIN_PASSWORD" \
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    --parameters kubernetesServicePrincipalSecret="$KUBERNETES_SP_SECRET" \
    --verbose

if [ $? -ne 0 ]; then
    log_error "Infrastructure deployment failed"
    exit 1
fi

log_success "Infrastructure deployment completed successfully!"

# Get deployment outputs
log_info "Retrieving deployment outputs..."
OUTPUTS=$(az deployment group show \
    --resource-group "$RESOURCE_GROUP" \
    --name "$DEPLOYMENT_NAME" \
    --query "properties.outputs" \
    --output json)

AKS_CLUSTER_NAME=$(echo $OUTPUTS | jq -r '.AKS_CLUSTER_NAME.value')
DATABASE_SERVER_NAME=$(echo $OUTPUTS | jq -r '.DATABASE_SERVER_NAME.value')
REDIS_CACHE_NAME=$(echo $OUTPUTS | jq -r '.REDIS_CACHE_NAME.value')
KEY_VAULT_NAME=$(echo $OUTPUTS | jq -r '.KEY_VAULT_NAME.value')
CONTAINER_REGISTRY=$(echo $OUTPUTS | jq -r '.AZURE_CONTAINER_REGISTRY_ENDPOINT.value')
BITCOIN_STORAGE=$(echo $OUTPUTS | jq -r '.BITCOIN_STORAGE_NAME.value')

# Display results
log_success "🎉 KoreNet Production Blockchain Infrastructure Deployed!"
log_info "=============================================="
log_info "Resource Group: $RESOURCE_GROUP"
log_info "Location: $LOCATION"
log_info "Deployment Name: $DEPLOYMENT_NAME"
echo ""
log_info "📊 Deployed Resources:"
log_info "  🏗️  AKS Cluster: $AKS_CLUSTER_NAME"
<<<<<<< origin/main
log_info "  🐘 PostgreSQL Server: $DATABASE_SERVER_NAME"
=======
log_info "  🗄️  Azure SQL Server: $DATABASE_SERVER_NAME"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
log_info "  🗃️  Redis Cache: $REDIS_CACHE_NAME"
log_info "  🔐 Key Vault: $KEY_VAULT_NAME"
log_info "  📦 Container Registry: $CONTAINER_REGISTRY"
log_info "  💾 Bitcoin Storage: $BITCOIN_STORAGE"
log_info "  📈 Application Insights: Connected"
log_info "  📊 Log Analytics: Connected"
echo ""
log_info "🔑 Next Steps:"
log_info "  1. Configure kubectl for AKS access:"
log_info "     az aks get-credentials --resource-group $RESOURCE_GROUP --name $AKS_CLUSTER_NAME"
echo ""
log_info "  2. Deploy blockchain smart contracts:"
log_info "     cd KoreNet.Blockchain && npm run deploy:mainnet"
echo ""
log_info "  3. Deploy Kubernetes applications:"
log_info "     kubectl apply -f .github/KoreNet/manifests/"
echo ""
log_info "  4. Monitor deployment:"
log_info "     kubectl get pods -A"
echo ""

# Save deployment information
DEPLOYMENT_INFO_PATH=".azure/deployment-info-$(date +%Y%m%d-%H%M%S).json"
cat > "$DEPLOYMENT_INFO_PATH" << EOF
{
  "resourceGroup": "$RESOURCE_GROUP",
  "location": "$LOCATION",
  "deploymentName": "$DEPLOYMENT_NAME",
  "deploymentTime": "$(date -u +"%Y-%m-%d %H:%M:%S UTC")",
  "outputs": $OUTPUTS,
  "credentials": {
<<<<<<< origin/main
    "postgreSQLPassword": "$POSTGRES_PASSWORD",
=======
    "sqlAdminPassword": "$SQL_ADMIN_PASSWORD",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    "kubernetesSecret": "$KUBERNETES_SP_SECRET"
  }
}
EOF

log_info "💾 Deployment information saved to: $DEPLOYMENT_INFO_PATH"
log_warning "⚠️  Keep this file secure - it contains sensitive credentials"

log_success "🚀 KoreNet Production Blockchain Infrastructure Ready!"