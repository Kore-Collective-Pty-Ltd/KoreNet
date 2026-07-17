#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

VERSION="${VERSION:-4.5.1}"
SUBSCRIPTION_ID="${SUBSCRIPTION_ID:-5ebb02ce-71f3-409b-91d3-e33bd7352b03}"
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
AKS_NAME="${AKS_NAME:-akskoreneet}"
NAMESPACE="${NAMESPACE:-korenet}"
ACR_NAME="${ACR_NAME:-korenetsacr}"
INGRESS_IP_OVERRIDE="${INGRESS_IP_OVERRIDE:-4.236.240.87}"

if [[ -n "${AZURE_SERVICE_PRINCIPAL_JSON:-}" ]]; then
  CLIENT_ID=$(jq -r '.clientId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  CLIENT_SECRET=$(jq -r '.clientSecret' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  TENANT_ID=$(jq -r '.tenantId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" >/dev/null
fi
az account set --subscription "$SUBSCRIPTION_ID"

echo "Checking ACR tags for ${VERSION}"
az acr login --name "$ACR_NAME" >/dev/null
for repo in \
  korenet/api \
  korenet/korebridge \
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
  az acr repository show-tags --name "$ACR_NAME" --repository "$repo" -o tsv 2>/dev/null | grep -E "^${VERSION}$" || echo "Tag ${VERSION} not found for $repo"
done

echo "Getting AKS credentials"
az aks get-credentials -g "$RESOURCE_GROUP" -n "$AKS_NAME" --overwrite-existing >/dev/null

echo "Pods in ${NAMESPACE}:"
kubectl -n "$NAMESPACE" get pods -o wide

echo "Waiting for core instances to be Ready"
kubectl -n "$NAMESPACE" wait --for=condition=ready pod -l app.kubernetes.io/instance=korenet-enterprise --timeout=600s || true

echo "Ingresses:"
kubectl -n "$NAMESPACE" get ingress

check_host () {
  local host="$1"
  local path="${2:-/health}"
  echo "--- ${host}${path} ---"
  curl -sk -w "HTTP %{http_code}\n" "https://${host}${path}" -o /dev/null || true
  echo "By IP with Host header:"
  curl -sk -H "Host: ${host}" -w "HTTP %{http_code}\n" "https://${INGRESS_IP_OVERRIDE}${path}" -o /dev/null || true
}

echo "Health checks for modules"
check_host governance.korenet.cloud /health
check_host compliance.korenet.cloud /health
check_host korehq.korenet.cloud /health
check_host korenation.korenet.cloud /health
check_host smartcontract.korenet.cloud /health
check_host stripe.korenet.cloud /health
check_host hooks.korenet.cloud /health
check_host one.korenet.cloud /health
check_host card.korenet.cloud /health
check_host morrison.korenet.cloud /health
check_host yellowcard.korenet.cloud /health
check_host docs.korenet.cloud /health
check_host charts.korenet.cloud /health
check_host treasury.korenet.cloud /health
check_host benjii.korenet.cloud /health
