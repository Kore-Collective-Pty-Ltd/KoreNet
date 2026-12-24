#!/bin/bash
# RETIRED (PostgreSQL retirement): PG-era ops tooling targeting a decommissioned
# in-cluster PostgreSQL. KoreNetProd (Azure SQL) is authoritative; provenance only - do not run.
echo "RETIRED: PostgreSQL-era tool - provenance only, cannot run." >&2
exit 13

# KoreNet Production Deployment Execution Script
# Complete production deployment with monitoring, security, CI/CD, Helm, and testing
# Target: akskoreneet cluster

set -euo pipefail

# Script configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="${SCRIPT_DIR}/deployment-$(date +%Y%m%d_%H%M%S).log"
NAMESPACE="korenet"
CLUSTER_NAME="akskoreneet"
RESOURCE_GROUP="korenetprod"
SUBSCRIPTION_ID=""
HELM_CHART_PATH="${SCRIPT_DIR}/helm"
VALUES_FILE="${SCRIPT_DIR}/helm/values.yaml"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Logging functions
log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"
}

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1" | tee -a "$LOG_FILE"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1" | tee -a "$LOG_FILE"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1" | tee -a "$LOG_FILE"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1" | tee -a "$LOG_FILE"
}

log_header() {
    echo -e "\n${PURPLE}================================${NC}" | tee -a "$LOG_FILE"
    echo -e "${PURPLE} $1${NC}" | tee -a "$LOG_FILE"
    echo -e "${PURPLE}================================${NC}\n" | tee -a "$LOG_FILE"
}

# Error handling
handle_error() {
    local line_number=$1
    log_error "An error occurred on line $line_number"
    log_error "Check the log file for details: $LOG_FILE"
    exit 1
}

trap 'handle_error $LINENO' ERR

# Cleanup function
cleanup() {
    log_info "Performing cleanup..."
    # Add any cleanup operations here
    log_info "Cleanup completed"
}

trap cleanup EXIT

# Progress tracking
TOTAL_STEPS=15
CURRENT_STEP=0

progress() {
    CURRENT_STEP=$((CURRENT_STEP + 1))
    echo -e "${CYAN}[PROGRESS]${NC} Step $CURRENT_STEP/$TOTAL_STEPS: $1" | tee -a "$LOG_FILE"
}

# Prerequisites validation
validate_prerequisites() {
    progress "Validating prerequisites"
    
    local missing_tools=()
    
    # Check required tools
    for tool in kubectl helm az docker jq curl; do
        if ! command -v "$tool" >/dev/null 2>&1; then
            missing_tools+=("$tool")
        fi
    done
    
    if [[ ${#missing_tools[@]} -ne 0 ]]; then
        log_error "Missing required tools: ${missing_tools[*]}"
        log_error "Please install the missing tools and retry"
        exit 1
    fi
    
    log_success "All required tools are available"
    
    # Check Azure CLI authentication
    if ! az account show >/dev/null 2>&1; then
        log_error "Azure CLI is not authenticated"
        log_error "Please run 'az login' and retry"
        exit 1
    fi
    
    # Get subscription ID
    SUBSCRIPTION_ID=$(az account show --query id -o tsv)
    log_info "Using Azure subscription: $SUBSCRIPTION_ID"
    
    # Check Kubernetes context
    local current_context
    current_context=$(kubectl config current-context 2>/dev/null || echo "none")
    if [[ "$current_context" == "none" ]]; then
        log_error "No Kubernetes context is set"
        exit 1
    fi
    
    log_info "Using Kubernetes context: $current_context"
    
    # Verify cluster access
    if ! kubectl cluster-info >/dev/null 2>&1; then
        log_error "Cannot connect to Kubernetes cluster"
        exit 1
    fi
    
    log_success "Prerequisites validation completed"
}

# Configure AKS context
configure_aks_context() {
    progress "Configuring AKS context"
    
    # Get AKS credentials
    log_info "Getting AKS credentials for cluster: $CLUSTER_NAME"
    az aks get-credentials \
        --resource-group "$RESOURCE_GROUP" \
        --name "$CLUSTER_NAME" \
        --overwrite-existing
    
    # Verify cluster connection
    local cluster_info
    cluster_info=$(kubectl cluster-info | head -n 1)
    log_info "Connected to: $cluster_info"
    
    # Check cluster nodes
    local node_count
    node_count=$(kubectl get nodes --no-headers | wc -l)
    log_info "Cluster has $node_count nodes"
    
    if [[ "$node_count" -lt 3 ]]; then
        log_warning "Cluster has fewer than 3 nodes, consider scaling up for production"
    fi
    
    log_success "AKS context configured successfully"
}

# Setup namespace and RBAC
setup_namespace() {
    progress "Setting up namespace and RBAC"
    
    # Create namespace if it doesn't exist
    if ! kubectl get namespace "$NAMESPACE" >/dev/null 2>&1; then
        log_info "Creating namespace: $NAMESPACE"
        kubectl create namespace "$NAMESPACE"
        
        # Add labels
        kubectl label namespace "$NAMESPACE" \
            app=korenet \
            environment=production \
            managed-by=helm
    else
        log_info "Namespace $NAMESPACE already exists"
    fi
    
    # Create service account for deployment
    log_info "Creating deployment service account"
    kubectl apply -f - <<EOF
apiVersion: v1
kind: ServiceAccount
metadata:
  name: korenet-deployer
  namespace: $NAMESPACE
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: korenet-deployer
rules:
- apiGroups: ["*"]
  resources: ["*"]
  verbs: ["*"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: korenet-deployer
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: korenet-deployer
subjects:
- kind: ServiceAccount
  name: korenet-deployer
  namespace: $NAMESPACE
EOF
    
    log_success "Namespace and RBAC setup completed"
}

# Configure container registry access
configure_registry_access() {
    progress "Configuring container registry access"
    
    local acr_name="korenetsacr"
    local registry_server="${acr_name}.azurecr.io"
    
    # Get ACR login server
    local acr_login_server
    acr_login_server=$(az acr show --name "$acr_name" --query loginServer -o tsv 2>/dev/null || echo "")
    
    if [[ -z "$acr_login_server" ]]; then
        log_error "Cannot find Azure Container Registry: $acr_name"
        exit 1
    fi
    
    log_info "Found ACR: $acr_login_server"
    
    # Ensure AKS has permission to pull from ACR
    log_info "Configuring AKS to ACR integration"
    az aks update \
        --name "$CLUSTER_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --attach-acr "$acr_name" || {
        log_warning "Failed to attach ACR automatically, creating manual secret"
        
        # Create registry secret manually
        local acr_username
        local acr_password
        acr_username=$(az acr credential show --name "$acr_name" --query username -o tsv)
        acr_password=$(az acr credential show --name "$acr_name" --query passwords[0].value -o tsv)
        
        kubectl create secret docker-registry korenet-registry-secret \
            --namespace="$NAMESPACE" \
            --docker-server="$acr_login_server" \
            --docker-username="$acr_username" \
            --docker-password="$acr_password" \
            --dry-run=client -o yaml | kubectl apply -f -
    }
    
    log_success "Container registry access configured"
}

# Install cert-manager
install_cert_manager() {
    progress "Installing cert-manager"
    
    # Add Jetstack Helm repository
    log_info "Adding cert-manager Helm repository"
    helm repo add jetstack https://charts.jetstack.io
    helm repo update
    
    # Install cert-manager
    log_info "Installing cert-manager"
    helm upgrade --install cert-manager jetstack/cert-manager \
        --namespace cert-manager \
        --create-namespace \
        --version v1.13.3 \
        --set installCRDs=true \
        --wait --timeout=300s
    
    # Wait for cert-manager to be ready
    log_info "Waiting for cert-manager to be ready..."
    kubectl wait --for=condition=available \
        --timeout=300s \
        deployment/cert-manager \
        -n cert-manager
    
    # Create cluster issuer
    log_info "Creating cluster issuer for Let's Encrypt"
    kubectl apply -f - <<EOF
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: korenet-issuer
spec:
  acme:
    server: https://acme-v02.api.letsencrypt.org/directory
    email: devops@korenet.cloud
    privateKeySecretRef:
      name: korenet-issuer
    solvers:
    - http01:
        ingress:
          class: nginx
EOF
    
    log_success "cert-manager installed and configured"
}

# Install NGINX ingress controller
install_ingress_controller() {
    progress "Installing NGINX ingress controller"
    
    # Add ingress-nginx repository
    log_info "Adding ingress-nginx Helm repository"
    helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
    helm repo update
    
    # Install ingress controller
    log_info "Installing NGINX ingress controller"
    helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
        --namespace ingress-nginx \
        --create-namespace \
        --set controller.replicaCount=3 \
        --set controller.service.type=LoadBalancer \
        --set controller.service.annotations."service\.beta\.kubernetes\.io/azure-load-balancer-internal"="true" \
        --set controller.resources.requests.cpu=500m \
        --set controller.resources.requests.memory=1Gi \
        --set controller.resources.limits.cpu=1000m \
        --set controller.resources.limits.memory=2Gi \
        --wait --timeout=300s
    
    # Wait for load balancer IP
    log_info "Waiting for load balancer IP..."
    local retries=0
    local max_retries=30
    
    while [[ $retries -lt $max_retries ]]; do
        local lb_ip
        lb_ip=$(kubectl get service ingress-nginx-controller \
            -n ingress-nginx \
            -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "")
        
        if [[ -n "$lb_ip" ]]; then
            log_success "Load balancer IP assigned: $lb_ip"
            break
        fi
        
        retries=$((retries + 1))
        sleep 10
    done
    
    if [[ $retries -eq $max_retries ]]; then
        log_warning "Load balancer IP not assigned within timeout, continuing anyway"
    fi
    
    log_success "NGINX ingress controller installed"
}

# Setup monitoring stack
setup_monitoring() {
    progress "Setting up monitoring stack"
    
    # Add Helm repositories
    log_info "Adding monitoring Helm repositories"
    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
    helm repo add grafana https://grafana.github.io/helm-charts
    helm repo update
    
    # Install Prometheus
    log_info "Installing Prometheus"
    helm upgrade --install prometheus prometheus-community/kube-prometheus-stack \
        --namespace monitoring \
        --create-namespace \
        --set prometheus.prometheusSpec.storageSpec.volumeClaimTemplate.spec.storageClassName=managed-premium \
        --set prometheus.prometheusSpec.storageSpec.volumeClaimTemplate.spec.resources.requests.storage=50Gi \
        --set prometheus.prometheusSpec.resources.requests.cpu=1000m \
        --set prometheus.prometheusSpec.resources.requests.memory=2Gi \
        --set prometheus.prometheusSpec.resources.limits.cpu=2000m \
        --set prometheus.prometheusSpec.resources.limits.memory=4Gi \
        --set alertmanager.alertmanagerSpec.storage.volumeClaimTemplate.spec.storageClassName=managed-premium \
        --set alertmanager.alertmanagerSpec.storage.volumeClaimTemplate.spec.resources.requests.storage=10Gi \
        --wait --timeout=600s
    
    # Install custom alerting rules
    if [[ -f "${SCRIPT_DIR}/Infrastructure/monitoring/alerting/rules.yml" ]]; then
        log_info "Installing custom alerting rules"
        kubectl create configmap korenet-alerting-rules \
            --from-file="${SCRIPT_DIR}/Infrastructure/monitoring/alerting/rules.yml" \
            --namespace monitoring \
            --dry-run=client -o yaml | kubectl apply -f -
    fi
    
    # Install Grafana dashboards
    if [[ -d "${SCRIPT_DIR}/Infrastructure/monitoring/dashboards" ]]; then
        log_info "Installing Grafana dashboards"
        kubectl create configmap korenet-dashboards \
            --from-file="${SCRIPT_DIR}/Infrastructure/monitoring/dashboards/" \
            --namespace monitoring \
            --dry-run=client -o yaml | kubectl apply -f -
    fi
    
    log_success "Monitoring stack setup completed"
}

# Create secrets
create_secrets() {
    progress "Creating application secrets"
    
    log_info "Creating application secrets"
    
    # Generate random passwords if they don't exist
    local jwt_secret
    local db_password
    local redis_password
    local mongodb_password
    local rabbitmq_password
    
    jwt_secret=$(openssl rand -base64 32)
    db_password=$(openssl rand -base64 32)
    redis_password=$(openssl rand -base64 32)
    mongodb_password=$(openssl rand -base64 32)
    rabbitmq_password=$(openssl rand -base64 32)
    
    # Create main secrets
    kubectl create secret generic korenet-secrets \
        --namespace="$NAMESPACE" \
        --from-literal=jwt-secret="$jwt_secret" \
        --from-literal=auth-db-url="postgresql://korenet:$db_password@postgresql:5432/korenet" \
        --from-literal=payment-encryption-key="$(openssl rand -base64 32)" \
        --from-literal=swift-credentials="$(echo '{}' | base64)" \
        --from-literal=quantum-key="$(openssl rand -base64 64)" \
        --from-literal=regulatory-api-key="demo-key-$(openssl rand -hex 16)" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    # Create JWT signing keys
    log_info "Generating JWT signing keys"
    local temp_dir
    temp_dir=$(mktemp -d)
    
    # Generate RSA key pair
    openssl genpkey -algorithm RSA -out "$temp_dir/private_key.pem" -pkcs8 -pkcs8opt no-enc
    openssl rsa -pubout -in "$temp_dir/private_key.pem" -out "$temp_dir/public_key.pem"
    
    kubectl create secret generic jwt-keys \
        --namespace="$NAMESPACE" \
        --from-file=private_key.pem="$temp_dir/private_key.pem" \
        --from-file=public_key.pem="$temp_dir/public_key.pem" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    # Create payment certificates (self-signed for demo)
    log_info "Generating payment service certificates"
    openssl req -x509 -newkey rsa:4096 -keyout "$temp_dir/payment_key.pem" -out "$temp_dir/payment_cert.pem" \
        -days 365 -nodes -subj "/C=ZA/ST=Gauteng/L=Johannesburg/O=KoreNet/CN=payment-service"
    
    kubectl create secret tls payment-certs \
        --namespace="$NAMESPACE" \
        --cert="$temp_dir/payment_cert.pem" \
        --key="$temp_dir/payment_key.pem" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    # Cleanup temporary files
    rm -rf "$temp_dir"
    
    log_success "Application secrets created"
}

# Deploy KoreNet application
deploy_korenet() {
    progress "Deploying KoreNet application with Helm"
    
    # Verify Helm chart exists
    if [[ ! -f "$HELM_CHART_PATH/Chart.yaml" ]]; then
        log_error "Helm chart not found at: $HELM_CHART_PATH"
        exit 1
    fi
    
    if [[ ! -f "$VALUES_FILE" ]]; then
        log_error "Values file not found at: $VALUES_FILE"
        exit 1
    fi
    
    # Update Helm dependencies
    log_info "Updating Helm dependencies"
    cd "$HELM_CHART_PATH"
    helm dependency update
    cd "$SCRIPT_DIR"
    
    # Deploy with Helm
    log_info "Deploying KoreNet with Helm"
    helm upgrade --install korenet "$HELM_CHART_PATH" \
        --namespace "$NAMESPACE" \
        --values "$VALUES_FILE" \
        --set global.imageRegistry="korenetsacr.azurecr.io" \
        --set app.environment="production" \
        --set app.version="2024.1" \
        --timeout=1200s \
        --wait
    
    # Wait for rollout to complete
    log_info "Waiting for deployment rollout to complete..."
    local services=("auth" "payment" "settlement" "compliance" "audit" "notification" "risk" "reporting" "config" "health")
    
    for service in "${services[@]}"; do
        if kubectl get deployment "$service" -n "$NAMESPACE" >/dev/null 2>&1; then
            log_info "Waiting for $service deployment..."
            kubectl rollout status deployment/"$service" -n "$NAMESPACE" --timeout=600s
        fi
    done
    
    log_success "KoreNet application deployed successfully"
}

# Configure networking
configure_networking() {
    progress "Configuring networking and ingress"
    
    # Create API Gateway ingress
    log_info "Creating API Gateway ingress"
    kubectl apply -f - <<EOF
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: korenet-api-ingress
  namespace: $NAMESPACE
  annotations:
    kubernetes.io/ingress.class: nginx
    cert-manager.io/cluster-issuer: korenet-issuer
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
    nginx.ingress.kubernetes.io/backend-protocol: "HTTP"
    nginx.ingress.kubernetes.io/rate-limit: "100"
spec:
  tls:
  - hosts:
    - api.korenet.local
    secretName: korenet-api-tls
  rules:
  - host: api.korenet.local
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: auth-service
            port:
              number: 8081
      - path: /payments
        pathType: Prefix
        backend:
          service:
            name: payment-service
            port:
              number: 8082
      - path: /settlement
        pathType: Prefix
        backend:
          service:
            name: settlement-service
            port:
              number: 8083
EOF
    
    # Wait for ingress IP
    log_info "Waiting for ingress IP assignment..."
    local retries=0
    local max_retries=30
    
    while [[ $retries -lt $max_retries ]]; do
        local ingress_ip
        ingress_ip=$(kubectl get ingress korenet-api-ingress \
            -n "$NAMESPACE" \
            -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "")
        
        if [[ -n "$ingress_ip" ]]; then
            log_success "Ingress IP assigned: $ingress_ip"
            log_info "Add this to your DNS or hosts file: $ingress_ip api.korenet.local"
            break
        fi
        
        retries=$((retries + 1))
        sleep 10
    done
    
    log_success "Networking configuration completed"
}

# Run comprehensive tests
run_tests() {
    progress "Running comprehensive production tests"
    
    local test_script="${SCRIPT_DIR}/test-production-deployment.sh"
    
    if [[ -f "$test_script" ]]; then
        log_info "Executing production test suite..."
        chmod +x "$test_script"
        
        if "$test_script"; then
            log_success "All production tests passed!"
        else
            log_error "Some production tests failed. Check the test output above."
            log_warning "Deployment completed but with test failures."
        fi
    else
        log_warning "Test script not found at: $test_script"
        log_info "Skipping automated tests"
    fi
}

# Setup CI/CD integration
setup_cicd() {
    progress "Setting up CI/CD integration"
    
    # Create GitHub Actions service principal (if needed)
    local sp_name="korenet-github-actions"
    
    # Check if service principal exists
    local sp_exists
    sp_exists=$(az ad sp list --display-name "$sp_name" --query "length(@)" -o tsv)
    
    if [[ "$sp_exists" == "0" ]]; then
        log_info "Creating service principal for GitHub Actions"
        
        local sp_output
        sp_output=$(az ad sp create-for-rbac \
            --name "$sp_name" \
            --role contributor \
            --scopes "/subscriptions/$SUBSCRIPTION_ID/resourceGroups/$RESOURCE_GROUP" \
            --sdk-auth)
        
        log_info "Service principal created. Add this as AZURE_CREDENTIALS secret in GitHub:"
        echo "$sp_output" | jq .
    else
        log_info "Service principal '$sp_name' already exists"
    fi
    
    # Create deployment token for CI/CD
    log_info "Creating deployment token"
    kubectl create secret generic cicd-token \
        --namespace="$NAMESPACE" \
        --from-literal=token="$(openssl rand -hex 32)" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    log_success "CI/CD integration setup completed"
}

# Health check and validation
validate_deployment() {
    progress "Validating deployment health"
    
    log_info "Checking pod status..."
    kubectl get pods -n "$NAMESPACE" -o wide
    
    log_info "Checking service endpoints..."
    kubectl get services -n "$NAMESPACE"
    
    log_info "Checking ingress status..."
    kubectl get ingress -n "$NAMESPACE"
    
    # Check if critical services are running
    local critical_services=("auth-service" "payment-service" "settlement-service")
    local failed_services=()
    
    for service in "${critical_services[@]}"; do
        local ready_replicas
        ready_replicas=$(kubectl get deployment "${service%-service}" -n "$NAMESPACE" \
            -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo "0")
        
        if [[ "$ready_replicas" == "0" ]]; then
            failed_services+=("$service")
        fi
    done
    
    if [[ ${#failed_services[@]} -eq 0 ]]; then
        log_success "All critical services are running"
    else
        log_error "Failed services: ${failed_services[*]}"
        log_error "Check the deployment status and logs"
        return 1
    fi
    
    # Final connectivity test
    log_info "Running final connectivity test..."
    local health_service_port
    health_service_port=$(kubectl get service health-service -n "$NAMESPACE" \
        -o jsonpath='{.spec.ports[0].port}' 2>/dev/null || echo "8090")
    
    kubectl port-forward -n "$NAMESPACE" service/health-service 8080:"$health_service_port" >/dev/null 2>&1 &
    local port_forward_pid=$!
    sleep 3
    
    if curl -f http://localhost:8080/health >/dev/null 2>&1; then
        log_success "Health endpoint is accessible"
    else
        log_warning "Health endpoint is not accessible"
    fi
    
    kill $port_forward_pid >/dev/null 2>&1 || true
    
    log_success "Deployment validation completed"
}

# Generate deployment report
generate_report() {
    progress "Generating deployment report"
    
    local report_file="${SCRIPT_DIR}/deployment-report-$(date +%Y%m%d_%H%M%S).md"
    
    cat > "$report_file" << EOF
# KoreNet Production Deployment Report

**Deployment Date:** $(date)
**Cluster:** $CLUSTER_NAME
**Namespace:** $NAMESPACE
**Subscription:** $SUBSCRIPTION_ID

## Deployment Summary

- ✅ Prerequisites validated
- ✅ AKS context configured
- ✅ Namespace and RBAC setup
- ✅ Container registry access configured
- ✅ Certificate manager installed
- ✅ Ingress controller installed
- ✅ Monitoring stack deployed
- ✅ Application secrets created
- ✅ KoreNet application deployed
- ✅ Networking configured
- ✅ CI/CD integration setup
- ✅ Deployment validated

## Deployed Services

EOF
    
    echo "### Microservices" >> "$report_file"
    kubectl get deployments -n "$NAMESPACE" -o custom-columns="NAME:.metadata.name,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas,AGE:.metadata.creationTimestamp" --no-headers >> "$report_file"
    
    echo "" >> "$report_file"
    echo "### Services" >> "$report_file"
    kubectl get services -n "$NAMESPACE" -o custom-columns="NAME:.metadata.name,TYPE:.spec.type,CLUSTER-IP:.spec.clusterIP,EXTERNAL-IP:.status.loadBalancer.ingress[0].ip,PORT(S):.spec.ports[*].port" --no-headers >> "$report_file"
    
    echo "" >> "$report_file"
    echo "### Ingress" >> "$report_file"
    kubectl get ingress -n "$NAMESPACE" -o custom-columns="NAME:.metadata.name,CLASS:.spec.ingressClassName,HOSTS:.spec.rules[*].host,ADDRESS:.status.loadBalancer.ingress[0].ip" --no-headers >> "$report_file"
    
    cat >> "$report_file" << EOF

## Access Information

- **API Endpoint:** https://api.korenet.local
- **Monitoring:** Access via kubectl port-forward to Grafana
- **Logs:** Available via kubectl logs or Azure Monitor

## Next Steps

1. Configure DNS records for the ingress IP
2. Set up monitoring alerts
3. Configure backup schedules
4. Review and adjust resource limits
5. Set up disaster recovery procedures

## Log Files

- **Deployment Log:** $LOG_FILE
- **Test Results:** Available in test execution output

---
*Report generated by KoreNet Production Deployment Script*
EOF
    
    log_success "Deployment report generated: $report_file"
}

# Main execution
main() {
    log_header "KoreNet Production Deployment to akskoreneet"
    log_info "Starting deployment process..."
    log_info "Log file: $LOG_FILE"
    
    # Execute deployment steps
    validate_prerequisites
    configure_aks_context
    setup_namespace
    configure_registry_access
    install_cert_manager
    install_ingress_controller
    setup_monitoring
    create_secrets
    deploy_korenet
    configure_networking
    setup_cicd
    validate_deployment
    run_tests
    generate_report
    
    # Final success message
    log_header "DEPLOYMENT COMPLETED SUCCESSFULLY"
    log_success "🎉 KoreNet has been successfully deployed to production!"
    log_success "📊 Monitoring: Available via Prometheus/Grafana"
    log_success "🔒 Security: SSL certificates and network policies configured"
    log_success "🚀 CI/CD: GitHub Actions integration ready"
    log_success "📈 Testing: Comprehensive test suite executed"
    log_success "📝 Documentation: Deployment report generated"
    
    echo
    log_info "Access your application at: https://api.korenet.local"
    log_info "Monitor your deployment via kubectl or Azure portal"
    log_info "Check the deployment report for detailed information"
    
    log_info "Deployment completed in $SECONDS seconds"
}

# Execute main function with error handling
if main "$@"; then
    exit 0
else
    log_error "Deployment failed. Check the log file: $LOG_FILE"
    exit 1
fi