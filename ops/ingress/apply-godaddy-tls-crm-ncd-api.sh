#!/usr/bin/env bash
# Apply GoDaddy wildcard full-chain TLS to CRM, NCD, and API ingresses.
# Requires: kubectl connected to AKS, complete_chain.crt, and TLS private key (cache or KV).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

export PATH="${PATH}:${HOME}/.local/bin:/usr/local/bin"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "ERROR: kubectl not installed." >&2
  exit 1
fi
if ! kubectl cluster-info >/dev/null 2>&1; then
  cat >&2 <<'EOF'
ERROR: kubectl is not connected to a cluster.

On an operator machine with Azure access:
  az login
  az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
  bash ops/ingress/apply-godaddy-tls-crm-ncd-api.sh
EOF
  exit 1
fi

echo "Syncing wildcardcloudcert-fullchain from complete_chain.crt..."
bash Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh

echo "Applying canonical ingress manifests (CRM, NCD, API)..."
kubectl apply -f ops/ingress/crm.korenet.cloud.yaml
kubectl apply -f ops/ingress/ncd.korenet.cloud.yaml
kubectl apply -f ops/ingress/api.korenet.cloud.yaml

if [[ -f k8s/Patch-AllIngressesTlsCert.ps1 ]] && command -v pwsh >/dev/null 2>&1; then
  echo "Patching all ingresses to wildcardcloudcert-fullchain..."
  pwsh -File k8s/Patch-AllIngressesTlsCert.ps1
elif [[ -f Infrastructure/scripts/patch-all-ingresses-tls.sh ]]; then
  bash Infrastructure/scripts/patch-all-ingresses-tls.sh
fi

echo "Done. Verify with:"
echo "  openssl s_client -connect crm.korenet.cloud:443 -servername crm.korenet.cloud </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject"
echo "  openssl s_client -connect ncd.korenet.cloud:443 -servername ncd.korenet.cloud </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject"
echo "  openssl s_client -connect api.korenet.cloud:443 -servername api.korenet.cloud </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject"
