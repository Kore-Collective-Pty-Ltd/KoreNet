#!/bin/bash

set -e

echo "🔐 Creating CryptoHost Service Secrets"
echo "====================================="

NAMESPACE=${NAMESPACE:-korenet}

echo "Namespace: $NAMESPACE"
echo ""

echo "📋 Checking if namespace exists..."
if ! kubectl get namespace $NAMESPACE &> /dev/null; then
    echo "Creating namespace: $NAMESPACE"
    kubectl create namespace $NAMESPACE
else
    echo "✅ Namespace $NAMESPACE exists"
fi

echo ""
echo "🔑 Generating CryptoHost secrets..."

echo "Generating superadmin password hash..."
CRYPTOHOST_PASSWORD_HASH=$(echo -n "${KORENET_SUPERADMIN_PASSWORD:?KORENET_SUPERADMIN_PASSWORD must be set from Key Vault}cryptohost_salt_korenet_2025" | openssl dgst -sha256 -binary | base64)

echo "Generating RSA private key..."
RSA_PRIVATE_KEY=$(openssl genrsa 2048 | base64 -w 0)

echo ""
echo "📦 Creating cryptohost-service-secrets..."
kubectl create secret generic cryptohost-service-secrets \
  --from-literal=superadmin-password-hash="${CRYPTOHOST_PASSWORD_HASH}" \
  --from-literal=rsa-private-key="${RSA_PRIVATE_KEY}" \
  --namespace=$NAMESPACE \
  --dry-run=client -o yaml | kubectl apply -f -

echo ""
echo "✅ CryptoHost secrets created successfully!"
echo ""
echo "📋 Secret summary:"
echo "  - cryptohost-service-secrets"
echo "    - superadmin-password-hash: ✅"
echo "    - rsa-private-key: ✅"
echo ""
echo "🎉 CryptoHost service secrets are ready for deployment!"
