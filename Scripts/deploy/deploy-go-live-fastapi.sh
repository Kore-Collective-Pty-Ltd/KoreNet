#!/usr/bin/env bash
# Build korenet-infrastructure-fastapi in ACR and roll out on AKS.
set -euo pipefail

REGISTRY="korenetsacr"
RESOURCE_GROUP="korenetprod"
IMAGE_REPO="korenet/korenet-infrastructure-fastapi"
CLUSTER="akskoreneet"
TAG=""
SKIP_BUILD=0

while [ $# -gt 0 ]; do
  case "$1" in
    --tag) TAG="${2:-}"; shift 2 ;;
    --cluster) CLUSTER="${2:-}"; shift 2 ;;
    --skip-build) SKIP_BUILD=1; shift ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${REPO_ROOT}"

if [ -x "${REPO_ROOT}/Scripts/deploy/sync-citibank-secrets-from-kv.sh" ]; then
  echo "Syncing Citibank CitiConnect secrets from Key Vault..."
  "${REPO_ROOT}/Scripts/deploy/sync-citibank-secrets-from-kv.sh" || echo "WARN: Citibank secret sync skipped/failed"
fi

if [ -x "${REPO_ROOT}/Scripts/deploy/sync-redis-secrets-from-kv.sh" ]; then
  echo "Syncing Redis connection string from Key Vault..."
  "${REPO_ROOT}/Scripts/deploy/sync-redis-secrets-from-kv.sh" || echo "WARN: Redis secret sync skipped/failed"
fi

if [ -z "${TAG}" ]; then
  TAG="$(git rev-parse HEAD | cut -c1-12)"
fi
IMAGE="${REGISTRY}.azurecr.io/${IMAGE_REPO}:${TAG}"
echo "FastAPI target image: ${IMAGE}"

if [ "${SKIP_BUILD}" -eq 0 ]; then
  echo "ACR build FastAPI ..."
  az acr build \
    --registry "${REGISTRY}" \
    --image "${IMAGE_REPO}:${TAG}" \
    --file korenet_infrastructure/api/Dockerfile \
    .
fi

if ! command -v kubelogin >/dev/null 2>&1; then
  echo "kubelogin not found" >&2
  exit 1
fi

az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing
kubelogin convert-kubeconfig -l azurecli

chmod +x "${REPO_ROOT}/Scripts/deploy/deploy-fastapi-aks.sh"
"${REPO_ROOT}/Scripts/deploy/deploy-fastapi-aks.sh" "${IMAGE}"

echo "FastAPI deploy complete: ${IMAGE}"
