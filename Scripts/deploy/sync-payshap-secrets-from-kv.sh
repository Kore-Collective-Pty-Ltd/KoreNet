#!/usr/bin/env bash
# Sync BankservAfrica PayShap credentials from Azure Key Vault into korenet-secrets.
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

apply_rail_env() {
  local ns="$1"
  local dep="korenet-korenet-api"
  if ! kubectl get deployment "${dep}" -n "${ns}" >/dev/null 2>&1; then
    return 0
  fi
  kubectl set env "deployment/${dep}" -n "${ns}" \
    PAYSHAP_BANKSERVAFRICA_URL="https://payshap.bankservafrica.com/api" \
    PayShap__BankservAfricaUrl="https://payshap.bankservafrica.com/api" \
    PAYSHAP_API_BASE_URL="https://payshap.bankservafrica.com/api" \
    PayShap__ApiBaseUrl="https://payshap.bankservafrica.com/api" \
    BankConnector__BaseUrl="https://payshap.bankservafrica.com/api" \
    PASA_SYNTHETIC_ENABLED="false" \
    Pasa__SyntheticEnabled="false" \
    FNB_API_BASE="https://api.p.fnb.co.za/apigateway" \
    FnbApi__RtcLive="true" \
    FnbApi__RtcBaseUrl="https://api.fnbconnect.co.za"
  if kubectl get secret korenet-secrets -n "${ns}" -o jsonpath='{.data.PAYSHAP_API_SECRET}' 2>/dev/null | grep -q .; then
    kubectl patch "deployment/${dep}" -n "${ns}" --type=json -p='[
      {"op":"add","path":"/spec/template/spec/containers/0/env/-","value":{"name":"PAYSHAP_API_SECRET","valueFrom":{"secretKeyRef":{"name":"korenet-secrets","key":"PAYSHAP_API_SECRET","optional":true}}}},
      {"op":"add","path":"/spec/template/spec/containers/0/env/-","value":{"name":"PayShap__ApiSecret","valueFrom":{"secretKeyRef":{"name":"korenet-secrets","key":"PAYSHAP_API_SECRET","optional":true}}}}
    ]' 2>/dev/null || true
  fi
  log "Updated ${ns}/${dep} PayShap rail env"
}

declare -A PAIRS=(
  [PAYSHAP_API_KEY]="PAYSHAP-API-KEY"
  [PAYSHAP_API_SECRET]="PAYSHAP-API-SECRET"
  [PAYSHAP_BANK_BIC]="PAYSHAP-BANK-BIC PAYSHAP-BANK-BIC-FNB"
  [PAYSHAP_API_BASE_URL]="PAYSHAP-API-BASE-URL"
  [PAYSHAP_BANKSERVAFRICA_URL]="PAYSHAP-BANKSERVAFRICA-URL"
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

az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing >/dev/null
if command -v kubelogin >/dev/null 2>&1; then
  kubelogin convert-kubeconfig -l azurecli
fi

IFS=',' read -ra NS_LIST <<< "${NAMESPACES}"
for NS in "${NS_LIST[@]}"; do
  NS="$(echo "${NS}" | xargs)"
  [ -n "${NS}" ] || continue
  if [ "${PRESENT}" -gt 0 ]; then
    log "Patching korenet-secrets in namespace ${NS} (${PRESENT} keys)"
    kubectl -n "${NS}" create secret generic korenet-secrets \
      "${LITERAL_ARGS[@]}" \
      --dry-run=client -o yaml | kubectl apply -f -
  fi
  apply_rail_env "${NS}"
done

log "PayShap secret sync complete: present=${PRESENT} missing=${MISSING}"
