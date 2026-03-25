#!/bin/bash
set -e

# Deploy BTC + ETH validators across many AKS clusters.
#
# Goal:
#   - Keep 12 Bitcoin + 12 Ethereum validator pods total
#   - Spread them across as many clusters as possible

CLUSTERS=(
  "akskoreneet:eastus"
  "akskoreneet-eastus2:eastus2"
  "akskoreneet-westeurope:westeurope"
  "akskoreneet-southafricanorth:southafricanorth"
  "akskoreneet-westus:westus"
  "akskoreneet-spaincentral:spaincentral"
  "akskoreneet-italynorth:italynorth"
  "akskoreneet-newzealandnorth:newzealandnorth"
  "akskoreneet-indonesiacentral:indonesiacentral"
  "akskoreneet-chilecentral:chilecentral"
  "akskoreneet-canadacentral:canadacentral"
  "akskoreneet-japaneast:japaneast"
  "akskoreneet-koreacentral:koreacentral"
  "akskoreneet-uksouth:uksouth"
  "akskoreneet-francecentral:francecentral"
  "akskoreneet-germanywestcentral:germanywestcentral"
  "akskoreneet-norwayeast:norwayeast"
  "akskoreneet-swedencentral:swedencentral"
  "akskoreneet-australiaeast:australiaeast"
  "akskoreneet-centralindia:centralindia"
  "akskoreneet-southeastasia:southeastasia"
  "akskoreneet-brazilsouth:brazilsouth"
  "akskoreneet-uaenorth:uaenorth"
  "akskoreneet-qatarcentral:qatarcentral"
  "akskoreneet-mexicocentral:mexicocentral"
)

echo "Deploying validators across ${#CLUSTERS[@]} clusters..."

# Function to deploy validators
deploy_validators() {
    local cluster_name=$1
    local context=$2
    local btc_replicas=$3
    local eth_replicas=$4

    if [ "$btc_replicas" -le 0 ] && [ "$eth_replicas" -le 0 ]; then
        return 0
    fi

    echo "Deploying to $cluster_name ($context): BTC=$btc_replicas ETH=$eth_replicas"

    kubectl --context="$context" create namespace korenet-validators --dry-run=client -o yaml | kubectl --context="$context" apply -f - 2>/dev/null || true

    if [ "$btc_replicas" -gt 0 ]; then
        cat <<YAML | kubectl --context="$context" apply -f -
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
        imagePullPolicy: Always
        env:
        - name: CHAIN_TYPE
          value: "Bitcoin"
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
YAML
    fi

    if [ "$eth_replicas" -gt 0 ]; then
        cat <<YAML | kubectl --context="$context" apply -f -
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
        imagePullPolicy: Always
        env:
        - name: CHAIN_TYPE
          value: "Ethereum"
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
YAML
    fi

    echo "✓ Deployed to $cluster_name"
}

# Get credentials for all clusters
echo "Getting cluster credentials..."
for entry in "${CLUSTERS[@]}"; do
    IFS=':' read -r cluster_name context <<< "$entry"
    az aks get-credentials --resource-group korenetprod --name "$cluster_name" --overwrite-existing --context "$context" 2>/dev/null || true
done

# Strategy: 12 clusters get 1 BTC + 1 ETH (12 total of each). Remaining clusters get 0.
BTC_LEFT=12
ETH_LEFT=12

for entry in "${CLUSTERS[@]}"; do
    IFS=':' read -r cluster_name context <<< "$entry"

    btc=0
    eth=0

    if [ $BTC_LEFT -gt 0 ]; then
        btc=1
        BTC_LEFT=$((BTC_LEFT - 1))
    fi

    if [ $ETH_LEFT -gt 0 ]; then
        eth=1
        ETH_LEFT=$((ETH_LEFT - 1))
    fi

    deploy_validators "$cluster_name" "$context" "$btc" "$eth"
done

echo "✓ All validators deployed!"
echo "Total: 12 Bitcoin validators, 12 Ethereum validators"
