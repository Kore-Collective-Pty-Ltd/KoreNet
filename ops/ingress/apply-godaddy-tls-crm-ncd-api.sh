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

echo "Running full fleet TLS fix (GoDaddy full chain, all ingresses)..."
bash Infrastructure/scripts/fix-insecure-crm-ncd-tls.sh

echo "Done. Verify with:"
echo "  openssl s_client -connect crm.korenet.cloud:443 -servername crm.korenet.cloud </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject"
echo "  openssl s_client -connect ncd.korenet.cloud:443 -servername ncd.korenet.cloud </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject"
echo "  openssl s_client -connect api.korenet.cloud:443 -servername api.korenet.cloud </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject"
