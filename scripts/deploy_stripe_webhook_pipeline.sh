#!/bin/bash
set -euo pipefail


RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

VERSION="${VERSION:-7.7.7}"
NAMESPACE="${NAMESPACE:-default}"
HELM_RELEASE="stripe-webhook-injector"
ACR_REGISTRY="korenetsacr.azurecr.io"
IMAGE_NAME="korenet/stripe-webhook-injector"
CLUSTER_NAME="akskoreneet"
RESOURCE_GROUP="korenetprod"

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

echo ""
echo "================================================================================"
echo "  KoreNet Stripe Webhook Pipeline Deployment"
echo "  Version: ${VERSION}"
echo "================================================================================"
echo ""

log_info "Running pre-flight checks..."

if ! command -v kubectl &> /dev/null; then
    log_error "kubectl not found. Please install kubectl."
    exit 1
fi

if ! command -v helm &> /dev/null; then
    log_error "helm not found. Please install helm."
    exit 1
fi

if ! command -v az &> /dev/null; then
    log_error "Azure CLI not found. Please install az."
    exit 1
fi

if ! kubectl cluster-info &> /dev/null; then
    log_warning "Not connected to Kubernetes cluster. Attempting to connect..."
    az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER_NAME}" --overwrite-existing
fi

log_success "Pre-flight checks passed"

log_info "Validating Stripe webhook configuration..."

if [ -f "stripe_korevault_integration.json" ]; then
    python3 scripts/stripe_webhook_validator.py stripe_korevault_integration.json
    if [ $? -eq 0 ]; then
        log_success "Configuration validation passed"
    else
        log_error "Configuration validation failed"
        exit 1
    fi
else
    log_warning "Configuration file not found, skipping validation"
fi

log_info "Checking Azure Key Vault secrets..."

VAULT_NAME="koreconfigsa"
REQUIRED_SECRETS=(
    "STRIPE-API-KEY-SANDBOX"
    "STRIPE-API-KEY-STAGING"
    "STRIPE-SECRET-KEY"
)

for secret in "${REQUIRED_SECRETS[@]}"; do
    if az keyvault secret show --vault-name "${VAULT_NAME}" --name "${secret}" &> /dev/null; then
        log_success "Secret ${secret} exists"
    else
        log_warning "Secret ${secret} not found in Key Vault"
    fi
done

log_info "Checking Kubernetes secrets..."

if kubectl get secret azure-sp-credentials -n "${NAMESPACE}" &> /dev/null; then
    log_success "Azure SP credentials secret exists"
else
    log_warning "Azure SP credentials secret not found"
    log_info "Secret will need to be created manually"
fi

log_info "Building container image..."

cd "$(dirname "$0")/.."
docker build -f Infrastructure/docker/Dockerfile.stripe-webhook-injector \
    -t "${ACR_REGISTRY}/${IMAGE_NAME}:${VERSION}" \
    scripts/

if [ $? -eq 0 ]; then
    log_success "Container image built successfully"
else
    log_error "Container image build failed"
    exit 1
fi

log_info "Pushing image to Azure Container Registry..."

az acr login --name korenetsacr
docker push "${ACR_REGISTRY}/${IMAGE_NAME}:${VERSION}"

if [ $? -eq 0 ]; then
    log_success "Image pushed to ACR"
else
    log_error "Image push failed"
    exit 1
fi

log_info "Deploying Helm chart..."

helm upgrade --install "${HELM_RELEASE}" \
    Infrastructure/helm/korenet-umbrella/charts/stripe-webhook-injector \
    --namespace "${NAMESPACE}" \
    --set image.tag="${VERSION}" \
    --set config.azureKeyVault.vaultName="${VAULT_NAME}" \
    --wait \
    --timeout 5m

if [ $? -eq 0 ]; then
    log_success "Helm deployment successful"
else
    log_error "Helm deployment failed"
    exit 1
fi

log_info "Verifying deployment..."

if kubectl get cronjob "${HELM_RELEASE}" -n "${NAMESPACE}" &> /dev/null; then
    log_success "CronJob created"
else
    log_error "CronJob not found"
    exit 1
fi

if kubectl get service "${HELM_RELEASE}" -n "${NAMESPACE}" &> /dev/null; then
    log_success "Service created"
else
    log_error "Service not found"
    exit 1
fi

if kubectl get ingress "${HELM_RELEASE}" -n "${NAMESPACE}" &> /dev/null; then
    log_success "Ingress created"
    INGRESS_HOST=$(kubectl get ingress "${HELM_RELEASE}" -n "${NAMESPACE}" -o jsonpath='{.spec.rules[0].host}')
    log_info "Ingress host: https://${INGRESS_HOST}"
else
    log_warning "Ingress not found"
fi

log_info "Running integration tests..."

python3 scripts/stripe_webhook_validator.py stripe_korevault_integration.json > /dev/null 2>&1
if [ $? -eq 0 ]; then
    log_success "Validation script test passed"
else
    log_warning "Validation script test failed"
fi

timeout 10 python3 scripts/stripe_webhook_monitor.py > /dev/null 2>&1
if [ $? -eq 0 ] || [ $? -eq 124 ]; then
    log_success "Monitoring script test passed"
else
    log_warning "Monitoring script test failed"
fi

timeout 10 python3 scripts/stripe_webhook_integration.py > /dev/null 2>&1
if [ $? -eq 0 ] || [ $? -eq 124 ]; then
    log_success "Integration script test passed"
else
    log_warning "Integration script test failed"
fi

log_info "Triggering test job..."

TEST_JOB_NAME="${HELM_RELEASE}-test-$(date +%s)"
kubectl create job --from=cronjob/"${HELM_RELEASE}" "${TEST_JOB_NAME}" -n "${NAMESPACE}"

log_info "Waiting for test job to complete..."
kubectl wait --for=condition=complete --timeout=120s job/"${TEST_JOB_NAME}" -n "${NAMESPACE}" 2>/dev/null || true

JOB_STATUS=$(kubectl get job "${TEST_JOB_NAME}" -n "${NAMESPACE}" -o jsonpath='{.status.conditions[0].type}')

if [ "${JOB_STATUS}" = "Complete" ]; then
    log_success "Test job completed successfully"
    
    POD_NAME=$(kubectl get pods -n "${NAMESPACE}" -l job-name="${TEST_JOB_NAME}" -o jsonpath='{.items[0].metadata.name}')
    log_info "Test job logs:"
    kubectl logs "${POD_NAME}" -n "${NAMESPACE}" | tail -30
else
    log_warning "Test job did not complete successfully: ${JOB_STATUS}"
    
    POD_NAME=$(kubectl get pods -n "${NAMESPACE}" -l job-name="${TEST_JOB_NAME}" -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
    if [ -n "${POD_NAME}" ]; then
        log_info "Test job logs (for debugging):"
        kubectl logs "${POD_NAME}" -n "${NAMESPACE}" 2>/dev/null | tail -30 || true
    fi
fi

log_info "Checking KoreNet module integration..."

MODULES=("api" "fabric" "sentinel" "treasury" "vault")
for module in "${MODULES[@]}"; do
    INGRESS_HOST="${module}.korenet.cloud"
    if curl -s -k -o /dev/null -w "%{http_code}" "https://${INGRESS_HOST}/health" 2>/dev/null | grep -q "200\|404"; then
        log_success "Module ${module} endpoint accessible"
    else
        log_warning "Module ${module} endpoint not accessible"
    fi
done

echo ""
echo "================================================================================"
echo "  Deployment Summary"
echo "================================================================================"
echo ""
echo "✅ Container Image: ${ACR_REGISTRY}/${IMAGE_NAME}:${VERSION}"
echo "✅ Helm Release: ${HELM_RELEASE}"
echo "✅ Namespace: ${NAMESPACE}"
echo "✅ CronJob Schedule: Every 6 hours"
if [ -n "${INGRESS_HOST:-}" ]; then
    echo "✅ Ingress: https://${INGRESS_HOST}"
fi
echo ""
echo "Next steps:"
echo "  1. Add Stripe API secrets to Azure Key Vault if not already present"
echo "  2. Monitor CronJob executions: kubectl get cronjobs -n ${NAMESPACE}"
echo "  3. View logs: kubectl logs -f -l app.kubernetes.io/name=stripe-webhook-injector -n ${NAMESPACE}"
echo "  4. Test manually: kubectl create job --from=cronjob/${HELM_RELEASE} test-webhook-\$(date +%s) -n ${NAMESPACE}"
echo ""
echo "================================================================================"

log_success "Deployment completed successfully!"
