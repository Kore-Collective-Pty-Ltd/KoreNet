#!/usr/bin/env bash
# Trigger the Azure DevOps "KoreNet.API Go-Live" pipeline.
#
# Source of truth is GitHub (Kore-Collective-Pty-Ltd/KoreNet); ADO Pipelines read
# .azure/pipelines/korenet-api-go-live-deploy.yml directly from GitHub (no Azure Repos).
# This script just kicks that pipeline off via `az pipelines run`.
#
# Prerequisites: az CLI + azure-devops extension; `az login` (or AZURE_DEVOPS_EXT_PAT) done.
#
# Usage:
#   ./Scripts/trigger-ado-go-live-korenet-api.sh
#   ./Scripts/trigger-ado-go-live-korenet-api.sh --tag abc123def456 --cluster akskoreneet
#   ./Scripts/trigger-ado-go-live-korenet-api.sh --skip-build --tag abc123def456
#   ./Scripts/trigger-ado-go-live-korenet-api.sh --no-verify
#
# Env overrides:
#   ADO_ORG        (default https://dev.azure.com/KoreNet)
#   ADO_PROJECT    (default KoreNet)
#   ADO_PIPELINE   (default korenet-api-go-live-deploy)
#   REF_BRANCH     (default main)
set -euo pipefail
IFS=$'\n\t'

ADO_ORG="${ADO_ORG:-https://dev.azure.com/KoreNet}"
ADO_PROJECT="${ADO_PROJECT:-KoreNet}"
ADO_PIPELINE="${ADO_PIPELINE:-korenet-api-go-live-deploy}"
REF_BRANCH="${REF_BRANCH:-main}"

TAG=""
CLUSTER="akskoreneet"
SKIP_BUILD="false"
VERIFY_COMPAT="true"

usage() {
  sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --tag) TAG="${2:-}"; shift 2 ;;
    --cluster) CLUSTER="${2:-}"; shift 2 ;;
    --skip-build) SKIP_BUILD="true"; shift ;;
    --no-verify) VERIFY_COMPAT="false"; shift ;;
    -h|--help) usage 0 ;;
    *) echo "Unknown option: $1" >&2; usage 1 ;;
  esac
done

# Build the parameter list mirroring .azure/pipelines/korenet-api-go-live-deploy.yml
PARAMS=(
  "clusterTarget=${CLUSTER}"
  "skipBuild=${SKIP_BUILD}"
  "verifyCompatRoutes=${VERIFY_COMPAT}"
)
if [ -n "${TAG}" ]; then
  PARAMS+=("imageTag=${TAG}")
fi

echo "Azure DevOps go-live trigger"
echo "  org      : ${ADO_ORG}"
echo "  project  : ${ADO_PROJECT}"
echo "  pipeline : ${ADO_PIPELINE}"
echo "  branch   : ${REF_BRANCH}"
echo "  params   : $(IFS=' '; echo "${PARAMS[*]}")"

if ! command -v az >/dev/null 2>&1; then
  echo
  echo "az CLI not installed or not on PATH. Trigger the pipeline manually:"
  echo "  ${ADO_ORG}/${ADO_PROJECT}/_build?definitionName=${ADO_PIPELINE}"
  echo "Or install az + the devops extension and re-run this script."
  exit 0
fi

if ! az extension show --name azure-devops >/dev/null 2>&1; then
  echo "Installing azure-devops extension..."
  az extension add --name azure-devops >/dev/null 2>&1 || {
    echo "Could not install azure-devops extension. Trigger manually:"
    echo "  ${ADO_ORG}/${ADO_PROJECT}/_build?definitionName=${ADO_PIPELINE}"
    exit 0
  }
fi

# Render --parameters as space-separated key=value pairs for `az pipelines run`.
echo
echo "Queuing pipeline run..."
az pipelines run \
  --org "${ADO_ORG}" \
  --project "${ADO_PROJECT}" \
  --name "${ADO_PIPELINE}" \
  --branch "${REF_BRANCH}" \
  --parameters "${PARAMS[@]}"

echo
echo "Pipeline run queued. Watch it at:"
echo "  ${ADO_ORG}/${ADO_PROJECT}/_build?definitionName=${ADO_PIPELINE}"
