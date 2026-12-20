#!/usr/bin/env bash
# Apply FastAPI manifests, roll out deployment, sync bridge, and apply ingress routes.
set -euo pipefail

IMAGE_REF="${1:?IMAGE_REF required}"
NAMESPACES="${2:-default,korenet}"
BRIDGE_TARGET="${3:-auto}"
CONTAINER_APP_NAME="${4:-korenet-infrastructure-fastapi}"
CONTAINER_APP_ENV="${5:-}"
RESOURCE_GROUP="${6:-korenetprod}"
REGISTRY="${7:-korenetsacr.azurecr.io}"
DEPLOYMENT_NAME="${8:-korenet-infrastructure-fastapi}"
CONTAINER_NAME="${9:-korenet-infrastructure-fastapi}"
DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="${10:-$(cd "${DEPLOY_DIR}/../.." && pwd)}"

cd "${REPO_ROOT}"

# Render the exact image into the manifests before applying them. This keeps
# image and configuration changes on one rollout boundary instead of briefly
# running the previous pinned image against the new pod template.
python3 - "${IMAGE_REF}" "${REGISTRY}/korenet/korenet-infrastructure-fastapi" <<'PY'
import re
import sys
from pathlib import Path

image_ref = sys.argv[1]
repo = re.escape(sys.argv[2])
pattern = re.compile(
    rf"(^\s*image:\s*){repo}(?:@sha256:[0-9a-f]{{64}}|:[^\s]+)\s*$",
    re.MULTILINE,
)
for manifest in (
    "Infrastructure/k8s/korenet-infrastructure-fastapi.yaml",
    "Infrastructure/k8s/korenet-infrastructure-fastapi-default.yaml",
):
    path = Path(manifest)
    text = path.read_text(encoding="utf-8")
    rendered, count = pattern.subn(lambda match: match.group(1) + image_ref, text)
    if count < 1:
        raise SystemExit(f"no FastAPI image reference rendered in {manifest}")
    path.write_text(rendered, encoding="utf-8")
    print(f"rendered {count} FastAPI image reference(s) in {manifest}: {image_ref}")
PY

kubectl apply -f Infrastructure/k8s/korenet-infrastructure-fastapi.yaml
kubectl apply -f Infrastructure/k8s/korenet-infrastructure-fastapi-default.yaml

ROLLED=0
IFS=',' read -ra NS_LIST <<< "${NAMESPACES}"
for NS in "${NS_LIST[@]}"; do
  NS="$(echo "${NS}" | xargs)"
  [ -n "${NS}" ] || continue
  if kubectl -n "${NS}" get deployment "${DEPLOYMENT_NAME}" >/dev/null 2>&1; then
    echo "Updating ${DEPLOYMENT_NAME} in namespace ${NS} -> ${IMAGE_REF}"
    kubectl -n "${NS}" set image "deployment/${DEPLOYMENT_NAME}" \
      "${CONTAINER_NAME}=${IMAGE_REF}"
    DESIRED="$(kubectl -n "${NS}" get deployment "${DEPLOYMENT_NAME}" -o jsonpath='{.spec.replicas}')"
    if [ "${DESIRED}" = "0" ]; then
      echo "Deployment ${DEPLOYMENT_NAME} in ${NS} is intentionally scaled to 0; image updated, skipping rollout wait"
      ROLLED=$((ROLLED + 1))
      continue
    fi
    kubectl -n "${NS}" rollout status "deployment/${DEPLOYMENT_NAME}" --timeout=600s
    ROLLED=$((ROLLED + 1))
  fi
done

if [ "${ROLLED}" -eq 0 ] && [ "${BRIDGE_TARGET}" != "containerapp" ]; then
  echo "No deployments updated."
  exit 1
fi

DOTNET_PRIMARY=0
if grep -Eq 'fastapi_upstream_enabled: false|fastApiUpstreamEnabled: false' config/api/unified-api-rollout.yaml; then
  DOTNET_PRIMARY=1
  echo "dotnet-primary mode (FastAPI upstream disabled)"
fi

if [ "${DOTNET_PRIMARY}" -eq 1 ]; then
  "${DEPLOY_DIR}/apply-gateway-ingress.sh"
  exit 0
fi

USE_CONTAINERAPP=0
if [ "${BRIDGE_TARGET}" = "containerapp" ]; then
  USE_CONTAINERAPP=1
elif [ "${BRIDGE_TARGET}" = "auto" ]; then
  RUNNING_AKS="$(kubectl get pods -A -l app=korenet-infrastructure-fastapi \
    --field-selector=status.phase=Running --no-headers 2>/dev/null | wc -l | tr -d ' ')"
  [ "${RUNNING_AKS}" = "0" ] && USE_CONTAINERAPP=1
fi

if [ "${USE_CONTAINERAPP}" -eq 1 ]; then
  chmod +x deploy/korenet-infrastructure-fastapi/containerapp-deploy.sh
  chmod +x Scripts/sync-fastapi-containerapp-bridge.sh
  FQDN="$(IMAGE_REF="${IMAGE_REF}" RESOURCE_GROUP="${RESOURCE_GROUP}" REGISTRY="${REGISTRY}" \
    CONTAINER_APP_NAME="${CONTAINER_APP_NAME}" CONTAINER_APP_ENV="${CONTAINER_APP_ENV}" \
    deploy/korenet-infrastructure-fastapi/containerapp-deploy.sh | tail -1)"
  Scripts/sync-fastapi-containerapp-bridge.sh "${FQDN}"
  "${DEPLOY_DIR}/apply-gateway-ingress.sh"
  exit 0
fi

SOURCE_NS=""
for NS in default korenet; do
  RUNNING="$(kubectl get pods -n "${NS}" -l app=korenet-infrastructure-fastapi \
    --field-selector=status.phase=Running --no-headers 2>/dev/null | wc -l | tr -d ' ')"
  [ "${RUNNING}" -gt 0 ] && SOURCE_NS="${NS}" && break
done

if [ -n "${SOURCE_NS}" ]; then
  if [ "${SOURCE_NS}" = "default" ]; then
    kubectl delete endpoints korenet-infrastructure-fastapi -n default --ignore-not-found
    kubectl apply -f Infrastructure/k8s/korenet-infrastructure-fastapi-default-service.yaml
  else
    kubectl apply -f Infrastructure/k8s/korenet-infrastructure-fastapi-default-bridge.yaml
    mapfile -t POD_IPS < <(kubectl get pods -n korenet -l app=korenet-infrastructure-fastapi \
      -o jsonpath='{range .items[?(@.status.phase=="Running")]}{.status.podIP}{"\n"}{end}' | sed '/^$/d')
    BRIDGE_FILE="$(mktemp)"
    {
      echo "apiVersion: v1"
      echo "kind: Endpoints"
      echo "metadata:"
      echo "  name: korenet-infrastructure-fastapi"
      echo "  namespace: default"
      echo "subsets:"
      echo "  - addresses:"
      for ip in "${POD_IPS[@]}"; do echo "      - ip: ${ip}"; done
      echo "    ports:"
      echo "      - name: http"
      echo "        port: 8000"
      echo "        protocol: TCP"
    } > "${BRIDGE_FILE}"
    kubectl apply -f "${BRIDGE_FILE}"
    rm -f "${BRIDGE_FILE}"
  fi
fi

"${DEPLOY_DIR}/apply-gateway-ingress.sh"
echo "FastAPI deploy complete"
