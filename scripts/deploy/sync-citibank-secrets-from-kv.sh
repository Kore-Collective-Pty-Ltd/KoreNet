#!/usr/bin/env bash
# Sync Citibank CitiConnect credentials from Azure Key Vault into korenet-secrets.
# Fail-closed: missing KV secrets are skipped (never fabricated).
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

declare -A PAIRS=(
  [CITIBANK_CLIENT_ID]="CITIBANK-CLIENT-ID"
  [CITIBANK_CLIENT_SECRET]="CITIBANK-CLIENT-SECRET"
  [CITIBANK_API_KEY]="CITIBANK-API-KEY CITI-FEDWIRE-API-KEY"
  [CITIBANK_API_BASE_URL]="CITIBANK-API-BASE-URL CITI-FEDWIRE-ENDPOINT"
  [CITIBANK_AUTH_URL]="CITIBANK-AUTH-URL"
  [CITIBANK_OPERATOR_APPROVAL_SECRET]="CITIBANK-OPERATOR-APPROVAL-SECRET"
)

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

LITERAL_ARGS=()
PRESENT=0
MISSING=0

for env_key in "${!PAIRS[@]}"; do
  value=""
  for kv_name in ${PAIRS[$env_key]}; do
    candidate="$(fetch_secret "${kv_name}")"
    if [ -n "${candidate}" ]; then
      value="${candidate}"
      log "PRESENT ${kv_name} -> ${env_key}"
      break
    fi
  done
  if [ -n "${value}" ]; then
    printf '%s' "${value}" > "${TMP_DIR}/${env_key}"
    LITERAL_ARGS+=(--from-file="${env_key}=${TMP_DIR}/${env_key}")
    PRESENT=$((PRESENT + 1))
  else
    log "MISSING ${env_key} (no KV secret found)"
    MISSING=$((MISSING + 1))
  fi
done

if [ "${PRESENT}" -eq 0 ]; then
  log "No Citibank secrets found in ${VAULT}; nothing to sync"
  exit 0
fi

az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing >/dev/null
if command -v kubelogin >/dev/null 2>&1; then
  kubelogin convert-kubeconfig -l azurecli
fi

IFS=',' read -ra NS_LIST <<< "${NAMESPACES}"
for NS in "${NS_LIST[@]}"; do
  NS="$(echo "${NS}" | xargs)"
  [ -n "${NS}" ] || continue
  log "Patching korenet-secrets in namespace ${NS} (${PRESENT} keys)"
  kubectl -n "${NS}" create secret generic korenet-secrets \
    "${LITERAL_ARGS[@]}" \
    --dry-run=client -o yaml | kubectl apply -f -
done

log "Citibank secret sync complete: present=${PRESENT} missing=${MISSING}"
