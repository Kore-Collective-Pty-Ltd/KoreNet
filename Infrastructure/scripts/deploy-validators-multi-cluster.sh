#!/bin/bash
set -e

# Cluster distribution plan:
# eastus (main): 4 Bitcoin, 4 Ethereum (reduced from 6 each)
# westeurope: 3 Bitcoin, 3 Ethereum
# eastus2: 2 Bitcoin, 2 Ethereum
# southafricanorth: 2 Bitcoin, 2 Ethereum
# westus: 1 Bitcoin, 1 Ethereum
# Total: 12 Bitcoin, 12 Ethereum

echo "Deploying validators across multiple clusters..."

# Function to deploy validators
deploy_validators() {
    local cluster=$1
    local context=$2
    local btc_replicas=$3
    local eth_replicas=$4
    
    echo "Deploying to $cluster: $btc_replicas Bitcoin, $eth_replicas Ethereum validators"
    
    # Create namespace if not exists
    kubectl --context=$context create namespace korenet-validators --dry-run=client -o yaml | kubectl --context=$context apply -f -
    
    # Deploy Bitcoin validators
    cat <<YAML | kubectl --context=$context apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: bitcoin-validator
  namespace: korenet-validators
spec:
  replicas: $btc_replicas
  selector:
    matchLabels:
      app: bitcoin-validator
  template:
    metadata:
      labels:
        app: bitcoin-validator
        chain: bitcoin
    spec:
      containers:
      - name: validator
        image: korenetsacr.azurecr.io/korechain.validators:7.7.7
        env:
        - name: CHAIN_TYPE
          value: "Bitcoin"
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
    
    # Deploy Ethereum validators
    cat <<YAML | kubectl --context=$context apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ethereum-validator
  namespace: korenet-validators
spec:
  replicas: $eth_replicas
  selector:
    matchLabels:
      app: ethereum-validator
  template:
    metadata:
      labels:
        app: ethereum-validator
        chain: ethereum
    spec:
      containers:
      - name: validator
        image: korenetsacr.azurecr.io/korechain.validators:7.7.7
        env:
        - name: CHAIN_TYPE
          value: "Ethereum"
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
    
    echo "✓ Deployed to $cluster"
}

# Get credentials for all clusters
echo "Getting cluster credentials..."
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing --context eastus
az aks get-credentials --resource-group korenetprod --name akskoreneet-westeurope --overwrite-existing --context westeurope
az aks get-credentials --resource-group korenetprod --name akskoreneet-eastus2 --overwrite-existing --context eastus2
az aks get-credentials --resource-group korenetprod --name akskoreneet-southafricanorth --overwrite-existing --context southafricanorth
az aks get-credentials --resource-group korenetprod --name akskoreneet-westus --overwrite-existing --context westus

# Deploy to each cluster
deploy_validators "eastus" "eastus" 4 4
deploy_validators "westeurope" "westeurope" 3 3
deploy_validators "eastus2" "eastus2" 2 2
deploy_validators "southafricanorth" "southafricanorth" 2 2
deploy_validators "westus" "westus" 1 1

echo "✓ All validators deployed!"
echo "Total: 12 Bitcoin validators, 12 Ethereum validators across 5 regions"
