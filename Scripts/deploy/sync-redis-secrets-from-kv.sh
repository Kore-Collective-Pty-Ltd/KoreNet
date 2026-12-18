#!/usr/bin/env bash
# Sync Azure Cache for Redis connection string from Key Vault into korenet-secrets.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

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
for kv_name in REDIS_CONNECTION_STRING REDIS-CONNECTION-STRING redis-connection-string redis-url REDIS-URL Redis-ConnectionString; do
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

az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing >/dev/null
if command -v kubelogin >/dev/null 2>&1; then
  kubelogin convert-kubeconfig -l azurecli
fi

IFS=',' read -ra NS_LIST <<< "${NAMESPACES}"
for NS in "${NS_LIST[@]}"; do
  NS="$(echo "${NS}" | xargs)"
  [ -n "${NS}" ] || continue
  log "Merging Redis keys into korenet-secrets in namespace ${NS}"
  "${REPO_ROOT}/Scripts/deploy/merge-korenet-secret.sh" "${NS}" \
    "REDIS_CONNECTION_STRING=${VALUE}" \
    "redis-connection-string=${VALUE}" \
    "KORENET_REDIS_URL=${VALUE}"
done

log "Redis secret sync complete"
