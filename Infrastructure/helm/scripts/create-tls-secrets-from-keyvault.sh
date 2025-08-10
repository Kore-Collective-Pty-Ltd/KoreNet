#!/usr/bin/env bash
set -euo pipefail

VAULT_NAME="${1:-korenet-vault}"
CLOUD_CERT_NAME="${2:-wildcardcloudcert}"
VIP_CERT_NAME="${3:-wildcardvipcert}"
PFX_PASSWORD="${4:-}"
NAMESPACE="${5:-korenet}"
API_TLS_SECRET="${6:-korenet-api-tls}"
MONITOR_TLS_SECRET="${7:-paylockx-monitor-tls}"

if [ -z "$PFX_PASSWORD" ]; then
  echo "Missing PFX password"
  exit 2
fi

WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT

mkdir -p "$WORKDIR"
pushd "$WORKDIR" >/dev/null

az keyvault certificate download --vault-name "$VAULT_NAME" -n "$CLOUD_CERT_NAME" -f cloud.pfx -e PKCS12
openssl pkcs12 -in cloud.pfx -clcerts -nokeys -out cloud.crt -passin pass:"$PFX_PASSWORD"
openssl pkcs12 -in cloud.pfx -nocerts -nodes -out cloud.key -passin pass:"$PFX_PASSWORD"
kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
kubectl -n "$NAMESPACE" delete secret "$API_TLS_SECRET" >/dev/null 2>&1 || true
kubectl -n "$NAMESPACE" create secret tls "$API_TLS_SECRET" --cert=cloud.crt --key=cloud.key

az keyvault certificate download --vault-name "$VAULT_NAME" -n "$VIP_CERT_NAME" -f vip.pfx -e PKCS12
openssl pkcs12 -in vip.pfx -clcerts -nokeys -out vip.crt -passin pass:"$PFX_PASSWORD"
openssl pkcs12 -in vip.pfx -nocerts -nodes -out vip.key -passin pass:"$PFX_PASSWORD"
kubectl -n "$NAMESPACE" delete secret "$MONITOR_TLS_SECRET" >/dev/null 2>&1 || true
kubectl -n "$NAMESPACE" create secret tls "$MONITOR_TLS_SECRET" --cert=vip.crt --key=vip.key

popd >/dev/null
echo "Created secrets $API_TLS_SECRET and $MONITOR_TLS_SECRET in namespace $NAMESPACE"
