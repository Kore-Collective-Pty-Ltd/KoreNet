#!/usr/bin/env bash
# Trigger the Azure DevOps "Go-Live Full Stack" pipeline (primary production deploy).
#
# Source of truth is GitHub (Kore-Collective-Pty-Ltd/KoreNet); ADO Pipelines read
# .azure/pipelines/go-live-full-stack-deploy.yml directly from GitHub (no Azure Repos).
#
# Auth: az login, service principal env vars, or AZURE_DEVOPS_EXT_PAT.
#
# Usage:
#   ./Scripts/trigger-ado-go-live-full-stack.sh
#   ./Scripts/trigger-ado-go-live-full-stack.sh --tag abc123def456 --cluster akskoreneet
#   ./Scripts/trigger-ado-go-live-full-stack.sh --skip-api-build --tag abc123def456
#   ./Scripts/trigger-ado-go-live-full-stack.sh --with-fastapi-build
#   ./Scripts/trigger-ado-go-live-full-stack.sh --no-verify
set -euo pipefail
IFS=$'\n\t'

ADO_ORG="${ADO_ORG:-https://dev.azure.com/KoreNet}"
ADO_PROJECT="${ADO_PROJECT:-KoreNet}"
ADO_PIPELINE="${ADO_PIPELINE:-go-live-full-stack-deploy}"
REF_BRANCH="${REF_BRANCH:-main}"
ADO_AAD_RESOURCE="${ADO_AAD_RESOURCE:-499b84ac-1321-427f-aa17-267ca6975798}"

TAG=""
CLUSTER="akskoreneet"
SKIP_API_BUILD="false"
SKIP_FASTAPI_BUILD="true"
VERIFY_COMPAT="true"

log() { echo "[ado-full-stack] $*"; }

print_portal_run_instructions() {
  log "Run in Azure DevOps portal (no CLI auth required):"
  log "  ${ADO_ORG}/${ADO_PROJECT}/_build?definitionName=${ADO_PIPELINE}"
  log "  Branch: ${REF_BRANCH}"
  log "  Parameters: clusterTarget=${CLUSTER} skipApiBuild=${SKIP_API_BUILD} skipFastApiBuild=${SKIP_FASTAPI_BUILD} verifyCompatRoutes=${VERIFY_COMPAT} imageTag=${TAG:-<empty=commit-sha>}"
  log "Local fallback: ./Scripts/deploy/deploy-go-live-full-stack.sh"
}

azure_login_if_needed() {
  if az account show >/dev/null 2>&1; then
    return 0
  fi
  if [[ -n "${Azure_Service_Principal:-}" ]]; then
    python3 - "$Azure_Service_Principal" <<'PY'
import json, subprocess, sys
cfg = json.loads(sys.argv[1])
subprocess.run(
    ["az", "login", "--service-principal", "-u", cfg["clientId"], "-p", cfg["clientSecret"], "--tenant", cfg["tenantId"]],
    check=True,
)
PY
  elif [[ -n "${AZURE_CLIENT_ID:-}" && -n "${AZURE_CLIENT_SECRET:-}" && -n "${AZURE_TENANT_ID:-}" ]]; then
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

usage() {
  sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --tag) TAG="${2:-}"; shift 2 ;;
    --cluster) CLUSTER="${2:-}"; shift 2 ;;
    --skip-api-build) SKIP_API_BUILD="true"; shift ;;
    --with-fastapi-build) SKIP_FASTAPI_BUILD="false"; shift ;;
    --no-verify) VERIFY_COMPAT="false"; shift ;;
    -h|--help) usage 0 ;;
    *) echo "Unknown option: $1" >&2; usage 1 ;;
  esac
done

PARAMS=(
  "clusterTarget=${CLUSTER}"
  "skipApiBuild=${SKIP_API_BUILD}"
  "skipFastApiBuild=${SKIP_FASTAPI_BUILD}"
  "verifyCompatRoutes=${VERIFY_COMPAT}"
)
if [ -n "${TAG}" ]; then
  PARAMS+=("imageTag=${TAG}")
fi

log "Azure DevOps full-stack go-live trigger"
log "  org      : ${ADO_ORG}"
log "  project  : ${ADO_PROJECT}"
log "  pipeline : ${ADO_PIPELINE}"
log "  branch   : ${REF_BRANCH}"
log "  params   : $(IFS=' '; echo "${PARAMS[*]}")"

if ! command -v az >/dev/null 2>&1; then
  print_portal_run_instructions
  exit 1
fi

if ! az extension show --name azure-devops >/dev/null 2>&1; then
  az extension add --name azure-devops --yes
fi

if ! azure_login_if_needed; then
  log "No az login / service principal credentials found."
  print_portal_run_instructions
  exit 3
fi

if ! ado_auth_from_az_login; then
  log "Could not obtain Azure DevOps token. Set AZURE_DEVOPS_EXT_PAT or run az login."
  print_portal_run_instructions
  exit 3
fi

az devops configure --defaults organization="${ADO_ORG}" project="${ADO_PROJECT}"

log "Queuing pipeline run..."
RUN_ID="$(az pipelines run \
  --name "${ADO_PIPELINE}" \
  --branch "${REF_BRANCH}" \
  --parameters "${PARAMS[@]}" \
  --query id -o tsv)"

log "Run id: ${RUN_ID}"
log "Open: ${ADO_ORG}/${ADO_PROJECT}/_build/results?buildId=${RUN_ID}"
az pipelines runs show --id "${RUN_ID}" --query '{status:status,result:result,url:url}' -o json
