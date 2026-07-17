#!/usr/bin/env bash
# Sync GoDaddy *.korenet.cloud TLS secret (leaf + intermediate) into Kubernetes.
# Creates/updates kubernetes.io/tls secret wildcardcloudcert-fullchain per namespace.
#
# Requires: kubectl, openssl, python3, repo-root complete_chain.crt (or --refresh from KV)
#
# Usage:
#   ./Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh
#   NAMESPACE=korenet,default ./Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh
#
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

SECRET_NAME="${TLS_SECRET_NAME:-wildcardcloudcert-fullchain}"
NAMESPACES="${NAMESPACES:-default,korenet,korenet-database,korenet-umbrella,koreid-deals,korenetprod,satellite-network,universal-core,validators}"

if [[ ! -f complete_chain.crt ]]; then
  echo "complete_chain.crt not found at repo root; run: python Scripts/resolve_godaddy_korenetcloud_mtls.py --refresh" >&2
  exit 1
fi

export PATH="${PATH}:${HOME}/.local/bin}"

if [[ -n "${TLS_KEY_FILE:-}" && -f "${TLS_KEY_FILE}" ]]; then
  KEY_FILE="${TLS_KEY_FILE}"
else
  if [[ ! -f infra/agent-identity/mtls-cache/godaddy-korenetcloud.key ]]; then
    if command -v az >/dev/null 2>&1; then
      python3 Scripts/resolve_godaddy_korenetcloud_mtls.py --refresh >/dev/null 2>&1 || true
    else
      echo "hint: populate infra/agent-identity/mtls-cache/godaddy-korenetcloud.key or set TLS_KEY_FILE" >&2
    fi
  fi
  PATHS="$(python3 Scripts/resolve_godaddy_korenetcloud_mtls.py --print-paths)"
  KEY_FILE="$(echo "$PATHS" | python3 -c 'import json,sys; print(json.load(sys.stdin)["key"])')"
fi
CERT_CHAIN="$REPO_ROOT/complete_chain.crt"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl not found; install kubectl and configure KUBECONFIG for the target AKS cluster" >&2
  exit 1
fi
if ! kubectl cluster-info >/dev/null 2>&1; then
  echo "kubectl is not connected to a cluster (check KUBECONFIG / az aks get-credentials)" >&2
  exit 1
fi

WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT

# tls.crt must be PEM with leaf first, then intermediates (GoDaddy gd_bundle)
cp "$CERT_CHAIN" "$WORKDIR/tls.crt"
cp "$KEY_FILE" "$WORKDIR/tls.key"

# Optional: append GoDaddy root if not already in chain
if [[ -f godaddy_intermediate.crt ]]; then
  if ! grep -q "Go Daddy Secure Certificate Authority" "$WORKDIR/tls.crt" 2>/dev/null; then
    cat godaddy_intermediate.crt >>"$WORKDIR/tls.crt"
  fi
fi

openssl x509 -in "$WORKDIR/tls.crt" -noout -subject >/dev/null

# Reject Kore Collective private-CA material (browsers show "Not secure")
issuer="$(openssl x509 -in "$WORKDIR/tls.crt" -noout -issuer 2>/dev/null || true)"
if echo "$issuer" | grep -qi 'Kore Collective'; then
  echo "ERROR: tls.crt is signed by Kore Collective private CA, not GoDaddy. Use complete_chain.crt + GoDaddy key from Key Vault." >&2
  exit 1
fi
if ! echo "$issuer" | grep -qi 'Go Daddy'; then
  echo "WARN: tls.crt issuer is not GoDaddy: $issuer" >&2
fi

cert_mod="$(openssl x509 -in "$WORKDIR/tls.crt" -noout -modulus | openssl md5 | awk '{print $2}')"
key_mod="$(openssl rsa -in "$WORKDIR/tls.key" -noout -modulus 2>/dev/null | openssl md5 | awk '{print $2}')"
if [[ "$cert_mod" != "$key_mod" ]]; then
  echo "ERROR: private key does not match leaf certificate in complete_chain.crt (modulus mismatch)." >&2
  echo "Fetch the correct GoDaddy key: az keyvault secret download from koreconfigsa (see Scripts/resolve_godaddy_korenetcloud_mtls.py)" >&2
  exit 1
fi

IFS=',' read -ra NS_LIST <<<"$NAMESPACES"
for ns in "${NS_LIST[@]}"; do
  ns="$(echo "$ns" | xargs)"
  [[ -z "$ns" ]] && continue
  kubectl create namespace "$ns" --dry-run=client -o yaml | kubectl apply -f - >/dev/null
  kubectl -n "$ns" delete secret "$SECRET_NAME" --ignore-not-found=true >/dev/null 2>&1 || true
  kubectl -n "$ns" create secret tls "$SECRET_NAME" \
    --cert="$WORKDIR/tls.crt" \
    --key="$WORKDIR/tls.key"
  echo "[ok] secret/$SECRET_NAME -> namespace/$ns"
done

echo "Done. Ingresses should reference secretName: $SECRET_NAME"
