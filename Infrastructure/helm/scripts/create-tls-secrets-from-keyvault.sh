<<<<<<< HEAD
#!/usr/bin/env bash
set -euo pipefail

VAULT_NAME="koreconfigsa"
CLOUD_CERT_NAME="wildcardcloudcert"
VIP_CERT_NAME="wildcardvipcert"
PFX_PASSWORD=""
NAMESPACE="korenet"
API_TLS_SECRET="korenet-api-tls"
MONITOR_TLS_SECRET="paylockx-monitor-tls"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --vault|-v)
      VAULT_NAME="$2"; shift 2 ;;
    --cloud-secret-name)
      CLOUD_CERT_NAME="$2"; shift 2 ;;
    --vip-secret-name)
      VIP_CERT_NAME="$2"; shift 2 ;;
    --pfx-password|-p)
      PFX_PASSWORD="$2"; shift 2 ;;
    --namespace|-n)
      NAMESPACE="$2"; shift 2 ;;
    --api-tls-secret)
      API_TLS_SECRET="$2"; shift 2 ;;
    --monitor-tls-secret)
      MONITOR_TLS_SECRET="$2"; shift 2 ;;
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
base64 -d cloud.pfx > cloud.pfx.bin || cp cloud.pfx cloud.pfx.bin
if [ -n "$PFX_PASSWORD" ]; then
  openssl pkcs12 -in cloud.pfx.bin -clcerts -nokeys -out cloud.crt -passin pass:"$PFX_PASSWORD"
  openssl pkcs12 -in cloud.pfx.bin -nocerts -nodes -out cloud.key -passin pass:"$PFX_PASSWORD"
else
  openssl pkcs12 -in cloud.pfx.bin -clcerts -nokeys -out cloud.crt -nodes
  openssl pkcs12 -in cloud.pfx.bin -nocerts -nodes -out cloud.key
fi
kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
kubectl -n "$NAMESPACE" delete secret "$API_TLS_SECRET" >/dev/null 2>&1 || true
kubectl -n "$NAMESPACE" create secret tls "$API_TLS_SECRET" --cert=cloud.crt --key=cloud.key

download_pfx "$VIP_CERT_NAME" vip.pfx
base64 -d vip.pfx > vip.pfx.bin || cp vip.pfx vip.pfx.bin
if [ -n "$PFX_PASSWORD" ]; then
  openssl pkcs12 -in vip.pfx.bin -clcerts -nokeys -out vip.crt -passin pass:"$PFX_PASSWORD"
  openssl pkcs12 -in vip.pfx.bin -nocerts -nodes -out vip.key -passin pass:"$PFX_PASSWORD"
else
  openssl pkcs12 -in vip.pfx.bin -clcerts -nokeys -out vip.crt -nodes
  openssl pkcs12 -in vip.pfx.bin -nocerts -nodes -out vip.key
fi
kubectl -n "$NAMESPACE" delete secret "$MONITOR_TLS_SECRET" >/dev/null 2>&1 || true
kubectl -n "$NAMESPACE" create secret tls "$MONITOR_TLS_SECRET" --cert=vip.crt --key=vip.key

popd >/dev/null
echo "Created secrets $API_TLS_SECRET and $MONITOR_TLS_SECRET in namespace $NAMESPACE"
||||||| merged common ancestors
=======
#!/usr/bin/env bash
set -euo pipefail

VAULT_NAME="koreconfigsa"
CLOUD_CERT_NAME="wildcardcloudcert"
VIP_CERT_NAME="wildcardvipcert"
PFX_PASSWORD=""
NAMESPACE="korenet"
API_TLS_SECRET="korenet-api-tls"
MONITOR_TLS_SECRET="paylockx-monitor-tls"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --vault|-v)
      VAULT_NAME="$2"; shift 2 ;;
    --cloud-secret-name)
      CLOUD_CERT_NAME="$2"; shift 2 ;;
    --vip-secret-name)
      VIP_CERT_NAME="$2"; shift 2 ;;
    --pfx-password|-p)
      PFX_PASSWORD="$2"; shift 2 ;;
    --namespace|-n)
      NAMESPACE="$2"; shift 2 ;;
    --api-tls-secret)
      API_TLS_SECRET="$2"; shift 2 ;;
    --monitor-tls-secret)
      MONITOR_TLS_SECRET="$2"; shift 2 ;;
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

popd >/dev/null
echo "Created secrets $API_TLS_SECRET and $MONITOR_TLS_SECRET in namespace $NAMESPACE"
>>>>>>> origin/main
