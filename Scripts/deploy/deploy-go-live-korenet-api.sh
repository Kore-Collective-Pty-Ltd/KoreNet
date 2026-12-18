#!/usr/bin/env bash
# Build KoreNet.API in ACR and roll out gateway deployments on AKS.
# Run locally [byte 0x9d] GitHub Actions is not used for deployment.
#
# Prerequisites: az, kubectl, kubelogin; az login already done.
#
# Usage:
#   ./Scripts/deploy/deploy-go-live-korenet-api.sh
#   ./Scripts/deploy/deploy-go-live-korenet-api.sh --tag abc123 --cluster akskoreneet
#   ./Scripts/deploy/deploy-go-live-korenet-api.sh --skip-build --tag abc123
#   ./Scripts/deploy/deploy-go-live-korenet-api.sh --verify
set -euo pipefail

REGISTRY="korenetsacr"
RESOURCE_GROUP="korenetprod"
IMAGE_REPO="korenet-api"
CLUSTER="akskoreneet"
TAG=""
SKIP_BUILD=0
VERIFY=0

usage() {
  sed -n '2,12p' "$0" | tail -n +2
  exit "${1:-0}"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --tag) TAG="${2:-}"; shift 2 ;;
    --cluster) CLUSTER="${2:-}"; shift 2 ;;
    --skip-build) SKIP_BUILD=1; shift ;;
    --verify) VERIFY=1; shift ;;
    -h|--help) usage 0 ;;
    *) echo "Unknown option: $1" >&2; usage 1 ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${REPO_ROOT}"
DEPLOY_DIR="${REPO_ROOT}/Scripts/deploy"

if [ -z "${TAG}" ]; then
  TAG="$(git rev-parse HEAD | cut -c1-12)"
fi
IMAGE="${REGISTRY}.azurecr.io/${IMAGE_REPO}:${TAG}"
echo "Target image: ${IMAGE}"
echo "Cluster: ${CLUSTER}"

if [ "${SKIP_BUILD}" -eq 0 ]; then
  echo "ACR build KoreNet.API ..."
  az acr build \
    --registry "${REGISTRY}" \
    --image "${IMAGE_REPO}:${TAG}" \
    --file KoreNet.API/Dockerfile \
    .
fi

if ! command -v kubelogin >/dev/null 2>&1; then
  echo "kubelogin not found [byte 0x9d] install from https://github.com/Azure/kubelogin" >&2
  exit 1
fi

az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing
kubelogin convert-kubeconfig -l azurecli
kubectl config current-context

chmod +x "${DEPLOY_DIR}/rollout-korenet-api.sh"
"${DEPLOY_DIR}/rollout-korenet-api.sh" "${IMAGE}"

if [ "${VERIFY}" -eq 1 ]; then
  chmod +x "${DEPLOY_DIR}/verify-api-compat-routes.sh"
  "${DEPLOY_DIR}/verify-api-compat-routes.sh"
fi

echo "KoreNet.API deploy complete: ${IMAGE}"
