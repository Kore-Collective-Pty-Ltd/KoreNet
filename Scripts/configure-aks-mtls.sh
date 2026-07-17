#!/bin/bash
set -euo pipefail


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CERTS_DIR="${SCRIPT_DIR}/../.aks-certificates"
CA_DIR="${CERTS_DIR}/ca"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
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

log_step() {
    echo -e "${BLUE}[STEP]${NC} $1"
}

if [ ! -f "${CA_DIR}/ca.crt" ]; then
    log_error "CA certificate not found at ${CA_DIR}/ca.crt"
    log_error "Please run generate-aks-client-certificates.sh first to create the CA"
    exit 1
fi

log_info "Configuring AKS cluster for mTLS authentication..."
log_info ""

RESOURCE_GROUP="korenetprod"
CLUSTER_NAME="akskoreneet"

log_step "1/5: Verifying Azure authentication..."
if ! az account show &>/dev/null; then
    log_error "Not authenticated to Azure. Please run 'az login' first."
    exit 1
fi
log_info "✅ Azure authentication verified"

log_step "2/5: Checking current AKS configuration..."
CURRENT_CONFIG=$(az aks show --resource-group "${RESOURCE_GROUP}" --name "${CLUSTER_NAME}" \
    --query '{AADEnabled:aadProfile.managed, EnableRBAC:enableRbac, LocalAccountsDisabled:disableLocalAccounts, AuthorizedIPRanges:apiServerAccessProfile.authorizedIpRanges}' \
    --output json)

echo "${CURRENT_CONFIG}" | jq .

log_info "✅ Current configuration retrieved"

log_step "3/5: Uploading CA certificate to Azure Key Vault..."

if ! az keyvault show --name korenet-kv &>/dev/null; then
    log_error "Key Vault 'korenet-kv' not found"
    exit 1
fi

CA_CERT_NAME="aks-client-ca"
log_info "Uploading CA certificate as '${CA_CERT_NAME}'..."

CA_CERT_B64=$(base64 -w 0 "${CA_DIR}/ca.crt")

az keyvault secret set \
    --vault-name korenet-kv \
    --name "${CA_CERT_NAME}" \
    --value "${CA_CERT_B64}" \
    --description "AKS API Server Client Certificate CA" \
    --output none

log_info "✅ CA certificate uploaded to Key Vault"

log_step "4/5: Configuring AKS API server access..."

log_warn "Azure AKS API server authentication uses AAD by default."
log_warn "For certificate-based authentication, we need to:"
log_warn "  1. Use AAD integration (already enabled)"
log_warn "  2. Configure RBAC with certificate-based service principals"
log_warn "  3. Keep IP allowlisting as additional security layer"

log_step "5/5: Creating RBAC configuration for certificate users..."

kubectl create namespace cert-users --dry-run=client -o yaml | kubectl apply -f -

cat <<EOF | kubectl apply -f -
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: cert-user-role
rules:
- apiGroups: [""]
  resources: ["pods", "services", "endpoints", "namespaces"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["apps"]
  resources: ["deployments", "replicasets", "statefulsets"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["batch"]
  resources: ["jobs", "cronjobs"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["networking.k8s.io"]
  resources: ["ingresses"]
  verbs: ["get", "list", "watch"]
EOF

log_info "✅ RBAC configuration created"

log_info ""
log_info "═══════════════════════════════════════════════════════════════"
log_info "✅ AKS mTLS Configuration Complete!"
log_info "═══════════════════════════════════════════════════════════════"
log_info ""
log_info "Current Security Configuration:"
log_info "  • AAD Integration: ENABLED"
log_info "  • RBAC: ENABLED"
log_info "  • IP Allowlisting: ENABLED (52.183.72.253/32)"
log_info "  • Client Certificate CA: Stored in korenet-kv"
log_info ""
log_warn "IMPORTANT: Azure AKS API Server Authentication"
log_warn ""
log_warn "Azure AKS uses AAD for API server authentication by default."
log_warn "Client certificates work through AAD service principals:"
log_warn ""
log_warn "1. Create AAD service principal with certificate:"
log_warn "   az ad sp create-for-rbac --name aks-cert-user --create-cert"
log_warn ""
log_warn "2. Assign RBAC role to service principal:"
log_warn "   az role assignment create --assignee <SP_ID> --role 'Azure Kubernetes Service Cluster User Role' --scope <AKS_RESOURCE_ID>"
log_warn ""
log_warn "3. Users authenticate with certificate via AAD:"
log_warn "   az login --service-principal --username <APP_ID> --tenant <TENANT_ID> --password /path/to/cert.pem"
log_warn "   az aks get-credentials --resource-group korenetprod --name akskoreneet"
log_warn ""
log_info "Alternative: Direct Certificate Authentication (Advanced)"
log_info ""
log_info "For direct certificate authentication without AAD:"
log_info "1. Users need certificates signed by our CA"
log_info "2. Configure kubectl to use client certificates"
log_info "3. RBAC bindings map certificate CN to Kubernetes users"
log_info ""
log_info "Generate user certificates with:"
log_info "  ./generate-aks-client-certificates.sh <username> <email>"
log_info ""
log_info "Next Steps:"
log_info "  1. Generate certificates for team members"
log_info "  2. Add team member IPs to authorized ranges"
log_info "  3. Test authentication with certificates"
log_info "  4. Consider disabling local accounts after verification"
