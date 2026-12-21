#!/usr/bin/env bash
set -euo pipefail

echo "=== KoreNet Launcher ==="

# --- Config (override via env) ---
ACR_NAME="${ACR_NAME:-korenetsacr}"
IMAGE_NAME="${IMAGE_NAME:-korenet-ops}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
NAMESPACE="${NAMESPACE:-default}"

# Ensure env
cp korenet/secrets/.env.template .env

# Detect cluster context: local single-node clusters can use a locally-built
# image; remote clusters (AKS) must pull from a registry (ACR).
CTX="$(kubectl config current-context 2>/dev/null || echo unknown)"
echo "kube-context: ${CTX}"

case "${CTX}" in
  docker-desktop|kind-*|minikube|k3d-*)
    LOCAL_CLUSTER=1 ;;
  *)
    LOCAL_CLUSTER=0 ;;
esac

if [ "${LOCAL_CLUSTER}" -eq 1 ]; then
  IMAGE="${IMAGE_NAME}:${IMAGE_TAG}"
  echo "Local cluster detected -> building image locally: ${IMAGE}"
  docker build -t "${IMAGE}" -f korenet/docker/Dockerfile korenet/
else
  IMAGE="${ACR_NAME}.azurecr.io/${IMAGE_NAME}:${IMAGE_TAG}"
  echo "Remote cluster detected -> building + pushing to ACR: ${IMAGE}"
  # Pipe through `cat` so az's log stream writes to a plain pipe rather than a
  # (pseudo-)tty. On Windows/Git-Bash this avoids colorama's Win32 console
  # conversion crashing on non-cp1252 build-log characters (UnicodeEncodeError).
  az acr build -r "${ACR_NAME}" -t "${IMAGE_NAME}:${IMAGE_TAG}" \
    -f korenet/docker/Dockerfile korenet/ 2>&1 | cat
fi

# Deploy, then pin the resolved image so AKS pulls from ACR (and local pulls
# the local build).
kubectl apply -n "${NAMESPACE}" -f korenet/k8s/
kubectl set image -n "${NAMESPACE}" deployment/korenet-ops "korenet-ops=${IMAGE}"
kubectl rollout status -n "${NAMESPACE}" deployment/korenet-ops --timeout=120s

# The autonomous controller now runs in-cluster as the korenet-ops Deployment
# (started above). Do NOT also run it locally — that would point a laptop at
# the cluster and self-heal production from outside.

# Run tests
python korenet/tests/test_all.py

echo "SYSTEM FULLY LIVE"
