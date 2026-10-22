#!/usr/bin/env bash
# deploy-teams-apps.sh - Deploy Teams apps (korenet-msteams + teams-approval-integration) to production AKS.
#
# Usage:
#   az login
#   ./Scripts/deploy/deploy-teams-apps.sh [--cluster akskoreneet] [--tag <imageTag>] [--namespace korenet]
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

echo "========================================"
echo "Teams Apps Deploy"
echo "  Cluster:   ${CLUSTER}"
echo "  Namespace: ${NAMESPACE}"
echo "  Tag:       ${TAG}"
echo "  Services:  korenet-msteams, teams-approval-integration"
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
echo ">> Helm upgrade with Teams app image tags..."
helm upgrade --install korenet "${CHART_PATH}" \
  --namespace "${NAMESPACE}" \
  --create-namespace \
  --set global.imageTag="${TAG}" \
  --set korenet-msteams.image.tag="${TAG}" \
  --set teams-approval-integration.image.tag="${TAG}" \
  --reuse-values \
  --wait \
  --timeout 600s

echo "Helm upgrade complete for Teams apps"

# Health check
echo ""
echo ">> Running health probes..."
HEALTH_OK=0
HEALTH_FAIL=0
check() { # name url expected_codes [method]
  local NAME="$1" URL="$2" EXPECTED="$3" METHOD="${4:-GET}"
  local CODE
  CODE="$(curl -s -o /dev/null -w '%{http_code}' --connect-timeout 10 --max-time 30 -X "${METHOD}" "https://${URL}" || echo "000")"
  if echo "${EXPECTED}" | grep -qw "${CODE}"; then
    echo "  OK  ${NAME} -> ${CODE}"
    HEALTH_OK=$((HEALTH_OK + 1))
  else
    echo "  FAIL ${NAME} -> ${CODE}"
    HEALTH_FAIL=$((HEALTH_FAIL + 1))
  fi
}

# msteams ingress only proxies exact /api/messages — POST returning 400 means
# the Bot Framework adapter is live. Approval bridge must fail closed 401/403.
check "bot-callback"    "msteams.korenet.cloud/api/messages"                    "400" POST
check "approval-bridge" "teams.korenet.cloud/api/teams/approval-bridge/invoke"  "401 403" POST
check "bot-ready"       "msteams.korenet.cloud/health/ready"                    "200"

echo ""
echo "========================================"
echo "Teams Apps Deploy Summary"
echo "  Health: ${HEALTH_OK} OK, ${HEALTH_FAIL} failed"
echo "========================================"

# Teams agent manifests status
echo ""
echo ">> Teams Agent Manifests:"
MANIFEST_DIR="${REPO_ROOT}/_publish_msteams_tmp/TeamsAppPackages"
[ -d "${MANIFEST_DIR}" ] || MANIFEST_DIR="${REPO_ROOT}/MSTeamsNotification.Module/TeamsAppPackages"
if [ -d "${MANIFEST_DIR}" ]; then
  for ZIP in "${MANIFEST_DIR}"/*.zip; do
    echo "  Ready: $(basename "${ZIP}")"
  done
  echo ""
  echo "To publish: Upload via https://admin.teams.microsoft.com/policies/manage-apps"
else
  echo "  No TeamsAppPackages found"
fi

if [ "${HEALTH_FAIL}" -gt 0 ]; then
  echo "WARNING: Some health checks failed"
  exit 1
fi

echo "Teams apps deploy complete"
