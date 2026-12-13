#!/usr/bin/env bash
# deploy-mcp-fleet.sh - Deploy the MCP server fleet (core + Sovereign
# Intelligence Brain Layer) to production AKS.
#
# Usage:
#   az login
#   ./Scripts/deploy/deploy-mcp-fleet.sh [--cluster akskoreneet] [--tag <imageTag>] [--servers all|korenet,graph,...]
#
# Requires: az cli, kubectl, kubelogin
set -euo pipefail

CLUSTER="akskoreneet"
RESOURCE_GROUP="korenetprod"
REGISTRY="korenetsacr.azurecr.io"
NAMESPACE="korenet-copilot"
TAG=""
SERVERS_PARAM="all"

while [[ $# -gt 0 ]]; do
  case $1 in
    --cluster) CLUSTER="$2"; shift 2 ;;
    --tag) TAG="$2"; shift 2 ;;
    --servers) SERVERS_PARAM="$2"; shift 2 ;;
    --namespace) NAMESPACE="$2"; shift 2 ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

if [ -z "${TAG}" ]; then
  TAG="$(git rev-parse HEAD | cut -c1-12)"
  echo "Using tag from HEAD: ${TAG}"
fi

ALL_SERVERS=(
  korenet graph eventbus runbook-executor
  atomic-settlement control-plane payments settlement
  ull koreoracle postgres redis fabric-proxy
  github devin escrow-smart-contracts foundry-toolkit
  memory genesis economic-brain dream coordinator
  knowledge-graph presence intent sovereign-signing simulation
)

if [ "${SERVERS_PARAM}" = "all" ]; then
  SERVERS=("${ALL_SERVERS[@]}")
else
  IFS=',' read -ra SERVERS <<< "${SERVERS_PARAM}"
fi

# mcp-postgres is retired (epic #7978): Deployment/Service mcp-sql in
# korenet-copilot replaces it (manifests: deploy/k8s/mcp-sql/). Refuse the
# legacy name up front, before touching the cluster, instead of silently
# skipping a Deployment that no longer exists.
for SERVER in "${SERVERS[@]}"; do
  if [ "$(echo "${SERVER}" | xargs)" = "postgres" ]; then
    echo "ERROR: 'postgres' (mcp-postgres) is retired; use '--servers sql' (mcp-sql)" >&2
    exit 1
  fi
done

echo "========================================"
echo "MCP Fleet Deploy"
echo "  Cluster:   ${CLUSTER}"
echo "  Namespace: ${NAMESPACE}"
echo "  Tag:       ${TAG}"
echo "  Servers:   ${SERVERS[*]}"
echo "========================================"

# Get AKS credentials
az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing
if command -v kubelogin >/dev/null 2>&1; then
  kubelogin convert-kubeconfig -l azurecli
fi

ROLLED=0
FAILED=0
SKIPPED=0

for SERVER in "${SERVERS[@]}"; do
  SERVER="$(echo "${SERVER}" | xargs)"
  DEP="mcp-${SERVER}"
  IMAGE="${REGISTRY}/mcp/${SERVER}:${TAG}"

  if kubectl get deployment "${DEP}" -n "${NAMESPACE}" >/dev/null 2>&1; then
    CONTAINER="$(kubectl get deployment "${DEP}" -n "${NAMESPACE}" -o jsonpath='{.spec.template.spec.containers[0].name}')"
    echo ""
    echo ">> Rolling out ${DEP} -> ${IMAGE}"
    kubectl set image "deployment/${DEP}" "${CONTAINER}=${IMAGE}" -n "${NAMESPACE}"
    if kubectl rollout status "deployment/${DEP}" -n "${NAMESPACE}" --timeout=300s; then
      echo "OK: ${DEP} rolled out"
      ROLLED=$((ROLLED + 1))
    else
      echo "WARN: ${DEP} rollout did not complete within 300s"
      FAILED=$((FAILED + 1))
    fi
  else
    echo "SKIP: Deployment ${DEP} not found in ${NAMESPACE}"
    SKIPPED=$((SKIPPED + 1))
  fi
done

# Apply ingresses
echo ""
echo ">> Applying MCP ingresses..."
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
kubectl apply -f "${REPO_ROOT}/deploy/k8s/mcp-ingresses.yaml"

echo ""
echo "========================================"
echo "MCP Fleet Deploy Summary"
echo "  Rolled:  ${ROLLED}"
echo "  Failed:  ${FAILED}"
echo "  Skipped: ${SKIPPED}"
echo "========================================"

# Health check
echo ""
echo ">> Running health probes..."
MCP_HOSTS=(
  mcp-eventbus.korenet.cloud
  mcp-graph.korenet.cloud
  mcp-korenet.korenet.cloud
  mcp-runbook-executor.korenet.cloud
  mcp-atomic-settlement.korenet.cloud
  mcp-control-plane.korenet.cloud
  mcp-payments.korenet.cloud
  mcp-settlement.korenet.cloud
  mcp-ull.korenet.cloud
  mcp-koreoracle.korenet.cloud
  mcp-postgres.korenet.cloud
  mcp-redis.korenet.cloud
  mcp-fabric-proxy.korenet.cloud
  mcp-github.korenet.cloud
  mcp-devin.korenet.cloud
  mcp-escrow-smart-contracts.korenet.cloud
  mcp-foundry-toolkit.korenet.cloud
  mcp-memory.korenet.cloud
  mcp-genesis.korenet.cloud
  mcp-economic-brain.korenet.cloud
  mcp-dream.korenet.cloud
  mcp-coordinator.korenet.cloud
  mcp-knowledge-graph.korenet.cloud
  mcp-presence.korenet.cloud
  mcp-intent.korenet.cloud
  mcp-sovereign-signing.korenet.cloud
  mcp-simulation.korenet.cloud
)

HEALTH_OK=0
HEALTH_FAIL=0
for HOST in "${MCP_HOSTS[@]}"; do
  CODE="$(curl -s -o /dev/null -w '%{http_code}' --connect-timeout 10 --max-time 30 "https://${HOST}/healthz" || echo "000")"
  if [ "${CODE}" = "200" ]; then
    echo "  OK  ${HOST} -> ${CODE}"
    HEALTH_OK=$((HEALTH_OK + 1))
  else
    echo "  FAIL ${HOST} -> ${CODE}"
    HEALTH_FAIL=$((HEALTH_FAIL + 1))
  fi
done

echo ""
echo "Health: ${HEALTH_OK} OK, ${HEALTH_FAIL} failed"

if [ "${FAILED}" -gt 0 ] || [ "${HEALTH_FAIL}" -gt 0 ]; then
  echo "WARNING: Some deployments or health checks failed"
  exit 1
fi

echo "MCP fleet deploy complete"
