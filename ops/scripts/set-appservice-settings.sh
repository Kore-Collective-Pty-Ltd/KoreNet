#!/usr/bin/env bash
set -euo pipefail

RG="${RG:-korenet-prod}"
APP="${APP:-korenetapi-prod}"
KV="${KV:-koreconfigsa}"

echo "Configuring Azure App Service settings for ${APP} in ${RG}"

if ! command -v az >/dev/null 2>&1; then
  echo "Azure CLI not found. Install az and login with service principal before running."
  exit 1
fi

az webapp config set -g "${RG}" -n "${APP}" --always-on true >/dev/null

TMP_SETTINGS="$(mktemp)"
az webapp config appsettings list -g "${RG}" -n "${APP}" > "${TMP_SETTINGS}"

declare -A SETTINGS
SETTINGS["JWT__SecretKey"]="@Microsoft.KeyVault(SecretUri=https://${KV}.vault.azure.net/secrets/JWT-API-KEY)"
SETTINGS["JWT__Issuer"]="korenet.cloud"
SETTINGS["JWT__Audience"]="api.korenet.cloud"
SETTINGS["SENTINEL_BEARER"]="@Microsoft.KeyVault(SecretUri=https://${KV}.vault.azure.net/secrets/SENTINEL-BEARER)"
SETTINGS["ConnectionStrings__RabbitMQ"]="@Microsoft.KeyVault(SecretUri=https://${KV}.vault.azure.net/secrets/RabbitMQ-ConnectionString)"
SETTINGS["ASPNETCORE_FORWARDEDHEADERS_ENABLED"]="true"

OUT_SETTINGS="$(mktemp)"
: > "${OUT_SETTINGS}"
for k in "${!SETTINGS[@]}"; do
  printf "%s=%s\n" "$k" "${SETTINGS[$k]}" >> "${OUT_SETTINGS}"
done

az webapp config appsettings set -g "${RG}" -n "${APP}" --settings @"${OUT_SETTINGS}" >/dev/null


rm -f "${TMP_SETTINGS}" "${OUT_SETTINGS}"

echo "Done updating app settings."
