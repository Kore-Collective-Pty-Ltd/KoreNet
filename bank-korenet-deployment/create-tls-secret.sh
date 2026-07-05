#!/bin/bash

set -euo pipefail

VAULT_NAME="korenet-kv"
CERT_NAME="wildcardcloudcert4f0cf0a3-e0bb-478b-9662-f57498140f54"
SECRET_NAME="korenetcloud"
NAMESPACE="default"

echo "🔐 Creating TLS secret from Azure Key Vault..."

TMP_DIR=$(mktemp -d)
trap "rm -rf $TMP_DIR" EXIT

echo "📥 Downloading certificate from Azure Key Vault..."
az keyvault secret download \
  --vault-name "$VAULT_NAME" \
  --name "$CERT_NAME" \
  --file "$TMP_DIR/wildcardcloudcert.pfx" \
  --encoding base64

echo "🔓 Extracting full certificate chain and key..."
openssl pkcs12 \
  -in "$TMP_DIR/wildcardcloudcert.pfx" \
  -nodes \
  -passin pass: \
  -out "$TMP_DIR/wildcardcloudcert.crt" \
  -nokeys

openssl pkcs12 \
  -in "$TMP_DIR/wildcardcloudcert.pfx" \
  -nodes \
  -passin pass: \
  -out "$TMP_DIR/wildcardcloudcert.key" \
  -nocerts

echo "✅ Verifying certificate..."
openssl x509 -in "$TMP_DIR/wildcardcloudcert.crt" -noout -subject -issuer -dates

echo "🔧 Creating Kubernetes TLS secret..."
kubectl create secret tls "$SECRET_NAME" \
  --cert="$TMP_DIR/wildcardcloudcert.crt" \
  --key="$TMP_DIR/wildcardcloudcert.key" \
  --namespace="$NAMESPACE" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "✅ Verifying secret creation..."
kubectl get secret "$SECRET_NAME" -n "$NAMESPACE"
kubectl describe secret "$SECRET_NAME" -n "$NAMESPACE"

echo "✅ TLS secret '$SECRET_NAME' created successfully in namespace '$NAMESPACE'"
echo "📋 Certificate details:"
kubectl get secret "$SECRET_NAME" -n "$NAMESPACE" -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -subject -issuer -dates
