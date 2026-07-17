#!/bin/bash

set -e  # Exit on any error

echo "=== Creating NSG Rule for KoreNet Access ==="

echo "Detecting current public IP..."
CURRENT_IP=$(curl -s --fail --max-time 5 ifconfig.me || echo "Failed to detect IP")
if [[ "$CURRENT_IP" == "Failed to detect IP" ]]; then
    echo "❌ Error: Could not determine public IP"
    exit 1
fi

echo "✅ Detected public IP: $CURRENT_IP"

RULE_NAME="allow-ubuntu-client-$(date +%s)"
echo "Adding NSG rule: $RULE_NAME for IP: $CURRENT_IP"

RESOURCE_GROUP="MC_korenet_korenet-cluster_australiaeast"
NSG_NAME="aks-agentpool-30761937-nsg"

echo "Resource Group: $RESOURCE_GROUP"
echo "NSG Name: $NSG_NAME"

az network nsg rule create \
  --resource-group "$RESOURCE_GROUP" \
  --nsg-name "$NSG_NAME" \
  --name "$RULE_NAME" \
  --priority 310 \
  --source-address-prefixes "$CURRENT_IP/32" \
  --destination-address-prefixes 51.8.19.83/32 \
  --destination-port-ranges 80 443 \
  --protocol Tcp \
  --access Allow

echo "Verifying NSG rule creation..."
RULE_EXISTS=$(az network nsg rule show \
  --resource-group "$RESOURCE_GROUP" \
  --nsg-name "$NSG_NAME" \
  --name "$RULE_NAME" \
  --query "name" -o tsv 2>/dev/null || echo "")

if [ -z "$RULE_EXISTS" ]; then
    echo "❌ Error: NSG rule creation failed"
    exit 1
else
    echo "✅ Success: NSG rule $RULE_EXISTS created"
    echo "✅ IP $CURRENT_IP is now whitelisted for ports 80,443"
    echo "✅ Resource Group: $RESOURCE_GROUP"
    echo "✅ NSG: $NSG_NAME"
fi

echo "=== NSG Rule Creation Complete ==="
