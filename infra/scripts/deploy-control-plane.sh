#!/usr/bin/env bash
# ============================================================
# KoreNet Control Plane — Production Deployment Pipeline
# Chains: Bicep MI deployment → Kustomize overlay patch → kubectl apply
# 
# PREREQUISITES:
#   - az login (OIDC/Workload Identity preferred in CI)
#   - kubectl configured for akskoreneet
#   - kustomize v5+ in PATH
#
# USAGE:
#   ./infra/scripts/deploy-control-plane.sh
# ============================================================
set -euo pipefail

RESOURCE_GROUP="korenetprod"
DEPLOYMENT_NAME="korenet-control-plane-identities"
BICEP_FILE="infra/bicep/control-plane-identities.bicep"
PARAMS_FILE="infra/bicep/control-plane-identities.parameters.json"
OVERLAY_DIR="manifests/control-plane/overlays/production"
OVERLAY_FILE="${OVERLAY_DIR}/kustomization.yaml"

echo "[korenet] === Control Plane Deployment Pipeline ==="
echo "[korenet] Resource group: ${RESOURCE_GROUP}"
echo "[korenet] Deployment name: ${DEPLOYMENT_NAME}"

# ── Step 1: Deploy managed identities ───────────────────────
echo ""
echo "[korenet] Step 1: Deploying managed identities via Bicep..."
az deployment group create \
  --resource-group "${RESOURCE_GROUP}" \
  --template-file "${BICEP_FILE}" \
  --parameters @"${PARAMS_FILE}" \
  --name "${DEPLOYMENT_NAME}" \
  --output json > /tmp/bicep-outputs.json

echo "[korenet] Bicep deployment complete."

# ── Step 2: Extract MI client IDs ────────────────────────────
echo ""
echo "[korenet] Step 2: Extracting managed identity client IDs..."
KORS_GOLIVE_CLIENT_ID=$(az deployment group show \
  -g "${RESOURCE_GROUP}" \
  -n "${DEPLOYMENT_NAME}" \
  --query "properties.outputs.korsGoLiveClientId.value" -o tsv)

SENTINEL_CLIENT_ID=$(az deployment group show \
  -g "${RESOURCE_GROUP}" \
  -n "${DEPLOYMENT_NAME}" \
  --query "properties.outputs.sentinelClientId.value" -o tsv)

ORCH_CLIENT_ID=$(az deployment group show \
  -g "${RESOURCE_GROUP}" \
  -n "${DEPLOYMENT_NAME}" \
  --query "properties.outputs.orchestratorClientId.value" -o tsv)

if [[ -z "${KORS_GOLIVE_CLIENT_ID}" || -z "${SENTINEL_CLIENT_ID}" || -z "${ORCH_CLIENT_ID}" ]]; then
  echo "[korenet] ERROR: One or more client IDs are empty. Bicep deployment may have failed." >&2
  exit 1
fi

echo "[korenet] kors-golive MI client ID:    ${KORS_GOLIVE_CLIENT_ID}"
echo "[korenet] sentinel MI client ID:       ${SENTINEL_CLIENT_ID}"
echo "[korenet] kore-orchestrator MI client ID: ${ORCH_CLIENT_ID}"

# ── Step 3: Patch Kustomize production overlay ───────────────
echo ""
echo "[korenet] Step 3: Patching Kustomize production overlay..."

# Work on a temp copy to avoid dirtying tracked placeholder file
cp "${OVERLAY_FILE}" "${OVERLAY_FILE}.bak"
sed -i \
  "s/PLACEHOLDER_KORS_GOLIVE_CLIENT_ID/${KORS_GOLIVE_CLIENT_ID}/g" \
  "${OVERLAY_FILE}"
sed -i \
  "s/PLACEHOLDER_SENTINEL_CLIENT_ID/${SENTINEL_CLIENT_ID}/g" \
  "${OVERLAY_FILE}"
sed -i \
  "s/PLACEHOLDER_ORCH_CLIENT_ID/${ORCH_CLIENT_ID}/g" \
  "${OVERLAY_FILE}"

echo "[korenet] Kustomize overlay patched."

# ── Step 4: Validate kustomize build (dry-run) ───────────────
echo ""
echo "[korenet] Step 4: Validating kustomize build..."
kustomize build "${OVERLAY_DIR}" > /tmp/korenet-control-plane-rendered.yaml
echo "[korenet] Rendered manifest: /tmp/korenet-control-plane-rendered.yaml"
echo "[korenet] Lines: $(wc -l < /tmp/korenet-control-plane-rendered.yaml)"

# ── Step 5: Apply to akskoreneet ────────────────────────────
echo ""
echo "[korenet] Step 5: Applying to cluster akskoreneet..."
az aks get-credentials --resource-group "${RESOURCE_GROUP}" --name akskoreneet --overwrite-existing

kubectl apply -k "${OVERLAY_DIR}"

echo ""
echo "[korenet] Step 6: Verifying control plane workloads..."
kubectl rollout status deployment/kors-golive -n korenet --timeout=120s
kubectl rollout status deployment/sentinel    -n korenet --timeout=120s
kubectl rollout status deployment/kore-orchestrator -n korenet --timeout=120s

echo ""
echo "[korenet] === Control Plane Deployment Complete ==="

# ── Cleanup: restore placeholder file ────────────────────────
mv "${OVERLAY_FILE}.bak" "${OVERLAY_FILE}"
echo "[korenet] Overlay file restored to placeholder state."
