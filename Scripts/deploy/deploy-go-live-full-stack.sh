#!/usr/bin/env bash
# Full go-live deploy: KoreNet.API rollout + gateway ingress sync + health probes.
# Run locally  GitHub Actions is not used for deployment.
#
# Usage:
#   ./Scripts/deploy/deploy-go-live-full-stack.sh
#   ./Scripts/deploy/deploy-go-live-full-stack.sh --skip-build
#   ./Scripts/deploy/deploy-go-live-full-stack.sh --ingress-only
set -euo pipefail

CLUSTER="akskoreneet"
TAG=""
SKIP_BUILD=0
SKIP_VERIFY=0
INGRESS_ONLY=0
API_ARGS=()

usage() {
  sed -n '2,10p' "$0" | tail -n +2
  exit "${1:-0}"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --tag) TAG="${2:-}"; API_ARGS+=(--tag "${2:-}"); shift 2 ;;
    --cluster) CLUSTER="${2:-}"; API_ARGS+=(--cluster "${2:-}"); shift 2 ;;
    --skip-build) SKIP_BUILD=1; API_ARGS+=(--skip-build); shift ;;
    --skip-verify) SKIP_VERIFY=1; shift ;;
    --ingress-only) INGRESS_ONLY=1; shift ;;
    -h|--help) usage 0 ;;
    *) echo "Unknown option: $1" >&2; usage 1 ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${REPO_ROOT}"
DEPLOY_DIR="${REPO_ROOT}/Scripts/deploy"
RESOURCE_GROUP="korenetprod"

if [ "${INGRESS_ONLY}" -eq 0 ]; then
  chmod +x "${REPO_ROOT}/Scripts/deploy/deploy-go-live-korenet-api.sh"
  chmod +x "${REPO_ROOT}/Scripts/deploy/deploy-go-live-fastapi.sh"
  "${REPO_ROOT}/Scripts/deploy/deploy-go-live-korenet-api.sh" "${API_ARGS[@]}"
  "${REPO_ROOT}/Scripts/deploy/deploy-go-live-fastapi.sh" "${API_ARGS[@]}"
else
  if ! command -v kubelogin >/dev/null 2>&1; then
    echo "kubelogin not found" >&2
    exit 1
  fi
  az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing
  kubelogin convert-kubeconfig -l azurecli
fi

chmod +x "${DEPLOY_DIR}/apply-gateway-ingress.sh"
"${DEPLOY_DIR}/apply-gateway-ingress.sh"

if [ "${SKIP_VERIFY}" -eq 0 ]; then
  chmod +x "${DEPLOY_DIR}/verify-api-compat-routes.sh"
  "${DEPLOY_DIR}/verify-api-compat-routes.sh"
fi

echo "Go-live full stack deploy complete"
