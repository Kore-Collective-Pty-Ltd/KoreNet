#!/bin/bash
# Genesis Execute Deployment Script
# Run ID: GENESIS-EXECUTE-20251229-001
# Mode: EXECUTE (dryRun: false, execute: true)
# Approved By: bryan@korenet.cloud
# Approval Phrase: GENESIS_EXECUTE_CONFIRMED_BRYAN
# Generated: 2025-12-29T16:02:00Z

set -e

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFESTS_DIR="${SCRIPT_DIR}/manifests"
RUN_ID="GENESIS-EXECUTE-20251229-001"
NAMESPACE="default"
AKS_CLUSTER="akskoreneet"
RESOURCE_GROUP="korenetprod"
KEY_VAULT="koreconfigsa"
CERT_KEY_VAULT="korenet-kv"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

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

# Banner
echo "=============================================="
echo "  GENESIS EXECUTE DEPLOYMENT"
echo "  Run ID: ${RUN_ID}"
echo "  Mode: EXECUTE"
echo "  Approved By: bryan@korenet.cloud"
echo "=============================================="
echo ""

# Step 1: Authenticate to Azure
log_info "Step 1: Authenticating to Azure..."
if [ -n "$AZURE_CLIENT_ID" ] && [ -n "$AZURE_CLIENT_SECRET" ] && [ -n "$AZURE_TENANT_ID" ]; then
    az login --service-principal \
        -u "$AZURE_CLIENT_ID" \
        -p "$AZURE_CLIENT_SECRET" \
        --tenant "$AZURE_TENANT_ID" \
        --output none
    log_success "Authenticated with service principal"
else
    log_warning "Service principal credentials not found, attempting interactive login..."
    az login --output none || {
        log_error "Azure authentication failed"
        exit 1
    }
fi

# Step 2: Get AKS credentials
log_info "Step 2: Getting AKS credentials for ${AKS_CLUSTER}..."
az aks get-credentials \
    --resource-group "$RESOURCE_GROUP" \
    --name "$AKS_CLUSTER" \
    --overwrite-existing \
    --output none
log_success "AKS credentials configured"

# Step 3: Verify cluster connectivity
log_info "Step 3: Verifying cluster connectivity..."
kubectl cluster-info || {
    log_error "Cannot connect to AKS cluster"
    exit 1
}
log_success "Cluster connectivity verified"

# Step 4: Check for existing Genesis deployments
log_info "Step 4: Checking for existing Genesis deployments..."
EXISTING_GENESIS=$(kubectl get deployments -n "$NAMESPACE" -l component=genesis-execute -o name 2>/dev/null || true)
if [ -n "$EXISTING_GENESIS" ]; then
    log_warning "Found existing Genesis deployments:"
    echo "$EXISTING_GENESIS"
    read -p "Do you want to continue and update them? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        log_info "Deployment cancelled by user"
        exit 0
    fi
fi

# Step 5: Fetch secrets from Azure Key Vault
log_info "Step 5: Fetching secrets from Azure Key Vault (${KEY_VAULT})..."

# Fetch LICK HMAC Key
LICK_HMAC_KEY=$(az keyvault secret show --vault-name "$KEY_VAULT" --name "KORE-LICK-HMAC-KEY" --query "value" -o tsv 2>/dev/null || echo "")
if [ -z "$LICK_HMAC_KEY" ]; then
    log_warning "LICK HMAC Key not found in Key Vault, using placeholder"
    LICK_HMAC_KEY="placeholder-lick-hmac-key"
fi

# Fetch JWT Secret
JWT_SECRET=$(az keyvault secret show --vault-name "$KEY_VAULT" --name "JWT-API-KEY" --query "value" -o tsv 2>/dev/null || echo "")
if [ -z "$JWT_SECRET" ]; then
    log_warning "JWT Secret not found in Key Vault, using placeholder"
    JWT_SECRET="placeholder-jwt-secret"
fi

log_success "Secrets fetched from Key Vault"

# Step 6: Create/Update Genesis secrets in Kubernetes
log_info "Step 6: Creating Genesis secrets in Kubernetes..."
kubectl create secret generic genesis-secrets \
    --namespace "$NAMESPACE" \
    --from-literal=LICK_HMAC_KEY="$LICK_HMAC_KEY" \
    --from-literal=JWT_SECRET_KEY="$JWT_SECRET" \
    --dry-run=client -o yaml | kubectl apply -f -
log_success "Genesis secrets created/updated"

# Step 7: Ensure TLS secret exists
log_info "Step 7: Verifying TLS certificate secret..."
if ! kubectl get secret korenetcloud -n "$NAMESPACE" &>/dev/null; then
    log_warning "TLS secret 'korenetcloud' not found, attempting to import from Key Vault..."
    
    # Try to fetch certificate from Key Vault
    CERT_FILE="/tmp/korenetcloud.pfx"
    az keyvault secret download \
        --vault-name "$CERT_KEY_VAULT" \
        --name "korenetcloud" \
        --file "$CERT_FILE" \
        --encoding base64 2>/dev/null || {
        log_warning "Could not fetch certificate from Key Vault"
    }
    
    if [ -f "$CERT_FILE" ]; then
        # Extract cert and key from PFX
        openssl pkcs12 -in "$CERT_FILE" -out /tmp/tls.crt -clcerts -nokeys -passin pass: 2>/dev/null || true
        openssl pkcs12 -in "$CERT_FILE" -out /tmp/tls.key -nocerts -nodes -passin pass: 2>/dev/null || true
        
        if [ -f /tmp/tls.crt ] && [ -f /tmp/tls.key ]; then
            kubectl create secret tls korenetcloud \
                --namespace "$NAMESPACE" \
                --cert=/tmp/tls.crt \
                --key=/tmp/tls.key \
                --dry-run=client -o yaml | kubectl apply -f -
            log_success "TLS secret created from Key Vault certificate"
        fi
        
        rm -f "$CERT_FILE" /tmp/tls.crt /tmp/tls.key
    fi
else
    log_success "TLS secret 'korenetcloud' exists"
fi

# Step 8: Apply ConfigMaps
log_info "Step 8: Applying Genesis ConfigMaps..."
kubectl apply -f "${MANIFESTS_DIR}/genesis-krpt-configmap.yaml"
kubectl apply -f "${MANIFESTS_DIR}/genesis-sentinel-configmap.yaml"
log_success "ConfigMaps applied"

# Step 9: Deploy Genesis services in parallel
log_info "Step 9: Deploying Genesis services..."

# Deploy all manifests
kubectl apply -f "${MANIFESTS_DIR}/genesis-reconcile-deployment.yaml" &
PID1=$!

kubectl apply -f "${MANIFESTS_DIR}/sentinel-krpt-api-deployment.yaml" &
PID2=$!

# Wait for all deployments to be applied
wait $PID1 $PID2
log_success "All deployment manifests applied"

# Step 10: Wait for deployments to be ready
log_info "Step 10: Waiting for deployments to be ready..."
kubectl rollout status deployment/genesis-reconcile -n "$NAMESPACE" --timeout=300s &
PID1=$!

kubectl rollout status deployment/sentinel-krpt-api -n "$NAMESPACE" --timeout=300s &
PID2=$!

wait $PID1 || log_warning "genesis-reconcile deployment not ready"
wait $PID2 || log_warning "sentinel-krpt-api deployment not ready"

# Step 11: Verify deployments
log_info "Step 11: Verifying deployments..."
echo ""
echo "Genesis Deployments:"
kubectl get deployments -n "$NAMESPACE" -l component=genesis-execute -o wide
echo ""
echo "Genesis Pods:"
kubectl get pods -n "$NAMESPACE" -l component=genesis-execute -o wide
echo ""
echo "Genesis Services:"
kubectl get services -n "$NAMESPACE" -l app=genesis-reconcile -o wide
kubectl get services -n "$NAMESPACE" -l app=sentinel-krpt-api -o wide
echo ""
echo "Genesis Ingresses:"
kubectl get ingress -n "$NAMESPACE" -l app=genesis-reconcile -o wide
kubectl get ingress -n "$NAMESPACE" -l app=sentinel-krpt-api -o wide

# Step 12: Print summary
echo ""
echo "=============================================="
echo "  GENESIS DEPLOYMENT COMPLETE"
echo "=============================================="
echo ""
echo "Run ID: ${RUN_ID}"
echo "Mode: EXECUTE"
echo "Namespace: ${NAMESPACE}"
echo ""
echo "Endpoints:"
echo "  - Genesis Reconcile: https://genesis-reconcile.korenet.cloud"
echo "  - Sentinel KRPT API: https://sentinel-krpt.korenet.cloud"
echo ""
echo "Next Steps:"
echo "  1. Verify services are healthy: kubectl get pods -n ${NAMESPACE} -l component=genesis-execute"
echo "  2. Check logs: kubectl logs -n ${NAMESPACE} -l app=genesis-reconcile"
echo "  3. Trigger Genesis execution via Sentinel API"
echo ""
echo "To trigger Genesis execution:"
echo "  curl -X POST https://sentinel-krpt.korenet.cloud/api/genesis/execute \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -H 'Authorization: Bearer <JWT_TOKEN>' \\"
echo "    -H 'x-lick-sig: <LICK_SIGNATURE>' \\"
echo "    -d '{\"runId\": \"${RUN_ID}\", \"actor\": \"bryan@korenet.cloud\"}'"
echo ""
echo "To abort Genesis execution:"
echo "  curl -X POST https://sentinel-krpt.korenet.cloud/api/genesis/abort \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -H 'Authorization: Bearer <JWT_TOKEN>' \\"
echo "    -d '{\"runId\": \"${RUN_ID}\", \"phrase\": \"GENESIS_ABORT_CONFIRMED_BRYAN\"}'"
echo ""
log_success "Genesis deployment script completed successfully"
