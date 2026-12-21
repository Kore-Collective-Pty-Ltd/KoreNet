#!/usr/bin/env bash
# =============================================================================
# Generate KoreNet Superadmin mTLS Universal Certificate
# =============================================================================
# Generates a Root CA and superadmin client certificate for universal mTLS
# authentication to all KoreNet services (api.korenet.cloud, auth.korenet.cloud,
# fabric.korenet.cloud).
#
# The superadmin certificate grants full-access mTLS authentication across all
# sovereign infrastructure endpoints without requiring per-service credentials.
#
# Output:
#   certs/korenet-sovereign-ca.pem          - Root CA certificate (public, committed)
#   certs/korenet-sovereign-ca-key.pem      - Root CA private key (Key Vault only)
#   certs/superadmin-mtls-universal.pem     - Superadmin client cert (public, committed)
#   certs/superadmin-mtls-universal-key.pem - Superadmin client key (Key Vault only)
#
# After generation, run import-mtls-ca-cert.sh to import the CA into Kubernetes.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
CERTS_DIR="$REPO_ROOT/certs"

DAYS="${CERT_VALIDITY_DAYS:-3650}"
KEY_SIZE="${KEY_SIZE:-4096}"

log()   { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }
error() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $*" >&2; }

mkdir -p "$CERTS_DIR"

# ---------------------------------------------------------------------------
# Step 1: Generate Root CA
# ---------------------------------------------------------------------------
if [[ -f "$CERTS_DIR/korenet-sovereign-ca.pem" ]] && [[ "${FORCE_REGENERATE:-}" != "true" ]]; then
    log "Root CA already exists at $CERTS_DIR/korenet-sovereign-ca.pem"
    log "Set FORCE_REGENERATE=true to overwrite"
else
    log "Generating KoreNet Sovereign Root CA (RSA-$KEY_SIZE, $DAYS days)..."
    openssl req -x509 -newkey "rsa:$KEY_SIZE" -sha256 -days "$DAYS" -nodes \
        -keyout "$CERTS_DIR/korenet-sovereign-ca-key.pem" \
        -out "$CERTS_DIR/korenet-sovereign-ca.pem" \
        -subj "/C=ZA/ST=Gauteng/L=Johannesburg/O=KoreNet Sovereign Platform/OU=Root Certificate Authority/CN=KoreNet Sovereign Root CA" \
        -addext "basicConstraints=critical,CA:TRUE,pathlen:1" \
        -addext "keyUsage=critical,keyCertSign,cRLSign" \
        -addext "subjectKeyIdentifier=hash" 2>/dev/null
    chmod 600 "$CERTS_DIR/korenet-sovereign-ca-key.pem"
    log "Root CA generated"
fi

# ---------------------------------------------------------------------------
# Step 2: Generate Superadmin Universal Client Certificate
# ---------------------------------------------------------------------------
log "Generating Superadmin mTLS Universal Client Certificate..."

cat > "$CERTS_DIR/_superadmin-ext.cnf" << 'EXTCNF'
[v3_client]
basicConstraints = CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = clientAuth
subjectAltName = DNS:*.korenet.cloud,DNS:korenet.cloud,DNS:api.korenet.cloud,DNS:auth.korenet.cloud,DNS:fabric.korenet.cloud
authorityKeyIdentifier = keyid,issuer
EXTCNF

openssl req -newkey "rsa:$KEY_SIZE" -sha256 -nodes \
    -keyout "$CERTS_DIR/superadmin-mtls-universal-key.pem" \
    -out "$CERTS_DIR/_superadmin.csr" \
    -subj "/C=ZA/ST=Gauteng/L=Johannesburg/O=KoreNet Sovereign Platform/OU=Superadmin Operations/CN=korenet-superadmin-universal" \
    -addext "subjectAltName=DNS:*.korenet.cloud,DNS:korenet.cloud,DNS:api.korenet.cloud,DNS:auth.korenet.cloud,DNS:fabric.korenet.cloud" \
    2>/dev/null

openssl x509 -req \
    -in "$CERTS_DIR/_superadmin.csr" \
    -CA "$CERTS_DIR/korenet-sovereign-ca.pem" \
    -CAkey "$CERTS_DIR/korenet-sovereign-ca-key.pem" \
    -CAcreateserial \
    -out "$CERTS_DIR/superadmin-mtls-universal.pem" \
    -days "$DAYS" \
    -sha256 \
    -extfile "$CERTS_DIR/_superadmin-ext.cnf" \
    -extensions v3_client 2>/dev/null

chmod 600 "$CERTS_DIR/superadmin-mtls-universal-key.pem"
rm -f "$CERTS_DIR/_superadmin.csr" "$CERTS_DIR/_superadmin-ext.cnf" "$CERTS_DIR/korenet-sovereign-ca.srl"

log "Superadmin client certificate generated"

# ---------------------------------------------------------------------------
# Step 3: Verify chain
# ---------------------------------------------------------------------------
log "Verifying certificate chain..."
openssl verify -CAfile "$CERTS_DIR/korenet-sovereign-ca.pem" "$CERTS_DIR/superadmin-mtls-universal.pem"

log ""
log "=== Root CA ==="
openssl x509 -in "$CERTS_DIR/korenet-sovereign-ca.pem" -noout -subject -issuer -dates -fingerprint -sha256
log ""
log "=== Superadmin Client Cert ==="
openssl x509 -in "$CERTS_DIR/superadmin-mtls-universal.pem" -noout -subject -issuer -dates -fingerprint -sha256

# ---------------------------------------------------------------------------
# Step 4: Next steps
# ---------------------------------------------------------------------------
log ""
log "============================================================"
log "NEXT STEPS:"
log "  1. Upload CA key to Azure Key Vault:"
log "     az keyvault secret set --vault-name koreconfigsa \\"
log "       --name korenet-sovereign-ca-key \\"
log "       --file $CERTS_DIR/korenet-sovereign-ca-key.pem"
log ""
log "  2. Upload superadmin client key to Azure Key Vault:"
log "     az keyvault secret set --vault-name koreconfigsa \\"
log "       --name superadmin-mtls-universal-key \\"
log "       --file $CERTS_DIR/superadmin-mtls-universal-key.pem"
log ""
log "  3. Import CA into Kubernetes mTLS trust stores:"
log "     ./Infrastructure/helm/scripts/import-mtls-ca-cert.sh"
log ""
log "  4. Restart NGINX Ingress to pick up new CA:"
log "     kubectl rollout restart deployment ingress-nginx-controller -n ingress-nginx"
log "============================================================"
