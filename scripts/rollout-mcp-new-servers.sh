#!/usr/bin/env bash
# Build + roll out the 5 MCP fleet servers added in PR #5149:
#   postgres, redis, fabric-proxy, devin, foundry-toolkit
#
# Per AGENTS.md, production rollout is operator-driven (NOT a GitHub Actions
# deploy). Run this from an authenticated shell (`az login` + `az acr login`
# + kubectl context pointed at the AKS cluster).
#
# Full build + apply (tag defaults to "1.0.0"):
#   ./Scripts/rollout-mcp-new-servers.sh
#
# Apply manifests only (images already in ACR):
#   SKIP_BUILD=true ./Scripts/rollout-mcp-new-servers.sh
#
# Build images only (no cluster changes):
#   SKIP_APPLY=true ./Scripts/rollout-mcp-new-servers.sh
#
# Overridable env:
#   REGISTRY   ACR name           (default: korenetsacr)
#   TAG        image tag          (default: 1.0.0)
#   NAMESPACE  k8s namespace      (default: korenet-copilot)
#   SERVERS    space-separated    (default: postgres redis fabric-proxy devin foundry-toolkit)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REGISTRY="${REGISTRY:-korenetsacr}"
TAG="${TAG:-1.0.0}"
NAMESPACE="${NAMESPACE:-korenet-copilot}"
SERVERS="${SERVERS:-postgres redis fabric-proxy devin foundry-toolkit}"
SKIP_BUILD="${SKIP_BUILD:-false}"
SKIP_APPLY="${SKIP_APPLY:-false}"

log() { printf '[rollout-mcp] %s\n' "$*"; }
is_true() { [ "$1" = "true" ] || [ "$1" = "1" ]; }

require() {
  command -v "$1" >/dev/null 2>&1 || { echo "Missing required tool: $1" >&2; exit 1; }
}

# Validate that every server we are asked to roll out actually exists in-repo
# (source dir + Dockerfile + k8s manifest dir) before touching the registry or
# the cluster. Fail-closed: a typo in SERVERS must not silently skip a server.
for s in ${SERVERS}; do
  src="${REPO_ROOT}/Tools/mcp-${s}-server"
  k8s="${REPO_ROOT}/deploy/k8s/mcp-${s}"
  [ -f "${src}/Dockerfile" ] || { echo "Missing ${src}/Dockerfile" >&2; exit 1; }
  [ -d "${k8s}" ] || { echo "Missing ${k8s}/ manifests" >&2; exit 1; }
done

if ! is_true "${SKIP_BUILD}"; then
  require az
  log "Building ${SERVERS} -> ${REGISTRY}.azurecr.io/mcp/<name>:${TAG}"
  for s in ${SERVERS}; do
    src="${REPO_ROOT}/Tools/mcp-${s}-server"
    log "az acr build mcp/${s}:${TAG}"
    az acr build \
      --registry "${REGISTRY}" \
      --image "mcp/${s}:${TAG}" \
      --file "${src}/Dockerfile" \
      "${src}"
  done
else
  log "SKIP_BUILD set — using existing mcp/<name>:${TAG} images in ${REGISTRY}"
fi

if ! is_true "${SKIP_APPLY}"; then
  require kubectl
  # mcp-common-config carries PNR_PREFLIGHT_URL; fabric-proxy + redis fail
  # closed (crashloop) without it, so apply config before the deployments.
  log "Applying shared config + ingress"
  kubectl apply -f "${REPO_ROOT}/deploy/k8s/configmaps/mcp-config.yaml"
  kubectl apply -f "${REPO_ROOT}/deploy/k8s/mcp-ingresses.yaml"

  for s in ${SERVERS}; do
    log "kubectl apply deploy/k8s/mcp-${s}/"
    kubectl apply -f "${REPO_ROOT}/deploy/k8s/mcp-${s}/"
  done

  log "Waiting for rollouts in namespace ${NAMESPACE}"
  for s in ${SERVERS}; do
    kubectl rollout status "deploy/mcp-${s}" -n "${NAMESPACE}" --timeout=180s
  done
  log "All ${SERVERS} rolled out."
else
  log "SKIP_APPLY set — images built, no cluster changes made."
fi
