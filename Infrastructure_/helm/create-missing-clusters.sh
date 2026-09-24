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

get_available_vm_size() {
    local region=$1
    local vm_sizes=("Standard_D4s_v3" "Standard_B4ms" "Standard_D2s_v3" "Standard_B2ms")
    
    for vm_size in "${vm_sizes[@]}"; do
        log "Checking VM size $vm_size availability in $region..."
        
        local available_skus
        available_skus=$(az vm list-skus --location "$region" --resource-type virtualMachines --query "[?name=='$vm_size'].name" -o tsv 2>/dev/null)
        
        if [ -n "$available_skus" ]; then
            log "VM size $vm_size is available in $region"
            echo "$vm_size"
            return 0
        else
            warning "VM size $vm_size not available in $region"
        fi
    done
    
    error "No suitable VM size found for $region"
    return 1
}

create_aks_cluster() {
    local region=$1
    local rg_name="korenetprod-$region"
    local cluster_name="akskoreneet-$region"
    local node_count=19
    
    log "Creating cluster $cluster_name in $region..."
    
    if az aks show --resource-group "$rg_name" --name "$cluster_name" >/dev/null 2>&1; then
        success "Cluster $cluster_name already exists"
        return 0
    fi
    
    log "Creating resource group $rg_name..."
    az group create --name "$rg_name" --location "$region" --tags Environment=Production Project=KoreNet Region="$region"
    
    local vm_size
    vm_size=$(get_available_vm_size "$region")
    if [ $? -ne 0 ]; then
        error "Cannot find suitable VM size for region $region"
        return 1
    fi
    
    log "Creating AKS cluster $cluster_name with $node_count nodes ($vm_size)..."
    
    local max_attempts=3
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        log "Attempt $attempt of $max_attempts..."
        
        if az aks create \
            --resource-group "$rg_name" \
            --name "$cluster_name" \
            --node-count "$node_count" \
            --node-vm-size "$vm_size" \
            --enable-addons monitoring \
            --enable-managed-identity \
            --generate-ssh-keys \
            --network-plugin azure \
            --network-policy azure \
            --load-balancer-sku standard \
            --vm-set-type VirtualMachineScaleSets \
            --kubernetes-version 1.28 \
            --tags Environment=Production Project=KoreNet Region="$region"; then
            
            success "Successfully created cluster $cluster_name"
            
            az aks get-credentials --resource-group "$rg_name" --name "$cluster_name" --context "$cluster_name" --overwrite-existing
            
            return 0
        else
            warning "Attempt $attempt failed"
            ((attempt++))
            if [ $attempt -le $max_attempts ]; then
                log "Retrying in 30 seconds..."
                sleep 30
            fi
        fi
    done
    
    error "Failed to create cluster $cluster_name after $max_attempts attempts"
    return 1
}

deploy_koredoctor() {
    local cluster_name=$1
    local region=$2
    local namespace="korenet"
    
    log "Deploying KoreDoctor to $cluster_name..."
    
    kubectl create namespace "$namespace" --context "$cluster_name" --dry-run=client -o yaml | kubectl apply --context "$cluster_name" -f -
    
    cd /home/ubuntu/repos/KoreNet
    
    cat koredoctor-direct.yaml | sed "s/koredoctor/koredoctor-$region/g" | kubectl apply --context "$cluster_name" -f -
    
    kubectl wait --for=condition=available --timeout=300s deployment/koredoctor-$region -n "$namespace" --context "$cluster_name"
    
    success "KoreDoctor deployed to $cluster_name"
}

deploy_umbrella() {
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
        --set mesh.enabled=true \
        --wait \
        --timeout 20m
    
    success "Umbrella chart deployed to $cluster_name"
}

main() {
    log "Creating missing AKS clusters for australiasoutheast and westeurope..."
    
    if create_aks_cluster "australiasoutheast"; then
        deploy_koredoctor "akskoreneet-australiasoutheast" "australiasoutheast"
        deploy_umbrella "akskoreneet-australiasoutheast" "australiasoutheast"
    fi
    
    if create_aks_cluster "westeurope"; then
        deploy_koredoctor "akskoreneet-westeurope" "westeurope"
        deploy_umbrella "akskoreneet-westeurope" "westeurope"
    fi
    
    log "=== Final Summary ==="
    az aks list --query "[].{name:name,location:location,resourceGroup:resourceGroup,nodeCount:agentPoolProfiles[0].count}" -o table
    
    success "Missing clusters created and deployed!"
}

main "$@"
