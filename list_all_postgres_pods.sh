#!/bin/bash

echo "=== Listing All PostgreSQL Pods Across All AKS Clusters ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get all AKS clusters
CLUSTERS=$(az aks list --query "[].{name:name, rg:resourceGroup}" -o tsv)

echo ""
echo "=== PostgreSQL Pods Found ==="

while IFS=$'\t' read -r CLUSTER_NAME RG; do
    # Get credentials
    az aks get-credentials -g "$RG" -n "$CLUSTER_NAME" --overwrite-existing --admin 2>/dev/null || continue
    
    # Check for postgres pods in all namespaces
    POSTGRES_PODS=$(kubectl get pods --all-namespaces 2>/dev/null | grep -i postgres || true)
    
    if [ -n "$POSTGRES_PODS" ]; then
        echo ""
        echo "Cluster: $CLUSTER_NAME (RG: $RG)"
        echo "$POSTGRES_PODS"
    fi
done <<< "$CLUSTERS"

echo ""
echo "=== Scan Complete ==="
