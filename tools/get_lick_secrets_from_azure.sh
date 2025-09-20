#!/usr/bin/env bash
set -euo pipefail

: "${TRACKING_ID:=D1872087387637}"
: "${TLS_IGNORE:=1}"
: "${AZ_SUBSCRIPTION:=5ebb02ce-71f3-409b-91d3-e33bd7352b03}"
: "${AZ_RG:=korenetprod}"
: "${AZ_VAULT:=koreconfigsa}"
: "${LICK_API_SECRET_NAME:=KORE_LICK_HMAC_KEY}"
: "${LICK_API_URL_NAME:=KORE_LICK_API_URL}"

if ! command -v az >/dev/null 2>&1; then
  echo "az cli not found" >&2
  exit 2
fi

az account set -s "${AZ_SUBSCRIPTION}"
LICK_HMAC_SECRET="$(az keyvault secret show --vault-name "${AZ_VAULT}" --name "${LICK_API_SECRET_NAME}" --query value -o tsv)"
LICK_API_URL="$(az keyvault secret show --vault-name "${AZ_VAULT}" --name "${LICK_API_URL_NAME}" --query value -o tsv)"

if [ -z "${LICK_HMAC_SECRET}" ] || [ -z "${LICK_API_URL}" ]; then
  echo "Failed to retrieve LICK secrets from Key Vault ${AZ_VAULT}" >&2
  exit 3
fi

export LICK_HMAC_SECRET
export LICK_API_URL
export TLS_IGNORE
export TRACKING_ID

echo "exported LICK_HMAC_SECRET and LICK_API_URL for tracking ${TRACKING_ID}"
