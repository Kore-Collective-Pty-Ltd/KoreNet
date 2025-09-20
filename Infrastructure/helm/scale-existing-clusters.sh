#!/bin/bash


set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

success() {
    echo -e "${GREEN}[SUCCESS] $1${NC}"
}

warning() {
    echo -e "${YELLOW}[WARNING] $1${NC}"
}

error() {
    echo -e "${RED}[ERROR] $1${NC}"
}

scale_cluster() {
    local rg_name=$1
    local cluster_name=$2
    local target_nodes=$3
    
    log "Scaling cluster $cluster_name to $target_nodes nodes..."
    
    local current_nodes
    current_nodes=$(az aks show --resource-group "$rg_name" --name "$cluster_name" --query "agentPoolProfiles[0].count" -o tsv 2>/dev/null || echo "0")
    
    if [ "$current_nodes" = "$target_nodes" ]; then
        success "Cluster $cluster_name already has $target_nodes nodes"
        return 0
    fi
    
    log "Current nodes: $current_nodes, target: $target_nodes"
    
    if az aks scale --resource-group "$rg_name" --name "$cluster_name" --node-count "$target_nodes" --nodepool-name nodepool1; then
        success "Successfully scaled $cluster_name to $target_nodes nodes"
        
        az aks get-credentials --resource-group "$rg_name" --name "$cluster_name" --context "$cluster_name" --overwrite-existing
        
        return 0
    else
        error "Failed to scale $cluster_name"
        return 1
    fi
}

deploy_koredoctor_to_cluster() {
    local cluster_name=$1
    local region=$2
    local namespace="korenet"
    
    log "Deploying KoreDoctor to $cluster_name..."
    
    kubectl create namespace "$namespace" --context "$cluster_name" --dry-run=client -o yaml | kubectl apply --context "$cluster_name" -f -
    
    cat <<EOF | kubectl apply --context "$cluster_name" -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: koredoctor-$region
  namespace: $namespace
spec:
  replicas: 1
  selector:
    matchLabels:
      app: koredoctor-$region
  template:
    metadata:
      labels:
        app: koredoctor-$region
    spec:
      containers:
      - name: koredoctor
        image: korenetsacr.azurecr.io/korenet/api:7.7.7
        ports:
        - containerPort: 8080
        env:
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
        - name: ASPNETCORE_URLS
          value: "http://+:8080"
        - name: BLOCKCHAIN_MODE
          value: "PRODUCTION"
        - name: REGION
          value: "$region"
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "500m"
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 60
          periodSeconds: 30
---
apiVersion: v1
kind: Service
metadata:
  name: koredoctor-$region-service
  namespace: $namespace
spec:
  selector:
    app: koredoctor-$region
  ports:
  - port: 80
    targetPort: 8080
  type: ClusterIP
EOF
    
    kubectl wait --for=condition=available --timeout=300s deployment/koredoctor-$region -n "$namespace" --context "$cluster_name"
    
    success "KoreDoctor deployed to $cluster_name"
}

deploy_umbrella_to_cluster() {
    local cluster_name=$1
    local region=$2
    local values_file="values-$region.yaml"
    local namespace="korenet"
    
    log "Deploying umbrella chart to $cluster_name..."
    
    cd /home/ubuntu/repos/KoreNet/Infrastructure/helm/korenet-umbrella
    
    helm dependency update
    
    helm upgrade --install korenet-umbrella . \
        --namespace "$namespace" \
        --kube-context "$cluster_name" \
        --values values.yaml \
        --values "$values_file" \
        --set global.environment="production" \
        --set global.region="$region" \
        --set bitcoin-node.enabled=true \
        --set bitcoin-node.persistence.size="16384Gi" \
        --set bitcoin-node.persistence.storageClass="managed-premium" \
        --set monitoring.enabled=true \
        --set globalmeshDashboard.enabled=true \
        --set mesh-module.enabled=true \
        --wait \
        --timeout 20m
    
    success "Umbrella chart deployed to $cluster_name"
}

main() {
    log "Scaling existing AKS clusters and deploying KoreNet..."
    
    log "=== Scaling existing clusters ==="
    
    if scale_cluster "korenetprod" "akskoreneet" 19; then
        deploy_koredoctor_to_cluster "akskoreneet" "eastus"
        deploy_umbrella_to_cluster "akskoreneet" "eastus"
    fi
    
    if scale_cluster "korenetprod" "akskoreneet-southafrica" 19; then
        deploy_koredoctor_to_cluster "akskoreneet-southafrica" "southafricanorth"
        deploy_umbrella_to_cluster "akskoreneet-southafrica" "southafricanorth"
    fi
    
    if scale_cluster "korenetprod" "akskoreneet-westus" 19; then
        deploy_koredoctor_to_cluster "akskoreneet-westus" "westus"
        deploy_umbrella_to_cluster "akskoreneet-westus" "westus"
    fi
    
    log "=== Summary ==="
    az aks list --query "[].{name:name,location:location,resourceGroup:resourceGroup,nodeCount:agentPoolProfiles[0].count}" -o table
    
    success "Existing clusters scaled and deployed!"
}

main "$@"
