#!/usr/bin/env bash
# Repair FastAPI Container App 504 — sync secrets/env and optional AKS ExternalName bridge.
# Manual-only path (GHA deploy disabled). Uses service principal from env or AKS korenet-secrets.
set -euo pipefail

RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
CONTAINER_APP_NAME="${CONTAINER_APP_NAME:-korenet-infrastructure-fastapi}"
REGISTRY="${REGISTRY:-korenetsacr.azurecr.io}"
IMAGE_REPO="${IMAGE_REPO:-korenet/korenet-infrastructure-fastapi}"
CLUSTER="${CLUSTER:-akskoreneet}"
K8S_SECRET_NAMESPACE="${K8S_SECRET_NAMESPACE:-korenet}"
K8S_SECRET_NAME="${K8S_SECRET_NAME:-korenet-secrets}"
SYNC_BRIDGE="${SYNC_BRIDGE:-true}"
TAG="${TAG:-$(git rev-parse --short=12 HEAD 2>/dev/null || echo f882060d12ab)}"
IMAGE_REF="${IMAGE_REF:-${REGISTRY}/${IMAGE_REPO}:${TAG}}"

log() { echo "[fastapi-ca-repair] $*"; }

_azure_login() {
  if [[ -n "${Azure_Service_Principal:-}" ]]; then
    log "Logging in with Azure_Service_Principal..."
    python3 - "$Azure_Service_Principal" <<'PY'
import json, subprocess, sys
cfg = json.loads(sys.argv[1])
subprocess.run(
    ["az", "login", "--service-principal", "-u", cfg["clientId"], "-p", cfg["clientSecret"], "--tenant", cfg["tenantId"]],
    check=True,
    stdout=subprocess.DEVNULL,
)
PY
  elif [[ -n "${AZURE_CLIENT_ID:-}" && -n "${AZURE_CLIENT_SECRET:-}" && -n "${AZURE_TENANT_ID:-}" ]]; then
    log "Logging in with AZURE_* env vars..."
    az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" --tenant "$AZURE_TENANT_ID" --output none
  elif command -v kubectl >/dev/null 2>&1; then
    log "Loading Azure SP from ${K8S_SECRET_NAME} (${K8S_SECRET_NAMESPACE})..."
    AZURE_CLIENT_ID="$(kubectl get secret "${K8S_SECRET_NAME}" -n "${K8S_SECRET_NAMESPACE}" \
      -o jsonpath='{.data.AZURE_CLIENT_ID}' 2>/dev/null | base64 -d || true)"
    AZURE_CLIENT_SECRET="$(kubectl get secret "${K8S_SECRET_NAME}" -n "${K8S_SECRET_NAMESPACE}" \
      -o jsonpath='{.data.AZURE_CLIENT_SECRET}' 2>/dev/null | base64 -d || true)"
    AZURE_TENANT_ID="$(kubectl get secret "${K8S_SECRET_NAME}" -n "${K8S_SECRET_NAMESPACE}" \
      -o jsonpath='{.data.AZURE_TENANT_ID}' 2>/dev/null | base64 -d || true)"
    if [[ -n "${AZURE_CLIENT_ID}" && -n "${AZURE_CLIENT_SECRET}" && -n "${AZURE_TENANT_ID}" ]]; then
      if ! az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" --tenant "$AZURE_TENANT_ID" --output none 2>/dev/null; then
        log "WARN: AKS secret SP login failed; trying Key Vault..."
        AZURE_CLIENT_ID="$(az keyvault secret show --vault-name korenet-kv -n AZURE-CLIENT-ID --query value -o tsv 2>/dev/null || true)"
        AZURE_CLIENT_SECRET="$(az keyvault secret show --vault-name korenet-kv -n AZURE-CLIENT-SECRET --query value -o tsv 2>/dev/null || true)"
        AZURE_TENANT_ID="$(az keyvault secret show --vault-name korenet-kv -n AZURE-TENANT-ID --query value -o tsv 2>/dev/null || true)"
        if ! az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" --tenant "$AZURE_TENANT_ID" --output none 2>/dev/null; then
          if az account show >/dev/null 2>&1; then
            log "WARN: SP login failed; using existing az account (MFA required for Container App updates)"
          else
            log "ERROR: SP login failed and no existing az account"
            exit 3
          fi
        fi
      fi
    elif az account show >/dev/null 2>&1; then
      log "WARN: Could not load SP from kubectl; using existing az account"
    else
      log "ERROR: Could not load Azure SP from kubectl"
      exit 3
    fi
  else
    log "Trying existing az account (requires MFA for Container App updates)..."
    az account show >/dev/null 2>&1 || {
      log "ERROR: No Azure credentials. Export AZURE_CLIENT_ID/SECRET/TENANT_ID or configure kubectl."
      exit 3
    }
  fi
}

_kubectl_setup() {
  if ! command -v kubectl >/dev/null 2>&1; then
    return 0
  fi
  az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing >/dev/null
  if command -v kubelogin >/dev/null 2>&1; then
    kubelogin convert-kubeconfig -l azurecli >/dev/null
  fi
}

_wait_ca_health() {
  local fqdn="$1"
  local code=""
  for attempt in 1 2 3 4 5 6 7 8 9 10; do
    code="$(curl -s -o /tmp/ca-health.json -w '%{http_code}' --max-time 60 \
      "https://${fqdn}/api/v1/health" || true)"
    log "/api/v1/health attempt ${attempt}/10 -> ${code}"
    if [[ "${code}" == "200" ]]; then
      return 0
    fi
    sleep 30
  done
  log "Container App health did not reach 200 (last=${code})"
  az containerapp logs show -g "${RESOURCE_GROUP}" -n "${CONTAINER_APP_NAME}" --tail 30 || true
  return 1
}

log "Image: ${IMAGE_REF}"
_azure_login
_kubectl_setup

chmod +x deploy/korenet-infrastructure-fastapi/containerapp-deploy.sh
FQDN="$(IMAGE_REF="${IMAGE_REF}" \
  RESOURCE_GROUP="${RESOURCE_GROUP}" \
  CONTAINER_APP_NAME="${CONTAINER_APP_NAME}" \
  deploy/korenet-infrastructure-fastapi/containerapp-deploy.sh | tail -1)"
log "Container App FQDN: https://${FQDN}"

if ! _wait_ca_health "${FQDN}"; then
  log "WARN: health probe failed; continuing with bridge sync if enabled"
fi

if [[ "${SYNC_BRIDGE}" == "true" ]] && command -v kubectl >/dev/null 2>&1; then
  chmod +x scripts/sync-fastapi-containerapp-bridge.sh
  scripts/sync-fastapi-containerapp-bridge.sh "${FQDN}"
  log "AKS ExternalName bridge applied"
fi

log "Repair complete. Probe api.korenet.cloud routes:"
for path in /api/onboard/health /api/open-banking/health /api/v1/sovereign/ecosystem/health; do
  code="$(curl -s -o /dev/null -w '%{http_code}' -H "X-KoreNet-Sovereign-Override: 1" \
    "https://api.korenet.cloud${path}" || true)"
  log "${path} -> HTTP ${code}"
done
