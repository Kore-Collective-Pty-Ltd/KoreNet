#!/bin/bash
set -euo pipefail


NAMESPACE="korenet"
SECRET_NAME="client-ca-secret"
CA_CERT_PATH="${1:-}"

echo "================================================================================"
echo "Create Client CA Secret for Zero-Trust mTLS"
echo "================================================================================"
echo "Namespace: $NAMESPACE"
echo "Secret Name: $SECRET_NAME"
echo "================================================================================"

if [ -z "$CA_CERT_PATH" ]; then
    echo ""
    echo "ERROR: CA certificate path not provided"
    echo ""
    echo "Usage: $0 <path-to-ca-cert.pem>"
    echo ""
    echo "The CA certificate should be the issuing CA that signed the client certificates."
    echo "For self-signed certificates, use the client certificate itself as the CA."
    echo ""
    echo "To extract CA from Azure Key Vault:"
    echo "  az keyvault certificate download --vault-name korenet-kv --name bryan-korenet-superadmin-pfx --file cert.pfx"
    echo "  openssl pkcs12 -in cert.pfx -cacerts -nokeys -out ca.pem"
    echo ""
    exit 1
fi

if [ ! -f "$CA_CERT_PATH" ]; then
    echo "ERROR: CA certificate file not found: $CA_CERT_PATH"
    exit 1
fi

echo "✓ CA certificate file: $CA_CERT_PATH"
echo ""

if kubectl get secret "$SECRET_NAME" -n "$NAMESPACE" &>/dev/null; then
    echo "⚠ Secret $SECRET_NAME already exists in namespace $NAMESPACE"
    read -p "Delete and recreate? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Deleting existing secret..."
        kubectl delete secret "$SECRET_NAME" -n "$NAMESPACE"
        echo "✓ Deleted existing secret"
    else
        echo "Aborted"
        exit 0
    fi
fi

echo ""
echo "Creating secret..."
kubectl create secret generic "$SECRET_NAME" \
    --from-file=ca.crt="$CA_CERT_PATH" \
    -n "$NAMESPACE"

if [ $? -eq 0 ]; then
    echo "✓ Created secret: $NAMESPACE/$SECRET_NAME"
else
    echo "✗ Failed to create secret"
    exit 1
fi

echo ""
echo "Verifying secret..."
kubectl get secret "$SECRET_NAME" -n "$NAMESPACE" -o yaml | grep -A 5 "data:"

echo ""
echo "================================================================================"
echo "✓ Client CA secret created successfully!"
echo "================================================================================"
echo ""
echo "Next steps:"
echo "1. Apply the Zero-Trust ingress configuration:"
echo "   kubectl apply -f Infrastructure/korenet-api-zerotrust-ingress.yaml"
echo ""
echo "2. Redeploy the KoreNet API with updated Program.cs"
echo ""
echo "3. Test Zero-Trust authentication:"
echo "   curl -v --cert client-cert.pem --key client-key.pem \\"
echo "     -H \"Authorization: Bearer \$KORENET_PROD_TOKEN\" \\"
echo "     https://api.korenet.cloud/api/health/zerotrust"
echo ""
echo "================================================================================"

exit 0
