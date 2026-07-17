#!/usr/bin/env bash
set -euo pipefail

NS="${NS:-korenet-prod}"
KV="${KV:-koreconfigsa}"

echo "Creating/updating Kubernetes secrets in namespace ${NS}"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl not found. Install kubectl and ensure you have AKS credentials."
  exit 1
fi

SENTINEL_BEARER_VAL="${SENTINEL_BEARER_VAL:-}"
SUPERADMIN_BEARER_VAL="${SUPERADMIN_BEARER_VAL:-}"

if [[ -n "${SENTINEL_BEARER_VAL}" ]]; then
  kubectl -n "${NS}" delete secret sentinel-secrets >/dev/null 2>&1 || true
  kubectl -n "${NS}" create secret generic sentinel-secrets --from-literal=SENTINEL_BEARER="${SENTINEL_BEARER_VAL}"
  echo "Created secret: sentinel-secrets"
else
  echo "SENTINEL_BEARER_VAL not provided; skipping sentinel-secrets"
fi

if [[ -n "${SUPERADMIN_BEARER_VAL}" ]]; then
  kubectl -n "${NS}" delete secret superadmin-bearer >/dev/null 2>&1 || true
  kubectl -n "${NS}" create secret generic superadmin-bearer --from-literal=SUPERADMIN_BEARER="${SUPERADMIN_BEARER_VAL}"
  echo "Created secret: superadmin-bearer"
else
  echo "SUPERADMIN_BEARER_VAL not provided; skipping superadmin-bearer"
fi

echo "Kubernetes secrets setup complete."
