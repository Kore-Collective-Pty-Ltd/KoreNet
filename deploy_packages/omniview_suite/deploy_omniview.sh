#!/bin/bash
# OmniView Visibility and Intelligence Suite Deployment Script
# Version: 7.7.7 - Omega Ultra Sovereign Edition
# Copyright (c) 2024 Kore Collective Pty Ltd

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAMESPACE="${NAMESPACE:-korenet}"
RELEASE_NAME="${RELEASE_NAME:-omniview}"
IMAGE_TAG="${IMAGE_TAG:-7.7.7}"
REGISTRY="${REGISTRY:-korenetsacr.azurecr.io}"
# Never hardcode webhook URLs — inject via the TEAMS_WEBHOOK_URL env var
# (from Key Vault / GitHub secret). Empty default = notifications simply skipped.
TEAMS_WEBHOOK_URL="${TEAMS_WEBHOOK_URL:-}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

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

send_teams_notification() {
    local message="$1"
    if [ -n "$TEAMS_WEBHOOK_URL" ]; then
        curl -s -X POST -H 'Content-type: application/json' \
            --data "{\"text\":\"$message\"}" \
            "$TEAMS_WEBHOOK_URL" > /dev/null 2>&1 || true
    fi
}

check_prerequisites() {
    log_info "Checking prerequisites..."
    
    if ! command -v kubectl &> /dev/null; then
        log_error "kubectl is not installed"
        exit 1
    fi
    
    if ! command -v helm &> /dev/null; then
        log_error "helm is not installed"
        exit 1
    fi
    
    if ! command -v az &> /dev/null; then
        log_error "Azure CLI is not installed"
        exit 1
    fi
    
    log_success "All prerequisites are installed"
}

authenticate_azure() {
    log_info "Authenticating with Azure..."
    
    if [ -n "$AZURE_CLIENT_ID" ] && [ -n "$AZURE_CLIENT_SECRET" ] && [ -n "$AZURE_TENANT_ID" ]; then
        az login --service-principal \
            -u "$AZURE_CLIENT_ID" \
            -p "$AZURE_CLIENT_SECRET" \
            --tenant "$AZURE_TENANT_ID" > /dev/null 2>&1
        log_success "Authenticated with service principal"
    else
        log_warning "Service principal credentials not found, using existing Azure session"
    fi
    
    az acr login --name korenetsacr > /dev/null 2>&1 || log_warning "ACR login failed, continuing..."
}

get_aks_credentials() {
    log_info "Getting AKS credentials..."
    
    az aks get-credentials \
        --resource-group korenetprod \
        --name akskoreneet \
        --overwrite-existing > /dev/null 2>&1
    
    log_success "AKS credentials configured"
}

create_namespace() {
    log_info "Creating namespace $NAMESPACE if not exists..."
    
    kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - > /dev/null 2>&1
    
    log_success "Namespace $NAMESPACE ready"
}

deploy_omniview() {
    log_info "Deploying OmniView Visibility and Intelligence Suite..."
    
    local MAX_RETRIES=3
    local RETRY_DELAY=30
    local attempt=1
    
    while [ $attempt -le $MAX_RETRIES ]; do
        log_info "Deployment attempt $attempt of $MAX_RETRIES..."
        
        if helm upgrade --install "$RELEASE_NAME" \
            "$SCRIPT_DIR/config/charts/omniview" \
            --namespace "$NAMESPACE" \
            --set image.repository="$REGISTRY/korenet/omniview" \
            --set image.tag="$IMAGE_TAG" \
            --set ingress.tls[0].secretName=korenetcloud \
            --wait \
            --timeout 10m; then
            
            log_success "OmniView deployed successfully"
            send_teams_notification "OmniView v$IMAGE_TAG deployed successfully to $NAMESPACE namespace"
            return 0
        else
            log_warning "Deployment attempt $attempt failed"
            if [ $attempt -lt $MAX_RETRIES ]; then
                log_info "Waiting $RETRY_DELAY seconds before retry..."
                sleep $RETRY_DELAY
                RETRY_DELAY=$((RETRY_DELAY * 2))
            fi
        fi
        
        attempt=$((attempt + 1))
    done
    
    log_error "Deployment failed after $MAX_RETRIES attempts"
    send_teams_notification "OmniView deployment FAILED after $MAX_RETRIES attempts"
    return 1
}

verify_deployment() {
    log_info "Verifying deployment..."
    
    kubectl rollout status deployment/omniview -n "$NAMESPACE" --timeout=5m
    
    log_info "Checking pod status..."
    kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=omniview
    
    log_info "Checking service status..."
    kubectl get svc -n "$NAMESPACE" -l app.kubernetes.io/name=omniview
    
    log_info "Checking ingress status..."
    kubectl get ingress -n "$NAMESPACE" -l app.kubernetes.io/name=omniview
    
    log_success "Deployment verification complete"
}

deploy_bicep_infrastructure() {
    log_info "Deploying Bicep infrastructure (optional)..."
    
    if [ -f "$SCRIPT_DIR/config/bicep/main.bicep" ]; then
        az deployment group create \
            --resource-group korenetprod \
            --template-file "$SCRIPT_DIR/config/bicep/main.bicep" \
            --parameters "$SCRIPT_DIR/config/bicep/parameters.prod.json" \
            --name "omniview-$(date +%Y%m%d%H%M%S)" || log_warning "Bicep deployment skipped or failed"
    else
        log_warning "Bicep templates not found, skipping infrastructure deployment"
    fi
}

print_summary() {
    echo ""
    echo "=========================================="
    echo "  OmniView Deployment Summary"
    echo "=========================================="
    echo "  Version:    $IMAGE_TAG"
    echo "  Namespace:  $NAMESPACE"
    echo "  Release:    $RELEASE_NAME"
    echo "  Registry:   $REGISTRY"
    echo ""
    echo "  Endpoints:"
    echo "    - https://omniview.korenet.cloud"
    echo "    - https://omniview.korenet.cloud/swagger"
    echo "    - https://omniview.korenet.cloud/health"
    echo ""
    echo "  API Routes:"
    echo "    - /api/v1/omniview/visibility"
    echo "    - /api/v1/omniview/ledger"
    echo "    - /api/v1/omniview/beneficiaries"
    echo "    - /api/v1/omniview/traces"
    echo "    - /api/v1/omniview/krpt"
    echo "    - /api/v1/omniview/console"
    echo "=========================================="
}

main() {
    echo ""
    echo "=========================================="
    echo "  OmniView Visibility and Intelligence Suite"
    echo "  Version 7.7.7 - Omega Ultra Sovereign Edition"
    echo "=========================================="
    echo ""
    
    check_prerequisites
    authenticate_azure
    get_aks_credentials
    create_namespace
    deploy_omniview
    verify_deployment
    deploy_bicep_infrastructure
    print_summary
    
    log_success "OmniView deployment complete!"
}

main "$@"
