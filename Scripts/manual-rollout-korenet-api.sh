#!/usr/bin/env bash
# Fallback manual KoreNet.API production rollout when Azure DevOps Pipelines is unavailable.
# Preferred path: pipelines/go-live-korenet-api.yml via Azure DevOps (GitHub source, not Azure Repos).
# Do NOT use GitHub Actions for deploy.
#
# Prerequisites: az CLI, kubectl, optional kubelogin; az login or service principal.
#
# Examples:
#   ./Scripts/manual-rollout-korenet-api.sh
#   SKIP_BUILD=true TAG=1d6ce39ae7 ./Scripts/manual-rollout-korenet-api.sh
#   CLUSTER=akskoreneet-australiaeast ./Scripts/manual-rollout-korenet-api.sh
set -euo pipefail

REGISTRY="${REGISTRY:-korenetsacr}"
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
IMAGE_REPO="${IMAGE_REPO:-korenet-api}"
CLUSTER="${CLUSTER:-akskoreneet}"
SKIP_BUILD="${SKIP_BUILD:-false}"
TAG="${TAG:-$(git rev-parse --short=12 HEAD 2>/dev/null || echo latest)}"
IMAGE="${REGISTRY}.azurecr.io/${IMAGE_REPO}:${TAG}"
NAMESPACES=(default korenet)
DEPLOYMENTS=(korenet-api korenet-korenet-api korenet-akskoreneet-korenet-api)

log() { echo "[manual-rollout] $*"; }

if ! command -v az >/dev/null 2>&1; then
  log "Azure CLI not found. Install: curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash"
  exit 1
fi

if [[ -n "${Azure_Service_Principal:-}" ]]; then
  log "Logging in with Azure_Service_Principal..."
  python3 - "$Azure_Service_Principal" <<'PY'
import json, subprocess, sys
cfg = json.loads(sys.argv[1])
subprocess.run(
    ["az", "login", "--service-principal", "-u", cfg["clientId"], "-p", cfg["clientSecret"], "--tenant", cfg["tenantId"]],
    check=True,
)
PY
elif [[ -n "${AZURE_CLIENT_ID:-}" && -n "${AZURE_CLIENT_SECRET:-}" && -n "${AZURE_TENANT_ID:-}" ]]; then
  log "Logging in with AZURE_* env vars..."
  az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" --tenant "$AZURE_TENANT_ID" --output none
else
  log "No service principal env vars. Trying existing az account..."
  az account show >/dev/null 2>&1 || {
    log "ERROR: Run 'az login' or export Azure_Service_Principal / AZURE_CLIENT_ID+SECRET+TENANT_ID"
    exit 3
  }
fi

if [[ "${SKIP_BUILD}" != "true" ]]; then
  log "ACR build ${IMAGE} ..."
  az acr build --registry "${REGISTRY}" --image "${IMAGE_REPO}:${TAG}" --file KoreNet.API/Dockerfile .
else
  log "Skipping ACR build (SKIP_BUILD=true); rolling out ${IMAGE}"
fi

if command -v kubelogin >/dev/null 2>&1; then
  az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing
  kubelogin convert-kubeconfig -l azurecli
else
  az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing
fi

ROLLED=0
for NS in "${NAMESPACES[@]}"; do
  for DEP in "${DEPLOYMENTS[@]}"; do
    if kubectl get deployment "${DEP}" -n "${NS}" >/dev/null 2>&1; then
      CONTAINER="$(kubectl get deployment "${DEP}" -n "${NS}" -o jsonpath='{.spec.template.spec.containers[0].name}')"
      log "Updating ${NS}/${DEP} -> ${IMAGE}"
      kubectl set image "deployment/${DEP}" "${CONTAINER}=${IMAGE}" -n "${NS}"
      # Primary gateway must succeed; secondary deployments best-effort (CI timeout on stuck terminating pods)
      if [[ "${DEP}" == "korenet-korenet-api" && "${NS}" == "default" ]]; then
        kubectl rollout status "deployment/${DEP}" -n "${NS}" --timeout=600s
      else
        kubectl rollout status "deployment/${DEP}" -n "${NS}" --timeout=600s || log "WARN: rollout ${NS}/${DEP} did not complete within 600s"
      fi
      ROLLED=$((ROLLED + 1))
    fi
  done
done

if [[ "${ROLLED}" -eq 0 ]]; then
  log "ERROR: No KoreNet.API deployments found"
  exit 1
fi

log "Rollout complete (${ROLLED} deployment(s)). Probing health..."
for path in /api/bankconnector/health /api/onboard/health /api/v1/sovereign/ecosystem/health /api/v1/vault-ecosystem/health; do
  code="$(curl -s -o /dev/null -w '%{http_code}' -H "X-KoreNet-Sovereign-Override: 1" "https://api.korenet.cloud${path}" || true)"
  log "${path} -> HTTP ${code}"
done
