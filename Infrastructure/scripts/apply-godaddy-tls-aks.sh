#!/usr/bin/env bash
# Apply trusted GoDaddy wildcard TLS to AKS (CRM, NCD, API, all ingresses).
# Run on any machine with: az login, kubectl, aks credentials.
#
#   az login
#   az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
#   bash Infrastructure/scripts/apply-godaddy-tls-aks.sh
#
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"
export PATH="${PATH}:${HOME}/.local/bin}:/usr/local/bin"

for cmd in az kubectl openssl jq; do
  command -v "$cmd" >/dev/null || { echo "Missing: $cmd" >&2; exit 1; }
done
kubectl cluster-info >/dev/null 2>&1 || {
  echo "kubectl not connected. Run: az aks get-credentials -g korenetprod -n akskoreneet" >&2
  exit 1
}

WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT
cd "$WORKDIR"

echo "== Fetch GoDaddy cert + key from Azure Key Vault =="
bash "$REPO_ROOT/Infrastructure/scripts/fetch-godaddy-tls-from-keyvault.sh"

CANONICAL=wildcardcloudcert-fullchain
LEGACY="wildcard-korenet-cloud-tls wildcardcloudcert korenetcloud crm-portal-tls ncd-portal-tls korenet-api-tls korenet-api-wildcard-tls korenet-wildcard-cloud-tls"

echo "== Discover all cluster namespaces (with ingress + system targets) =="
mapfile -t ALL_NS < <(
  {
    kubectl get ingress -A -o jsonpath='{range .items[*]}{.metadata.namespace}{"\n"}{end}' 2>/dev/null || true
    kubectl get ns -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' 2>/dev/null || true
  } | sort -u
)
echo "Namespaces to sync TLS secrets: ${#ALL_NS[@]}"

echo "== Apply GoDaddy TLS secrets to every namespace =="
for ns in "${ALL_NS[@]}"; do
  [[ -z "$ns" ]] && continue
  [[ "$ns" == kube-* ]] && continue
  kubectl get namespace "$ns" >/dev/null 2>&1 || continue
  kubectl -n "$ns" create secret tls "$CANONICAL" --cert=tls.crt --key=tls.key \
    --dry-run=client -o yaml | kubectl apply -f -
  for leg in $LEGACY; do
    kubectl -n "$ns" create secret tls "$leg" --cert=tls.crt --key=tls.key \
      --dry-run=client -o yaml | kubectl apply -f -
  done
  echo "[ok] $ns"
done

echo "== Strip cert-manager from wildcard ingresses =="
bash "$REPO_ROOT/Infrastructure/scripts/strip-certmanager-wildcard-annotations.sh"

echo "== Patch all ingress TLS secretName =="
bash "$REPO_ROOT/Infrastructure/scripts/patch-all-ingresses-tls.sh"

echo "== Apply CRM / NCD / API ingress manifests =="
kubectl apply -f "$REPO_ROOT/ops/ingress/crm.korenet.cloud.yaml"
kubectl apply -f "$REPO_ROOT/ops/ingress/ncd.korenet.cloud.yaml"
kubectl apply -f "$REPO_ROOT/ops/ingress/api.korenet.cloud.yaml"

echo "== Reload ingress-nginx =="
kubectl -n ingress-nginx rollout restart deployment/ingress-nginx-controller 2>/dev/null \
  || kubectl -n ingress-nginx rollout restart daemonset/ingress-nginx-controller 2>/dev/null \
  || true
kubectl -n ingress-nginx rollout status deployment/ingress-nginx-controller --timeout=120s 2>/dev/null || sleep 20

echo "== Verify sample hosts + count ingress TLS patches =="
patched=$(kubectl get ingress -A -o json | jq '[.items[] | select(.spec.tls != null) | .spec.tls[]?.secretName] | map(select(. == "wildcardcloudcert-fullchain")) | length')
total=$(kubectl get ingress -A -o json | jq '[.items[] | select(.spec.tls != null)] | length')
echo "Ingress TLS entries on wildcardcloudcert-fullchain: $patched (ingress resources with tls: $total)"

fail=0
for h in crm ncd api; do
  issuer="$(echo | openssl s_client -connect "${h}.korenet.cloud:443" -servername "${h}.korenet.cloud" 2>/dev/null \
    | openssl x509 -noout -issuer 2>/dev/null || true)"
  echo "  ${h}.korenet.cloud: $issuer"
  echo "$issuer" | grep -qi 'Go Daddy' || fail=1
done
[[ "$fail" -eq 0 ]] || { echo "FAIL: CRM/NCD/API still not GoDaddy" >&2; exit 1; }
echo "SUCCESS: GoDaddy trusted certificate applied cluster-wide."
