#!/usr/bin/env bash
# Apply GoDaddy wildcard full-chain TLS to CRM, NCD, and API ingresses.
# Prerequisite: wildcardcloudcert-fullchain secret exists in target namespaces.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

echo "Syncing wildcardcloudcert-fullchain from complete_chain.crt..."
bash Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh

echo "Applying canonical ingress manifests (CRM, NCD, API)..."
kubectl apply -f ops/ingress/crm.korenet.cloud.yaml
kubectl apply -f ops/ingress/ncd.korenet.cloud.yaml
kubectl apply -f ops/ingress/api.korenet.cloud.yaml

echo "Done. Verify with:"
echo "  openssl s_client -connect crm.korenet.cloud:443 -servername crm.korenet.cloud </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject"
echo "  openssl s_client -connect ncd.korenet.cloud:443 -servername ncd.korenet.cloud </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject"
echo "  openssl s_client -connect api.korenet.cloud:443 -servername api.korenet.cloud </dev/null 2>/dev/null | openssl x509 -noout -issuer -subject"
