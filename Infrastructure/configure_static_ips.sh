#!/bin/bash
set -e

echo "=== AKS Static IP Configuration Script ==="
echo ""

if [ -z "$CLIENT_ID" ] || [ -z "$CLIENT_SECRET" ] || [ -z "$SUBSCRIPTION_ID" ] || [ -z "$TENANT_ID" ]; then
    echo "ERROR: Azure credentials not set. Run parse_azure_credentials.py first."
    exit 1
fi

echo "Step 1: Authenticating with Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" > /dev/null
az account set --subscription "$SUBSCRIPTION_ID"
echo "✅ Azure authentication successful"
echo ""

echo "Step 2: Getting AKS cluster information..."
AKS_NAME="akskoreneet"
AKS_RG="korenetprod"
AKS_LOCATION=$(az aks show --resource-group "$AKS_RG" --name "$AKS_NAME" --query "location" -o tsv)
NODE_RG=$(az aks show --resource-group "$AKS_RG" --name "$AKS_NAME" --query "nodeResourceGroup" -o tsv)
echo "AKS Location: $AKS_LOCATION"
echo "Node Resource Group: $NODE_RG"
echo ""

echo "Step 3: Checking existing public IPs in node resource group..."
az network public-ip list --resource-group "$NODE_RG" --output table
echo ""

echo "Step 4: Checking LoadBalancer services in cluster..."
kubectl get svc --all-namespaces -o wide | grep LoadBalancer || echo "No LoadBalancer services found"
echo ""

echo "Step 5: Getting ingress-nginx controller details..."
INGRESS_NAMESPACE="ingress-nginx"
INGRESS_SVC="ingress-nginx-controller"
CURRENT_IP=$(kubectl get svc -n "$INGRESS_NAMESPACE" "$INGRESS_SVC" -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "")

if [ -z "$CURRENT_IP" ]; then
    echo "WARNING: Could not find ingress-nginx controller LoadBalancer IP"
else
    echo "Current ingress-nginx IP: $CURRENT_IP"
    
    IP_NAME=$(az network public-ip list --resource-group "$NODE_RG" --query "[?ipAddress=='$CURRENT_IP'].name" -o tsv)
    if [ -z "$IP_NAME" ]; then
        echo "WARNING: Could not find public IP resource for $CURRENT_IP"
    else
        echo "Public IP resource name: $IP_NAME"
        
        ALLOCATION_METHOD=$(az network public-ip show --resource-group "$NODE_RG" --name "$IP_NAME" --query "publicIpAllocationMethod" -o tsv)
        echo "Current allocation method: $ALLOCATION_METHOD"
        
        if [ "$ALLOCATION_METHOD" = "Dynamic" ]; then
            echo ""
            echo "Step 6: Converting IP to Static..."
            az network public-ip update \
                --resource-group "$NODE_RG" \
                --name "$IP_NAME" \
                --allocation-method Static
            echo "✅ IP converted to Static"
            
            NEW_IP=$(az network public-ip show --resource-group "$NODE_RG" --name "$IP_NAME" --query "ipAddress" -o tsv)
            echo "Static IP address: $NEW_IP"
        else
            echo "✅ IP is already Static"
        fi
    fi
fi
echo ""

echo "Step 7: Final verification..."
az network public-ip list --resource-group "$NODE_RG" --query "[].{Name:name, IP:ipAddress, AllocationMethod:publicIpAllocationMethod, SKU:sku.name}" --output table
echo ""
echo "=== Configuration Complete ==="
