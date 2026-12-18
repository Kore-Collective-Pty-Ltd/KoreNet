#!/usr/bin/env bash
# Apply trusted GoDaddy TLS to crm.korenet.cloud only (fastest fix for ERR_CERT_AUTHORITY_INVALID).
#
#   az login
#   az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
#   bash Infrastructure/scripts/apply-godaddy-tls-crm-only.sh
#
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"
export PATH="${PATH}:${HOME}/.local/bin}:/usr/local/bin"

NS="${CRM_NAMESPACE:-default}"
ING="${CRM_INGRESS:-crm-portal}"
HOST="${CRM_HOST:-crm.korenet.cloud}"
CANONICAL="${TLS_SECRET:-wildcardcloudcert-fullchain}"
# CRM ingress currently uses this legacy name in production:
LEGACY="${CRM_LEGACY_SECRET:-wildcard-korenet-cloud-tls}"

for cmd in az kubectl openssl; do
  command -v "$cmd" >/dev/null || { echo "Missing: $cmd" >&2; exit 1; }
done
kubectl cluster-info >/dev/null 2>&1 || {
  echo "Run: az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing" >&2
  exit 1
}

WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT
cd "$WORKDIR"

echo "== Fetch GoDaddy cert from Key Vault =="
bash "$REPO_ROOT/Infrastructure/scripts/fetch-godaddy-tls-from-keyvault.sh"

echo "== Write TLS secrets in namespace/$NS =="
for sec in "$CANONICAL" "$LEGACY" crm-portal-tls korenetcloud wildcardcloudcert; do
  kubectl -n "$NS" create secret tls "$sec" --cert=tls.crt --key=tls.key \
    --dry-run=client -o yaml | kubectl apply -f -
  echo "[ok] secret/$sec"
done

echo "== Patch ingress/$ING -> $CANONICAL =="
kubectl -n "$NS" annotate ingress "$ING" \
  cert-manager.io/cluster-issuer- cert-manager.io/issuer- --overwrite 2>/dev/null || true
kubectl apply -f "$REPO_ROOT/ops/ingress/crm.korenet.cloud.yaml"
kubectl -n "$NS" patch ingress "$ING" --type=json -p='[
  {"op":"replace","path":"/spec/tls/0/secretName","value":"'"$CANONICAL"'"},
  {"op":"replace","path":"/spec/tls/0/hosts/0","value":"'"$HOST"'"}
]' 2>/dev/null || kubectl apply -f "$REPO_ROOT/ops/ingress/crm.korenet.cloud.yaml"

echo "== Reload ingress-nginx =="
kubectl -n ingress-nginx rollout restart deployment/ingress-nginx-controller 2>/dev/null \
  || kubectl -n ingress-nginx rollout restart daemonset/ingress-nginx-controller 2>/dev/null \
  || true
sleep 15

echo "== Verify $HOST =="
issuer="$(echo | openssl s_client -connect "${HOST}:443" -servername "$HOST" 2>/dev/null \
  | openssl x509 -noout -issuer 2>/dev/null || true)"
echo "$issuer"
echo "$issuer" | grep -qi 'Go Daddy' || { echo "FAIL: still not GoDaddy [byte 0x97] wait 30s and retry verify" >&2; exit 1; }
echo "SUCCESS: $HOST now uses browser-trusted GoDaddy certificate."
