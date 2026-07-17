#!/bin/bash
set -e

# Parse Azure Service Principal
SP_JSON="$Azure_Service_Principal"
CLIENT_ID=$(echo "$SP_JSON" | jq -r '.clientId')
CLIENT_SECRET=$(echo "$SP_JSON" | jq -r '.clientSecret')
TENANT_ID=$(echo "$SP_JSON" | jq -r '.tenantId')
SUBSCRIPTION_ID=$(echo "$SP_JSON" | jq -r '.subscriptionId')

echo "=== Azure Login ==="
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none
az account set --subscription "$SUBSCRIPTION_ID"
echo "Logged in to Azure subscription: $SUBSCRIPTION_ID"

echo ""
echo "=== Getting AKS Credentials ==="
# Try to find the AKS cluster
RESOURCE_GROUP=$(az aks list --query "[0].resourceGroup" -o tsv 2>/dev/null || echo "")
AKS_NAME=$(az aks list --query "[0].name" -o tsv 2>/dev/null || echo "")

if [ -z "$AKS_NAME" ]; then
    echo "No AKS cluster found, listing all resources..."
    az resource list --query "[?type=='Microsoft.ContainerService/managedClusters']" -o table
    exit 1
fi

echo "Found AKS cluster: $AKS_NAME in resource group: $RESOURCE_GROUP"

# Get credentials (this may require kubelogin)
az aks get-credentials --resource-group "$RESOURCE_GROUP" --name "$AKS_NAME" --overwrite-existing

echo ""
echo "=== Checking Fabric.Data Deployment ==="
kubectl get deployments --all-namespaces | grep -i fabric || echo "No fabric deployments found"

echo ""
echo "=== Attempting to restart Fabric.Data ==="
# Try to find and restart the fabric-data deployment
NAMESPACE=$(kubectl get deployments --all-namespaces -o json | jq -r '.items[] | select(.metadata.name | contains("fabric")) | .metadata.namespace' | head -1)
DEPLOYMENT=$(kubectl get deployments --all-namespaces -o json | jq -r '.items[] | select(.metadata.name | contains("fabric")) | .metadata.name' | head -1)

if [ -n "$DEPLOYMENT" ] && [ -n "$NAMESPACE" ]; then
    echo "Found deployment: $DEPLOYMENT in namespace: $NAMESPACE"
    kubectl rollout restart deployment/$DEPLOYMENT -n $NAMESPACE
    echo "Rollout restart triggered!"
else
    echo "Could not find Fabric.Data deployment"
    kubectl get deployments --all-namespaces
fi
