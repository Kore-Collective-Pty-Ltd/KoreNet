#!/usr/bin/env bash
# Queue Azure DevOps pipeline korenet-api-go-live-deploy (GitHub source, not Azure Repos).
# Auth: az login / service principal only — no PAT files, no .env.local.
set -euo pipefail

ORG="${ADO_ORG:-https://dev.azure.com/KoreNet}"
ORG_HOST="${ORG#https://}"
PROJECT="${ADO_PROJECT:-KoreNet}"
PIPELINE_NAME="${ADO_PIPELINE_NAME:-korenet-api-go-live-deploy}"
GITHUB_REPO="${ADO_GITHUB_REPO:-https://github.com/Kore-Collective-Pty-Ltd/KoreNet}"
BRANCH="${ADO_BRANCH:-main}"
SKIP_BUILD="${SKIP_BUILD:-false}"
IMAGE_TAG="${IMAGE_TAG:-$(git rev-parse --short=12 HEAD 2>/dev/null || echo '')}"
ADO_AAD_RESOURCE="${ADO_AAD_RESOURCE:-499b84ac-1321-427f-aa17-267ca6975798}"

log() { echo "[ado-go-live] $*"; }

print_portal_run_instructions() {
  log "Run in Azure DevOps portal (no PAT required):"
  log "  ${ORG}/${PROJECT}/_build?definitionScope=${PROJECT}"
  log "  Pipeline: ${PIPELINE_NAME}"
  log "  Branch: ${BRANCH}"
  log "  Parameters: skipBuild=${SKIP_BUILD} clusterTarget=akskoreneet imageTag=${IMAGE_TAG:-<empty=commit-sha>}"
}

azure_login_if_needed() {
  if az account show >/dev/null 2>&1; then
    return 0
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
    log "Logging in with AZURE_* service principal..."
    az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" --tenant "$AZURE_TENANT_ID" --output none
  else
    return 1
  fi
}

ado_auth_from_az_login() {
  if [[ -n "${AZURE_DEVOPS_EXT_PAT:-}" ]]; then
    return 0
  fi
  local token
  token="$(az account get-access-token --resource "${ADO_AAD_RESOURCE}" --query accessToken -o tsv 2>/dev/null || true)"
  if [[ -n "${token}" ]]; then
    export AZURE_DEVOPS_EXT_PAT="${token}"
    return 0
  fi
  return 1
}

resolve_pipeline_id() {
  az pipelines list --name "$1" --query '[0].id' -o tsv 2>/dev/null || true
}

create_pipeline() {
  local name="$1"
  log "Creating pipeline '${name}' from GitHub ${GITHUB_REPO} ..."
  az pipelines create \
    --name "${name}" \
    --description "Go-Live KoreNet.API — GitHub source, not Azure Repos" \
    --repository "${GITHUB_REPO}" \
    --repository-type github \
    --yaml-path pipelines/go-live-korenet-api.yml \
    --branch "${BRANCH}" \
    --skip-first-run true
}

if ! command -v az >/dev/null 2>&1; then
  log "Azure CLI not found."
  print_portal_run_instructions
  exit 1
fi

if ! az extension show --name azure-devops >/dev/null 2>&1; then
  az extension add --name azure-devops --yes
fi

if ! azure_login_if_needed; then
  log "No az login / service principal. Use ADO portal instead:"
  print_portal_run_instructions
  exit 3
fi

if ! ado_auth_from_az_login; then
  log "Could not obtain Azure DevOps token from az login."
  print_portal_run_instructions
  exit 3
fi

az devops configure --defaults organization="${ORG}" project="${PROJECT}"

PIPELINE_ID="$(resolve_pipeline_id "${PIPELINE_NAME}")"
if [[ -z "${PIPELINE_ID}" && "${PIPELINE_NAME}" != "Go-Live KoreNet API" ]]; then
  PIPELINE_ID="$(resolve_pipeline_id "Go-Live KoreNet API")"
  [[ -n "${PIPELINE_ID}" ]] && PIPELINE_NAME="Go-Live KoreNet API"
fi

if [[ -z "${PIPELINE_ID}" ]]; then
  create_pipeline "${PIPELINE_NAME}"
  PIPELINE_ID="$(resolve_pipeline_id "${PIPELINE_NAME}")"
fi

if [[ -z "${PIPELINE_ID}" ]]; then
  log "ERROR: Could not find or create pipeline '${PIPELINE_NAME}'."
  az pipelines list --query '[].{name:name,id:id}' -o table 2>/dev/null || true
  print_portal_run_instructions
  exit 4
fi

PARAMS=("skipBuild=${SKIP_BUILD}" "clusterTarget=akskoreneet")
if [[ -n "${IMAGE_TAG}" ]]; then
  PARAMS+=("imageTag=${IMAGE_TAG}")
fi

log "Running ${PIPELINE_NAME} (id=${PIPELINE_ID}) on ${BRANCH} ..."
RUN_ID="$(az pipelines run \
  --id "${PIPELINE_ID}" \
  --branch "${BRANCH}" \
  --parameters "${PARAMS[@]}" \
  --query id -o tsv)"

log "Run id: ${RUN_ID}"
log "Open: ${ORG}/${PROJECT}/_build/results?buildId=${RUN_ID}"
az pipelines runs show --id "${RUN_ID}" --query '{status:status,result:result,url:url}' -o json
