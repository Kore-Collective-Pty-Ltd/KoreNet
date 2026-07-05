#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

VERSION="${VERSION:-4.5.1}"
ACR_NAME="${ACR_NAME:-korenetsacr}"
ACR_LOGIN_SERVER="${ACR_NAME}.azurecr.io"

if [[ -n "${AZURE_SERVICE_PRINCIPAL_JSON:-}" ]]; then
  CLIENT_ID=$(jq -r '.clientId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  CLIENT_SECRET=$(jq -r '.clientSecret' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  TENANT_ID=$(jq -r '.tenantId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  SUB_ID=$(jq -r '.subscriptionId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" >/dev/null
  az account set --subscription "$SUB_ID"
fi

az acr login --name "$ACR_NAME" >/dev/null

ROOT_DIR="$(git rev-parse --show-toplevel)"
cd "$ROOT_DIR"

docker build -t "${ACR_LOGIN_SERVER}/korenet/stripehook:${VERSION}" -f KoreNet.StripeWebhook/Dockerfile .
docker push "${ACR_LOGIN_SERVER}/korenet/stripehook:${VERSION}"

for repo in \
  korenet/stripehook \
  korenet/paystack \
  korenet/vale \
  korenet/coinbase \
  korenet/ovex \
  korenet/okx \
  korenet/binance \
  korenet/kraken \
  korenet/card \
  korenet/morrison \
  korenet/yellowcard \
  korenet/docs \
  korenet/charts \
  korenet/treasury \
  korenet/benjii; do
  echo "== $repo =="
  az acr repository show-tags --name "$ACR_NAME" --repository "$repo" -o tsv 2>/dev/null | grep -E "^${VERSION}$" || true
done
