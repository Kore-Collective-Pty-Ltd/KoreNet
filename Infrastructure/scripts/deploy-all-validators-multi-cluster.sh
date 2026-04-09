#!/bin/bash
set -e

# Deploy validators for all blockchain networks across many AKS clusters.
#
# Goal:
#   - Keep 12 validator pods per network (as before)
#   - Spread those 12 pods across different clusters per network so that the
#     overall validator fleet is distributed across all clusters.
#
# This script assumes the AKS clusters already exist.

NETWORKS=("Bitcoin" "Ethereum" "Polygon" "BSC" "Arbitrum" "Avalanche" "Tron")

# cluster_name:context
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

PRIMARY_CLUSTER_NAME="akskoreneet"
PRIMARY_CONTEXT="eastus"

# Function to deploy validators for a specific network
deploy_network_validators() {
    local network=$1
    local cluster_name=$2
    local context=$3
    local replicas=$4

    local network_lower
    network_lower=$(echo "$network" | tr '[:upper:]' '[:lower:]')

    echo "Deploying $replicas $network validators to $cluster_name ($context)..."

    kubectl --context="$context" create namespace korenet-validators --dry-run=client -o yaml | kubectl --context="$context" apply -f - 2>/dev/null || true

    cat <<YAML | kubectl --context="$context" apply -f -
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
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
YAML
}

select_clusters_for_network() {
    local network_index=$1
    local desired=$2

    local cluster_count=${#CLUSTERS[@]}

    # Always include primary
    echo "$PRIMARY_CLUSTER_NAME:$PRIMARY_CONTEXT"

    # Fill remaining slots by walking the cluster list with an offset.
    # Using a step helps distribute selections across networks.
    local step=7
    local start=$(( (network_index * 5) % cluster_count ))

    local selected=1
    local attempts=0
    while [ $selected -lt $desired ] && [ $attempts -lt $((cluster_count * 2)) ]; do
        local idx=$(( (start + (attempts * step)) % cluster_count ))
        local entry=${CLUSTERS[$idx]}

        if [ "$entry" != "$PRIMARY_CLUSTER_NAME:$PRIMARY_CONTEXT" ]; then
            echo "$entry"
            selected=$((selected + 1))
        fi

        attempts=$((attempts + 1))
    done
}

# Get credentials for all clusters (safe no-op if a cluster doesn't exist)
echo "Getting cluster credentials..."
for entry in "${CLUSTERS[@]}"; do
    IFS=':' read -r cluster_name context <<< "$entry"
    az aks get-credentials --resource-group korenetprod --name "$cluster_name" --overwrite-existing --context "$context" 2>/dev/null || true
done

TOTAL_VALIDATORS=0
for i in "${!NETWORKS[@]}"; do
    network="${NETWORKS[$i]}"

    echo ""
    echo "=== Deploying $network validators ==="

    NETWORK_TOTAL=0

    mapfile -t selected_clusters < <(select_clusters_for_network "$i" 12)

    for entry in "${selected_clusters[@]}"; do
        IFS=':' read -r cluster_name context <<< "$entry"
        deploy_network_validators "$network" "$cluster_name" "$context" 1
        NETWORK_TOTAL=$((NETWORK_TOTAL + 1))
    done

    echo "✓ $network validators deployed ($NETWORK_TOTAL total)"
    TOTAL_VALIDATORS=$((TOTAL_VALIDATORS + NETWORK_TOTAL))
done

echo ""
echo "=== DEPLOYMENT SUMMARY ==="
echo "Networks deployed: ${#NETWORKS[@]}"
echo "Clusters listed: ${#CLUSTERS[@]}"
echo "Total validator pods across all networks: $TOTAL_VALIDATORS"
echo ""
echo "✓ All blockchain validators deployed successfully!"
