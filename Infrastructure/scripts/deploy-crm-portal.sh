#!/usr/bin/env bash
# Build, push, and deploy CRM Portal to AKS (manual operator path).
#
# Prerequisites:
#   az login   (or export Azure_Service_Principal / AZURE_CLIENT_ID+SECRET+TENANT)
#   kubectl    (installed automatically if missing)
#
# Usage:
#   bash Infrastructure/scripts/deploy-crm-portal.sh
#   TAG=my-tag bash Infrastructure/scripts/deploy-crm-portal.sh
#
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

RG="${AKS_RESOURCE_GROUP:-korenetprod}"
CLUSTER="${AKS_CLUSTER_NAME:-akskoreneet}"
ACR_NAME="${ACR_NAME:-korenetsacr}"
ACR_FQDN="${ACR_FQDN:-${ACR_NAME}.azurecr.io}"
IMAGE="${CRM_IMAGE:-crm-portal}"
NAMESPACE="${CRM_NAMESPACE:-default}"
DEPLOYMENT="${CRM_DEPLOYMENT:-crm-portal}"
CONTAINER="${CRM_CONTAINER:-crm-portal}"
TAG="${TAG:-$(git rev-parse HEAD)}"

for cmd in az git; do
  command -v "$cmd" >/dev/null || { echo "Missing required command: $cmd" >&2; exit 1; }
done

if ! command -v kubectl >/dev/null; then
  echo "Installing kubectl..."
  curl -fsSL "https://dl.k8s.io/release/$(curl -fsSL https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" \
    | sudo install -o root -g root -m 0755 /dev/stdin /usr/local/bin/kubectl
fi

login_azure() {
  if az account show >/dev/null 2>&1; then
    return 0
  fi
  if [[ -n "${Azure_Service_Principal:-}" ]]; then
    eval "$(python3 Infrastructure/parse_azure_credentials.py | sed \
      's/export CLIENT_ID=/export AZURE_CLIENT_ID=/; s/export CLIENT_SECRET=/export AZURE_CLIENT_SECRET=/; s/export TENANT_ID=/export AZURE_TENANT_ID=/; s/export SUBSCRIPTION_ID=/export AZURE_SUBSCRIPTION_ID=/')"
    az login --service-principal \
      -u "$AZURE_CLIENT_ID" \
      -p "$AZURE_CLIENT_SECRET" \
      --tenant "$AZURE_TENANT_ID" >/dev/null
  elif [[ -n "${AZURE_CLIENT_ID:-}" && -n "${AZURE_CLIENT_SECRET:-}" && -n "${AZURE_TENANT_ID:-}" ]]; then
    az login --service-principal \
      -u "$AZURE_CLIENT_ID" \
      -p "$AZURE_CLIENT_SECRET" \
      --tenant "$AZURE_TENANT_ID" >/dev/null
  else
    echo "Azure CLI not logged in. Run: az login" >&2
    exit 1
  fi
  if [[ -n "${AZURE_SUBSCRIPTION_ID:-}" ]]; then
    az account set --subscription "$AZURE_SUBSCRIPTION_ID"
  fi
}

echo "== Azure login =="
login_azure
az account show --query "{subscription:name, id:id, user:user.name}" -o table

echo "== Build and push ${ACR_FQDN}/${IMAGE}:${TAG} =="
az acr build \
  --registry "$ACR_NAME" \
  --image "${IMAGE}:${TAG}" \
  --image "${IMAGE}:latest" \
  --file services/crm-portal/Dockerfile \
  .

echo "== AKS credentials (${RG}/${CLUSTER}) =="
az aks get-credentials --resource-group "$RG" --name "$CLUSTER" --overwrite-existing

echo "== Rollout CRM Portal =="
kubectl -n "$NAMESPACE" set image "deployment/${DEPLOYMENT}" \
  "${CONTAINER}=${ACR_FQDN}/${IMAGE}:${TAG}"
kubectl -n "$NAMESPACE" rollout status "deployment/${DEPLOYMENT}" --timeout=180s

echo "== Verify M365 login endpoint =="
code="$(curl -sS -o /tmp/crm-m365-login.json -w "%{http_code}" \
  "https://crm.korenet.cloud/auth/login/m365" || true)"
echo "HTTP ${code}"
head -c 300 /tmp/crm-m365-login.json || true
echo
if [[ "$code" == "500" ]]; then
  echo "WARNING: /auth/login/m365 still returns 500 [byte 0x97] check pod logs:" >&2
  echo "  kubectl -n ${NAMESPACE} logs deployment/${DEPLOYMENT} --tail=80" >&2
  exit 1
fi

echo "Done. Deployed ${ACR_FQDN}/${IMAGE}:${TAG}"
