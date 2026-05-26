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
python3 Scripts/resolve_godaddy_korenetcloud_mtls.py --refresh >/dev/null 2>&1 || true
PATHS="$(python3 Scripts/resolve_godaddy_korenetcloud_mtls.py --print-paths)"
KEY_FILE="$(echo "$PATHS" | python3 -c 'import json,sys; print(json.load(sys.stdin)["key"])')"
CERT_CHAIN="$REPO_ROOT/complete_chain.crt"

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
