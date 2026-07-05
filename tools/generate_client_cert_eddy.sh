#!/usr/bin/env bash
set -euo pipefail

USER_EMAIL="${EDDY_EMAIL:-eddy@korenet.vip}"
CERT_PASSWORD="${EDDY_CERT_PASSWORD:-}"
CERT_DIR="$(pwd)/certs"
CERT_NAME="eddy-korenet-client"
DAYS_VALID=365

if [ -z "$CERT_PASSWORD" ]; then
    echo "Error: EDDY_CERT_PASSWORD environment variable is not set"
    echo "Please set it with: export EDDY_CERT_PASSWORD='your-password'"
    exit 1
fi

echo "🔐 Generating client certificate for ${USER_EMAIL}"
echo "================================================"

mkdir -p "${CERT_DIR}"

echo "📝 Step 1: Generating private key..."
openssl genrsa -out "${CERT_DIR}/${CERT_NAME}.key" 4096

echo "📝 Step 2: Generating certificate signing request..."
openssl req -new -key "${CERT_DIR}/${CERT_NAME}.key" \
    -out "${CERT_DIR}/${CERT_NAME}.csr" \
    -subj "/C=ZA/ST=Gauteng/L=Johannesburg/O=KoreNet/OU=Development/CN=${USER_EMAIL}/emailAddress=${USER_EMAIL}"

echo "📝 Step 3: Generating self-signed certificate (valid for ${DAYS_VALID} days)..."
openssl x509 -req -days ${DAYS_VALID} \
    -in "${CERT_DIR}/${CERT_NAME}.csr" \
    -signkey "${CERT_DIR}/${CERT_NAME}.key" \
    -out "${CERT_DIR}/${CERT_NAME}.crt" \
    -extfile <(printf "subjectAltName=email:${USER_EMAIL}\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=clientAuth")

echo "📝 Step 4: Creating PFX bundle with password..."
openssl pkcs12 -export \
    -out "${CERT_DIR}/${CERT_NAME}.pfx" \
    -inkey "${CERT_DIR}/${CERT_NAME}.key" \
    -in "${CERT_DIR}/${CERT_NAME}.crt" \
    -passout pass:"${CERT_PASSWORD}"

echo "📝 Step 5: Creating PEM bundle..."
cat "${CERT_DIR}/${CERT_NAME}.crt" "${CERT_DIR}/${CERT_NAME}.key" > "${CERT_DIR}/${CERT_NAME}.pem"

echo ""
echo "✅ Certificate generation complete!"
echo "================================================"
echo "📁 Certificate files created in: ${CERT_DIR}"
echo ""
echo "Files generated:"
echo "  - ${CERT_NAME}.key     (Private key)"
echo "  - ${CERT_NAME}.crt     (Certificate)"
echo "  - ${CERT_NAME}.csr     (Certificate signing request)"
echo "  - ${CERT_NAME}.pfx     (PFX bundle with password)"
echo "  - ${CERT_NAME}.pem     (PEM bundle)"
echo ""
echo "🔑 Certificate password: ${CERT_PASSWORD}"
echo "📧 User email: ${USER_EMAIL}"
echo ""

echo "📋 Certificate details:"
openssl x509 -in "${CERT_DIR}/${CERT_NAME}.crt" -noout -subject -issuer -dates -fingerprint

echo ""
echo "================================================"
echo "Usage instructions:"
echo ""
echo "For Rails configuration, add to config/application.rb:"
echo "  config.force_ssl = true"
echo "  config.ssl_options = {"
echo "    client_cert_required: true,"
echo "    ca_file: '${CERT_DIR}/${CERT_NAME}.crt'"
echo "  }"
echo ""
echo "For developer use with curl:"
echo "  curl --cert ${CERT_DIR}/${CERT_NAME}.pem --key ${CERT_DIR}/${CERT_NAME}.key https://api.korenet.cloud/api/health"
echo ""
echo "For developer use with PFX:"
echo "  curl --cert-type P12 --cert ${CERT_DIR}/${CERT_NAME}.pfx:${CERT_PASSWORD} https://api.korenet.cloud/api/health"
echo ""
echo "To import into Azure Key Vault:"
echo "  az keyvault certificate import --vault-name korenet-kv --name ${CERT_NAME} --file ${CERT_DIR}/${CERT_NAME}.pfx --password '${CERT_PASSWORD}'"
echo ""
