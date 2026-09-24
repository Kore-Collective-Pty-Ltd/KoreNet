#!/usr/bin/env bash
# =============================================================================
# KoreNet Staging Environment — Cluster Creation + Production Replication
# Target: akskoreneetstage  (same tenant / subscription as prod)
# Source: akskoreneet  (korenetprod resource group, eastus)
#
# Usage:
#   export SUBSCRIPTION_ID=5ebb02ce-71f3-409b-91d3-e33bd7352b03
#   bash deploy/staging/create-staging-cluster.sh
# =============================================================================
set -euo pipefail

SUBSCRIPTION="${SUBSCRIPTION_ID:-5ebb02ce-71f3-409b-91d3-e33bd7352b03}"
STAGING_RG="korenet-staging"
STAGING_CLUSTER="akskoreneetstage"
PROD_RG="korenetprod"
PROD_CLUSTER="akskoreneet"
ACR_NAME="korenetsacr"
LOCATION="eastus"
K8S_VERSION="1.34"   # GA non-LTS (1.32/1.31 require LTS premium tier)
NODE_VM="Standard_D2_v3"
NODE_COUNT=3   # staging: 3 nodes (prod has 5)

# ── 1. Resource Group ─────────────────────────────────────────────────────────
echo "=== [1/8] Resource Group: ${STAGING_RG} ==="
az group create \
  --name "${STAGING_RG}" \
  --location "${LOCATION}" \
  --subscription "${SUBSCRIPTION}" \
  --tags environment=staging cluster="${STAGING_CLUSTER}" owner=korenet \
  --output table

# ── 2. AKS Cluster ────────────────────────────────────────────────────────────
echo "=== [2/8] AKS Cluster: ${STAGING_CLUSTER} ==="
az aks create \
  --resource-group "${STAGING_RG}" \
  --name "${STAGING_CLUSTER}" \
  --subscription "${SUBSCRIPTION}" \
  --kubernetes-version "${K8S_VERSION}" \
  --node-count "${NODE_COUNT}" \
  --node-vm-size "${NODE_VM}" \
  --enable-managed-identity \
  --enable-oidc-issuer \
  --enable-workload-identity \
  --network-plugin azure \
  --load-balancer-sku standard \
  --enable-cluster-autoscaler \
  --min-count 2 \
  --max-count 6 \
  --generate-ssh-keys \
  --tags environment=staging cluster="${STAGING_CLUSTER}" \
  --output table

# ── 3. Attach ACR ─────────────────────────────────────────────────────────────
echo "=== [3/8] Attach ACR: ${ACR_NAME} → ${STAGING_CLUSTER} ==="
az aks update \
  --resource-group "${STAGING_RG}" \
  --name "${STAGING_CLUSTER}" \
  --attach-acr "${ACR_NAME}"

# ── 4. Get Credentials ────────────────────────────────────────────────────────
echo "=== [4/8] Get Credentials ==="
az aks get-credentials \
  --resource-group "${STAGING_RG}" \
  --name "${STAGING_CLUSTER}" \
  --context "akskoreneetstage" \
  --overwrite-existing

# ── 5. Namespaces ─────────────────────────────────────────────────────────────
echo "=== [5/8] Create Namespaces ==="
for ns in default korenet korenet-copilot korenet-umbrella lick sentinel \
          korenation korenet-bridges korenet-portal korenet-database \
          universal-core koreconfigsa korenet-entereprise; do
  kubectl create namespace "${ns}" --dry-run=client -o yaml \
    | kubectl --context akskoreneetstage apply -f -
done

# ── 6. ACR Pull Secret ────────────────────────────────────────────────────────
echo "=== [6/8] ACR Pull Secret ==="
ACR_SERVER="korenetsacr.azurecr.io"
ACR_TOKEN=$(az acr token create \
  --name "staging-pull-token" \
  --registry "${ACR_NAME}" \
  --scope-map _repositories_pull \
  --query "credentials.passwords[0].value" \
  --output tsv 2>/dev/null || \
  az acr credential show --name "${ACR_NAME}" --query "passwords[0].value" -o tsv)

for ns in default korenet korenet-copilot korenet-umbrella korenet-portal; do
  kubectl --context akskoreneetstage create secret docker-registry acr-pull-secret \
    --docker-server="${ACR_SERVER}" \
    --docker-username="${ACR_NAME}" \
    --docker-password="${ACR_TOKEN}" \
    --namespace="${ns}" \
    --dry-run=client -o yaml \
    | kubectl --context akskoreneetstage apply -f -
done

# ── 7. Apply Staging Manifests (kustomized) ───────────────────────────────────
echo "=== [7/8] Apply Staging Kustomize Overlay ==="
kubectl --context akskoreneetstage apply -k deploy/staging/overlays/ \
  --server-side \
  --force-conflicts \
  --timeout=10m

# ── 8. Install NGINX Ingress ──────────────────────────────────────────────────
echo "=== [8/8] NGINX Ingress Controller ==="
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx 2>/dev/null || true
helm repo update
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
  --kube-context akskoreneetstage \
  --namespace ingress-nginx \
  --create-namespace \
  --set controller.replicaCount=2 \
  --set controller.service.annotations."service\.beta\.kubernetes\.io/azure-load-balancer-health-probe-request-path"=/healthz \
  --wait --timeout=5m

echo ""
echo "=== STAGING CLUSTER READY ==="
kubectl --context akskoreneetstage get nodes
kubectl --context akskoreneetstage get pods -n default | head -20
