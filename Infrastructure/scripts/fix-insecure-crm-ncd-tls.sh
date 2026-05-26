#!/usr/bin/env bash
# Fix browser "Not secure" on CRM/NCD (and fleet): replace Kore Collective private-CA certs
# with GoDaddy wildcardcloudcert-fullchain on all ingresses.
#
# Root cause: secret wildcard-korenet-cloud-tls (and similar) held an internal
# Kore Collective Root CA cert — trusted only inside KoreNet, not by browsers.
#
# Requires: az login (for key), kubectl + AKS credentials, complete_chain.crt at repo root.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"
export PATH="${PATH}:${HOME}/.local/bin}:/usr/local/bin"

echo "== 1/5 Sync GoDaddy full-chain TLS secrets to all namespaces =="
bash Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh

echo "== 2/5 Mirror canonical secret to legacy secret names (in-cluster drift) =="
LEGACY_NAMES="${TLS_LEGACY_SECRET_NAMES:-wildcard-korenet-cloud-tls,wildcardcloudcert,korenetcloud,crm-portal-tls,ncd-portal-tls}"
WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT
IFS=',' read -ra LEGACY <<<"$LEGACY_NAMES"
for ns in default korenet korenetprod; do
  kubectl get namespace "$ns" >/dev/null 2>&1 || continue
  kubectl -n "$ns" get secret wildcardcloudcert-fullchain -o jsonpath='{.data.tls\.crt}' \
    | base64 -d >"$WORKDIR/tls.crt" || continue
  kubectl -n "$ns" get secret wildcardcloudcert-fullchain -o jsonpath='{.data.tls\.key}' \
    | base64 -d >"$WORKDIR/tls.key" || continue
  for leg in "${LEGACY[@]}"; do
    leg=$(echo "$leg" | xargs)
    [[ -z "$leg" ]] && continue
    kubectl -n "$ns" delete secret "$leg" --ignore-not-found
    kubectl -n "$ns" create secret tls "$leg" \
      --cert="$WORKDIR/tls.crt" \
      --key="$WORKDIR/tls.key"
    echo "[ok] $ns/$leg <- wildcardcloudcert-fullchain"
  done
done

echo "== 3/5 Strip cert-manager from wildcard ingresses =="
bash Infrastructure/scripts/strip-certmanager-wildcard-annotations.sh

echo "== 4/5 Patch all ingress secretName -> wildcardcloudcert-fullchain =="
bash Infrastructure/scripts/patch-all-ingresses-tls.sh

echo "== 5/5 Apply canonical CRM / NCD / API ingress manifests =="
kubectl apply -f ops/ingress/crm.korenet.cloud.yaml
kubectl apply -f ops/ingress/ncd.korenet.cloud.yaml
kubectl apply -f ops/ingress/api.korenet.cloud.yaml

echo "== 6/6 Force-reload nginx ingress (pick up new TLS secrets) =="
kubectl -n ingress-nginx rollout restart deployment/ingress-nginx-controller 2>/dev/null \
  || kubectl -n ingress-nginx rollout restart daemonset/ingress-nginx-controller 2>/dev/null \
  || echo "WARN: could not restart ingress-nginx (reload may still occur automatically)"

echo ""
echo "Verify (issuer must be Go Daddy Secure Certificate Authority - G2):"
for h in crm ncd api; do
  printf "  %s.korenet.cloud: " "$h"
  echo | openssl s_client -connect "${h}.korenet.cloud:443" -servername "${h}.korenet.cloud" 2>/dev/null \
    | openssl x509 -noout -issuer 2>/dev/null | sed 's/issuer=//'
done
