#!/usr/bin/env bash
# deploy-elite-apex-mesh.sh - Deploy Elite/Apex/Mesh apps to production AKS via Helm.
#
# Usage:
#   az login
#   ./Scripts/deploy/deploy-elite-apex-mesh.sh [--cluster akskoreneet] [--tag <imageTag>] [--namespace korenet]
#
# Requires: az cli, kubectl, kubelogin, helm
set -euo pipefail

CLUSTER="akskoreneet"
RESOURCE_GROUP="korenetprod"
NAMESPACE="korenet"
TAG=""
CHART_PATH="Infrastructure/helm/korenet-umbrella"

while [[ $# -gt 0 ]]; do
  case $1 in
    --cluster) CLUSTER="$2"; shift 2 ;;
    --tag) TAG="$2"; shift 2 ;;
    --namespace) NAMESPACE="$2"; shift 2 ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
CHART_PATH="${REPO_ROOT}/${CHART_PATH}"

if [ -z "${TAG}" ]; then
  TAG="$(git rev-parse HEAD | cut -c1-12)"
  echo "Using tag from HEAD: ${TAG}"
fi

SERVICES=(elite-bank apikoremesh globalmesh globalmesh-dashboard koremesh)

echo "========================================"
echo "Elite/Apex/Mesh Deploy"
echo "  Cluster:   ${CLUSTER}"
echo "  Namespace: ${NAMESPACE}"
echo "  Tag:       ${TAG}"
echo "  Services:  ${SERVICES[*]}"
echo "========================================"

# Get AKS credentials
az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing
if command -v kubelogin >/dev/null 2>&1; then
  kubelogin convert-kubeconfig -l azurecli
fi

# Build Helm dependencies
echo ""
echo ">> Building Helm dependencies..."
helm dependency build "${CHART_PATH}"

# Deploy via Helm upgrade
echo ""
echo ">> Helm upgrade with Elite/Apex/Mesh image tags..."
helm upgrade --install korenet "${CHART_PATH}" \
  --namespace "${NAMESPACE}" \
  --create-namespace \
  --set global.imageTag="${TAG}" \
  --set elite-bank.image.tag="${TAG}" \
  --set apikoremesh.image.tag="${TAG}" \
  --set globalmesh.image.tag="${TAG}" \
  --set globalmesh-dashboard.image.tag="${TAG}" \
  --set koremesh.image.tag="${TAG}" \
  --reuse-values \
  --wait \
  --timeout 600s

echo "Helm upgrade complete"

# Health check
echo ""
echo ">> Running health probes..."
HOSTS=(
  elite.korenet.cloud
  fnb.korenet.cloud
  mesh.korenet.cloud
  globalmesh.korenet.cloud
  koremesh.korenet.cloud
)

HEALTH_OK=0
HEALTH_FAIL=0
for HOST in "${HOSTS[@]}"; do
  CODE="$(curl -s -o /dev/null -w '%{http_code}' --connect-timeout 10 --max-time 30 "https://${HOST}/" || echo "000")"
  ACCEPTABLE="200 301 302"
  if echo "${ACCEPTABLE}" | grep -qw "${CODE}"; then
    echo "  OK  ${HOST} -> ${CODE}"
    HEALTH_OK=$((HEALTH_OK + 1))
  else
    echo "  FAIL ${HOST} -> ${CODE}"
    HEALTH_FAIL=$((HEALTH_FAIL + 1))
  fi
done

echo ""
echo "========================================"
echo "Elite/Apex/Mesh Deploy Summary"
echo "  Health: ${HEALTH_OK} OK, ${HEALTH_FAIL} failed"
echo "========================================"

if [ "${HEALTH_FAIL}" -gt 0 ]; then
  echo "WARNING: Some health checks failed"
  exit 1
fi

echo "Elite/Apex/Mesh deploy complete"
