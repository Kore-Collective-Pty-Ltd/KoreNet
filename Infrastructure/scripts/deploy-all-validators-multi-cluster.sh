#!/bin/bash
set -e

# Cluster distribution plan for all blockchain validators:
# Each network gets 12 validators distributed across 5 regions
# Distribution: eastus(4), westeurope(3), eastus2(2), southafricanorth(2), westus(1)

NETWORKS=("Bitcoin" "Ethereum" "Polygon" "BSC" "Arbitrum" "Avalanche" "Tron")
CLUSTERS=("eastus:4" "westeurope:3" "eastus2:2" "southafricanorth:2" "westus:1")

echo "Deploying validators for all blockchain networks across 5 clusters..."

# Function to deploy validators for a specific network
deploy_network_validators() {
    local network=$1
    local cluster=$2
    local context=$3
    local replicas=$4
    
    local network_lower=$(echo "$network" | tr '[:upper:]' '[:lower:]')
    
    echo "Deploying $replicas $network validators to $cluster..."
    
    # Create namespace if not exists
    kubectl --context=$context create namespace korenet-validators --dry-run=client -o yaml | kubectl --context=$context apply -f - 2>/dev/null || true
    
    # Deploy validators
    cat <<YAML | kubectl --context=$context apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ${network_lower}-validator
  namespace: korenet-validators
  labels:
    app: ${network_lower}-validator
    chain: ${network_lower}
spec:
  replicas: $replicas
  selector:
    matchLabels:
      app: ${network_lower}-validator
  template:
    metadata:
      labels:
        app: ${network_lower}-validator
        chain: ${network_lower}
    spec:
      containers:
      - name: validator
        image: korenetsacr.azurecr.io/korechain.validators:7.7.7
        imagePullPolicy: Always
        env:
        - name: CHAIN_TYPE
          value: "$network"
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
YAML
}

# Get credentials for all clusters
echo "Getting cluster credentials..."
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing --context eastus 2>/dev/null
az aks get-credentials --resource-group korenetprod --name akskoreneet-westeurope --overwrite-existing --context westeurope 2>/dev/null
az aks get-credentials --resource-group korenetprod --name akskoreneet-eastus2 --overwrite-existing --context eastus2 2>/dev/null
az aks get-credentials --resource-group korenetprod --name akskoreneet-southafricanorth --overwrite-existing --context southafricanorth 2>/dev/null
az aks get-credentials --resource-group korenetprod --name akskoreneet-westus --overwrite-existing --context westus 2>/dev/null

# Deploy each network to all clusters
for network in "${NETWORKS[@]}"; do
    echo ""
    echo "=== Deploying $network validators ==="
    
    # eastus: 4 replicas
    deploy_network_validators "$network" "eastus" "eastus" 4
    
    # westeurope: 3 replicas
    deploy_network_validators "$network" "westeurope" "westeurope" 3
    
    # eastus2: 2 replicas
    deploy_network_validators "$network" "eastus2" "eastus2" 2
    
    # southafricanorth: 2 replicas
    deploy_network_validators "$network" "southafricanorth" "southafricanorth" 2
    
    # westus: 1 replica
    deploy_network_validators "$network" "westus" "westus" 1
    
    echo "✓ $network validators deployed across all regions (12 total)"
done

echo ""
echo "=== DEPLOYMENT SUMMARY ==="
echo "Networks deployed: ${#NETWORKS[@]}"
echo "Total validators per network: 12"
echo "Total validators across all networks: $((${#NETWORKS[@]} * 12))"
echo "Regions: 5 (eastus, westeurope, eastus2, southafricanorth, westus)"
echo ""
echo "✓ All blockchain validators deployed successfully!"
