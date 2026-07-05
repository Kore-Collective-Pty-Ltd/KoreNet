#!/bin/bash
set -euo pipefail

ACR_NAME="korenetsacr.azurecr.io"
TAG="7.7.7"
REPO_ROOT="/home/ubuntu/repos/KoreNet"

az acr login --name korenetsacr

# Modules still needing builds (17 remaining from original 32)
declare -a MODULES=(
    "KoreOracle.Module/Dockerfile:koreoracle:."
    "KorePulse.Module/Dockerfile:korepulse:."
    "KoreRouter.Module/Dockerfile:korerouter:."
    "KoreSettlement.Module/Dockerfile:koresettlement:."
    "KoreValues.Module/Dockerfile:korevalues:."
    "KoreVault.Master/Dockerfile:korevault-master:."
    "KoreVaultDAO.Module/Dockerfile:korevaultdao:."
    "LICK.Module/Dockerfile:lick:."
    "LiquidityCard.Module/Dockerfile:liquiditycard:."
    "Morrison.Module/Dockerfile:morrison:."
    "OnOffRamp.Module/Dockerfile:onofframp:."
    "PaymentReconciliation.Module/Dockerfile:payment-reconciliation:."
    "Stablecoin.Module/Dockerfile:stablecoin:."
    "Tokenization.Module/Dockerfile:tokenization:."
    "UCC.Module/Dockerfile:ucc:."
    "UFG.Module/Dockerfile:ufg:."
    "ULL.Module/Dockerfile:ull:."
)

echo "Building ${#MODULES[@]} remaining modules in batches of 8..."

for ((i=0; i<${#MODULES[@]}; i+=8)); do
    batch_end=$((i + 8))
    if ((batch_end > ${#MODULES[@]})); then
        batch_end=${#MODULES[@]}
    fi
    
    echo "=== Batch starting at index $i ==="
    
    for ((j=i; j<batch_end; j++)); do
        IFS=':' read -r dockerfile repo context <<< "${MODULES[$j]}"
        full_image="${ACR_NAME}/${repo}:${TAG}"
        
        echo "[$repo] Building $full_image"
        (
            docker build -f "$REPO_ROOT/$dockerfile" -t "$full_image" "$REPO_ROOT/$context" && \
            docker push "$full_image" && \
            echo "[$repo] ✅ SUCCESS"
        ) &
    done
    
    wait
    echo "Batch complete"
done

echo "All builds complete!"
