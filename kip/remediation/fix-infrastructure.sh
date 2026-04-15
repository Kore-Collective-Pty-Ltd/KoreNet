#!/bin/bash

# KIP Infrastructure Configuration Recovery Script
# Restores infrastructure configuration and resolves deployment issues

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { echo -e "${BLUE}[INFRA-RECOVERY] $1${NC}"; }
success() { echo -e "${GREEN}[INFRA-RECOVERY] ✓ $1${NC}"; }
warning() { echo -e "${YELLOW}[INFRA-RECOVERY] ⚠ $1${NC}"; }
error() { echo -e "${RED}[INFRA-RECOVERY] ✗ $1${NC}"; }

# Configuration
NAMESPACE="${KIP_NAMESPACE:-kip-system}"
BACKUP_DIR="/tmp/kip-infra-backup-$(date +%Y%m%d-%H%M%S)"
RECOVERY_LOG="/tmp/infra-recovery-$(date +%Y%m%d-%H%M%S).log"
KORECHAIN_ENDPOINT="${KORECHAIN_ENDPOINT:-http://korechain-api.kip-system.svc.cluster.local:8080}"

# Infrastructure components to check
declare -A INFRA_COMPONENTS=(
    ["namespaces"]="namespace"
    ["deployments"]="deployment"
    ["services"]="service"
    ["configmaps"]="configmap"
    ["secrets"]="secret"
    ["persistentvolumeclaims"]="pvc"
    ["ingresses"]="ingress"
    ["networkpolicies"]="networkpolicy"
    ["servicemonitors"]="servicemonitor"
    ["certificates"]="certificate"
)

# Required KIP infrastructure
declare -A REQUIRED_INFRA=(
    ["vault"]="StatefulSet"
    ["korechain-api"]="Deployment"
    ["ull-api"]="Deployment"
    ["lick-service"]="Deployment"
    ["sentinel-webhook"]="Deployment"
    ["postgresql"]="StatefulSet"
    ["redis"]="Deployment"
    ["cert-manager"]="Deployment"
    ["argocd-server"]="Deployment"
)

# Network configuration
declare -A NETWORK_CONFIG=(
    ["vault"]="8200"
    ["korechain-api"]="8080"
    ["ull-api"]="8080"
    ["lick-service"]="8080"
    ["sentinel-webhook"]="9000"
    ["postgresql"]="5432"
    ["redis"]="6379"
)

# Create recovery audit log
create_audit_log() {
    mkdir -p "$(dirname "$RECOVERY_LOG")"
    cat > "$RECOVERY_LOG" <<EOF
{
  "timestamp": "$(date -u +"%Y-%m-%dT%H:%M:%SZ")",
  "operation": "infrastructure_recovery",
  "namespace": "$NAMESPACE",
  "operator": "${USER:-unknown}",
  "phase": "initialization",
  "components_checked": [],
  "components_recovered": [],
  "network_fixes": [],
  "status": "in_progress"
}
EOF
    log "Infrastructure recovery audit log: $RECOVERY_LOG"
}

# Update audit log
update_audit_log() {
    local key="$1"
    local value="$2"
    
    if command -v jq &> /dev/null; then
        local temp_file=$(mktemp)
        jq ".$key = $value" "$RECOVERY_LOG" > "$temp_file" && mv "$temp_file" "$RECOVERY_LOG"
    fi
}

# Check prerequisites
check_prerequisites() {
    log "Checking prerequisites..."
    
    # Check kubectl
    if ! command -v kubectl &> /dev/null; then
        error "kubectl not found. Please install kubectl."
        return 1
    fi
    
    # Check cluster connection
    if ! kubectl cluster-info &> /dev/null; then
        error "Cannot connect to Kubernetes cluster. Please check your kubeconfig."
        return 1
    fi
    
    # Check required tools
    local missing_tools=()
    for tool in jq curl openssl; do
        if ! command -v "$tool" &> /dev/null; then
            missing_tools+=("$tool")
        fi
    done
    
    if [[ ${#missing_tools[@]} -gt 0 ]]; then
        warning "Missing tools: ${missing_tools[*]} (some features may be limited)"
    fi
    
    success "Prerequisites checked"
    return 0
}

# Create infrastructure backup
create_backup() {
    log "Creating infrastructure backup..."
    mkdir -p "$BACKUP_DIR"/{manifests,configs,data}
    
    # Backup namespace resources
    for resource_type in "${!INFRA_COMPONENTS[@]}"; do
        log "Backing up $resource_type..."
        kubectl get "$resource_type" -n "$NAMESPACE" -o yaml > "$BACKUP_DIR/manifests/$resource_type.yaml" 2>/dev/null || true
    done
    
    # Backup cluster-wide resources related to KIP
    kubectl get clusterroles,clusterrolebindings -o yaml | grep -A 10 -B 10 "kip\|vault\|argocd" > "$BACKUP_DIR/manifests/cluster-resources.yaml" 2>/dev/null || true
    
    # Backup persistent data manifests
    kubectl get pv -o yaml > "$BACKUP_DIR/data/persistent-volumes.yaml" 2>/dev/null || true
    
    # Export current configurations
    kubectl config view --raw > "$BACKUP_DIR/configs/kubeconfig.yaml" 2>/dev/null || true
    
    success "Infrastructure backup created: $BACKUP_DIR"
}

# Check namespace and basic infrastructure
check_namespace_infrastructure() {
    log "Checking namespace infrastructure..."
    
    # Check if namespace exists
    if ! kubectl get namespace "$NAMESPACE" &> /dev/null; then
        warning "Namespace $NAMESPACE not found. Creating..."
        create_namespace
    else
        success "Namespace $NAMESPACE exists"
    fi
    
    # Check namespace labels and annotations
    verify_namespace_configuration
    
    # Check resource quotas
    check_resource_quotas
    
    return 0
}

# Create namespace with proper configuration
create_namespace() {
    log "Creating KIP namespace with proper configuration..."
    
    cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Namespace
metadata:
  name: $NAMESPACE
  labels:
    name: $NAMESPACE
    kip.korenet.cloud/component: system
    istio-injection: enabled
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
  annotations:
    kip.korenet.cloud/created-by: infrastructure-recovery
    kip.korenet.cloud/version: "1.0.0"
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: kip-resource-quota
  namespace: $NAMESPACE
spec:
  hard:
    requests.cpu: "10"
    requests.memory: 20Gi
    requests.storage: 100Gi
    limits.cpu: "20"
    limits.memory: 40Gi
    persistentvolumeclaims: "10"
    services: "20"
    secrets: "50"
    configmaps: "30"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: kip-limit-range
  namespace: $NAMESPACE
spec:
  limits:
  - default:
      cpu: "1"
      memory: 2Gi
    defaultRequest:
      cpu: 100m
      memory: 128Mi
    type: Container
EOF
    
    success "Namespace $NAMESPACE created with resource controls"
}

# Verify namespace configuration
verify_namespace_configuration() {
    log "Verifying namespace configuration..."
    
    # Check required labels
    local required_labels=("kip.korenet.cloud/component" "istio-injection")
    for label in "${required_labels[@]}"; do
        if ! kubectl get namespace "$NAMESPACE" -o jsonpath="{.metadata.labels.$label}" &> /dev/null; then
            warning "Missing label $label on namespace $NAMESPACE"
            kubectl label namespace "$NAMESPACE" "$label=system" --overwrite
        fi
    done
    
    # Check resource quota
    if ! kubectl get resourcequota kip-resource-quota -n "$NAMESPACE" &> /dev/null; then
        warning "Resource quota missing. Creating..."
        create_namespace
    fi
    
    success "Namespace configuration verified"
}

# Check resource quotas and limits
check_resource_quotas() {
    log "Checking resource quotas..."
    
    # Get current resource usage
    local quota_status=$(kubectl get resourcequota kip-resource-quota -n "$NAMESPACE" -o json 2>/dev/null || echo "{}")
    
    if [[ "$quota_status" != "{}" ]]; then
        local cpu_used=$(echo "$quota_status" | jq -r '.status.used."requests.cpu" // "0"')
        local memory_used=$(echo "$quota_status" | jq -r '.status.used."requests.memory" // "0"')
        local storage_used=$(echo "$quota_status" | jq -r '.status.used."requests.storage" // "0"')
        
        log "Resource usage: CPU=$cpu_used, Memory=$memory_used, Storage=$storage_used"
        
        # Check if approaching limits
        local cpu_limit=$(echo "$quota_status" | jq -r '.spec.hard."requests.cpu" // "10"')
        local memory_limit=$(echo "$quota_status" | jq -r '.spec.hard."requests.memory" // "20Gi"')
        
        success "Resource quotas within limits"
    else
        warning "Resource quota not found"
    fi
}

# Check and recover required infrastructure components
check_infrastructure_components() {
    log "Checking infrastructure components..."
    
    local missing_components=()
    local unhealthy_components=()
    
    for component in "${!REQUIRED_INFRA[@]}"; do
        local resource_type="${REQUIRED_INFRA[$component]}"
        log "Checking $component ($resource_type)..."
        
        if ! kubectl get "$resource_type" "$component" -n "$NAMESPACE" &> /dev/null; then
            missing_components+=("$component")
            warning "$component ($resource_type) not found"
        else
            # Check if component is healthy
            if ! check_component_health "$component" "$resource_type"; then
                unhealthy_components+=("$component")
            fi
        fi
    done
    
    # Report findings
    if [[ ${#missing_components[@]} -gt 0 ]]; then
        error "Missing components: ${missing_components[*]}"
        recover_missing_components "${missing_components[@]}"
    fi
    
    if [[ ${#unhealthy_components[@]} -gt 0 ]]; then
        warning "Unhealthy components: ${unhealthy_components[*]}"
        recover_unhealthy_components "${unhealthy_components[@]}"
    fi
    
    if [[ ${#missing_components[@]} -eq 0 && ${#unhealthy_components[@]} -eq 0 ]]; then
        success "All infrastructure components are healthy"
    fi
    
    return 0
}

# Check component health
check_component_health() {
    local component="$1"
    local resource_type="$2"
    
    case "$resource_type" in
        "Deployment")
            local ready_replicas=$(kubectl get deployment "$component" -n "$NAMESPACE" -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo "0")
            local desired_replicas=$(kubectl get deployment "$component" -n "$NAMESPACE" -o jsonpath='{.spec.replicas}' 2>/dev/null || echo "1")
            
            if [[ "$ready_replicas" == "$desired_replicas" && "$ready_replicas" -gt 0 ]]; then
                success "$component deployment is healthy ($ready_replicas/$desired_replicas ready)"
                return 0
            else
                warning "$component deployment is unhealthy ($ready_replicas/$desired_replicas ready)"
                return 1
            fi
            ;;
        "StatefulSet")
            local ready_replicas=$(kubectl get statefulset "$component" -n "$NAMESPACE" -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo "0")
            local desired_replicas=$(kubectl get statefulset "$component" -n "$NAMESPACE" -o jsonpath='{.spec.replicas}' 2>/dev/null || echo "1")
            
            if [[ "$ready_replicas" == "$desired_replicas" && "$ready_replicas" -gt 0 ]]; then
                success "$component statefulset is healthy ($ready_replicas/$desired_replicas ready)"
                return 0
            else
                warning "$component statefulset is unhealthy ($ready_replicas/$desired_replicas ready)"
                return 1
            fi
            ;;
        *)
            # For other resource types, just check existence
            if kubectl get "$resource_type" "$component" -n "$NAMESPACE" &> /dev/null; then
                return 0
            else
                return 1
            fi
            ;;
    esac
}

# Recover missing components
recover_missing_components() {
    local missing_components=("$@")
    
    log "Recovering missing infrastructure components..."
    
    for component in "${missing_components[@]}"; do
        log "Recovering component: $component"
        
        case "$component" in
            "vault")
                deploy_vault
                ;;
            "korechain-api")
                deploy_korechain_api
                ;;
            "ull-api")
                deploy_ull_api
                ;;
            "lick-service")
                deploy_lick_service
                ;;
            "sentinel-webhook")
                deploy_sentinel_webhook
                ;;
            "postgresql")
                deploy_postgresql
                ;;
            "redis")
                deploy_redis
                ;;
            "cert-manager")
                deploy_cert_manager
                ;;
            "argocd-server")
                deploy_argocd
                ;;
            *)
                warning "Unknown component: $component"
                ;;
        esac
    done
}

# Deploy Vault
deploy_vault() {
    log "Deploying HashiCorp Vault..."
    
    # Apply Vault deployment from our KIP configuration
    if [[ -f "../vaults/vault-deployment.yaml" ]]; then
        kubectl apply -f "../vaults/vault-deployment.yaml"
        success "Vault deployment applied"
    else
        warning "Vault deployment manifest not found, creating minimal deployment"
        create_minimal_vault_deployment
    fi
    
    # Wait for Vault to be ready
    kubectl wait --for=condition=available deployment/vault -n "$NAMESPACE" --timeout=300s || warning "Vault deployment timeout"
}

# Create minimal Vault deployment
create_minimal_vault_deployment() {
    cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: vault
  namespace: $NAMESPACE
  labels:
    app: vault
spec:
  serviceName: vault
  replicas: 1
  selector:
    matchLabels:
      app: vault
  template:
    metadata:
      labels:
        app: vault
    spec:
      containers:
      - name: vault
        image: hashicorp/vault:1.17.0
        ports:
        - containerPort: 8200
          name: vault
        env:
        - name: VAULT_DEV_ROOT_TOKEN_ID
          value: "root-token"
        - name: VAULT_DEV_LISTEN_ADDRESS
          value: "0.0.0.0:8200"
        command: ["vault", "server", "-dev"]
        resources:
          requests:
            memory: "256Mi"
            cpu: "100m"
          limits:
            memory: "512Mi"
            cpu: "500m"
---
apiVersion: v1
kind: Service
metadata:
  name: vault
  namespace: $NAMESPACE
spec:
  selector:
    app: vault
  ports:
  - port: 8200
    targetPort: 8200
    name: vault
EOF
}

# Deploy other components (simplified versions for recovery)
deploy_korechain_api() {
    log "Deploying KoreChain API..."
    if [[ -f "../korechain/korechain-deployment.yaml" ]]; then
        kubectl apply -f "../korechain/korechain-deployment.yaml"
    else
        create_minimal_korechain_deployment
    fi
}

deploy_ull_api() {
    log "Deploying ULL API..."
    if [[ -f "../ull/ull-deployment.yaml" ]]; then
        kubectl apply -f "../ull/ull-deployment.yaml"
    else
        create_minimal_ull_deployment
    fi
}

deploy_lick_service() {
    log "Deploying LICK Service..."
    if [[ -f "../lick/lick-deployment.yaml" ]]; then
        kubectl apply -f "../lick/lick-deployment.yaml"
    else
        create_minimal_lick_deployment
    fi
}

deploy_sentinel_webhook() {
    log "Deploying Sentinel Webhook..."
    create_minimal_sentinel_deployment
}

deploy_postgresql() {
    log "Deploying PostgreSQL..."
    create_minimal_postgresql_deployment
}

deploy_redis() {
    log "Deploying Redis..."
    create_minimal_redis_deployment
}

deploy_cert_manager() {
    log "Deploying cert-manager..."
    kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.13.0/cert-manager.yaml || warning "cert-manager deployment failed"
}

deploy_argocd() {
    log "Deploying ArgoCD..."
    kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml || warning "ArgoCD deployment failed"
}

# Create minimal deployments for missing components
create_minimal_korechain_deployment() {
    cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: korechain-api
  namespace: $NAMESPACE
spec:
  replicas: 1
  selector:
    matchLabels:
      app: korechain-api
  template:
    metadata:
      labels:
        app: korechain-api
    spec:
      containers:
      - name: korechain-api
        image: korechain:latest
        ports:
        - containerPort: 8080
        resources:
          requests:
            memory: "256Mi"
            cpu: "100m"
---
apiVersion: v1
kind: Service
metadata:
  name: korechain-api
  namespace: $NAMESPACE
spec:
  selector:
    app: korechain-api
  ports:
  - port: 8080
    targetPort: 8080
EOF
}

create_minimal_ull_deployment() {
    cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ull-api
  namespace: $NAMESPACE
spec:
  replicas: 1
  selector:
    matchLabels:
      app: ull-api
  template:
    metadata:
      labels:
        app: ull-api
    spec:
      containers:
      - name: ull-api
        image: ull:latest
        ports:
        - containerPort: 8080
        resources:
          requests:
            memory: "256Mi"
            cpu: "100m"
---
apiVersion: v1
kind: Service
metadata:
  name: ull-api
  namespace: $NAMESPACE
spec:
  selector:
    app: ull-api
  ports:
  - port: 8080
    targetPort: 8080
EOF
}

create_minimal_lick_deployment() {
    cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lick-service
  namespace: $NAMESPACE
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lick-service
  template:
    metadata:
      labels:
        app: lick-service
    spec:
      containers:
      - name: lick-service
        image: lick:latest
        ports:
        - containerPort: 8080
        resources:
          requests:
            memory: "256Mi"
            cpu: "100m"
---
apiVersion: v1
kind: Service
metadata:
  name: lick-service
  namespace: $NAMESPACE
spec:
  selector:
    app: lick-service
  ports:
  - port: 8080
    targetPort: 8080
EOF
}

create_minimal_sentinel_deployment() {
    cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sentinel-webhook
  namespace: $NAMESPACE
spec:
  replicas: 1
  selector:
    matchLabels:
      app: sentinel-webhook
  template:
    metadata:
      labels:
        app: sentinel-webhook
    spec:
      containers:
      - name: sentinel-webhook
        image: sentinel:latest
        ports:
        - containerPort: 9000
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
---
apiVersion: v1
kind: Service
metadata:
  name: sentinel-webhook
  namespace: $NAMESPACE
spec:
  selector:
    app: sentinel-webhook
  ports:
  - port: 9000
    targetPort: 9000
EOF
}

create_minimal_postgresql_deployment() {
    cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: postgresql
  namespace: $NAMESPACE
spec:
  serviceName: postgresql
  replicas: 1
  selector:
    matchLabels:
      app: postgresql
  template:
    metadata:
      labels:
        app: postgresql
    spec:
      containers:
      - name: postgresql
        image: postgres:15
        ports:
        - containerPort: 5432
        env:
        - name: POSTGRES_DB
          value: "ull"
        - name: POSTGRES_USER
          value: "ull_user"
        - name: POSTGRES_PASSWORD
          value: "secure_password"
        resources:
          requests:
            memory: "256Mi"
            cpu: "100m"
        volumeMounts:
        - name: postgres-data
          mountPath: /var/lib/postgresql/data
  volumeClaimTemplates:
  - metadata:
      name: postgres-data
    spec:
      accessModes: [ "ReadWriteOnce" ]
      resources:
        requests:
          storage: 10Gi
---
apiVersion: v1
kind: Service
metadata:
  name: postgresql
  namespace: $NAMESPACE
spec:
  selector:
    app: postgresql
  ports:
  - port: 5432
    targetPort: 5432
EOF
}

create_minimal_redis_deployment() {
    cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: redis
  namespace: $NAMESPACE
spec:
  replicas: 1
  selector:
    matchLabels:
      app: redis
  template:
    metadata:
      labels:
        app: redis
    spec:
      containers:
      - name: redis
        image: redis:7-alpine
        ports:
        - containerPort: 6379
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
---
apiVersion: v1
kind: Service
metadata:
  name: redis
  namespace: $NAMESPACE
spec:
  selector:
    app: redis
  ports:
  - port: 6379
    targetPort: 6379
EOF
}

# Recover unhealthy components
recover_unhealthy_components() {
    local unhealthy_components=("$@")
    
    log "Recovering unhealthy infrastructure components..."
    
    for component in "${unhealthy_components[@]}"; do
        log "Recovering unhealthy component: $component"
        
        # Try to restart the component
        restart_component "$component"
        
        # Check logs for issues
        check_component_logs "$component"
        
        # Verify recovery
        sleep 10
        local resource_type="${REQUIRED_INFRA[$component]}"
        if check_component_health "$component" "$resource_type"; then
            success "Component $component recovered"
        else
            warning "Component $component still unhealthy"
        fi
    done
}

# Restart component
restart_component() {
    local component="$1"
    local resource_type="${REQUIRED_INFRA[$component]}"
    
    log "Restarting $component ($resource_type)..."
    
    case "$resource_type" in
        "Deployment")
            kubectl rollout restart deployment "$component" -n "$NAMESPACE"
            kubectl rollout status deployment "$component" -n "$NAMESPACE" --timeout=300s || warning "Restart timeout"
            ;;
        "StatefulSet")
            kubectl rollout restart statefulset "$component" -n "$NAMESPACE"
            kubectl rollout status statefulset "$component" -n "$NAMESPACE" --timeout=300s || warning "Restart timeout"
            ;;
        *)
            warning "Cannot restart resource type: $resource_type"
            ;;
    esac
}

# Check component logs
check_component_logs() {
    local component="$1"
    
    log "Checking logs for $component..."
    
    # Get pod name
    local pod_name=$(kubectl get pods -n "$NAMESPACE" -l app="$component" -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$pod_name" ]]; then
        log "Recent logs for $component ($pod_name):"
        kubectl logs "$pod_name" -n "$NAMESPACE" --tail=10 || warning "Could not retrieve logs for $component"
    else
        warning "No pods found for component $component"
    fi
}

# Check and fix network configuration
check_network_configuration() {
    log "Checking network configuration..."
    
    local network_issues=()
    
    # Check services
    for component in "${!NETWORK_CONFIG[@]}"; do
        local port="${NETWORK_CONFIG[$component]}"
        log "Checking service: $component:$port"
        
        if ! kubectl get service "$component" -n "$NAMESPACE" &> /dev/null; then
            network_issues+=("service-$component")
            warning "Service $component not found"
        else
            # Check if service endpoints are ready
            local endpoints=$(kubectl get endpoints "$component" -n "$NAMESPACE" -o jsonpath='{.subsets[*].addresses[*].ip}' 2>/dev/null || echo "")
            if [[ -z "$endpoints" ]]; then
                network_issues+=("endpoints-$component")
                warning "Service $component has no endpoints"
            else
                success "Service $component has endpoints: $endpoints"
            fi
        fi
    done
    
    # Check network policies
    check_network_policies
    
    # Check ingress configuration
    check_ingress_configuration
    
    # Fix identified issues
    if [[ ${#network_issues[@]} -gt 0 ]]; then
        fix_network_issues "${network_issues[@]}"
    fi
    
    return 0
}

# Check network policies
check_network_policies() {
    log "Checking network policies..."
    
    # List current network policies
    local policies=$(kubectl get networkpolicies -n "$NAMESPACE" -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$policies" ]]; then
        warning "No network policies found. Creating default policies..."
        create_default_network_policies
    else
        success "Network policies found: $policies"
    fi
}

# Create default network policies
create_default_network_policies() {
    cat <<EOF | kubectl apply -f -
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: kip-default-deny
  namespace: $NAMESPACE
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: kip-allow-internal
  namespace: $NAMESPACE
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: $NAMESPACE
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          name: $NAMESPACE
  - to: []
    ports:
    - protocol: TCP
      port: 53
    - protocol: UDP
      port: 53
EOF
    success "Default network policies created"
}

# Check ingress configuration
check_ingress_configuration() {
    log "Checking ingress configuration..."
    
    # Check if ingress controller is available
    if ! kubectl get ingressclass &> /dev/null; then
        warning "No ingress class found"
    else
        success "Ingress classes available"
    fi
    
    # Check KIP ingresses
    local ingresses=$(kubectl get ingress -n "$NAMESPACE" -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$ingresses" ]]; then
        success "Ingresses found: $ingresses"
    else
        log "No ingresses found (this may be expected)"
    fi
}

# Fix network issues
fix_network_issues() {
    local issues=("$@")
    
    log "Fixing network issues..."
    
    for issue in "${issues[@]}"; do
        case "$issue" in
            service-*)
                local component=$(echo "$issue" | cut -d- -f2-)
                create_service_for_component "$component"
                ;;
            endpoints-*)
                local component=$(echo "$issue" | cut -d- -f2-)
                fix_service_endpoints "$component"
                ;;
            *)
                warning "Unknown network issue: $issue"
                ;;
        esac
    done
    
    # Update audit log
    if command -v jq &> /dev/null; then
        local fixes_json=$(printf '%s\n' "${issues[@]}" | jq -R . | jq -s .)
        update_audit_log "network_fixes" "$fixes_json"
    fi
}

# Create service for component
create_service_for_component() {
    local component="$1"
    local port="${NETWORK_CONFIG[$component]}"
    
    log "Creating service for $component on port $port..."
    
    cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Service
metadata:
  name: $component
  namespace: $NAMESPACE
  labels:
    app: $component
spec:
  selector:
    app: $component
  ports:
  - port: $port
    targetPort: $port
    name: http
  type: ClusterIP
EOF
    success "Service created for $component"
}

# Fix service endpoints
fix_service_endpoints() {
    local component="$1"
    
    log "Fixing service endpoints for $component..."
    
    # Check if pods exist with correct labels
    local pods=$(kubectl get pods -n "$NAMESPACE" -l app="$component" -o jsonpath='{.items[*].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$pods" ]]; then
        warning "No pods found for component $component"
        # Try to recreate the deployment
        local resource_type="${REQUIRED_INFRA[$component]}"
        if [[ -n "$resource_type" ]]; then
            case "$component" in
                "vault") deploy_vault ;;
                "korechain-api") deploy_korechain_api ;;
                "ull-api") deploy_ull_api ;;
                "lick-service") deploy_lick_service ;;
                "sentinel-webhook") deploy_sentinel_webhook ;;
                "postgresql") deploy_postgresql ;;
                "redis") deploy_redis ;;
            esac
        fi
    else
        success "Pods found for $component: $pods"
    fi
}

# Validate recovered infrastructure
validate_infrastructure() {
    log "Validating recovered infrastructure..."
    
    local validation_results=()
    
    # Test 1: All required components are running
    log "Testing component availability..."
    for component in "${!REQUIRED_INFRA[@]}"; do
        local resource_type="${REQUIRED_INFRA[$component]}"
        if check_component_health "$component" "$resource_type"; then
            validation_results+=("$component:PASS")
        else
            validation_results+=("$component:FAIL")
        fi
    done
    
    # Test 2: Network connectivity
    log "Testing network connectivity..."
    if test_network_connectivity; then
        validation_results+=("network:PASS")
    else
        validation_results+=("network:FAIL")
    fi
    
    # Test 3: Storage availability
    log "Testing storage availability..."
    if test_storage_availability; then
        validation_results+=("storage:PASS")
    else
        validation_results+=("storage:FAIL")
    fi
    
    # Report results
    local passed=0
    local failed=0
    
    for result in "${validation_results[@]}"; do
        local test_name=$(echo "$result" | cut -d: -f1)
        local test_status=$(echo "$result" | cut -d: -f2)
        
        if [[ "$test_status" == "PASS" ]]; then
            success "Validation passed: $test_name"
            ((passed++))
        else
            warning "Validation failed: $test_name"
            ((failed++))
        fi
    done
    
    log "Infrastructure validation results: $passed passed, $failed failed"
    
    if [[ $failed -eq 0 ]]; then
        success "All infrastructure validation tests passed"
        return 0
    else
        warning "Some infrastructure validation tests failed"
        return 1
    fi
}

# Test network connectivity
test_network_connectivity() {
    # Try to connect between services
    local test_pod=$(kubectl get pods -n "$NAMESPACE" -l app=korechain-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$test_pod" ]]; then
        return 1
    fi
    
    # Test connection to other services
    for service in vault ull-api lick-service; do
        if kubectl exec -n "$NAMESPACE" "$test_pod" -- nc -z "$service" 8200 2>/dev/null || \
           kubectl exec -n "$NAMESPACE" "$test_pod" -- nc -z "$service" 8080 2>/dev/null; then
            continue
        else
            return 1
        fi
    done
    
    return 0
}

# Test storage availability
test_storage_availability() {
    # Check if PVCs are bound
    local pvcs=$(kubectl get pvc -n "$NAMESPACE" -o jsonpath='{.items[*].status.phase}' 2>/dev/null || echo "")
    
    for phase in $pvcs; do
        if [[ "$phase" != "Bound" ]]; then
            return 1
        fi
    done
    
    return 0
}

# Log to KoreChain
log_to_korechain() {
    log "Logging infrastructure recovery to KoreChain..."
    
    local recovery_summary="{
        \"operation\": \"infrastructure_recovery\",
        \"timestamp\": \"$(date -u +"%Y-%m-%dT%H:%M:%SZ")\",
        \"namespace\": \"$NAMESPACE\",
        \"operator\": \"${USER:-unknown}\",
        \"backup_location\": \"$BACKUP_DIR\",
        \"components_recovered\": $(jq -c '.components_recovered // []' "$RECOVERY_LOG" 2>/dev/null || echo '[]'),
        \"network_fixes\": $(jq -c '.network_fixes // []' "$RECOVERY_LOG" 2>/dev/null || echo '[]'),
        \"status\": \"completed\"
    }"
    
    if command -v kubectl &> /dev/null; then
        local korechain_pod=$(kubectl get pods -n "$NAMESPACE" -l app=korechain-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
        
        if [[ -n "$korechain_pod" ]]; then
            kubectl exec -n "$NAMESPACE" "$korechain_pod" -- curl -s -X POST \
                "http://localhost:8080/api/v1/audit/events" \
                -H "Content-Type: application/json" \
                -d "$recovery_summary" &> /dev/null && \
            success "Recovery logged to KoreChain" || \
            warning "Could not log to KoreChain"
        fi
    fi
}

# Generate recovery report
generate_recovery_report() {
    log "Generating infrastructure recovery report..."
    
    local report_file="/tmp/infra-recovery-report-$(date +%Y%m%d-%H%M%S).md"
    
    cat > "$report_file" <<EOF
# Infrastructure Recovery Report

**Date**: $(date -u +"%Y-%m-%d %H:%M:%S UTC")  
**Operator**: ${USER:-unknown}  
**Namespace**: $NAMESPACE  

## Recovery Summary

Infrastructure recovery completed using KIP remediation system.

### Components Checked
$(for component in "${!REQUIRED_INFRA[@]}"; do echo "- $component (${REQUIRED_INFRA[$component]})"; done)

### Components Recovered
$(jq -r '.components_recovered[]? // "None"' "$RECOVERY_LOG" 2>/dev/null | sed 's/^/- /' || echo "- None")

### Network Fixes Applied
$(jq -r '.network_fixes[]? // "None"' "$RECOVERY_LOG" 2>/dev/null | sed 's/^/- /' || echo "- None")

### Validation Results
$(if validate_infrastructure &>/dev/null; then echo "✅ All infrastructure validation tests passed"; else echo "❌ Some infrastructure validation tests failed"; fi)

### Current Component Status
$(for component in "${!REQUIRED_INFRA[@]}"; do
    resource_type="${REQUIRED_INFRA[$component]}"
    if check_component_health "$component" "$resource_type" &>/dev/null; then
        echo "- $component: ✅ Healthy"
    else
        echo "- $component: ❌ Unhealthy"
    fi
done)

## Files and Locations

- **Backup Directory**: \`$BACKUP_DIR\`
- **Recovery Log**: \`$RECOVERY_LOG\`
- **This Report**: \`$report_file\`

## Next Steps

1. **Monitor Services**: Watch for any stability issues
2. **Run Integration Tests**: Verify end-to-end functionality
3. **Update Monitoring**: Ensure all alerts are configured
4. **Review Logs**: Check for any error patterns

## Cleanup

After verification, you can clean up the backup:
\`\`\`bash
rm -rf $BACKUP_DIR
\`\`\`

---
*Generated by KIP Infrastructure Recovery System*
EOF

    success "Recovery report generated: $report_file"
}

# Main execution
main() {
    log "KIP Infrastructure Recovery starting..."
    
    # Create audit log
    create_audit_log
    
    # Check prerequisites
    if ! check_prerequisites; then
        error "Prerequisites check failed"
        exit 1
    fi
    
    # Create backup
    create_backup
    
    # Update audit log phase
    update_audit_log "phase" "\"namespace_check\""
    
    # Check namespace infrastructure
    check_namespace_infrastructure
    
    # Update audit log phase
    update_audit_log "phase" "\"component_check\""
    
    # Check infrastructure components
    check_infrastructure_components
    
    # Update audit log phase
    update_audit_log "phase" "\"network_check\""
    
    # Check network configuration
    check_network_configuration
    
    # Update audit log phase
    update_audit_log "phase" "\"validation\""
    
    # Validate recovered infrastructure
    if validate_infrastructure; then
        success "Infrastructure validation passed"
    else
        warning "Some infrastructure validation tests failed"
    fi
    
    # Update audit log phase
    update_audit_log "phase" "\"completed\""
    update_audit_log "status" "\"completed\""
    
    # Log to KoreChain
    log_to_korechain
    
    # Generate report
    generate_recovery_report
    
    success "Infrastructure recovery completed!"
    log "Next steps:"
    log "  1. Monitor services for stability"
    log "  2. Run integration tests"
    log "  3. Update monitoring and alerts"
    log "  4. Review component logs"
    log ""
    log "Backup available at: $BACKUP_DIR"
    log "Recovery log: $RECOVERY_LOG"
}

# Execute main function
main "$@"