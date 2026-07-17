#!/bin/bash
# deploy-prod.sh — deploy korenet-umbrella Helm chart to all 41 production AKS clusters
# Usage: bash scripts/deploy-prod.sh [--dry-run]
set -euo pipefail

RESOURCE_GROUP="korenetprod"
NAMESPACE="korenet"
CHART_PATH="charts/korenet-umbrella"
VALUES_HYDRATED="charts/korenet-umbrella/values.hydrated.yaml"
CLASS_FILE="deploy/korenet-prod/values/classes/m.yaml"
RELEASE_NAME="korenet-umbrella"

DRY_RUN=false
[[ "${1:-}" == "--dry-run" ]] && DRY_RUN=true

HELM_DRY_RUN_FLAG=""
$DRY_RUN && HELM_DRY_RUN_FLAG="--dry-run"

# ---------------------------------------------------------------------------
# Pre-flight
# ---------------------------------------------------------------------------
if [[ ! -f "$VALUES_HYDRATED" ]]; then
  echo "[ERROR] $VALUES_HYDRATED not found — run bob_the_builder_orchestrator.py first"
  exit 1
fi

if [[ ! -f "$CLASS_FILE" ]]; then
  echo "[ERROR] $CLASS_FILE not found"
  exit 1
fi

# ---------------------------------------------------------------------------
# All 41 production AKS clusters in korenetprod
# ---------------------------------------------------------------------------
CLUSTERS=(
  akskoreneet
  akskoreneet-eastus
  akskoreneet-eastus2
  akskoreneet-australiacentral
  akskoreneet-australiaeast
  akskoreneet-australiasoutheast
  akskoreneet-brazilsouth
  akskoreneet-canadacentral
  akskoreneet-canadaeast
  akskoreneet-centralindia
  akskoreneet-centralus
  akskoreneet-eastasia
  akskoreneet-francecentral
  akskoreneet-germanywestcentral
  akskoreneet-indonesiacentral
  akskoreneet-israelcentral
  akskoreneet-italynorth
  akskoreneet-japaneast
  akskoreneet-japanwest
  akskoreneet-koreacentral
  akskoreneet-malaysiawest
  akskoreneet-mexicocentral
  akskoreneet-newzealandnorth
  akskoreneet-northcentralus
  akskoreneet-northeurope
  akskoreneet-norwayeast
  akskoreneet-polandcentral
  akskorenet-sa
  akskoreneet-southcentralus
  akskoreneet-southindia
  akskoreneet-southeastasia
  akskoreneet-spaincentral
  akskoreneet-swedencentral
  akskoreneet-uaenorth
  akskoreneet-uksouth
  akskoreneet-ukwest
  akskoreneet-westcentralus
  akskoreneet-westeurope
  akskoreneet-westus
  akskoreneet-westus2
  akskoreneet-westus3
)

TOTAL=${#CLUSTERS[@]}
PASS=0
FAIL=0
FAILED_CLUSTERS=()

echo "============================================================"
echo " KoreNet Production Umbrella Deploy"
echo " Clusters: $TOTAL"
echo " Chart:    $CHART_PATH"
echo " Values:   $VALUES_HYDRATED + $CLASS_FILE"
echo " DryRun:   $DRY_RUN"
echo "============================================================"

for CLUSTER in "${CLUSTERS[@]}"; do
  echo ""
  echo "--- [$((PASS + FAIL + 1))/$TOTAL] $CLUSTER ---"

  # Fetch kubeconfig
  if ! az aks get-credentials \
      --resource-group "$RESOURCE_GROUP" \
      --name "$CLUSTER" \
      --overwrite-existing 2>&1; then
    echo "[WARN] Could not fetch credentials for $CLUSTER — skipping"
    FAIL=$((FAIL + 1))
    FAILED_CLUSTERS+=("$CLUSTER")
    continue
  fi

  # Create namespace if it doesn't exist (skip on dry-run)
  if ! $DRY_RUN; then
    kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - 2>/dev/null || true
  fi

  # Helm upgrade --install
  if helm upgrade --install "$RELEASE_NAME" "$CHART_PATH" \
      --namespace "$NAMESPACE" \
      --create-namespace \
      --values "$VALUES_HYDRATED" \
      --values "$CLASS_FILE" \
      --wait \
      --timeout 10m \
      --atomic \
      $HELM_DRY_RUN_FLAG; then
    echo "[OK] $CLUSTER"
    PASS=$((PASS + 1))
  else
    echo "[FAIL] $CLUSTER"
    FAIL=$((FAIL + 1))
    FAILED_CLUSTERS+=("$CLUSTER")
  fi
done

echo ""
echo "============================================================"
echo " Deploy complete"
echo " Passed:  $PASS / $TOTAL"
echo " Failed:  $FAIL / $TOTAL"
echo "============================================================"

if [[ $FAIL -gt 0 ]]; then
  echo "Failed clusters:"
  for c in "${FAILED_CLUSTERS[@]}"; do
    echo "  - $c"
  done
  exit 1
fi

exit 0
