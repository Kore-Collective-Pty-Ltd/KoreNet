#!/bin/bash
set -euo pipefail


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
ACR_NAME="${ACR_NAME:-korenetsacr}"
AKS_CLUSTER="${AKS_CLUSTER:-akskoreneet}"
KEY_VAULT="${KEY_VAULT:-koreconfigsa}"
IMAGE_NAME="korenet/stripehook"
IMAGE_TAG="${IMAGE_TAG:-$(date +%s)}"
NAMESPACE="${NAMESPACE:-korenet}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

success() {
    echo -e "${GREEN}✓ $1${NC}"
}

warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

error() {
    echo -e "${RED}✗ $1${NC}"
    exit 1
}

check_prerequisites() {
    log "Checking prerequisites..."
    
    command -v az >/dev/null 2>&1 || error "Azure CLI not found"
    command -v docker >/dev/null 2>&1 || error "Docker not found"
    command -v kubectl >/dev/null 2>&1 || error "kubectl not found"
    command -v helm >/dev/null 2>&1 || error "Helm not found"
    
    success "Prerequisites check passed"
}

authenticate_azure() {
    log "Authenticating with Azure..."
    
    if [[ -n "${AZURE_CLIENT_ID:-}" && -n "${AZURE_CLIENT_SECRET:-}" && -n "${AZURE_TENANT_ID:-}" ]]; then
        az login --service-principal \
            --username "$AZURE_CLIENT_ID" \
            --password "$AZURE_CLIENT_SECRET" \
            --tenant "$AZURE_TENANT_ID" >/dev/null 2>&1 || {
            warning "Service principal login failed, trying interactive login..."
            az login --use-device-code
        }
    else
        warning "Service principal credentials not found, using interactive login..."
        az login --use-device-code
    fi
    
    success "Azure authentication completed"
}

build_and_push_image() {
    log "Building and pushing Stripe webhook Docker image..."
    
    az acr login --name "$ACR_NAME" || error "Failed to login to ACR"
    
    docker build -t "$ACR_NAME.azurecr.io/$IMAGE_NAME:$IMAGE_TAG" \
        -f "$PROJECT_ROOT/KoreNet.StripeWebhook/Dockerfile" \
        "$PROJECT_ROOT" || error "Failed to build Docker image"
    
    docker tag "$ACR_NAME.azurecr.io/$IMAGE_NAME:$IMAGE_TAG" \
        "$ACR_NAME.azurecr.io/$IMAGE_NAME:latest"
    
    docker push "$ACR_NAME.azurecr.io/$IMAGE_NAME:$IMAGE_TAG" || error "Failed to push tagged image"
    docker push "$ACR_NAME.azurecr.io/$IMAGE_NAME:latest" || error "Failed to push latest image"
    
    success "Docker image built and pushed: $ACR_NAME.azurecr.io/$IMAGE_NAME:$IMAGE_TAG"
}

deploy_infrastructure() {
    log "Deploying Azure infrastructure..."
    
    az deployment group create \
        --resource-group "$RESOURCE_GROUP" \
        --template-file "$SCRIPT_DIR/stripehook-deployment.bicep" \
        --parameters \
            acrName="$ACR_NAME" \
            aksClusterName="$AKS_CLUSTER" \
            keyVaultName="$KEY_VAULT" \
        --output table || error "Failed to deploy Azure infrastructure"
    
    success "Azure infrastructure deployed"
}

configure_aks() {
    log "Configuring AKS access..."
    
    az aks get-credentials \
        --resource-group "$RESOURCE_GROUP" \
        --name "$AKS_CLUSTER" \
        --overwrite-existing || error "Failed to get AKS credentials"
    
    kubectl cluster-info >/dev/null || error "Cannot access AKS cluster"
    
    success "AKS access configured"
}

create_secrets() {
    log "Creating Kubernetes secrets..."
    
    kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
    
    STRIPE_WEBHOOK_SECRET=$(az keyvault secret show \
        --vault-name "$KEY_VAULT" \
        --name "stripehook-secret" \
        --query value -o tsv 2>/dev/null || echo "")
    
    if [[ -z "$STRIPE_WEBHOOK_SECRET" ]]; then
        warning "Stripe webhook secret not found in Key Vault, generating new one..."
        STRIPE_WEBHOOK_SECRET="whsec_$(openssl rand -hex 32)"
        
        az keyvault secret set \
            --vault-name "$KEY_VAULT" \
            --name "stripehook-secret" \
            --value "$STRIPE_WEBHOOK_SECRET" >/dev/null
        
        success "Generated and stored new Stripe webhook secret"
    fi
    
    kubectl create secret generic stripehook-secrets \
        --namespace="$NAMESPACE" \
        --from-literal=STRIPE_WEBHOOK_SECRET="$STRIPE_WEBHOOK_SECRET" \
        --from-literal=STRIPE_API_KEY="${STRIPE_API_KEY:-sk_test_placeholder}" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    success "Kubernetes secrets created"
}

deploy_helm_chart() {
    log "Deploying Stripe webhook Helm chart..."
    
    helm dependency update "$PROJECT_ROOT/Infrastructure/helm/korenet-umbrella" || warning "Failed to update Helm dependencies"
    
    helm upgrade --install stripehook \
        "$PROJECT_ROOT/Infrastructure/helm/korenet-umbrella/charts/stripehook" \
        --namespace="$NAMESPACE" \
        --set image.tag="$IMAGE_TAG" \
        --set image.repository="$ACR_NAME.azurecr.io/$IMAGE_NAME" \
        --wait \
        --timeout=10m || error "Failed to deploy Helm chart"
    
    success "Stripe webhook deployed successfully"
}

verify_deployment() {
    log "Verifying deployment..."
    
    kubectl wait --for=condition=ready pod \
        --selector=app.kubernetes.io/name=stripehook \
        --namespace="$NAMESPACE" \
        --timeout=300s || error "Pods failed to become ready"
    
    kubectl get ingress -n "$NAMESPACE" | grep stripehook || warning "Ingress not found"
    
    WEBHOOK_URL="https://stripe.korenet.cloud/health"
    if curl -f -s "$WEBHOOK_URL" >/dev/null 2>&1; then
        success "Health endpoint accessible: $WEBHOOK_URL"
    else
        warning "Health endpoint not accessible: $WEBHOOK_URL"
    fi
    
    success "Deployment verification completed"
}

main() {
    log "Starting Stripe webhook deployment for KoreNet..."
    
    check_prerequisites
    authenticate_azure
    build_and_push_image
    deploy_infrastructure
    configure_aks
    create_secrets
    deploy_helm_chart
    verify_deployment
    
    success "Stripe webhook deployment completed successfully!"
    
    echo ""
    echo "Next steps:"
    echo "1. Configure Stripe webhook endpoint: https://stripe.korenet.cloud/api/v1/webhooks/stripe-payment-webhook"
    echo "2. Update Stripe dashboard with webhook URL"
    echo "3. Test webhook with Stripe CLI: stripe listen --forward-to https://stripe.korenet.cloud/api/v1/webhooks/stripe-payment-webhook"
    echo "4. Monitor logs: kubectl logs -f deployment/stripehook -n $NAMESPACE"
}

main "$@"
