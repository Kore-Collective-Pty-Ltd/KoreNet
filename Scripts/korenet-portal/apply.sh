#!/usr/bin/env bash
#
# apply.sh — apply / re-apply the KoreNet Tenant Portal manifests to AKS.
#
# Prerequisites:
#   - kubeconfig pointing at `akskoreneet` (eastus)
#   - `acr-pull-secret` present in `korenet` namespace
#   - `default/wildcardcloudcert-fullchain` present (GoDaddy *.korenet.cloud full chain)

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$HERE/../.." && pwd)"
MANIFESTS="${REPO_ROOT}/Infrastructure/k8s/korenet-portal"

echo "==> ensuring namespace, TLS copy, and session secret exist"
kubectl apply -f "${MANIFESTS}/namespace.yaml"

# Ensure GoDaddy full-chain TLS exists in default, then copy into korenet (idempotent)
if ! kubectl -n default get secret wildcardcloudcert-fullchain >/dev/null 2>&1; then
  "${REPO_ROOT}/Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh"
fi
kubectl -n default get secret wildcardcloudcert-fullchain -o json \
  | jq '{apiVersion,kind,type,data,metadata:{name:"wildcardcloudcert-fullchain",namespace:"korenet"}}' \
  | kubectl apply -f -

# Create the session secret only if missing
if ! kubectl -n korenet get secret korenet-portal-session >/dev/null 2>&1; then
  echo "==> creating korenet-portal-session"
  kubectl -n korenet create secret generic korenet-portal-session \
    --from-literal=KORENET_SESSION_SECRET="$(openssl rand -base64 48)"
fi

echo "==> applying portal Deployment / Service / Ingress"
kubectl apply -k "${MANIFESTS}"

echo "==> waiting for rollout"
kubectl -n korenet rollout status deployment/korenet-portal

echo "==> smoke test"
for h in korenet.cloud www.korenet.cloud tenant.korenet.cloud; do
  code=$(curl -sS -o /dev/null --resolve "${h}:443:172.191.98.135" \
    -w '%{http_code}' "https://${h}/healthz" --max-time 10)
  echo "  https://${h}/healthz → ${code}"
done
