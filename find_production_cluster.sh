#!/bin/bash
set -e

echo "=== Finding Production AKS Cluster with KoreNet Services ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get all AKS clusters
echo ""
echo "Checking all AKS clusters for KoreNet services..."

# List of clusters to check
CLUSTERS=$(az aks list --query "[].{name:name, rg:resourceGroup}" -o tsv)

while IFS=$'\t' read -r CLUSTER_NAME RG; do
    echo ""
    echo "=== Checking cluster: $CLUSTER_NAME (RG: $RG) ==="
    
    # Get credentials
    az aks get-credentials -g "$RG" -n "$CLUSTER_NAME" --overwrite-existing --admin 2>/dev/null || {
        echo "  Could not get admin credentials, trying regular..."
        az aks get-credentials -g "$RG" -n "$CLUSTER_NAME" --overwrite-existing 2>/dev/null || {
            echo "  Could not get credentials, skipping..."
            continue
        }
    }
    
    # Check for pods in korenet namespace
    echo "  Checking korenet namespace..."
    PODS=$(kubectl get pods -n korenet 2>/dev/null || echo "")
    if [ -n "$PODS" ] && [ "$PODS" != "No resources found in korenet namespace." ]; then
        echo "  FOUND PODS IN KORENET NAMESPACE:"
        echo "$PODS"
        
        # Check for postgresql
        echo ""
        echo "  Checking for PostgreSQL..."
        kubectl get pods -n korenet -l app=postgresql 2>/dev/null || true
        kubectl get svc -n korenet | grep -i postgres 2>/dev/null || true
        
        # Check for fabric-data
        echo ""
        echo "  Checking for Fabric.Data..."
        kubectl get pods -n korenet | grep -i fabric 2>/dev/null || true
    else
        echo "  No pods in korenet namespace"
    fi
    
    # Also check default namespace
    echo "  Checking default namespace..."
    PODS_DEFAULT=$(kubectl get pods -n default 2>/dev/null | grep -E "(korenet|fabric|postgres)" || echo "")
    if [ -n "$PODS_DEFAULT" ]; then
        echo "  FOUND KORENET PODS IN DEFAULT NAMESPACE:"
        echo "$PODS_DEFAULT"
    fi
    
done <<< "$CLUSTERS"

echo ""
echo "=== Scan Complete ==="
