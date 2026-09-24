#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

SUBSCRIPTION_ID="${AZURE_SUBSCRIPTION_ID:-5ebb02ce-71f3-409b-91d3-e33bd7352b03}"
TENANT_ID="${AZURE_TENANT_ID:-c44685be-fd01-4433-a3b6-c46d3e11b82c}"
CLIENT_ID="${AZURE_CLIENT_ID:-ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288}"
# Client secret MUST be supplied via the environment (from Key Vault / CI secret
# store). Fail-closed: never embed a secret value in this script. A previously
# hardcoded fallback was removed and that secret MUST be rotated in Entra.
CLIENT_SECRET="${AZURE_CLIENT_SECRET:?AZURE_CLIENT_SECRET is required (source it from Key Vault / your secret store; do not hardcode)}"

RESOURCE_GROUP="korenetprod"
AKS_NAME="akskoreneet-australiaeast"
LOCATION="australiaeast"
NODE_POOL_NAME="nodepool1"

APP_NAMESPACE="korenet"
HELM_RELEASE="korenet"
HELM_CHART="./Infrastructure/helm/korenet-umbrella"
HELM_VALUES_BASE="./Infrastructure/helm/korenet-umbrella/values.yaml"
HELM_VALUES_PROD="./Infrastructure/helm/prod-values-akskoreneet.yaml"

ACR_NAME="korenetsacr"
ACR_LOGIN_SERVER="korenetsacr.azurecr.io"

KEYVAULT_NAME="korenet-kv"
CLOUD_CERT_NAME="wildcardcloudcert2a355947-4abf-421a-88e0-80df83a72a94"
VIP_CERT_NAME="korenetvipe7163959-e107-4c59-a9bb-34d9ee14705c"
TLS_PFX_PASSWORD="${TLS_PFX_PASSWORD:-}"

API_TLS_SECRET="korenet-api-tls"
MONITOR_TLS_SECRET="paylockx-monitor-tls"

CREATE_AKS="false"
INSTALL_INGRESS="true"
INSTALL_SECRETS_CSI="false"
ENABLE_MONITORING="false"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }
err() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $*" >&2; }
require_cmd() { command -v "$1" >/dev/null 2>&1 || { err "Missing command: $1"; exit 1; }; }

require_cmd az
require_cmd kubectl
require_cmd helm
require_cmd openssl

if [ -n "${AZURE_SERVICE_PRINCIPAL_JSON:-}" ]; then
  require_cmd jq
  CLIENT_ID="$(jq -r '.clientId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")"
  CLIENT_SECRET="$(jq -r '.clientSecret' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")"
  SUBSCRIPTION_ID="$(jq -r '.subscriptionId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")"
  TENANT_ID="$(jq -r '.tenantId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")"
fi

log "Authenticating to Azure using service principal"
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" >/dev/null
az account set --subscription "$SUBSCRIPTION_ID"

log "Fetching AKS credentials for $AKS_NAME in $RESOURCE_GROUP"
az aks get-credentials --resource-group "$RESOURCE_GROUP" --name "$AKS_NAME" --overwrite-existing

log "Ensuring namespace: $APP_NAMESPACE"
kubectl create namespace "$APP_NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -

if [ "$INSTALL_INGRESS" = "true" ]; then
  if ! kubectl get ns ingress-nginx >/dev/null 2>&1; then
    log "Installing ingress-nginx"
    helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx >/dev/null 2>&1 || true
    helm repo update >/dev/null
    helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
      --namespace ingress-nginx --create-namespace \
      --set controller.replicaCount=2 \
      --set controller.nodeSelector."kubernetes\.io/os"=linux \
      --wait --timeout 10m
  else
    log "ingress-nginx already present"
  fi
  log "Ingress Controller Service:"
  kubectl -n ingress-nginx get svc ingress-nginx-controller || true
fi

log "Importing TLS certificates from Key Vault ($KEYVAULT_NAME) as secrets (PFX) into Kubernetes"
bash ./Infrastructure/helm/scripts/create-tls-secrets-from-keyvault.sh \
  "$KEYVAULT_NAME" \
  "$CLOUD_CERT_NAME" \
  "$VIP_CERT_NAME" \
  "${TLS_PFX_PASSWORD:-}" \
  "$APP_NAMESPACE" \
  "$API_TLS_SECRET" \
  "$MONITOR_TLS_SECRET"

log "Updating Helm dependencies for umbrella chart"
helm dependency update "$HELM_CHART"

OVEX_JWT_TOKEN="$(az keyvault secret show --vault-name koreconfigsa -n OVEX-JWT-TOKEN --query value -o tsv || true)"
if [ -z "${OVEX_JWT_TOKEN:-}" ]; then
  err "Missing OVEX-JWT-TOKEN in Key Vault 'koreconfigsa' or insufficient permissions."
  exit 1
fi

kubectl -n "$APP_NAMESPACE" delete secret korenet-secrets --ignore-not-found=true || true


log "Deploying umbrella chart: $HELM_RELEASE"
helm upgrade --install "$HELM_RELEASE" "$HELM_CHART" \
  -n "$APP_NAMESPACE" \
  -f "$HELM_VALUES_BASE" \
  -f "$HELM_VALUES_PROD" \
  --set-string global.blockchain.ovexJwtToken="$OVEX_JWT_TOKEN" \
  --atomic \
  --wait --timeout 15m

log "Post-deploy status"
kubectl get pods,svc,ingress -n "$APP_NAMESPACE"

log "Verifying critical services exist"
kubectl -n "$APP_NAMESPACE" get ingress | grep -E 'api\.korenet\.cloud|command\.korenet\.cloud|koretreasury\.korenet\.cloud|watchdog\.korenet\.cloud|doctor\.korenet\.cloud' || true

log "Rollout complete. Reminder:"
echo "- DNS is managed via Azure Public DNS zones; all A records point to the ingress LB IP (4.157.37.241)."
echo "- No Let's Encrypt/ACME operations performed; TLS provided via Key Vault-imported secrets."
echo "- Ensure required images exist in $ACR_LOGIN_SERVER before deploying specific tags."
