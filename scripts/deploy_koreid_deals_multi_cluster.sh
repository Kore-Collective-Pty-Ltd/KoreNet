#!/usr/bin/env bash
# Deploy KoreID Transaction Portal (koreid-deals) to multiple AKS clusters.
# Usage: ./scripts/deploy_koreid_deals_multi_cluster.sh [SUPERADMIN_TOKEN]
#
# Clusters:
#   1. akskoreneet          (australiaeast)  — deals.korenet.cloud       [primary]
#   2. akskoreneet-westeurope (westeurope)   — deals-eu.korenet.cloud
#   3. akskoreneet-southafricanorth (southafricanorth) — deals-af.korenet.cloud
#   4. akskorenetasia       (southeastasia)  — deals-asia.korenet.cloud

set -euo pipefail

SUPERADMIN_TOKEN="${1:-${KOREID_SUPERADMIN_TOKEN:-}}"
IMAGE="korenetsacr.azurecr.io/korenet/koreid-deals:latest"
NAMESPACE="koreid-deals"
RESOURCE_GROUP="korenetprod"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFESTS_DIR="${SCRIPT_DIR}/../k8s/manifests/koreid-deals"

declare -A CLUSTERS=(
  [westeurope]="akskoreneet-westeurope"
  [southafricanorth]="akskoreneet-southafricanorth"
  [southeastasia]="akskorenetasia"
)

declare -A HOSTNAMES=(
  [westeurope]="deals-eu.korenet.cloud"
  [southafricanorth]="deals-af.korenet.cloud"
  [southeastasia]="deals-asia.korenet.cloud"
)

echo "=== KoreID Deals Multi-Cluster Deployment ==="
echo "Image: ${IMAGE}"
echo "Namespace: ${NAMESPACE}"
echo ""

for region in westeurope southafricanorth southeastasia; do
  cluster="${CLUSTERS[$region]}"
  hostname="${HOSTNAMES[$region]}"
  echo "--- Deploying to ${cluster} (${region}) → ${hostname} ---"

  # Get credentials
  echo "  [1/7] Getting AKS credentials for ${cluster}..."
  az aks get-credentials \
    --resource-group "${RESOURCE_GROUP}" \
    --name "${cluster}" \
    --overwrite-existing \
    --admin || {
    echo "  WARNING: Could not get credentials for ${cluster}, skipping."
    continue
  }

  # Create namespace
  echo "  [2/7] Creating namespace..."
  kubectl apply -f "${MANIFESTS_DIR}/clusters/${region}/namespace.yaml"

  # Create/update secret
  echo "  [3/7] Configuring secrets..."
  if [ -n "${SUPERADMIN_TOKEN}" ]; then
    kubectl create secret generic koreid-deals-secrets \
      --from-literal=superadmin-token="${SUPERADMIN_TOKEN}" \
      -n "${NAMESPACE}" \
      --dry-run=client -o yaml | kubectl apply -f -
  else
    echo "  WARNING: No SUPERADMIN_TOKEN provided. Applying placeholder secret — the app will NOT work correctly."
    kubectl apply -f "${MANIFESTS_DIR}/clusters/${region}/secret.yaml"
  fi

  # Sync wildcard TLS cert into koreid-deals namespace
  echo "  [4/7] Syncing wildcard TLS cert..."
  if kubectl get secret wildcardcloudcert -n korenet >/dev/null 2>&1; then
    kubectl get secret wildcardcloudcert -n korenet -o json | \
      jq --arg ns "${NAMESPACE}" \
        '.metadata.namespace = $ns | .metadata.name = "koreid-deals-tls" | del(.metadata.resourceVersion, .metadata.uid, .metadata.selfLink, .metadata.creationTimestamp, .metadata.managedFields, .metadata.annotations["kubectl.kubernetes.io/last-applied-configuration"])' | \
      kubectl apply -f -
    echo "  ✓ koreid-deals-tls secret synced from wildcardcloudcert"
  else
    echo "  WARNING: wildcardcloudcert secret not found in korenet namespace. TLS will not work for ${hostname}."
  fi

  # Create ACR pull secret if not exists
  echo "  [5/7] Ensuring ACR pull secret..."
  kubectl get secret korenetsacr -n "${NAMESPACE}" >/dev/null 2>&1 || \
    echo "  NOTE: ACR pull secret 'korenetsacr' not found. Create it manually or attach ACR to AKS."

  # Apply deployment, service, ingress, HPA
  echo "  [6/7] Applying deployment manifests..."
  kubectl apply -f "${MANIFESTS_DIR}/clusters/${region}/deployment.yaml"

  # Wait for rollout
  echo "  [7/7] Waiting for rollout..."
  kubectl rollout status deployment/koreid-deals -n "${NAMESPACE}" --timeout=120s || \
    echo "  WARNING: Rollout not complete within timeout. Check pod status manually."

  echo "  ✓ ${cluster} (${region}) deployed → https://${hostname}"
  echo ""
done

echo "=== Deployment complete ==="
echo ""
echo "Cluster topology:"
echo "  1. akskoreneet          (australiaeast)    → https://deals.korenet.cloud"
echo "  2. akskoreneet-westeurope (westeurope)     → https://deals-eu.korenet.cloud"
echo "  3. akskoreneet-southafricanorth (southafricanorth) → https://deals-af.korenet.cloud"
echo "  4. akskorenetasia       (southeastasia)    → https://deals-asia.korenet.cloud"
