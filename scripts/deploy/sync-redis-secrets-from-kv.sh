#!/usr/bin/env bash
# Sync Azure Cache for Redis connection string from Key Vault into korenet-secrets.
set -euo pipefail

VAULT="${KORENET_KEYVAULT_NAME:-koreconfigsa}"
RESOURCE_GROUP="${AZURE_RESOURCE_GROUP:-korenetprod}"
CLUSTER="${AKS_CLUSTER:-akskoreneet}"
NAMESPACES="${KORENET_SECRET_NAMESPACES:-default,korenet}"

log() { echo "[$(date '+%H:%M:%S')] $*"; }

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || { echo "Missing: $1" >&2; exit 1; }
}

require_cmd az
require_cmd kubectl

if ! az account show >/dev/null 2>&1; then
  echo "az login required" >&2
  exit 1
fi

fetch_secret() {
  local name="$1"
  az keyvault secret show --vault-name "${VAULT}" --name "${name}" --query value -o tsv 2>/dev/null || true
}

VALUE=""
for kv_name in REDIS_CONNECTION_STRING REDIS-CONNECTION-STRING redis-connection-string redis-url REDIS-URL; do
  candidate="$(fetch_secret "${kv_name}")"
  if [ -n "${candidate}" ]; then
    VALUE="${candidate}"
    log "PRESENT ${kv_name}"
    break
  fi
done

if [ -z "${VALUE}" ]; then
  log "MISSING Redis secret in ${VAULT} (tried REDIS_CONNECTION_STRING, redis-url)"
  exit 1
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT
printf '%s' "${VALUE}" > "${TMP_DIR}/REDIS_CONNECTION_STRING"
printf '%s' "${VALUE}" > "${TMP_DIR}/redis-connection-string"
printf '%s' "${VALUE}" > "${TMP_DIR}/KORENET_REDIS_URL"

az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing >/dev/null
if command -v kubelogin >/dev/null 2>&1; then
  kubelogin convert-kubeconfig -l azurecli
fi

IFS=',' read -ra NS_LIST <<< "${NAMESPACES}"
for NS in "${NS_LIST[@]}"; do
  NS="$(echo "${NS}" | xargs)"
  [ -n "${NS}" ] || continue
  log "Patching korenet-secrets in namespace ${NS} (REDIS_CONNECTION_STRING)"
  kubectl -n "${NS}" create secret generic korenet-secrets \
    --from-file=REDIS_CONNECTION_STRING="${TMP_DIR}/REDIS_CONNECTION_STRING" \
    --from-file=redis-connection-string="${TMP_DIR}/redis-connection-string" \
    --from-file=KORENET_REDIS_URL="${TMP_DIR}/KORENET_REDIS_URL" \
    --dry-run=client -o yaml | kubectl apply -f -
done

log "Redis secret sync complete"
