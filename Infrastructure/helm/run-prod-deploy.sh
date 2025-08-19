#!/usr/bin/env bash
set -euo pipefail

RG="${AKS_RESOURCE_GROUP:-korenetprod}"
CLUSTER="${AKS_CLUSTER_NAME:-akskoreneet}"
NAMESPACE="${K8S_NAMESPACE:-korenet}"
VAULT_NAME="${KORENET_KEYVAULT:-koreconfigsa}"
CLOUD_CERT_NAME="${KORENET_CLOUD_CERT_NAME:-wildcardcloudcert}"
VIP_CERT_NAME="${KORENET_VIP_CERT_NAME:-wildcardvipcert}"
TLS_PFX_PASSWORD="${TLS_PFX_PASSWORD:-}"
CHART_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${CHART_DIR}/../.." && pwd)"
DEPLOY_SCRIPT="${CHART_DIR}/deploy-umbrella.sh"
TLS_SCRIPT="${CHART_DIR}/scripts/create-tls-secrets-from-keyvault.sh"
PROD_VALUES="${PROD_VALUES:-${CHART_DIR}/prod-values-akskoreneet.yaml}"
HELM_EXTRA_ARGS="${HELM_EXTRA_ARGS:-}"
RELEASE_NAME="${HELM_RELEASE_NAME:-korenet-enterprise}"

if ! command -v az >/dev/null 2>&1; then
  echo "Azure CLI (az) is required"
  exit 1
fi
if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl is required"
  exit 1
fi
if ! command -v helm >/dev/null 2>&1; then
  echo "helm is required"
  exit 1
fi

if [ -n "${Azure_Service_Principal:-}" ]; then
  APP_ID="$(echo "$Azure_Service_Principal" | jq -r '.appId // .clientId')"
  PASSWORD="$(echo "$Azure_Service_Principal" | jq -r '.password // .clientSecret')"
  TENANT="$(echo "$Azure_Service_Principal" | jq -r '.tenant // .tenantId')"
  SUBSCRIPTION="$(echo "$Azure_Service_Principal" | jq -r '.subscriptionId // .subscription')"
  if [ -n "$APP_ID" ] && [ -n "$PASSWORD" ] && [ -n "$TENANT" ]; then
    az login --service-principal -u "$APP_ID" -p "$PASSWORD" --tenant "$TENANT" >/dev/null
    if [ -n "$SUBSCRIPTION" ] && [ "$SUBSCRIPTION" != "null" ]; then
      az account set --subscription "$SUBSCRIPTION"
    fi
  fi
fi

if ! az account show >/dev/null 2>&1; then
  if [ -n "${KORENET_FALLBACK_USER:-}" ] && [ -n "${KORENET_FALLBACK_PASS:-}" ]; then
    az login -u "${KORENET_FALLBACK_USER}" -p "${KORENET_FALLBACK_PASS}" >/dev/null
  else
    echo "Azure authentication failed and no fallback provided"
    exit 2
  fi
fi

az aks get-credentials -g "$RG" -n "$CLUSTER" --overwrite-existing

if ! kubectl get ns "$NAMESPACE" >/dev/null 2>&1; then
  kubectl create namespace "$NAMESPACE"
fi

echo "Using existing nginx ingress controller (webApplicationRouting addon not needed)"
# ADDON_ENABLED="$(az aks show -g "$RG" -n "$CLUSTER" --query "addonProfiles.webApplicationRouting.enabled" -o tsv || echo "false")"
# if [ "$ADDON_ENABLED" != "true" ]; then
#   az aks enable-addons -g "$RG" -n "$CLUSTER" -a web_application_routing
#   sleep 10
# fi

ENHANCED_TLS_SCRIPT="${CHART_DIR}/scripts/enhanced-tls-cert-deployer.sh"

if [ -f "$ENHANCED_TLS_SCRIPT" ]; then
  echo "Using enhanced TLS certificate deployment"
  bash "$ENHANCED_TLS_SCRIPT" --namespace "$NAMESPACE" --keyvault "korenet-kv" || {
    echo "Enhanced TLS deployment failed, falling back to legacy method"
    if [ -n "$TLS_PFX_PASSWORD" ]; then
      bash "$TLS_SCRIPT" "$VAULT_NAME" "$CLOUD_CERT_NAME" "$VIP_CERT_NAME" "$TLS_PFX_PASSWORD" "$NAMESPACE" "korenet-api-tls" "paylockx-monitor-tls" || true
    else
      if ! kubectl -n "$NAMESPACE" get secret korenet-api-tls >/dev/null 2>&1; then
        echo "TLS_PFX_PASSWORD not provided and korenet-api-tls secret not found; continuing without creating TLS secrets"
      fi
    fi
  }
else
  echo "Enhanced TLS script not found, using legacy method"
  if [ -n "$TLS_PFX_PASSWORD" ]; then
    bash "$TLS_SCRIPT" "$VAULT_NAME" "$CLOUD_CERT_NAME" "$VIP_CERT_NAME" "$TLS_PFX_PASSWORD" "$NAMESPACE" "korenet-api-tls" "paylockx-monitor-tls" || true
  else
    if ! kubectl -n "$NAMESPACE" get secret korenet-api-tls >/dev/null 2>&1; then
      echo "TLS_PFX_PASSWORD not provided and korenet-api-tls secret not found; continuing without creating TLS secrets"
    fi
  fi
fi

pushd "$CHART_DIR" >/dev/null
helm dependency update
popd >/dev/null

export CONTROLCENTER_ENABLED="${CONTROLCENTER_ENABLED:-true}"

if [ -n "$PROD_VALUES" ] && [ -f "$PROD_VALUES" ]; then
  helm upgrade --install "$RELEASE_NAME" "${CHART_DIR}/korenet-umbrella" \
    --namespace="${NAMESPACE}" \
    --values="${CHART_DIR}/korenet-umbrella/values.yaml" \
    --values="$PROD_VALUES" \
    --timeout=7m \
    --wait \
    $HELM_EXTRA_ARGS
else
  bash "$DEPLOY_SCRIPT"
fi

kubectl get pods -n "$NAMESPACE"
kubectl get svc -n "$NAMESPACE"
kubectl get ingress -n "$NAMESPACE"
