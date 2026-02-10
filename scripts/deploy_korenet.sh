#!/usr/bin/env bash
set -euo pipefail

LOG_DIR="${LOG_DIR:-/tmp/korenet-deploy-logs}"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/deploy_$(date +%Y%m%d_%H%M%S).log"

exec > >(tee -a "$LOG_FILE") 2>&1

ROLLBACK_STACK=()

push_rollback() {
  ROLLBACK_STACK+=("$1")
}

run_rollbacks() {
  set +e
  echo "[rollback] starting rollback with ${#ROLLBACK_STACK[@]} steps"
  for (( idx=${#ROLLBACK_STACK[@]}-1 ; idx>=0 ; idx-- )); do
    echo "[rollback] step: ${ROLLBACK_STACK[$idx]}"
    bash -c "${ROLLBACK_STACK[$idx]}" || echo "[rollback] step failed (continuing)"
  done
  echo "[rollback] completed"
}

trap 'code=$?; if [ $code -ne 0 ]; then echo "[error] deployment failed with code $code"; run_rollbacks; fi; exit $code' EXIT

AZ_SUBSCRIPTION_ID="${AZ_SUBSCRIPTION_ID:-}"
AZ_TENANT_ID="${AZ_TENANT_ID:-}"
AZ_CLIENT_ID="${AZ_CLIENT_ID:-}"
AZ_CLIENT_SECRET="${AZ_CLIENT_SECRET:-}"
AZ_SP_JSON="${Azure_Service_Principal:-}"

AKS_RG="${AKS_RG:-korenetprod}"
AKS_CLUSTER="${AKS_CLUSTER:-akskoreneet}"
KUBE_CONTEXT="${KUBE_CONTEXT:-akskoreneet}"
NAMESPACE="${NAMESPACE:-default}"
HELM_RELEASE="${HELM_RELEASE:-korenet}"
HELM_CHART_PATH="${HELM_CHART_PATH:-Infrastructure/helm/korenet-umbrella}"
HELM_VALUES="${HELM_VALUES:-config/values.production.yaml}"
IMAGE_TAG="${IMAGE_TAG:-7.7.7}"

TLS_SECRET_CLOUD="${TLS_SECRET_CLOUD:-wildcardcloudcert}"
TLS_SECRET_VIP="${TLS_SECRET_VIP:-korenetvip}"

cd "$(dirname "$0")/.."

echo "[info] starting KoreNet deploy: release=$HELM_RELEASE ns=$NAMESPACE chart=$HELM_CHART_PATH imageTag=$IMAGE_TAG"

if [ -n "$AZ_SP_JSON" ] && { [ -z "$AZ_CLIENT_ID" ] || [ -z "$AZ_CLIENT_SECRET" ] || [ -z "$AZ_TENANT_ID" ]; }; then
  echo "[info] extracting Azure SP from env"
  CLIENT_ID=$(python3 - <<'PY'
import os, json
sp = os.environ.get('Azure_Service_Principal') or '{}'
j = json.loads(sp)
print(j.get('clientId','') + '|' + j.get('clientSecret','') + '|' + j.get('tenantId','') + '|' + j.get('subscriptionId',''))
PY
)
  AZ_CLIENT_ID="${AZ_CLIENT_ID:-$(echo "$CLIENT_ID" | cut -d'|' -f1)}"
  AZ_CLIENT_SECRET="${AZ_CLIENT_SECRET:-$(echo "$CLIENT_ID" | cut -d'|' -f2)}"
  AZ_TENANT_ID="${AZ_TENANT_ID:-$(echo "$CLIENT_ID" | cut -d'|' -f3)}"
  AZ_SUBSCRIPTION_ID="${AZ_SUBSCRIPTION_ID:-$(echo "$CLIENT_ID" | cut -d'|' -f4)}"
fi

command -v az >/dev/null 2>&1 || { echo "[install] Azure CLI"; sudo apt-get update -y && curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash; }
command -v kubectl >/dev/null 2>&1 || { echo "[install] kubectl"; curl -sSL -o kubectl "https://storage.googleapis.com/kubernetes-release/release/$(curl -s https://storage.googleapis.com/kubernetes-release/release/stable.txt)/bin/linux/amd64/kubectl" && chmod +x kubectl && sudo mv kubectl /usr/local/bin/kubectl; }
command -v helm >/dev/null 2>&1 || { echo "[install] helm"; curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash; }

echo "[auth] az login with service principal"
az logout >/dev/null 2>&1 || true
az login --service-principal -u "$AZ_CLIENT_ID" -p "$AZ_CLIENT_SECRET" --tenant "$AZ_TENANT_ID" >/dev/null
az account set --subscription "$AZ_SUBSCRIPTION_ID"

echo "[aks] fetching kube credentials for $AKS_RG/$AKS_CLUSTER"
az aks get-credentials -g "$AKS_RG" -n "$AKS_CLUSTER" --overwrite-existing
kubectl config use-context "$KUBE_CONTEXT"

echo "[k8s] ensuring namespace $NAMESPACE exists"
kubectl get ns "$NAMESPACE" >/dev/null 2>&1 || kubectl create ns "$NAMESPACE"

echo "[acr] validating images exist at tag $IMAGE_TAG"
az acr login --name korenetsacr >/dev/null
docker pull "korenetsacr.azurecr.io/korenet/korenet-api:7.7.7:${IMAGE_TAG}" >/dev/null || {
  echo "[warn] korenet-api:${IMAGE_TAG} not found or pull failed; proceeding but deployment may ImagePullBackOff"
}

echo "[helm] checking for existing release state"
if helm status "$HELM_RELEASE" -n "$NAMESPACE" >/dev/null 2>&1; then
  echo "[helm] existing release found: $HELM_RELEASE in $NAMESPACE"
fi

rollback_uninstall="helm uninstall ${HELM_RELEASE} -n ${NAMESPACE}"
push_rollback "$rollback_uninstall"

echo "[helm] upgrade --install $HELM_RELEASE with values $HELM_VALUES"
helm upgrade --install "$HELM_RELEASE" "$HELM_CHART_PATH" \
  -n "$NAMESPACE" \
  -f "$HELM_VALUES" \
  --set global.imageTag="$IMAGE_TAG" \
  --set korenet-api.image.tag="$IMAGE_TAG" \
  --atomic --timeout 10m

echo "[verify] pods in $NAMESPACE"
kubectl get pods -n "$NAMESPACE" -o wide

echo "[verify] ingresses and TLS"
kubectl get ing -n "$NAMESPACE" || true
kubectl describe ing -n "$NAMESPACE" | grep -E "TLS|${TLS_SECRET_CLOUD}|${TLS_SECRET_VIP}" || true

echo "[verify] deployments across all namespaces"
kubectl get deployments --all-namespaces

echo "[success] deployment completed. Logs at $LOG_FILE"
