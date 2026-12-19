#!/bin/bash
# KoreNet Production Deployment Script for AKS
# Version: 1.0
# Description: Comprehensive production deployment with security, monitoring, and testing

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
CLUSTER_NAME="${CLUSTER_NAME:-akskoreneet}"
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
NAMESPACE="${NAMESPACE:-korenet}"
MONITORING_NAMESPACE="${MONITORING_NAMESPACE:-monitoring}"
CHART_PATH="${PROJECT_ROOT}/Infrastructure/helm/korenet-umbrella"
RELEASE_NAME="${RELEASE_NAME:-korenet-production}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
DEPLOYMENT_MODE="${DEPLOYMENT_MODE:-production}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_header() {
    echo -e "${BLUE}===================================================="
    echo -e "$1"
    echo -e "====================================================${NC}"
}

# Error handling
error_exit() {
    log_error "$1"
    exit 1
}

# Check prerequisites
check_prerequisites() {
    log_header "Checking Prerequisites"
    
    # Check required tools
    for tool in kubectl helm az jq curl; do
        if ! command -v $tool &> /dev/null; then
            error_exit "$tool is required but not installed"
        fi
        log_info "$tool: ✓"
    done
    
    # Check Azure CLI login
    if ! az account show &> /dev/null; then
        error_exit "Please login to Azure CLI: az login"
    fi
    
    # Check kubectl context
    if ! kubectl cluster-info &> /dev/null; then
        log_warn "Setting AKS context..."
        az aks get-credentials --resource-group "$RESOURCE_GROUP" --name "$CLUSTER_NAME"
    fi
    
    # Verify cluster access
    if ! kubectl get nodes &> /dev/null; then
        error_exit "Cannot access Kubernetes cluster. Please check your credentials."
    fi
    
    local node_count=$(kubectl get nodes --no-headers | wc -l)
    log_info "Connected to cluster '$CLUSTER_NAME' with $node_count nodes"
}

# Install prerequisites
install_prerequisites() {
    log_header "Installing Prerequisites"
    
    # Add Helm repositories
    log_info "Adding Helm repositories..."
    helm repo add bitnami https://charts.bitnami.com/bitnami
    helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
    helm repo add jetstack https://charts.jetstack.io
    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
    helm repo add grafana https://grafana.github.io/helm-charts
    helm repo update
    
    # Create namespaces
    log_info "Creating namespaces..."
    kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
    kubectl create namespace "$MONITORING_NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
    kubectl create namespace cert-manager --dry-run=client -o yaml | kubectl apply -f -
    kubectl create namespace ingress-nginx --dry-run=client -o yaml | kubectl apply -f -
    
    # Install cert-manager
    log_info "Installing cert-manager..."
    if ! kubectl get deployment cert-manager -n cert-manager 2>/dev/null; then
        helm install cert-manager jetstack/cert-manager \
            --namespace cert-manager \
            --set installCRDs=true \
            --set prometheus.enabled=true \
            --wait --timeout=5m
    else
        log_info "cert-manager already installed"
    fi
    
    # Install ingress-nginx
    log_info "Installing ingress-nginx..."
    if ! kubectl get deployment ingress-nginx-controller -n ingress-nginx 2>/dev/null; then
        helm install ingress-nginx ingress-nginx/ingress-nginx \
            --namespace ingress-nginx \
            --set controller.service.type=LoadBalancer \
            --set controller.metrics.enabled=true \
            --set 'controller.podAnnotations.prometheus\.io/scrape=true' \
            --set 'controller.podAnnotations.prometheus\.io/port=10254' \
            --wait --timeout=10m
    else
        log_info "ingress-nginx already installed"
    fi
    
    # Wait for external IP
    log_info "Waiting for external IP assignment..."
    local timeout=300
    while [[ $timeout -gt 0 ]]; do
        EXTERNAL_IP=$(kubectl get svc ingress-nginx-controller -n ingress-nginx -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "")
        if [[ -n "$EXTERNAL_IP" && "$EXTERNAL_IP" != "null" ]]; then
            log_info "External IP assigned: $EXTERNAL_IP"
            break
        fi
        sleep 10
        ((timeout-=10))
    done
    
    if [[ -z "$EXTERNAL_IP" || "$EXTERNAL_IP" == "null" ]]; then
        log_warn "External IP not yet assigned, continuing anyway"
    fi
}

# Install monitoring stack
install_monitoring() {
    log_header "Installing Monitoring Stack"
    
    if ! kubectl get deployment prometheus-kube-prometheus-prometheus -n "$MONITORING_NAMESPACE" 2>/dev/null; then
        log_info "Installing kube-prometheus-stack..."
        helm install prometheus prometheus-community/kube-prometheus-stack \
            --namespace "$MONITORING_NAMESPACE" \
            --set prometheus.prometheusSpec.storageSpec.volumeClaimTemplate.spec.resources.requests.storage=50Gi \
            --set prometheus.prometheusSpec.retention=30d \
            --set grafana.persistence.enabled=true \
            --set grafana.persistence.size=10Gi \
<<<<<<< origin/main
            --set grafana.adminPassword=admin123 \
=======
            --set grafana.adminPassword="${GRAFANA_ADMIN_PASSWORD:?GRAFANA_ADMIN_PASSWORD must be set from Key Vault}" \
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            --wait --timeout=10m
        log_info "Monitoring stack installed successfully"
    else
        log_info "Monitoring stack already installed"
    fi
}

# Configure DNS and certificates
configure_certificates() {
    log_header "Configuring Certificates"
    
    # Create ClusterIssuer for Let's Encrypt
    cat <<EOF | kubectl apply -f -
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: letsencrypt-prod
spec:
  acme:
    server: https://acme-v02.api.letsencrypt.org/directory
    email: admin@korecollective.korenet.cloud
    privateKeySecretRef:
      name: letsencrypt-prod
    solvers:
    - http01:
        ingress:
          class: nginx
EOF
    
    log_info "ClusterIssuer configured for automatic certificate management"
}

# Deploy secrets
deploy_secrets() {
    log_header "Deploying Secrets"
    
    # W26 credential scrub: NO literal secrets. Every value must come from the
    # environment (sourced from Azure Key Vault / secret manager) — the script
    # fails closed when any required variable is unset.
    : "${KORENET_JWT_SECRET:?required}"
    : "${KORENET_PG_CONNECTION_STRING:?required}"
    : "${KORENET_REDIS_PASSWORD:?required}"
    : "${KORENET_RABBITMQ_PASSWORD:?required}"
    : "${KORENET_PAYLOCKX_API_KEY:?required}"
    : "${KORENET_ENCRYPTION_KEY:?required}"
    : "${BITCOIN_RPC_USER:?required}"
    : "${BITCOIN_RPC_PASSWORD:?required}"
    kubectl create secret generic korenet-secrets \
        --namespace "$NAMESPACE" \
        --from-literal=jwt-secret="$KORENET_JWT_SECRET" \
        --from-literal=postgres-connection-string="$KORENET_PG_CONNECTION_STRING" \
        --from-literal=redis-password="$KORENET_REDIS_PASSWORD" \
        --from-literal=rabbitmq-password="$KORENET_RABBITMQ_PASSWORD" \
        --from-literal=paylockx-api-key="$KORENET_PAYLOCKX_API_KEY" \
        --from-literal=encryption-key="$KORENET_ENCRYPTION_KEY" \
        --from-literal=blockchain-rpc-url="http://bitcoin-node:8332" \
        --from-literal=bitcoin-rpc-user="$BITCOIN_RPC_USER" \
        --from-literal=bitcoin-rpc-password="$BITCOIN_RPC_PASSWORD" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    log_info "Secrets deployed successfully"
}

# Validate Helm chart
validate_helm_chart() {
    log_header "Validating Helm Chart"
    
    cd "$CHART_PATH"
    
    # Update dependencies
    log_info "Updating Helm dependencies..."
    helm dependency update
    
    # Lint chart
    log_info "Linting Helm chart..."
    helm lint .
    
    # Template validation
    log_info "Validating Helm templates..."
    helm template "$RELEASE_NAME" . \
        --values prod-values-akskoreneet.yaml \
        --set global.imageTag="$IMAGE_TAG" \
        --validate > /tmp/korenet-manifests.yaml
    
    log_info "Helm chart validation completed"
}

# Deploy application
deploy_application() {
    log_header "Deploying KoreNet Application"
    
    cd "$CHART_PATH"
    
    case "$DEPLOYMENT_MODE" in
        production)
            log_info "Deploying in production mode..."
            helm upgrade --install "$RELEASE_NAME" . \
                --namespace "$NAMESPACE" \
                --values prod-values-akskoreneet.yaml \
                --set global.imageTag="$IMAGE_TAG" \
                --set global.env="Production" \
                --set global.blockchainMode="PRODUCTION" \
                --set monitoring.enabled=true \
                --set bitcoin-node.enabled=true \
                --set bitcoin-node.persistence.size=16384Gi \
                --set bitcoin-node.persistence.storageClass=managed-csi-premium \
                --atomic --wait --timeout=30m
            ;;
        canary)
            log_info "Deploying in canary mode..."
            helm upgrade --install "${RELEASE_NAME}-canary" . \
                --namespace "$NAMESPACE" \
                --values prod-values-akskoreneet.yaml \
                --set global.imageTag="$IMAGE_TAG" \
                --set replicaCount=1 \
                --set canary.enabled=true \
                --set canary.weight=10 \
                --atomic --wait --timeout=20m
            ;;
        *)
            error_exit "Unknown deployment mode: $DEPLOYMENT_MODE"
            ;;
    esac
    
    log_info "Application deployed successfully"
}

# Post-deployment verification
verify_deployment() {
    log_header "Verifying Deployment"
    
    # Wait for deployments
    log_info "Waiting for deployments to be ready..."
    kubectl wait --for=condition=available --timeout=600s deployment/korenet-api -n "$NAMESPACE" || log_warn "korenet-api deployment not ready"
    kubectl wait --for=condition=available --timeout=300s deployment/treasury -n "$NAMESPACE" || log_warn "treasury deployment not ready"
    kubectl wait --for=condition=available --timeout=300s deployment/governance -n "$NAMESPACE" || log_warn "governance deployment not ready"
    
    # Check pod status
    log_info "Checking pod status..."
    kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/instance="$RELEASE_NAME"
    
    # Check services
    log_info "Checking services..."
    kubectl get svc -n "$NAMESPACE" -l app.kubernetes.io/instance="$RELEASE_NAME"
    
    # Check ingress
    log_info "Checking ingress..."
    kubectl get ingress -n "$NAMESPACE"
    
    # Basic health check
    log_info "Performing health checks..."
    for domain in "api.korenet.cloud" "admin.korenet.cloud" "control.korenet.cloud"; do
        if curl -f -s -k "https://$domain/health" > /dev/null 2>&1; then
            log_info "✅ $domain is responding"
        else
            log_warn "⚠️ $domain health check failed"
        fi
    done
}

# Configure monitoring
configure_monitoring() {
    log_header "Configuring Monitoring"
    
    # Create ServiceMonitor for Prometheus
    cat <<EOF | kubectl apply -f -
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: korenet-api-metrics
  namespace: $MONITORING_NAMESPACE
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: korenet-api
  endpoints:
  - port: metrics
    path: /metrics
    interval: 30s
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: treasury-metrics
  namespace: $MONITORING_NAMESPACE
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: treasury
  endpoints:
  - port: metrics
    path: /metrics
    interval: 30s
EOF
    
    # Create alerting rules
    cat <<EOF | kubectl apply -f -
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: korenet-alerts
  namespace: $MONITORING_NAMESPACE
spec:
  groups:
  - name: korenet.rules
    rules:
    - alert: KoreNetAPIDown
      expr: up{job="korenet-api-metrics"} == 0
      for: 1m
      labels:
        severity: critical
      annotations:
        summary: "KoreNet API is down"
        description: "KoreNet API has been down for more than 1 minute"
    
    - alert: HighResponseTime
      expr: histogram_quantile(0.95, http_request_duration_seconds_bucket{job="korenet-api-metrics"}) > 0.5
      for: 5m
      labels:
        severity: warning
      annotations:
        summary: "High response time detected"
        description: "95th percentile response time is above 500ms"
    
    - alert: HighErrorRate
      expr: rate(http_requests_total{job="korenet-api-metrics",status=~"5.."}[5m]) > 0.1
      for: 2m
      labels:
        severity: critical
      annotations:
        summary: "High error rate detected"
        description: "Error rate is above 10% for 2 minutes"
EOF
    
    log_info "Monitoring configuration deployed"
}

# Performance testing
run_performance_tests() {
    log_header "Running Performance Tests"
    
    # Install k6 if not present
    if ! command -v k6 &> /dev/null; then
        log_info "Installing k6..."
        curl -s https://github.com/grafana/k6/releases/download/v0.47.0/k6-v0.47.0-linux-amd64.tar.gz | tar -xz
        K6_BIN="./k6-v0.47.0-linux-amd64/k6"
    else
        K6_BIN="k6"
    fi
    
    # Create basic load test
    cat << 'EOF' > /tmp/loadtest.js
import http from 'k6/http';
import { check, sleep } from 'k6';

export let options = {
  stages: [
    { duration: '30s', target: 10 },
    { duration: '1m', target: 20 },
    { duration: '30s', target: 0 },
  ],
};

export default function() {
  let response = http.get('https://api.korenet.cloud/health');
  check(response, {
    'status is 200': (r) => r.status === 200,
    'response time < 500ms': (r) => r.timings.duration < 500,
  });
  sleep(1);
}
EOF
    
    log_info "Running load test..."
    $K6_BIN run /tmp/loadtest.js || log_warn "Load test completed with warnings"
}

# Generate deployment summary
generate_summary() {
    log_header "Deployment Summary"
    
    local summary_file="$PROJECT_ROOT/.azure/deployment-summary-$(date +%Y%m%d-%H%M%S).md"
    
    cat > "$summary_file" << EOF
# KoreNet Production Deployment Summary

**Deployment Date:** $(date -u)
**Cluster:** $CLUSTER_NAME
**Namespace:** $NAMESPACE
**Release Name:** $RELEASE_NAME
**Image Tag:** $IMAGE_TAG
**Deployment Mode:** $DEPLOYMENT_MODE

## Deployed Components

### Core Services
- KoreNet API Gateway
- Treasury Service
- Governance Service
- Compliance Service
- Bitcoin Service
- CryptoHost Service

### Infrastructure
- PostgreSQL Database
- Redis Cluster
- RabbitMQ
- Bitcoin Full Node (16TB storage)
- NGINX Ingress Controller
- Cert-Manager

### Monitoring
- Prometheus
- Grafana
- ServiceMonitors
- Alerting Rules

## Service Endpoints
- API: https://api.korenet.cloud
- Admin: https://admin.korenet.cloud
- Control Center: https://control.korenet.cloud
- Treasury: https://koretreasury.korenet.cloud
- Monitoring: https://monitor.korenet.cloud

## Post-Deployment Tasks
- [ ] Update DNS records if needed
- [ ] Configure backup schedules
- [ ] Set up log retention policies
- [ ] Schedule security scans
- [ ] Update monitoring dashboards

## Health Status
\`\`\`
$(kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/instance="$RELEASE_NAME" 2>/dev/null || echo "Unable to retrieve pod status")
\`\`\`

## Resource Usage
\`\`\`
$(kubectl top nodes 2>/dev/null || echo "Metrics server not available")
\`\`\`
EOF
    
    log_info "Deployment summary saved to: $summary_file"
    echo
    cat "$summary_file"
}

# Main execution
main() {
    log_header "KoreNet Production Deployment to AKS"
    echo "Cluster: $CLUSTER_NAME"
    echo "Namespace: $NAMESPACE"
    echo "Image Tag: $IMAGE_TAG"
    echo "Deployment Mode: $DEPLOYMENT_MODE"
    echo
    
    # Parse command line arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            --cluster)
                CLUSTER_NAME="$2"
                shift 2
                ;;
            --namespace)
                NAMESPACE="$2"
                shift 2
                ;;
            --image-tag)
                IMAGE_TAG="$2"
                shift 2
                ;;
            --deployment-mode)
                DEPLOYMENT_MODE="$2"
                shift 2
                ;;
            --skip-prerequisites)
                SKIP_PREREQUISITES=true
                shift
                ;;
            --skip-monitoring)
                SKIP_MONITORING=true
                shift
                ;;
            --skip-tests)
                SKIP_TESTS=true
                shift
                ;;
            --help)
                echo "Usage: $0 [OPTIONS]"
                echo "Options:"
                echo "  --cluster NAME           AKS cluster name (default: akskoreneet)"
                echo "  --namespace NAME         Kubernetes namespace (default: korenet)"
                echo "  --image-tag TAG          Container image tag (default: latest)"
                echo "  --deployment-mode MODE   Deployment mode: production|canary (default: production)"
                echo "  --skip-prerequisites     Skip prerequisites installation"
                echo "  --skip-monitoring        Skip monitoring setup"
                echo "  --skip-tests            Skip performance tests"
                echo "  --help                   Show this help message"
                exit 0
                ;;
            *)
                error_exit "Unknown option: $1"
                ;;
        esac
    done
    
    # Execute deployment steps
    check_prerequisites
    
    if [[ "${SKIP_PREREQUISITES:-false}" != "true" ]]; then
        install_prerequisites
        configure_certificates
    fi
    
    deploy_secrets
    validate_helm_chart
    deploy_application
    verify_deployment
    
    if [[ "${SKIP_MONITORING:-false}" != "true" ]]; then
        install_monitoring
        configure_monitoring
    fi
    
    if [[ "${SKIP_TESTS:-false}" != "true" ]]; then
        run_performance_tests
    fi
    
    generate_summary
    
    log_info "🎉 KoreNet deployment completed successfully!"
    log_info "Access the application at: https://api.korenet.cloud"
    log_info "Control Center: https://control.korenet.cloud"
    log_info "Monitoring: https://monitor.korenet.cloud"
}

# Run main function
main "$@"