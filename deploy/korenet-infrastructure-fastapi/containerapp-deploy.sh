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
K8S_SECRET_NAMESPACE="${K8S_SECRET_NAMESPACE:-korenet}"
K8S_SECRET_NAME="${K8S_SECRET_NAME:-korenet-secrets}"

if [ -z "${CONTAINER_APP_ENV}" ]; then
  CONTAINER_APP_ENV="$(az containerapp env list -g "${RESOURCE_GROUP}" --query "[0].name" -o tsv)"
fi
if [ -z "${CONTAINER_APP_ENV}" ]; then
  echo "No Container Apps environment found in ${RESOURCE_GROUP}; set CONTAINER_APP_ENV"
  exit 1
fi

echo "Using Container Apps environment: ${CONTAINER_APP_ENV}"

_k8s_secret() {
  local key="$1"
  kubectl get secret "${K8S_SECRET_NAME}" -n "${K8S_SECRET_NAMESPACE}" \
    -o "jsonpath={.data.${key}}" 2>/dev/null | base64 -d
}

_resolve_boot_secrets() {
  CA_ADMIN_PASSWORD="${KORENET_ADMIN_PASSWORD:-}"
  CA_JWT_SECRET="${KORENET_JWT_SECRET:-}"
  CA_SIGNING_KEY="${KORENET_SIGNING_KEY:-}"

  if [ -z "${CA_ADMIN_PASSWORD}" ] && command -v kubectl >/dev/null 2>&1; then
    CA_ADMIN_PASSWORD="$(_k8s_secret KORENET_ADMIN_PASSWORD || true)"
    if [ -z "${CA_ADMIN_PASSWORD}" ]; then
      CA_ADMIN_PASSWORD="$(kubectl get secret superadmin-credentials -n default \
        -o jsonpath='{.data.SUPERADMIN_PASSWORD}' 2>/dev/null | base64 -d || true)"
    fi
  fi
  if [ -z "${CA_JWT_SECRET}" ] && command -v kubectl >/dev/null 2>&1; then
    CA_JWT_SECRET="$(_k8s_secret JWT__SecretKey || true)"
  fi
  if [ -z "${CA_SIGNING_KEY}" ] && command -v kubectl >/dev/null 2>&1; then
    CA_SIGNING_KEY="$(_k8s_secret KORENET_SIGNING_KEY || true)"
    if [ -z "${CA_SIGNING_KEY}" ]; then
      CA_SIGNING_KEY="$(kubectl get secret kore-security-secrets -n "${K8S_SECRET_NAMESPACE}" \
        -o jsonpath='{.data.ENCRYPTION_KEY}' 2>/dev/null | base64 -d || true)"
    fi
  fi

  if [ -z "${CA_ADMIN_PASSWORD}" ] || [ -z "${CA_JWT_SECRET}" ] || [ -z "${CA_SIGNING_KEY}" ]; then
    echo "Missing Container App secrets. Set KORENET_ADMIN_PASSWORD, KORENET_JWT_SECRET, and"
    echo "KORENET_SIGNING_KEY or ensure kubectl can read ${K8S_SECRET_NAME} in ${K8S_SECRET_NAMESPACE}."
    exit 1
  fi
}

_resolve_life_bridge_env() {
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  # shellcheck source=life-bridge-production-env.sh
  source "${SCRIPT_DIR}/life-bridge-production-env.sh"
  LIFE_BRIDGE_ENV=("${LB_STATIC_ENV[@]}")
  LB_CA_SECRETS=(
    "admin-password=${CA_ADMIN_PASSWORD}"
    "jwt-secret=${CA_JWT_SECRET}"
    "signing-key=${CA_SIGNING_KEY}"
  )
  if [[ -n "${LB_ALCHEMY_KEY:-}" ]]; then
    LB_CA_SECRETS+=("alchemy-api-key=${LB_ALCHEMY_KEY}")
    LIFE_BRIDGE_ENV+=("ALCHEMY_API_KEY=secretref:alchemy-api-key")
  fi
  if [[ -n "${LB_SUBMITTER_KEY:-}" ]]; then
    LB_CA_SECRETS+=("kore-relayer-submitter-key=${LB_SUBMITTER_KEY}")
    LIFE_BRIDGE_ENV+=("KORE_RELAYER_SUBMITTER_KEY=secretref:kore-relayer-submitter-key")
  fi
  if [[ -n "${LB_ORACLE_SIGNERS:-}" ]]; then
    LB_CA_SECRETS+=("life-bridge-oracle-signers=${LB_ORACLE_SIGNERS}")
    LIFE_BRIDGE_ENV+=("LIFE_BRIDGE_ORACLE_SIGNERS=secretref:life-bridge-oracle-signers")
  fi
  if [[ -n "${LB_LICK_KEY:-}" ]]; then
    LB_CA_SECRETS+=("lick-hmac-key=${LB_LICK_KEY}")
    LIFE_BRIDGE_ENV+=("KORE_LICK_HMAC_KEY=secretref:lick-hmac-key")
  fi
  if [[ -n "${LB_VALE_API_KEY:-}" ]]; then
    LB_CA_SECRETS+=("vale-api-key=${LB_VALE_API_KEY}")
    LIFE_BRIDGE_ENV+=("VALE_API_KEY=secretref:vale-api-key")
  fi
  if [[ -n "${LB_VALE_API_SECRET:-}" ]]; then
    LB_CA_SECRETS+=("vale-api-secret=${LB_VALE_API_SECRET}")
    LIFE_BRIDGE_ENV+=("VALE_API_SECRET=secretref:vale-api-secret")
  fi
}

_apply_containerapp_secrets() {
  _resolve_life_bridge_env
  az containerapp secret set \
    -g "${RESOURCE_GROUP}" \
    -n "${CONTAINER_APP_NAME}" \
    --secrets \
      "${LB_CA_SECRETS[@]}" \
    >/dev/null
  echo "Container App secrets synced (boot + Life Bridge corridor)"
}

COMMON_ENV=(
  "PYTHONUNBUFFERED=1"
  "UVICORN_WORKERS=1"
  "KORE_ENVIRONMENT=production"
  "KORENET_SKIP_PG_SCHEMA_ON_BOOT=true"
  "KORENET_SOVEREIGN_OVERRIDE_ALLOWED=1"
  "JWT__Issuer=korenet.cloud"
  "JWT__Audience=api.korenet.cloud"
  "KORENET_ADMIN_PASSWORD=${KORENET_ADMIN_PASSWORD:?KORENET_ADMIN_PASSWORD must be set from Key Vault}"
  "KORENET_JWT_SECRET=${KORENET_JWT_SECRET:?KORENET_JWT_SECRET must be set from Key Vault}"
  "JWT__SecretKey=${KORENET_JWT_SECRET:?KORENET_JWT_SECRET must be set from Key Vault}"
  "KORENET_SIGNING_KEY=secretref:signing-key"
)

_resolve_boot_secrets
_resolve_life_bridge_env
MERGED_ENV=("${COMMON_ENV[@]}" "${LIFE_BRIDGE_ENV[@]}")

if az containerapp show -g "${RESOURCE_GROUP}" -n "${CONTAINER_APP_NAME}" >/dev/null 2>&1; then
  echo "Updating Container App ${CONTAINER_APP_NAME} -> ${IMAGE_REF}"
  _apply_containerapp_secrets
  az containerapp update \
    -g "${RESOURCE_GROUP}" \
    -n "${CONTAINER_APP_NAME}" \
    --image "${IMAGE_REF}" \
    --set-env-vars "${MERGED_ENV[@]}"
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
    --secrets \
      "${LB_CA_SECRETS[@]}" \
    --env-vars "${MERGED_ENV[@]}"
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
