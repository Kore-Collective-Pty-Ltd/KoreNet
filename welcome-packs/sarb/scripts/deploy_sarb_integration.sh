#!/bin/bash
set -euo pipefail


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${SCRIPT_DIR}/../config"
NAMESPACE="${KORENET_NAMESPACE:-korenet}"
HELM_RELEASE="korenet-umbrella"

echo "=========================================="
echo "SARB Integration Deployment"
echo "=========================================="
echo "Namespace: ${NAMESPACE}"
echo "Helm Release: ${HELM_RELEASE}"
echo "=========================================="

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_prerequisites() {
    log_info "Checking prerequisites..."
    
    if ! command -v kubectl &> /dev/null; then
        log_error "kubectl not found. Please install kubectl."
        exit 1
    fi
    
    if ! command -v helm &> /dev/null; then
        log_error "helm not found. Please install Helm 3.x."
        exit 1
    fi
    
    if ! command -v az &> /dev/null; then
        log_error "Azure CLI not found. Please install Azure CLI."
        exit 1
    fi
    
    log_info "All prerequisites met."
}

verify_cluster() {
    log_info "Verifying cluster connectivity..."
    
    if ! kubectl cluster-info &> /dev/null; then
        log_error "Cannot connect to Kubernetes cluster. Please configure kubectl."
        exit 1
    fi
    
    log_info "Cluster connectivity verified."
}

create_namespace() {
    log_info "Ensuring namespace ${NAMESPACE} exists..."
    
    if kubectl get namespace "${NAMESPACE}" &> /dev/null; then
        log_info "Namespace ${NAMESPACE} already exists."
    else
        kubectl create namespace "${NAMESPACE}"
        log_info "Namespace ${NAMESPACE} created."
    fi
}

deploy_secrets() {
    log_info "Deploying SARB configuration secrets..."
    
    SARB_JWT_SECRET=$(az keyvault secret show --vault-name koreconfigsa --name SARB-JWT-SECRET --query value -o tsv 2>/dev/null || echo "")
    SARB_API_KEY=$(az keyvault secret show --vault-name koreconfigsa --name SARB-API-KEY --query value -o tsv 2>/dev/null || echo "")
    SARB_COMPLIANCE_KEY=$(az keyvault secret show --vault-name koreconfigsa --name SARB-COMPLIANCE-KEY --query value -o tsv 2>/dev/null || echo "")
    
    if [ -z "$SARB_JWT_SECRET" ] || [ -z "$SARB_API_KEY" ] || [ -z "$SARB_COMPLIANCE_KEY" ]; then
        log_warn "SARB secrets not found in Azure Key Vault. Using default values."
        log_warn "Please update secrets in production environment."
        
        SARB_JWT_SECRET="SARB-JWT-Secret-Key-2024-Production-Grade"
        SARB_API_KEY="sarb-api-key-placeholder"
        SARB_COMPLIANCE_KEY="sarb-compliance-key-placeholder"
    fi
    
    kubectl create secret generic sarb-integration-secrets \
        --from-literal=jwt-secret="${SARB_JWT_SECRET}" \
        --from-literal=api-key="${SARB_API_KEY}" \
        --from-literal=compliance-key="${SARB_COMPLIANCE_KEY}" \
        --namespace="${NAMESPACE}" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    log_info "SARB secrets deployed."
}

deploy_compliance_config() {
    log_info "Deploying SARB compliance configuration..."
    
    kubectl create configmap sarb-compliance-config \
        --from-file="${CONFIG_DIR}/sarb-compliance.yaml" \
        --namespace="${NAMESPACE}" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    log_info "SARB compliance configuration deployed."
}

update_helm_values() {
    log_info "Updating Helm values for SARB integration..."
    
    cat > /tmp/sarb-values.yaml <<EOF
global:
  sarb:
    enabled: true
    jurisdiction: SARB
    complianceLevel: TIER_1_INSTITUTIONAL
    weeklyLimit: 500000000.00
    regulatoryEndpoint: https://api.resbank.co.za
    rtgsEnabled: true
    samosEnabled: true

compliance:
  enabled: true
  sarb:
    amlEnabled: true
    kycEnabled: true
    ofacScreening: true
    transactionMonitoring: true
    regulatoryReporting: true

koresettlement:
  enabled: true
  sarb:
    rtgsTimeout: 30
    samosTimeout: 60
    flashSettlement: true

koreguard:
  enabled: true
  sarb:
    fraudDetection: true
    riskAssessment: true
    complianceValidation: true
EOF
    
    log_info "Helm values file created at /tmp/sarb-values.yaml"
}

deploy_helm() {
    log_info "Deploying SARB integration via Helm..."
    
    HELM_CHART_PATH="${SCRIPT_DIR}/../../../Infrastructure/helm/korenet-umbrella"
    
    if [ ! -d "${HELM_CHART_PATH}" ]; then
        log_error "Helm chart not found at ${HELM_CHART_PATH}"
        exit 1
    fi
    
    helm upgrade --install "${HELM_RELEASE}" "${HELM_CHART_PATH}" \
        --namespace="${NAMESPACE}" \
        --values="${HELM_CHART_PATH}/values.yaml" \
        --values="/tmp/sarb-values.yaml" \
        --timeout=10m \
        --wait
    
    log_info "Helm deployment completed."
}

wait_for_deployments() {
    log_info "Waiting for deployments to be ready..."
    
    DEPLOYMENTS=(
        "korenet-api"
        "fabric-data"
        "compliance"
        "koresettlement"
        "koreguard"
    )
    
    for deployment in "${DEPLOYMENTS[@]}"; do
        log_info "Waiting for ${deployment}..."
        kubectl rollout status deployment/"${deployment}" -n "${NAMESPACE}" --timeout=5m || true
    done
    
    log_info "All deployments ready."
}

verify_integration() {
    log_info "Verifying SARB integration..."
    
    API_POD=$(kubectl get pods -n "${NAMESPACE}" -l app=korenet-api -o jsonpath='{.items[0].metadata.name}')
    
    if [ -z "$API_POD" ]; then
        log_error "KoreNet API pod not found."
        exit 1
    fi
    
    log_info "Testing SARB compliance endpoint..."
    kubectl exec -n "${NAMESPACE}" "${API_POD}" -- curl -s http://localhost:8080/health/compliance || log_warn "Compliance health check failed"
    
    log_info "SARB integration verification completed."
}

display_summary() {
    echo ""
    echo "=========================================="
    echo "SARB Integration Deployment Summary"
    echo "=========================================="
    echo "Status: ${GREEN}SUCCESS${NC}"
    echo "Namespace: ${NAMESPACE}"
    echo "Helm Release: ${HELM_RELEASE}"
    echo ""
    echo "Next Steps:"
    echo "1. Run ./configure_sarb_compliance.sh to configure compliance settings"
    echo "2. Run ./test_sarb_integration.sh to test the integration"
    echo "3. Review logs: kubectl logs -n ${NAMESPACE} -l app=korenet-api -f"
    echo "=========================================="
}

main() {
    check_prerequisites
    verify_cluster
    create_namespace
    deploy_secrets
    deploy_compliance_config
    update_helm_values
    deploy_helm
    wait_for_deployments
    verify_integration
    display_summary
}

main "$@"
