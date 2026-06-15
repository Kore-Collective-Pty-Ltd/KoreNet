#!/usr/bin/env bash
# Trigger Azure DevOps Go-Live KoreNet.API pipeline.
# Uses GitHub (Kore-Collective-Pty-Ltd/KoreNet) as the pipeline source — NOT Azure Repos.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=load-ado-pat.sh
source "${SCRIPT_DIR}/load-ado-pat.sh" 2>/dev/null || true

ORG="${ADO_ORG:-https://dev.azure.com/KoreNet}"
PROJECT="${ADO_PROJECT:-KoreNet}"
PIPELINE_NAME="${ADO_PIPELINE_NAME:-korenet-api-go-live-deploy}"
GITHUB_REPO="${ADO_GITHUB_REPO:-https://github.com/Kore-Collective-Pty-Ltd/KoreNet}"
BRANCH="${ADO_BRANCH:-main}"
SKIP_BUILD="${SKIP_BUILD:-false}"
IMAGE_TAG="${IMAGE_TAG:-$(git rev-parse --short=12 HEAD 2>/dev/null || echo '')}"

resolve_pipeline_id() {
  local name="$1"
  az pipelines list --name "${name}" --query '[0].id' -o tsv 2>/dev/null || true
}

create_pipeline() {
  local name="$1"
  echo "Creating pipeline '${name}' from GitHub ${GITHUB_REPO} ..."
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
  echo "Azure CLI required. Install: curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash"
  exit 1
fi

if ! az extension show --name azure-devops >/dev/null 2>&1; then
  echo "Installing azure-devops extension..."
  az extension add --name azure-devops --yes
fi

if [[ -z "${AZURE_DEVOPS_EXT_PAT:-}" ]]; then
  echo "ERROR: AZURE_DEVOPS_EXT_PAT not available in this agent VM."
  if [[ -n "${CLOUD_AGENT_INJECTED_SECRET_NAMES:-}" ]]; then
    echo "  Cursor injected secret names: ${CLOUD_AGENT_INJECTED_SECRET_NAMES}"
    echo "  Ensure one is AZURE_DEVOPS_EXT_PAT (Runtime Secret, not Build Secret)."
  else
    echo "  No Cursor runtime secrets detected in this session."
    echo "  Add Runtime Secret AZURE_DEVOPS_EXT_PAT to the Cloud Agent environment,"
    echo "  confirm the environment is bound to KoreNet repo, then start a NEW agent run."
  fi
  echo "  Local fallback: ./Scripts/capture-ado-pat.sh"
  echo "  Portal fallback: Pipelines -> korenet-api-go-live-deploy -> Run pipeline"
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
  echo "ERROR: Could not find or create pipeline '${PIPELINE_NAME}' in project '${PROJECT}'." >&2
  echo "Existing pipelines (name / id):" >&2
  az pipelines list --query '[].{name:name,id:id}' -o table 2>/dev/null || true
  echo "Import manually: Pipelines -> New -> GitHub -> KoreNet -> pipelines/go-live-korenet-api.yml" >&2
  echo "Name it: korenet-api-go-live-deploy" >&2
  exit 4
fi

PARAMS=()
PARAMS+=("skipBuild=${SKIP_BUILD}")
PARAMS+=("clusterTarget=akskoreneet")
if [[ -n "${IMAGE_TAG}" ]]; then
  PARAMS+=("imageTag=${IMAGE_TAG}")
fi

echo "Running pipeline ${PIPELINE_NAME} (id=${PIPELINE_ID}) on GitHub ${BRANCH} ..."
RUN_ID="$(az pipelines run \
  --id "${PIPELINE_ID}" \
  --branch "${BRANCH}" \
  --parameters "${PARAMS[@]}" \
  --query id -o tsv)"

echo "Run id: ${RUN_ID}"
echo "Open: ${ORG}/${PROJECT}/_build/results?buildId=${RUN_ID}"
az pipelines runs show --id "${RUN_ID}" --query '{status:status,result:result,url:url}' -o json
