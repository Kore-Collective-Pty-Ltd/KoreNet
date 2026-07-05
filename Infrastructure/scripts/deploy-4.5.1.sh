#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

VERSION="4.5.1"
SUBSCRIPTION_ID="${SUBSCRIPTION_ID:-5ebb02ce-71f3-409b-91d3-e33bd7352b03}"
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
AKS_NAME="${AKS_NAME:-akskoreneet}"
NAMESPACE="${NAMESPACE:-korenet}"
KEYVAULT_CONFIG="${KEYVAULT_CONFIG:-koreconfigsa}"
KEYVAULT_TLS="${KEYVAULT_TLS:-korenet-kv}"
RELEASE_NAME="${RELEASE_NAME:-korenet-enterprise}"

ROOT_DIR="$(git rev-parse --show-toplevel)"
cd "$ROOT_DIR"

if [[ -n "${AZURE_SERVICE_PRINCIPAL_JSON:-}" ]]; then
  CLIENT_ID=$(jq -r '.clientId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  CLIENT_SECRET=$(jq -r '.clientSecret' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  TENANT_ID=$(jq -r '.tenantId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" >/dev/null
fi
az account set --subscription "$SUBSCRIPTION_ID"

az aks get-credentials -g "$RESOURCE_GROUP" -n "$AKS_NAME" --overwrite-existing

kubectl get ns "$NAMESPACE" >/dev/null 2>&1 || kubectl create namespace "$NAMESPACE"

export TLS_PFX_PASSWORD="${TLS_PFX_PASSWORD:-}"
KV="${KEYVAULT_TLS}"
CLOUD_SECRET=$(az keyvault secret list --vault-name "$KV" --query "[?starts_with(name,'wildcardcloudcert')].name | [0]" -o tsv)
VIP_SECRET=$(az keyvault secret list --vault-name "$KV" --query "[?starts_with(name,'korenetvip')].name | [0]" -o tsv)
bash Infrastructure/helm/scripts/create-tls-secrets-from-keyvault.sh \
  --vault "$KV" \
  --cloud-secret-name "$CLOUD_SECRET" \
  --vip-secret-name "$VIP_SECRET" \
  --pfx-password "$TLS_PFX_PASSWORD" \
  --namespace "$NAMESPACE" \
  --api-tls-secret korenet-api-tls \
  --monitor-tls-secret korenet-vip-tls

OVEX_JWT_TOKEN="$(az keyvault secret show -n OVEX-JWT-TOKEN --vault-name "$KEYVAULT_CONFIG" --query value -o tsv)"

pushd Infrastructure/helm/korenet-umbrella >/dev/null
helm dependency update
popd >/dev/null

helm upgrade --install "$RELEASE_NAME" Infrastructure/helm/korenet-umbrella \
  -n "$NAMESPACE" \
  -f Infrastructure/helm/korenet-umbrella/values.yaml \
  -f Infrastructure/helm/prod-values-akskoreneet.yaml \
  --set-string global.imageTag="$VERSION" \
  --set-string global.blockchain.ovexJwtToken="$OVEX_JWT_TOKEN" \
  --atomic --wait --timeout 30m

kubectl -n "$NAMESPACE" get pods
