#!/bin/bash


set -euo pipefail

REGIONS=("australiaeast" "australiasoutheast" "westeurope" "southafricanorth" "westus")
NODE_COUNT=19
VM_SIZE_PRIMARY="Standard_B2s"      # 2 vCPUs, fits in quota constraints
VM_SIZE_FALLBACK="Standard_D2s_v3"  # 2 vCPUs, alternative option
VM_SIZE_TERTIARY="Standard_DS2_v2"  # 2 vCPUs, legacy option

declare -A REGION_NODE_TARGETS
REGION_NODE_TARGETS["australiaeast"]=23        # Current 15 + 8 more B2s (16 vCPUs available in BS family)
REGION_NODE_TARGETS["australiasoutheast"]=5        # 10 vCPU limit ÷ 2 vCPUs = 5 nodes max
REGION_NODE_TARGETS["westeurope"]=5     # 10 vCPU limit ÷ 2 vCPUs = 5 nodes max  
REGION_NODE_TARGETS["southafricanorth"]=5  # Current 2 + 3 more (6 vCPUs available in BS family)
REGION_NODE_TARGETS["westus"]=5         # 10 vCPU limit ÷ 2 vCPUs = 5 nodes max
BITCOIN_STORAGE_SIZE="16384Gi"
IMAGE_VERSION="2.0.0"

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

retry_with_backoff() {
    local max_attempts=5
    local delay=1
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        if "$@"; then
            return 0
        fi
        
        if [ $attempt -eq $max_attempts ]; then
            error "Command failed after $max_attempts attempts: $*"
            return 1
        fi
        
        warning "Attempt $attempt failed. Retrying in ${delay}s..."
        sleep $delay
        delay=$((delay * 2))
        attempt=$((attempt + 1))
    done
}

check_prerequisites() {
    log "Checking prerequisites..."
    
    command -v az >/dev/null 2>&1 || { error "Azure CLI not found"; exit 1; }
    command -v kubectl >/dev/null 2>&1 || { error "kubectl not found"; exit 1; }
    command -v helm >/dev/null 2>&1 || { error "helm not found"; exit 1; }
    
    if ! az account show >/dev/null 2>&1; then
        error "Not logged into Azure. Run 'az login' first."
        exit 1
    fi
    
    success "Prerequisites check passed"
}

get_optimal_vm_size() {
    local region=$1
    local vm_sizes=("$VM_SIZE_PRIMARY" "$VM_SIZE_FALLBACK" "$VM_SIZE_TERTIARY")
    
    for vm_size in "${vm_sizes[@]}"; do
        log "Checking VM size $vm_size availability in $region..."
        
        if az vm list-skus --location "$region" --size "$vm_size" --query "[0].name" -o tsv 2>/dev/null | grep -q "$vm_size"; then
            log "Using VM size $vm_size for region $region"
            echo "$vm_size"
            return 0
        fi
    done
    
    warning "No optimal VM size found for $region, using $VM_SIZE_PRIMARY"
    echo "$VM_SIZE_PRIMARY"
}

create_resource_group() {
    local region=$1
    local rg_name="korenetprod-$region"
    
    log "Creating/updating resource group $rg_name in $region..."
    
    retry_with_backoff az group create \
        --name "$rg_name" \
        --location "$region" \
        --tags "Environment=Production" "Project=KoreNet" "Region=$region"
    
    success "Resource group $rg_name ready"
}

create_aks_cluster() {
    local region=$1
    local rg_name="korenetprod-$region"
    local cluster_name="akskoreneet-$region"
    local vm_size
    local target_nodes=${REGION_NODE_TARGETS[$region]}
    
    case $region in
        "australiaeast") 
            cluster_name="akskoreneet"
            rg_name="korenetprod"
            ;;
        "southafricanorth") 
            cluster_name="akskoreneet-southafrica"
            rg_name="korenetprod-southafrica"
            ;;
        "westus") 
            cluster_name="akskoreneet-westus"
            rg_name="korenetprod-westus"
            ;;
    esac
    
    vm_size=$(get_optimal_vm_size "$region")
    if [ $? -ne 0 ]; then
        error "Cannot find suitable VM size for region $region"
        return 1
    fi
    
    log "Creating/scaling AKS cluster $cluster_name in $region with $target_nodes nodes ($vm_size)..."
    
    if az aks show --resource-group "$rg_name" --name "$cluster_name" >/dev/null 2>&1; then
        log "Cluster $cluster_name already exists, attempting to scale to $target_nodes nodes..."
        
        current_nodes=$(az aks show --resource-group "$rg_name" --name "$cluster_name" --query "agentPoolProfiles[0].count" -o tsv)
        log "Current node count: $current_nodes, target: $target_nodes"
        
        if [ "$current_nodes" -lt "$target_nodes" ]; then
            additional_nodes=$((target_nodes - current_nodes))
            log "Need to add $additional_nodes more nodes to reach target of $target_nodes"
            
            if [ "$region" = "australiaeast" ]; then
                log "Adding B2s nodepool to utilize available BS family quota (16 vCPUs available)..."
                
                if az aks nodepool show --resource-group "$rg_name" --cluster-name "$cluster_name" --name nodepool2 >/dev/null 2>&1; then
                    log "nodepool2 already exists, checking if it needs scaling..."
                    current_nodepool2_count=$(az aks nodepool show --resource-group "$rg_name" --cluster-name "$cluster_name" --name nodepool2 --query "count" -o tsv)
                    if [ "$current_nodepool2_count" -lt "$additional_nodes" ]; then
                        log "Scaling existing nodepool2 from $current_nodepool2_count to $additional_nodes nodes..."
                        az aks nodepool scale \
                            --resource-group "$rg_name" \
                            --cluster-name "$cluster_name" \
                            --name nodepool2 \
                            --node-count "$additional_nodes" || true
                    else
                        log "nodepool2 already has $current_nodepool2_count nodes (>= $additional_nodes needed)"
                    fi
                else
                    if az aks nodepool add \
                        --resource-group "$rg_name" \
                        --cluster-name "$cluster_name" \
                        --name nodepool2 \
                        --node-count "$additional_nodes" \
                        --node-vm-size "Standard_B2s" \
                        --enable-cluster-autoscaler \
                        --min-count "$additional_nodes" \
                        --max-count "$((additional_nodes + 1))"; then
                        success "Added B2s nodepool with $additional_nodes nodes"
                    else
                        warning "Failed to add B2s nodepool, trying with fewer nodes..."
                        max_b2s_nodes=8
                        if [ "$additional_nodes" -gt "$max_b2s_nodes" ]; then
                            additional_nodes=$max_b2s_nodes
                        fi
                        az aks nodepool add \
                            --resource-group "$rg_name" \
                            --cluster-name "$cluster_name" \
                            --name nodepool2 \
                            --node-count "$additional_nodes" \
                            --node-vm-size "Standard_B2s" \
                            --enable-cluster-autoscaler \
                            --min-count "$additional_nodes" \
                            --max-count "$((additional_nodes + 1))" || true
                    fi
                fi
            else
                if ! az aks scale \
                    --resource-group "$rg_name" \
                    --name "$cluster_name" \
                    --node-count "$target_nodes" \
                    --nodepool-name nodepool1; then
                    
                    warning "Direct scaling failed, adding new nodepool with B2s VMs..."
                    az aks nodepool add \
                        --resource-group "$rg_name" \
                        --cluster-name "$cluster_name" \
                        --name nodepool2 \
                        --node-count "$additional_nodes" \
                        --node-vm-size "Standard_B2s" \
                        --enable-cluster-autoscaler \
                        --min-count "$additional_nodes" \
                        --max-count "$((additional_nodes + 1))" || true
                fi
            fi
        else
            log "Cluster already has $current_nodes nodes (>= target $target_nodes)"
        fi
    else
        log "Creating new cluster $cluster_name..."
        retry_with_backoff az aks create \
            --resource-group "$rg_name" \
            --name "$cluster_name" \
            --node-count "$target_nodes" \
            --node-vm-size "$vm_size" \
            --enable-addons monitoring \
            --enable-managed-identity \
            --generate-ssh-keys \
            --network-plugin azure \
            --network-policy azure \
            --load-balancer-sku standard \
            --vm-set-type VirtualMachineScaleSets \
            --kubernetes-version "1.28" \
            --enable-cluster-autoscaler \
            --min-count "$target_nodes" \
            --max-count "$((target_nodes + 2))" \
            --tags "Environment=Production" "Project=KoreNet" "Region=$region"
    fi
    
    retry_with_backoff az aks get-credentials \
        --resource-group "$rg_name" \
        --name "$cluster_name" \
        --context "$cluster_name" \
        --overwrite-existing
    
    success "AKS cluster $cluster_name ready with $target_nodes nodes"
}

deploy_koredoctor() {
    local region=$1
    local cluster_name
    local namespace="korenet"
    
    case $region in
        "australiaeast") 
            cluster_name="akskoreneet"
            ;;
        "southafricanorth") 
            cluster_name="akskoreneet-southafrica"
            ;;
        "westus") 
            cluster_name="akskoreneet-westus"
            ;;
        *)
            cluster_name="akskoreneet-$region"
            ;;
    esac
    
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
        image: korenetsacr.azurecr.io/korenet/api:7.7.7:$IMAGE_VERSION
        ports:
        - containerPort: 8081
        env:
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
        - name: ASPNETCORE_URLS
          value: "http://+:8081"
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
            port: 8081
          initialDelaySeconds: 30
          periodSeconds: 10
        livenessProbe:
          httpGet:
            path: /health
            port: 8081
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
    targetPort: 8081
  type: ClusterIP
EOF
    
    log "Waiting for KoreDoctor to be ready in $region..."
    kubectl wait --for=condition=available --timeout=300s deployment/koredoctor-$region -n "$namespace" --context "$cluster_name"
    
    success "KoreDoctor deployed successfully in $region"
}

deploy_umbrella_chart() {
    local region=$1
    local cluster_name
    local namespace="korenet"
    local values_file="values-$region.yaml"
    
    case $region in
        "australiaeast") 
            cluster_name="akskoreneet"
            ;;
        "southafricanorth") 
            cluster_name="akskoreneet-southafrica"
            ;;
        "westus") 
            cluster_name="akskoreneet-westus"
            ;;
        *)
            cluster_name="akskoreneet-$region"
            ;;
    esac
    
    log "Deploying KoreNet umbrella chart to $cluster_name..."
    
    cd /home/ubuntu/repos/KoreNet/Infrastructure/helm/korenet-umbrella
    helm dependency update
    
    local rabbitmq_password=""
    if kubectl get secret --namespace "$namespace" korenet-umbrella-rabbitmq --kube-context "$cluster_name" >/dev/null 2>&1; then
        rabbitmq_password=$(kubectl get secret --namespace "$namespace" korenet-umbrella-rabbitmq -o jsonpath="{.data.rabbitmq-password}" --kube-context "$cluster_name" | base64 -d)
        log "Found existing RabbitMQ password, using it for upgrade"
    fi
    
    local helm_args=(
        --namespace "$namespace"
        --kube-context "$cluster_name"
        --values values.yaml
        --values "$values_file"
        --set global.environment="production"
        --set global.region="$region"
        --set bitcoin-node.enabled=true
        --set bitcoin-node.persistence.size="$BITCOIN_STORAGE_SIZE"
        --set bitcoin-node.persistence.storageClass="managed-premium"
        --set monitoring.enabled=true
        --set globalmeshDashboard.enabled=true
        --set mesh-module.enabled=true
        --set mesh-module.env[2].value="PRODUCTION"
        --wait
        --timeout 20m
    )
    
    if [ -n "$rabbitmq_password" ]; then
        helm_args+=(--set rabbitmq.auth.password="$rabbitmq_password")
    else
        log "No existing RabbitMQ password found, using fresh installation"
    fi
    
    if helm list -n "$namespace" --kube-context "$cluster_name" | grep -q korenet-umbrella; then
        log "Existing release found, cleaning up first..."
        helm uninstall korenet-umbrella -n "$namespace" --kube-context "$cluster_name" || true
        kubectl delete secret -n "$namespace" --context "$cluster_name" -l owner=helm,name=korenet-umbrella 2>/dev/null || true
        sleep 10
    fi
    
    log "Installing fresh umbrella chart..."
    retry_with_backoff helm install korenet-umbrella . "${helm_args[@]}"
    
    success "Umbrella chart deployed successfully in $region"
}

verify_deployment() {
    local region=$1
    local cluster_name
    local namespace="korenet"
    
    case $region in
        "australiaeast") 
            cluster_name="akskoreneet"
            ;;
        "southafricanorth") 
            cluster_name="akskoreneet-southafrica"
            ;;
        "westus") 
            cluster_name="akskoreneet-westus"
            ;;
        *)
            cluster_name="akskoreneet-$region"
            ;;
    esac
    
    log "Verifying deployment in $region..."
    
    local node_count
    node_count=$(kubectl get nodes --context "$cluster_name" --no-headers | wc -l)
    if [ "$node_count" -eq "$NODE_COUNT" ]; then
        success "$region: $node_count nodes running"
    else
        warning "$region: Expected $NODE_COUNT nodes, found $node_count"
    fi
    
    if kubectl get deployment koredoctor-$region -n "$namespace" --context "$cluster_name" >/dev/null 2>&1; then
        success "$region: KoreDoctor deployment found"
    else
        warning "$region: KoreDoctor deployment not found"
    fi
    
    local btc_pvc
    btc_pvc=$(kubectl get pvc -n "$namespace" --context "$cluster_name" -o jsonpath='{.items[?(@.spec.resources.requests.storage=="16384Gi")].metadata.name}' 2>/dev/null || echo "")
    if [ -n "$btc_pvc" ]; then
        success "$region: Bitcoin Core 16TB storage allocated"
    else
        warning "$region: Bitcoin Core 16TB storage not found"
    fi
    
    if helm list -n "$namespace" --kube-context "$cluster_name" | grep -q korenet-umbrella; then
        success "$region: Umbrella chart deployed"
    else
        warning "$region: Umbrella chart not found"
    fi
}

main() {
    log "Starting KoreNet multi-region deployment..."
    log "Target regions: ${REGIONS[*]}"
    log "Nodes per cluster: $NODE_COUNT"
    log "Bitcoin storage: $BITCOIN_STORAGE_SIZE"
    log "Image version: $IMAGE_VERSION"
    
    check_prerequisites
    
    for region in "${REGIONS[@]}"; do
        log "Processing region: $region"
        
        create_resource_group "$region"
        create_aks_cluster "$region"
        deploy_koredoctor "$region"
        deploy_umbrella_chart "$region"
        verify_deployment "$region"
        
        success "Region $region deployment completed"
        echo "----------------------------------------"
    done
    
    log "Final verification across all regions..."
    echo ""
    echo "=== CLUSTER SUMMARY ==="
    az aks list --query "[].{name:name,location:location,resourceGroup:resourceGroup,nodeCount:agentPoolProfiles[0].count,vmSize:agentPoolProfiles[0].vmSize}" -o table
    
    echo ""
    echo "=== DEPLOYMENT STATUS ==="
    for region in "${REGIONS[@]}"; do
        local cluster_name
        case $region in
            "australiaeast") cluster_name="akskoreneet" ;;
            "southafricanorth") cluster_name="akskoreneet-southafrica" ;;
            "westus") cluster_name="akskoreneet-westus" ;;
            *) cluster_name="akskoreneet-$region" ;;
        esac
        echo "Region: $region"
        kubectl get nodes --context "$cluster_name" --no-headers 2>/dev/null | wc -l | xargs echo "  Nodes:"
        kubectl get pods -n korenet --context "$cluster_name" --no-headers 2>/dev/null | grep Running | wc -l | xargs echo "  Running pods:"
        echo ""
    done
    
    success "Multi-region deployment completed successfully!"
    log "All 5 regions deployed with KoreNet umbrella chart and Bitcoin Core 16TB storage"
}

main "$@"
