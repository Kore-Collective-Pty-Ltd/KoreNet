#!/usr/bin/env bash
set -euo pipefail

VAULT_NAME="korenet-kv"
CLOUD_CERT_NAME="korenetcloud2a355947-4abf-421a-88e0-80df83a72a94"
VIP_CERT_NAME="korenetvipe7163959-e107-4c59-a9bb-34d9ee14705c"
BANK_CERT_NAME="wildcardbankcertf0e1b16f-18f8-4158-a34c-f6db5649d0e2"
PFX_PASSWORD=""
NAMESPACE="korenet"
API_TLS_SECRET="korenetcloud"
MONITOR_TLS_SECRET="korenetvip"
BANK_TLS_SECRET="wildcardbankcert"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --vault|-v)
      VAULT_NAME="$2"; shift 2 ;;
    --cloud-secret-name)
      CLOUD_CERT_NAME="$2"; shift 2 ;;
    --vip-secret-name)
      VIP_CERT_NAME="$2"; shift 2 ;;
    --bank-secret-name)
      BANK_CERT_NAME="$2"; shift 2 ;;
    --pfx-password|-p)
      PFX_PASSWORD="$2"; shift 2 ;;
    --namespace|-n)
      NAMESPACE="$2"; shift 2 ;;
    --api-tls-secret)
      API_TLS_SECRET="$2"; shift 2 ;;
    --monitor-tls-secret)
      MONITOR_TLS_SECRET="$2"; shift 2 ;;
    --bank-tls-secret)
      BANK_TLS_SECRET="$2"; shift 2 ;;
    *)
      break ;;
  esac
done

if [ -z "$PFX_PASSWORD" ]; then
  if [ $# -ge 4 ]; then
    VAULT_NAME="${1:-$VAULT_NAME}"
    CLOUD_CERT_NAME="${2:-$CLOUD_CERT_NAME}"
    VIP_CERT_NAME="${3:-$VIP_CERT_NAME}"
    PFX_PASSWORD="${4:-$PFX_PASSWORD}"
    NAMESPACE="${5:-$NAMESPACE}"
    API_TLS_SECRET="${6:-$API_TLS_SECRET}"
    MONITOR_TLS_SECRET="${7:-$MONITOR_TLS_SECRET}"
  fi
fi

if [ -z "$PFX_PASSWORD" ]; then
  echo "Warning: PFX password not provided, trying empty password for KoreNet wildcard certificates"
  PFX_PASSWORD=""
fi

download_pfx() {
  local name="$1"
  local outfile="$2"
  set +e
  az keyvault secret download --vault-name "$VAULT_NAME" -n "$name" -f "$outfile"
  rc=$?
  set -e
  if [ $rc -ne 0 ]; then
    echo "Failed to download PFX as a secret from Key Vault for '$name'. Ensure the certificate was imported with private key and that this principal has secrets get permission." >&2
  fi
  return $rc
}

WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT
mkdir -p "$WORKDIR"
pushd "$WORKDIR" >/dev/null

download_pfx "$CLOUD_CERT_NAME" cloud.pfx
openssl pkcs12 -in cloud.pfx -clcerts -nokeys -out cloud.crt -passin pass:"$PFX_PASSWORD"
openssl pkcs12 -in cloud.pfx -nocerts -nodes -out cloud.key -passin pass:"$PFX_PASSWORD"
kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
kubectl -n "$NAMESPACE" delete secret "$API_TLS_SECRET" >/dev/null 2>&1 || true
kubectl -n "$NAMESPACE" create secret tls "$API_TLS_SECRET" --cert=cloud.crt --key=cloud.key

download_pfx "$VIP_CERT_NAME" vip.pfx
openssl pkcs12 -in vip.pfx -clcerts -nokeys -out vip.crt -passin pass:"$PFX_PASSWORD"
openssl pkcs12 -in vip.pfx -nocerts -nodes -out vip.key -passin pass:"$PFX_PASSWORD"
kubectl -n "$NAMESPACE" delete secret "$MONITOR_TLS_SECRET" >/dev/null 2>&1 || true
kubectl -n "$NAMESPACE" create secret tls "$MONITOR_TLS_SECRET" --cert=vip.crt --key=vip.key

download_pfx "$BANK_CERT_NAME" bank.pfx
openssl pkcs12 -in bank.pfx -clcerts -nokeys -out bank.crt -passin pass:"$PFX_PASSWORD"
openssl pkcs12 -in bank.pfx -nocerts -nodes -out bank.key -passin pass:"$PFX_PASSWORD"
kubectl -n "$NAMESPACE" delete secret "$BANK_TLS_SECRET" >/dev/null 2>&1 || true
kubectl -n "$NAMESPACE" create secret tls "$BANK_TLS_SECRET" --cert=bank.crt --key=bank.key

popd >/dev/null
echo "Created secrets $API_TLS_SECRET (wildcardcloudcert), $MONITOR_TLS_SECRET (wildcardvipcert), and $BANK_TLS_SECRET (wildcardbankcert) in namespace $NAMESPACE"
