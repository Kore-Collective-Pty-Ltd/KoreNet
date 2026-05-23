#!/usr/bin/env bash
# Deploy KoreNet Edge Nodes to all South African banks
# Usage: ./deploy-all-banks.sh [environment] [bank]
#   environment: production (default), staging
#   bank: all (default), absa, fnb, nedbank, capitec, standard_bank, investec

set -euo pipefail

ENVIRONMENT="${1:-production}"
TARGET_BANK="${2:-all}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HELM_CHART="${SCRIPT_DIR}/helm/korenet-edge"
CONFIGS_DIR="${SCRIPT_DIR}/configs"

BANKS=("absa" "fnb" "nedbank" "capitec" "standard_bank" "investec")

deploy_bank() {
    local bank="$1"
    local config_file="${CONFIGS_DIR}/${bank}.yaml"

    if [[ ! -f "$config_file" ]]; then
        echo "ERROR: Config file not found: ${config_file}"
        return 1
    fi

    echo "=========================================="
    echo "Deploying edge node for: ${bank}"
    echo "Environment: ${ENVIRONMENT}"
    echo "=========================================="

    # Get AKS credentials
    az aks get-credentials \
        --resource-group "rg-korenet-edge-${bank}-${ENVIRONMENT}" \
        --name "aks-korenet-edge-${bank}" \
        --overwrite-existing

    # Deploy via Helm
    helm upgrade --install \
        "korenet-edge-${bank}" \
        "${HELM_CHART}" \
        -f "${config_file}" \
        --namespace korenet-edge \
        --create-namespace \
        --wait \
        --timeout 10m

    # Verify
    kubectl rollout status "deployment/korenet-edge-${bank}" \
        -n korenet-edge --timeout=300s

    echo "Edge node deployed successfully for ${bank}"
    echo ""
}

echo "KoreNet Edge Node Deployment"
echo "============================"
echo "Environment: ${ENVIRONMENT}"
echo "Target: ${TARGET_BANK}"
echo ""

if [[ "$TARGET_BANK" == "all" ]]; then
    for bank in "${BANKS[@]}"; do
        deploy_bank "$bank"
    done
    echo "All SA bank edge nodes deployed successfully!"
else
    deploy_bank "$TARGET_BANK"
fi
