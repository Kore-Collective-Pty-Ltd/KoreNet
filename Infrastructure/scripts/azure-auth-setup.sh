#!/bin/bash

set -e

echo "🔐 Azure Authentication Setup for Bitcoin Service Deployment"
echo "==========================================================="

echo "Checking Azure CLI installation..."
if ! command -v az &> /dev/null; then
    echo "❌ Azure CLI not found. Installing..."
    curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash
else
    echo "✅ Azure CLI found"
fi

echo ""
echo "Checking current Azure authentication..."
if az account show &> /dev/null; then
    echo "✅ Already authenticated to Azure"
    az account show --query "{subscriptionId:id, tenantId:tenantId, user:user.name}" -o table
else
    echo "❌ Not authenticated to Azure"
    echo ""
    echo "Please authenticate using one of these methods:"
    echo "1. Service Principal (recommended for automation):"
    echo "   az login --service-principal -u <client-id> -p <client-secret> --tenant <tenant-id>"
    echo ""
    echo "2. Interactive login:"
    echo "   az login"
    echo ""
    echo "3. Using environment variables:"
    echo "   export AZURE_CLIENT_ID=<client-id>"
    echo "   export AZURE_CLIENT_SECRET=<client-secret>"
    echo "   export AZURE_TENANT_ID=<tenant-id>"
    echo "   az login --service-principal -u \$AZURE_CLIENT_ID -p \$AZURE_CLIENT_SECRET --tenant \$AZURE_TENANT_ID"
    exit 1
fi

echo ""
echo "Checking AKS cluster access..."
CLUSTER_NAME=${CLUSTER_NAME:-akskoreneet}
RESOURCE_GROUP=${RESOURCE_GROUP:-korenetprod}

echo "Getting AKS credentials for cluster: $CLUSTER_NAME in resource group: $RESOURCE_GROUP"
az aks get-credentials --resource-group $RESOURCE_GROUP --name $CLUSTER_NAME --overwrite-existing

echo ""
echo "Testing kubectl connectivity..."
if kubectl get nodes &> /dev/null; then
    echo "✅ kubectl connectivity successful"
    kubectl get nodes
else
    echo "❌ kubectl connectivity failed"
    exit 1
fi

echo ""
echo "Checking Azure Container Registry access..."
REGISTRY=${REGISTRY:-korenetsacr}
echo "Logging into Azure Container Registry: $REGISTRY"
az acr login --name $REGISTRY

echo ""
echo "🎉 Azure authentication setup completed successfully!"
echo ""
echo "You can now run the Bitcoin service deployment:"
echo "./Infrastructure/scripts/deploy-bitcoin-service.sh"
