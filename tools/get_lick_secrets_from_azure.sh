#!/usr/bin/env bash
set -euo pipefail

: "${TRACKING_ID:=D1872087387637}"
: "${TLS_IGNORE:=1}"
: "${AZ_SUBSCRIPTION:=5ebb02ce-71f3-409b-91d3-e33bd7352b03}"
: "${AZ_RG:=korenetprod}"
: "${AZ_VAULT:=koreconfigsa}"

HMAC_CANDIDATES=("KORE_LICK_HMAC_KEY" "KORE-LICK-HMAC-KEY" "LICK_HMAC_KEY" "LICK-HMAC-KEY")
URL_CANDIDATES=("KORE_LICK_API_URL" "KORE-LICK-API-URL" "LICK_API_URL" "LICK-API-URL")

if ! command -v az >/dev/null 2>&1; then
  echo "az cli not found" >&2
  exit 2
fi

az account set -s "${AZ_SUBSCRIPTION}"

LICK_HMAC_SECRET=""
for name in "${HMAC_CANDIDATES[@]}"; do
  if LICK_HMAC_SECRET="$(az keyvault secret show --vault-name "${AZ_VAULT}" --name "${name}" --query value -o tsv 2>/dev/null)"; then
    if [ -n "${LICK_HMAC_SECRET}" ]; then
      echo "Found LICK HMAC secret in Key Vault: ${name}"
      break
    fi
  fi
done

LICK_API_URL=""
for name in "${URL_CANDIDATES[@]}"; do
  if LICK_API_URL="$(az keyvault secret show --vault-name "${AZ_VAULT}" --name "${name}" --query value -o tsv 2>/dev/null)"; then
    if [ -n "${LICK_API_URL}" ]; then
      echo "Found LICK API URL in Key Vault: ${name}"
      break
    fi
  fi
done

if [ -z "${LICK_API_URL}" ]; then
  echo "LICK API URL not found in Key Vault ${AZ_VAULT}; falling back to https://lick.korenet.cloud"
  LICK_API_URL="https://lick.korenet.cloud"
fi

if [ -z "${LICK_HMAC_SECRET}" ]; then
  echo "Failed to retrieve LICK HMAC secret from Key Vault ${AZ_VAULT}" >&2
  exit 3
fi

export LICK_HMAC_SECRET
export LICK_API_URL
export TLS_IGNORE
export TRACKING_ID

echo "exported LICK_HMAC_SECRET and LICK_API_URL for tracking ${TRACKING_ID}: ${LICK_API_URL}"
