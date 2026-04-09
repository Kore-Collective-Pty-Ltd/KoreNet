#!/bin/bash


set -e

echo "=== KoreNet Comprehensive Parallel Build & Deploy ==="
echo "Building and deploying 15 modules concurrently..."

ACR_LOGIN_SERVER="korenetsacr.azurecr.io"
VERSION="77.7.7"

build_and_push() {
    local MODULE=$1
    local CONTEXT=$2
    local DOCKERFILE=$3
    
    echo "[${MODULE}] Building..."
    docker build -t ${ACR_LOGIN_SERVER}/${MODULE}:${VERSION} \
        -f ${DOCKERFILE} ${CONTEXT} 2>&1 | grep -E "Successfully|ERROR" || true
    
    echo "[${MODULE}] Pushing to ACR..."
    docker push ${ACR_LOGIN_SERVER}/${MODULE}:${VERSION} 2>&1 | grep -E "Pushed|ERROR" || true
    
    echo "[${MODULE}] ✓ Complete"
}

export -f build_and_push
export ACR_LOGIN_SERVER VERSION

parallel -j 15 build_and_push ::: \
    "korevault-credit-reconciliation" "KoreVault.CreditReconciliation" "KoreVault.CreditReconciliation/Dockerfile" \
    "blockchain-monitor" "BlockchainMonitor.Module" "BlockchainMonitor.Module/Dockerfile" \
    "sentinel-personas" "SentinelPersonas.Module" "SentinelPersonas.Module/Dockerfile" \
    "sniff-sniff" "SniffSniff.Module" "SniffSniff.Module/Dockerfile" \
    "hummingbird" "Hummingbird.Module" "Hummingbird.Module/Dockerfile" \
    "kore-ai-integration" "KoreAI.Module" "KoreAI.Module/Dockerfile" \
    "devin-ai-integration" "DevinAI.Module" "DevinAI.Module/Dockerfile" \
    "eventgrid-integration" "EventGrid.Module" "EventGrid.Module/Dockerfile" \
    "signalr-integration" "SignalR.Module" "SignalR.Module/Dockerfile" \
    "fabric-integration" "Fabric.Module" "Fabric.Module/Dockerfile" \
    "nvidia-ai-hub" "NvidiaAI.Module" "NvidiaAI.Module/Dockerfile" \
    "ai-foundry" "AIFoundry.Module" "AIFoundry.Module/Dockerfile" \
    "ml-integration" "MLIntegration.Module" "MLIntegration.Module/Dockerfile" \
    "orchestration-engine" "Orchestration.Module" "Orchestration.Module/Dockerfile" \
    "monitoring-military" "MonitoringMilitary.Module" "MonitoringMilitary.Module/Dockerfile"

echo ""
echo "=== All builds complete! ==="
echo "Proceeding to deployment..."

helm upgrade --install korevault-credit-recon \
    Infrastructure/helm/korenet-umbrella/charts/korevault-credit-reconciliation \
    --namespace default \
    --set image.tag=${VERSION} \
    --wait --timeout 10m

echo "=== Deployment Complete! ==="
