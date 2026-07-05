#!/usr/bin/env bash
# Resolve Life Bridge production env for Azure Container Apps (FastAPI).
# Non-secrets are exported as plain env vars; secrets use Container App secretref names.
set -euo pipefail

K8S_SECRET_NAMESPACE="${K8S_SECRET_NAMESPACE:-korenet}"
K8S_SECRET_NAME="${K8S_SECRET_NAME:-korenet-secrets}"
KEYVAULT_NAME="${KEYVAULT_NAME:-koreconfigsa}"

_k8s_secret() {
  local key="$1"
  kubectl get secret "${K8S_SECRET_NAME}" -n "${K8S_SECRET_NAMESPACE}" \
    -o "jsonpath={.data.${key}}" 2>/dev/null | base64 -d 2>/dev/null || true
}

_kv_secret() {
  local name="$1"
  az keyvault secret show --vault-name "${KEYVAULT_NAME}" --name "${name}" \
    --query value -o tsv 2>/dev/null || true
}

_first_non_empty() {
  for candidate in "$@"; do
    if [[ -n "${candidate}" ]]; then
      printf '%s' "${candidate}"
      return 0
    fi
  done
  return 1
}

_resolve_oracle_signers() {
  local raw=""
  raw="$(_first_non_empty \
    "${LIFE_BRIDGE_ORACLE_SIGNERS:-}" \
    "$(_k8s_secret LIFE_BRIDGE_ORACLE_SIGNERS)" \
    "$(_k8s_secret LIFE-BRIDGE-ORACLE-SIGNERS)" \
    "$(_kv_secret LIFE-BRIDGE-ORACLE-SIGNERS)" \
    || true)"
  if [[ -n "${raw}" ]]; then
    printf '%s' "${raw}"
    return 0
  fi
  # Fail-closed: a real M-of-N federation requires three DISTINCT, independently
  # custodied oracle signer keys supplied via LIFE-BRIDGE-ORACLE-SIGNERS. The
  # previous LICK-derived fallback set all three signers to the same key, which
  # collapsed the quorum to 1-of-1 and defeated the bridge's signature security.
  # If distinct signers are not provisioned, return non-zero so the caller runs
  # the bridge fail-closed rather than with a forged quorum.
  return 1
}

LB_ALCHEMY_KEY=""
LB_SUBMITTER_KEY=""
LB_ORACLE_SIGNERS=""
LB_VALE_API_KEY=""
LB_VALE_API_SECRET=""
LB_LICK_KEY=""

if command -v kubectl >/dev/null 2>&1; then
  LB_ALCHEMY_KEY="$(_first_non_empty \
    "${ALCHEMY_API_KEY:-}" \
    "$(_k8s_secret ALCHEMY_API_KEY)" \
    "$(_k8s_secret ALCHEMY-API-KEY)" \
    || true)"
  # Fail-closed: the relayer submitter key MUST be the dedicated
  # KORE-RELAYER-SUBMITTER-KEY. Do NOT fall back to deployer / generic Ethereum
  # keys (KORECHAIN_DEPLOYER_KEY / ETHEREUM_PRIVATE_KEY / KORESAFE alpha) — those
  # risk signing mainnet bridge txns with a shared or dev-grade key.
  LB_SUBMITTER_KEY="$(_first_non_empty \
    "${KORE_RELAYER_SUBMITTER_KEY:-}" \
    "$(_k8s_secret KORE_RELAYER_SUBMITTER_KEY)" \
    "$(_k8s_secret KORE-RELAYER-SUBMITTER-KEY)" \
    || true)"
  LB_VALE_API_KEY="$(_first_non_empty \
    "${VALE_API_KEY:-}" \
    "$(_k8s_secret VALE_API_KEY)" \
    "$(_k8s_secret VALE-API-KEY)" \
    || true)"
  LB_VALE_API_SECRET="$(_first_non_empty \
    "${VALE_API_SECRET:-}" \
    "$(_k8s_secret VALE_API_SECRET)" \
    "$(_k8s_secret VALE-API-SECRET)" \
    || true)"
  LB_LICK_KEY="$(_first_non_empty \
    "${KORE_LICK_HMAC_KEY:-}" \
    "$(_k8s_secret UNIVERSAL_LICK_HMAC_KEY)" \
    "$(_k8s_secret KORE_LICK_HMAC_KEY)" \
    || true)"
fi

if [[ -z "${LB_ALCHEMY_KEY}" ]]; then
  LB_ALCHEMY_KEY="$(_kv_secret ALCHEMY-API-KEY || true)"
fi
if [[ -z "${LB_SUBMITTER_KEY}" ]]; then
  # Pinned to the dedicated relayer submitter secret only (no deployer fallback).
  LB_SUBMITTER_KEY="$(_kv_secret KORE-RELAYER-SUBMITTER-KEY || true)"
fi
if [[ -z "${LB_LICK_KEY}" ]]; then
  LB_LICK_KEY="$(_kv_secret UNIVERSAL-LICK-HMAC-KEY || true)"
fi

export LICK="${LB_LICK_KEY}"
LB_ORACLE_SIGNERS="$(LICK="${LB_LICK_KEY}" _resolve_oracle_signers 2>/dev/null || true)"

export LB_ALCHEMY_KEY LB_SUBMITTER_KEY LB_ORACLE_SIGNERS LB_VALE_API_KEY LB_VALE_API_SECRET LB_LICK_KEY

# Static (non-secret) Life Bridge corridor config for production.
LB_STATIC_ENV=(
  "LIFE_BRIDGE_INTEGRATION_MODE=live"
  "LIFE_BRIDGE_URL=https://api.korenet.cloud/api/v1/LifeBridge"
  "LIFE_BRIDGE_VALE_EXCHANGE=true"
  "LIFE_BRIDGE_ALLOW_BURN_MINT=true"
  "PNR_PREFLIGHT_URL=https://pnr.korenet.cloud"
  "SOVEREIGN_STACK_LIVE_PROBES=true"
  "KORECHAIN_ESCROW_VAULT=0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85"
  "KORECHAIN_LOCK_MINT_BRIDGE=0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e"
  "KORESAFE_KORECHAIN_SOURCE_ADDRESS=0x5b73C48d5829F8454B4f7087535480B55EA1Fc25"
  "KORECHAIN_BRIDGE_KORESAFE_ADDRESS=0x5b73C48d5829F8454B4f7087535480B55EA1Fc25"
  "EXCHANGE_LIQUIDITY_URL=https://exchangeliquidity.korenet.cloud"
  "EXCHANGE_LIQUIDITY_HTTP_URL=https://exchangeliquidity.korenet.cloud"
  "KORESAFE_URL=https://koresafe.korenet.cloud"
)
