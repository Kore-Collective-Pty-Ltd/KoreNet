#!/usr/bin/env bash
#
# Fetch the KoreNet superadmin universal mTLS leaf certificate + key from
# Azure Key Vault (koreconfigsa/superadmin-universal-tls) and write the
# resulting PEM pair into <repo>/certs/. This is the cert that the
# api.korenet.cloud nginx ingress trusts via its ssl_client_certificate
# bundle. Local files are gitignored (*.pem / *.key / *.pfx).
#
# Usage:
#   ./scripts/fetch_korenet_mtls_universal.sh
#
# Requires:
#   - az CLI authenticated against a tenant with Get permissions on
#     koreconfigsa
#   - openssl
#
# After running, the Lloyd's transfer script auto-discovers the certs at:
#   certs/universal-leaf.pem
#   certs/universal-leaf.key
#
# To override the path, set KORENET_MTLS_CLIENT_CERT and
# KORENET_MTLS_CLIENT_KEY env vars.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CERTS_DIR="${REPO_ROOT}/certs"
VAULT_NAME="${KORENET_KEYVAULT:-koreconfigsa}"
CERT_NAME="${KORENET_UNIVERSAL_CERT:-superadmin-universal-tls}"

mkdir -p "${CERTS_DIR}"
chmod 700 "${CERTS_DIR}"

echo "Fetching ${CERT_NAME} from ${VAULT_NAME}..."

# The cert + private key are stored together as a base64-encoded PFX in the
# secret of the same name as the certificate. No passphrase is set.
PFX_TMP="$(mktemp --suffix=.pfx)"
trap 'rm -f "${PFX_TMP}"' EXIT

az keyvault secret show \
    --vault-name "${VAULT_NAME}" \
    --name "${CERT_NAME}" \
    --query value \
    -o tsv | base64 -d > "${PFX_TMP}"

CERT_OUT="${CERTS_DIR}/universal-leaf.pem"
KEY_OUT="${CERTS_DIR}/universal-leaf.key"

openssl pkcs12 -in "${PFX_TMP}" -passin pass: -nokeys -clcerts -out "${CERT_OUT}" >/dev/null 2>&1
openssl pkcs12 -in "${PFX_TMP}" -passin pass: -nocerts -nodes -passout pass: -out "${KEY_OUT}" >/dev/null 2>&1

chmod 600 "${KEY_OUT}"
chmod 644 "${CERT_OUT}"

CERT_CRT_MOD="$(openssl x509 -in "${CERT_OUT}" -noout -modulus | openssl md5)"
CERT_KEY_MOD="$(openssl rsa -in "${KEY_OUT}" -noout -modulus 2>/dev/null | openssl md5)"
if [ "${CERT_CRT_MOD}" != "${CERT_KEY_MOD}" ]; then
    echo "ERROR: cert and key moduli do not match. Refusing to continue." >&2
    exit 1
fi

echo "Cert : ${CERT_OUT}"
openssl x509 -in "${CERT_OUT}" -noout -subject -issuer -dates | sed 's/^/  /'
echo "Key  : ${KEY_OUT}"

echo
echo "Smoke test against api.korenet.cloud (expect HTTP code != 400 if mTLS chain accepted):"
HTTP_CODE="$(curl -sS -o /dev/null -w '%{http_code}' \
    --max-time 15 \
    --cert "${CERT_OUT}" \
    --key "${KEY_OUT}" \
    https://api.korenet.cloud/health 2>/dev/null || true)"
echo "  /health HTTP ${HTTP_CODE}"
if [ "${HTTP_CODE}" = "400" ]; then
    echo "  WARN: server returned 400 — mTLS handshake may have failed." >&2
fi
