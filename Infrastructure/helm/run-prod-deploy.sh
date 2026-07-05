#!/usr/bin/env bash
set -euo pipefail

RG="${AKS_RESOURCE_GROUP:-korenetprod}"
CLUSTER="${AKS_CLUSTER_NAME:-akskoreneet}"
NAMESPACE="korenet"
VAULT_NAME="${KORENET_KEYVAULT:-korenet-kv}"
CLOUD_CERT_NAME="${KORENET_CLOUD_CERT_NAME:-wildcardcloudcert2a355947-4abf-421a-88e0-80df83a72a94}"
VIP_CERT_NAME="${KORENET_VIP_CERT_NAME:-korenetvipe7163959-e107-4c59-a9bb-34d9ee14705c}"
TLS_PFX_PASSWORD="${TLS_PFX_PASSWORD:-}"
CHART_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${CHART_DIR}/../.." && pwd)"
DEPLOY_SCRIPT="${CHART_DIR}/deploy-umbrella.sh"
TLS_SCRIPT="${CHART_DIR}/scripts/create-tls-secrets-from-keyvault.sh"
PROD_VALUES="${PROD_VALUES:-${CHART_DIR}/prod-values-akskoreneet.yaml}"
HELM_EXTRA_ARGS="${HELM_EXTRA_ARGS:-}"
RELEASE_NAME="korenet"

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
  kubectl create namespace "korenet"
fi

echo "Using existing nginx ingress controller (webApplicationRouting addon not needed)"

if [ -n "$TLS_PFX_PASSWORD" ]; then
  echo "Creating TLS secrets from Azure Key Vault..."
  bash "$TLS_SCRIPT" "$VAULT_NAME" "$CLOUD_CERT_NAME" "$VIP_CERT_NAME" "$TLS_PFX_PASSWORD" "korenet" "korenetcloud" "korenetvip" || true
else
  if ! kubectl -n "korenet" get secret korenetcloud >/dev/null 2>&1; then
    echo "TLS_PFX_PASSWORD not provided and korenetcloud secret not found"
    echo "Warning: SSL certificates may need manual deployment"
  else
    echo "TLS_PFX_PASSWORD not provided but korenetcloud secret exists"
    echo "Using existing manual certificates for SSL functionality"
  fi
fi

pushd "$CHART_DIR/korenet-umbrella" >/dev/null
helm dependency update
popd >/dev/null

export CONTROLCENTER_ENABLED="${CONTROLCENTER_ENABLED:-true}"

if [ -n "$PROD_VALUES" ] && [ -f "$PROD_VALUES" ]; then
  helm upgrade --install "$RELEASE_NAME" "${CHART_DIR}/korenet-umbrella" \
    --namespace="${NAMESPACE}" \
    --values="$PROD_VALUES" \
    --post-renderer="${CHART_DIR}/fix-env-post-renderer.sh" \
    --timeout=7m \
    --wait \
    $HELM_EXTRA_ARGS
else
  bash "$DEPLOY_SCRIPT"
fi

kubectl get pods -n "$NAMESPACE"
kubectl get svc -n "$NAMESPACE"
kubectl get ingress -n "$NAMESPACE"
