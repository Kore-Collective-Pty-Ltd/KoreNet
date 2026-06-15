#!/bin/bash

set -euo pipefail

NAMESPACE="${KORENET_NAMESPACE:-korenet}"
RELEASE_NAME="${KORENET_RELEASE:-korenet-umbrella}"
CHART_PATH="${CHART_PATH:-../Infrastructure/helm/korenet-umbrella}"
TIMEOUT="${DEPLOY_TIMEOUT:-15m}"
TEAMS_WEBHOOK_URL="${TEAMS_WEBHOOK_URL:-}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

warn() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] WARNING: $1${NC}"
}

error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ERROR: $1${NC}"
}

send_teams_notification() {
    local message="$1"
    local status="$2"
    
    if [[ -n "$TEAMS_WEBHOOK_URL" ]]; then
        local color="good"
        [[ "$status" == "error" ]] && color="danger"
        [[ "$status" == "warning" ]] && color="warning"
        
        curl -X POST -H 'Content-type: application/json' \
            --data "{\"attachments\":[{\"color\":\"$color\",\"text\":\"$message\"}]}" \
            "$TEAMS_WEBHOOK_URL" || true
    fi
}

check_prerequisites() {
    log "Checking deployment prerequisites..."
    
    if ! command -v kubectl &> /dev/null; then
        error "kubectl is not installed or not in PATH"
        exit 1
    fi
    
    if ! command -v helm &> /dev/null; then
        error "helm is not installed or not in PATH"
        exit 1
    fi
    
    if ! kubectl cluster-info &> /dev/null; then
        error "Cannot connect to Kubernetes cluster"
        error "Please ensure kubectl is configured with valid cluster credentials"
        exit 1
    fi
    
    if ! kubectl get namespace "$NAMESPACE" &> /dev/null; then
        log "Creating namespace $NAMESPACE..."
        kubectl create namespace "$NAMESPACE" || {
            error "Failed to create namespace $NAMESPACE"
            exit 1
        }
    fi
    
    log "Prerequisites check passed ✅"
}

deploy_with_retry() {
    local max_attempts=3
    local attempt=1
    local backoff=30
    
    while [[ $attempt -le $max_attempts ]]; do
        log "Deployment attempt $attempt/$max_attempts..."
        
        if helm upgrade --install "$RELEASE_NAME" "$CHART_PATH" \
            --namespace "$NAMESPACE" \
            --values config/values.yaml \
            --values config/korevault-values.yaml \
            --set global.environment=production \
            --set global.domain=api.korenet.cloud \
            --set korevault.enabled=true \
            --set korevault.configMap.enabled=true \
            --set korevault.api.image.tag=latest \
            --wait --timeout="$TIMEOUT"; then
            
            log "Deployment successful on attempt $attempt ✅"
            return 0
        else
            error "Deployment attempt $attempt failed"
            
            if [[ $attempt -lt $max_attempts ]]; then
                warn "Retrying in ${backoff}s..."
                sleep $backoff
                backoff=$((backoff * 2))
            fi
        fi
        
        ((attempt++))
    done
    
    error "All deployment attempts failed"
    return 1
}

verify_deployment() {
    log "Verifying deployment..."
    
    if kubectl get configmap korevault-configmap -n "$NAMESPACE" &> /dev/null; then
        log "ConfigMap 'korevault-configmap' exists ✅"
        
        log "ConfigMap vault data:"
        kubectl get configmap korevault-configmap -n "$NAMESPACE" -o jsonpath='{.data.vaults}' | head -5
        echo ""
    else
        error "ConfigMap 'korevault-configmap' not found ❌"
        return 1
    fi
    
    log "Checking KoreVault pod status..."
    if kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=korevault --no-headers | grep -q Running; then
        log "KoreVault pods are running ✅"
        kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=korevault
    else
        error "KoreVault pods are not running ❌"
        kubectl get pods -n "$NAMESPACE" -l app.kubernetes.io/name=korevault
        return 1
    fi
    
    log "Checking services..."
    kubectl get services -n "$NAMESPACE" -l app.kubernetes.io/name=korevault
    
    log "Deployment verification completed ✅"
}

test_compliance_digest() {
    log "Testing compliance digest generation..."
    
    if ./generate_korevault_compliance_digest.sh; then
        log "Compliance digest generation test passed ✅"
    else
        error "Compliance digest generation test failed ❌"
        return 1
    fi
}

main() {
    log "Starting KoreNet production deployment with ConfigMap-driven compliance digest..."
    send_teams_notification "🚀 Starting KoreNet deployment with ConfigMap compliance digest system" "good"
    
    check_prerequisites
    
    if deploy_with_retry; then
        log "Deployment completed successfully ✅"
        
        if verify_deployment; then
            log "Verification completed successfully ✅"
            
            if test_compliance_digest; then
                log "All tests passed ✅"
                send_teams_notification "✅ KoreNet deployment completed successfully with ConfigMap compliance digest system" "good"
            else
                warn "Deployment successful but compliance digest test failed"
                send_teams_notification "⚠️ KoreNet deployed but compliance digest test failed" "warning"
            fi
        else
            error "Deployment completed but verification failed"
            send_teams_notification "❌ KoreNet deployment verification failed" "error"
            exit 1
        fi
    else
        error "Deployment failed"
        send_teams_notification "❌ KoreNet deployment failed" "error"
        exit 1
    fi
    
    log "🎉 KoreNet ConfigMap-driven compliance digest system deployment complete!"
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    echo "KoreNet Production Deployment Script"
    echo ""
    echo "Usage: $0 [options]"
    echo ""
    echo "Environment Variables:"
    echo "  KORENET_NAMESPACE    - Kubernetes namespace (default: korenet)"
    echo "  KORENET_RELEASE      - Helm release name (default: korenet-umbrella)"
    echo "  CHART_PATH           - Path to Helm chart (default: ../Infrastructure/helm/korenet-umbrella)"
    echo "  DEPLOY_TIMEOUT       - Deployment timeout (default: 15m)"
    echo "  TEAMS_WEBHOOK_URL    - Teams webhook for notifications (optional)"
    echo ""
    echo "Prerequisites:"
    echo "  - kubectl configured with cluster access"
    echo "  - helm v3.x installed"
    echo "  - Kubernetes cluster connectivity"
    echo ""
    exit 0
fi

main "$@"
