#!/usr/bin/env bash
# =============================================================================
# Import KoreNet Sovereign Root CA into Kubernetes mTLS trust stores
# =============================================================================
# This script imports the superadmin sovereign quantum CA certificate into the
# Kubernetes secrets used by NGINX Ingress for mTLS client verification.
#
# Secrets updated:
#   - korenet/ca-secret           (zero-trust mTLS annotations)
#   - default/korenet-client-mtls (API client mTLS ingress)
#
# The CA cert is also uploaded to Azure Key Vault for backup/retrieval.
#
# Prerequisites:
#   - kubectl configured with AKS cluster credentials
#   - az CLI authenticated (for Key Vault upload)
#   - CA cert file: certs/korenet-sovereign-ca.pem (or provide via --ca-cert)
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

CA_CERT="${CA_CERT:-$REPO_ROOT/certs/korenet-sovereign-ca.pem}"
KEYVAULT_NAME="${KEYVAULT_NAME:-koreconfigsa}"
DRY_RUN=false
SKIP_KEYVAULT=false

usage() {
    cat <<EOF
Usage: $0 [options]

Options:
  --ca-cert PATH          Path to CA PEM file (default: certs/korenet-sovereign-ca.pem)
  --keyvault NAME         Azure Key Vault name (default: koreconfigsa)
  --skip-keyvault         Skip Azure Key Vault upload
  --dry-run               Show what would be done without making changes
  -h, --help              Show this help message
EOF
    exit 0
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --ca-cert)       CA_CERT="$2"; shift 2 ;;
        --keyvault)      KEYVAULT_NAME="$2"; shift 2 ;;
        --skip-keyvault) SKIP_KEYVAULT=true; shift ;;
        --dry-run)       DRY_RUN=true; shift ;;
        -h|--help)       usage ;;
        *)               echo "Unknown option: $1"; usage ;;
    esac
done

log()   { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }
error() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $*" >&2; }

# ---------------------------------------------------------------------------
# Validate CA cert
# ---------------------------------------------------------------------------
if [[ ! -f "$CA_CERT" ]]; then
    # Try decoding from env var
    if [[ -n "${KORENET_MTLS_CA_CERT_B64:-}" ]]; then
        log "Decoding CA cert from KORENET_MTLS_CA_CERT_B64 env var"
        CA_CERT="/tmp/korenet-sovereign-ca.pem"
        echo "$KORENET_MTLS_CA_CERT_B64" | base64 -d > "$CA_CERT"
    else
        error "CA cert not found at: $CA_CERT"
        error "Provide via --ca-cert or set KORENET_MTLS_CA_CERT_B64 env var"
        exit 1
    fi
fi

log "CA certificate: $CA_CERT"
openssl x509 -in "$CA_CERT" -noout -subject -issuer -dates 2>/dev/null || {
    error "Invalid certificate: $CA_CERT"
    exit 1
}

# ---------------------------------------------------------------------------
# Import into Kubernetes secrets
# ---------------------------------------------------------------------------
import_k8s_secret() {
    local namespace="$1"
    local secret_name="$2"

    log "Importing CA cert into $namespace/$secret_name"

    if $DRY_RUN; then
        log "[DRY-RUN] Would create/update secret $namespace/$secret_name"
        return 0
    fi

    kubectl create namespace "$namespace" --dry-run=client -o yaml | kubectl apply -f - 2>/dev/null || true

    kubectl -n "$namespace" create secret generic "$secret_name" \
        --from-file=ca.crt="$CA_CERT" \
        --dry-run=client -o yaml | kubectl apply -f -

    log "Secret $namespace/$secret_name updated"
}

if command -v kubectl &>/dev/null; then
    import_k8s_secret "korenet" "ca-secret"
    import_k8s_secret "default" "korenet-client-mtls"
    log "Kubernetes mTLS trust stores updated"
else
    log "kubectl not available — skipping Kubernetes secret import"
    log "Run this script on a machine with AKS credentials to import"
fi

# ---------------------------------------------------------------------------
# Upload to Azure Key Vault
# ---------------------------------------------------------------------------
if ! $SKIP_KEYVAULT; then
    if command -v az &>/dev/null; then
        log "Uploading CA cert to Azure Key Vault: $KEYVAULT_NAME"

        if $DRY_RUN; then
            log "[DRY-RUN] Would upload to Key Vault $KEYVAULT_NAME"
        else
            CA_CERT_B64=$(base64 -w0 "$CA_CERT")
            az keyvault secret set \
                --vault-name "$KEYVAULT_NAME" \
                --name "korenet-sovereign-ca-cert" \
                --value "$CA_CERT_B64" \
                --content-type "application/x-pem-file;base64" \
                --tags purpose="mTLS-client-CA" scope="superadmin-sovereign-quantum" \
                >/dev/null

            log "CA cert uploaded to Key Vault as 'korenet-sovereign-ca-cert'"
        fi
    else
        log "az CLI not available — skipping Key Vault upload"
    fi
fi

# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------
if command -v kubectl &>/dev/null && ! $DRY_RUN; then
    log "Verifying secrets..."
    for ns_secret in "korenet/ca-secret" "default/korenet-client-mtls"; do
        ns="${ns_secret%%/*}"
        name="${ns_secret##*/}"
        if kubectl -n "$ns" get secret "$name" &>/dev/null; then
            log "  ✓ $ns_secret exists"
        else
            error "  ✗ $ns_secret not found"
        fi
    done

    log ""
    log "NGINX Ingress will now verify client certificates signed by:"
    openssl x509 -in "$CA_CERT" -noout -subject -issuer
    log ""
    log "To force NGINX to reload the CA cert:"
    log "  kubectl rollout restart deployment ingress-nginx-controller -n ingress-nginx"
fi

log "Done."
