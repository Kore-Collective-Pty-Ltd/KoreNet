#!/usr/bin/env bash
# Deploy or update korenet-infrastructure-fastapi on Azure Container Apps.
set -euo pipefail

RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
CONTAINER_APP_NAME="${CONTAINER_APP_NAME:-korenet-infrastructure-fastapi}"
CONTAINER_APP_ENV="${CONTAINER_APP_ENV:-}"
REGISTRY="${REGISTRY:-korenetsacr.azurecr.io}"
IMAGE_REF="${IMAGE_REF:?IMAGE_REF is required}"
TARGET_PORT="${TARGET_PORT:-8000}"
MIN_REPLICAS="${MIN_REPLICAS:-1}"
MAX_REPLICAS="${MAX_REPLICAS:-3}"

if [ -z "${CONTAINER_APP_ENV}" ]; then
  CONTAINER_APP_ENV="$(az containerapp env list -g "${RESOURCE_GROUP}" --query "[0].name" -o tsv)"
fi
if [ -z "${CONTAINER_APP_ENV}" ]; then
  echo "No Container Apps environment found in ${RESOURCE_GROUP}; set CONTAINER_APP_ENV"
  exit 1
fi

echo "Using Container Apps environment: ${CONTAINER_APP_ENV}"

if az containerapp show -g "${RESOURCE_GROUP}" -n "${CONTAINER_APP_NAME}" >/dev/null 2>&1; then
  echo "Updating Container App ${CONTAINER_APP_NAME} -> ${IMAGE_REF}"
  az containerapp update \
    -g "${RESOURCE_GROUP}" \
    -n "${CONTAINER_APP_NAME}" \
    --image "${IMAGE_REF}" \
    --set-env-vars \
      "PYTHONUNBUFFERED=1" \
      "UVICORN_WORKERS=2" \
      "KORE_ENVIRONMENT=production" \
      "KORENET_SKIP_PG_SCHEMA_ON_BOOT=true"
else
  echo "Creating Container App ${CONTAINER_APP_NAME} -> ${IMAGE_REF}"
  az containerapp create \
    -g "${RESOURCE_GROUP}" \
    -n "${CONTAINER_APP_NAME}" \
    --environment "${CONTAINER_APP_ENV}" \
    --image "${IMAGE_REF}" \
    --registry-server "${REGISTRY}" \
    --registry-identity system \
    --target-port "${TARGET_PORT}" \
    --ingress external \
    --min-replicas "${MIN_REPLICAS}" \
    --max-replicas "${MAX_REPLICAS}" \
    --cpu 1.0 \
    --memory 2.0Gi \
    --system-assigned \
    --env-vars \
      "PYTHONUNBUFFERED=1" \
      "UVICORN_WORKERS=2" \
      "KORE_ENVIRONMENT=production" \
      "KORENET_SKIP_PG_SCHEMA_ON_BOOT=true"
  PRINCIPAL_ID="$(az containerapp show -g "${RESOURCE_GROUP}" -n "${CONTAINER_APP_NAME}" \
    --query identity.principalId -o tsv)"
  if [ -n "${PRINCIPAL_ID}" ]; then
    ACR_ID="$(az acr show -n "${REGISTRY%%.azurecr.io}" --query id -o tsv 2>/dev/null || true)"
    if [ -n "${ACR_ID}" ]; then
      az role assignment create --assignee "${PRINCIPAL_ID}" --role AcrPull --scope "${ACR_ID}" \
        >/dev/null 2>&1 || true
    fi
  fi
fi

FQDN="$(az containerapp show -g "${RESOURCE_GROUP}" -n "${CONTAINER_APP_NAME}" \
  --query 'properties.configuration.ingress.fqdn' -o tsv)"
if [ -z "${FQDN}" ]; then
  echo "Container App ${CONTAINER_APP_NAME} has no ingress FQDN"
  exit 1
fi

echo "Container App FQDN: https://${FQDN}"
echo "${FQDN}"
