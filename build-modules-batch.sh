#!/bin/bash

ACR_NAME="korenetsacr.azurecr.io"
TAG="7.7.7"
REPO_ROOT="/home/ubuntu/repos/KoreNet"
MAX_CONCURRENT=8

echo "=== KoreNet Batch Build Script ==="
echo "Building all modules with tag: $TAG"
echo "Max concurrent builds: $MAX_CONCURRENT"
echo "Started at: $(date)"
echo ""

az acr login --name korenetsacr || { echo "ACR login failed"; exit 1; }

SUCCESS_COUNT=0
FAILURE_COUNT=0
declare -a FAILED_BUILDS

build_and_push() {
    local dockerfile="$1"
    local repo="$2"
    local context="$3"
    local full_image="${ACR_NAME}/${repo}:${TAG}"
    local log_file="/tmp/build_${repo//\//_}_$(date +%s).log"
    
    echo "[$repo] Building $full_image" | tee -a "$log_file"
    
    if docker build -f "$REPO_ROOT/$dockerfile" -t "$full_image" "$REPO_ROOT/$context" > "$log_file" 2>&1; then
        echo "[$repo] Build successful, pushing..." | tee -a "$log_file"
        if docker push "$full_image" >> "$log_file" 2>&1; then
            echo "[$repo] ✅ SUCCESS" | tee -a "$log_file"
            return 0
        else
            echo "[$repo] ❌ PUSH FAILED" | tee -a "$log_file"
            return 1
        fi
    else
        echo "[$repo] ❌ BUILD FAILED" | tee -a "$log_file"
        return 1
    fi
}

declare -a ALL_BUILDS=(
    "Fabric.Data/Dockerfile:fabric-data:."
    "KoreNet.API/Dockerfile:korenet-api:."
    "KoreRouter.Module/Dockerfile:korerouter:."
    "KorePulse.Module/Dockerfile:korepulse:."
    "KoreID.Module/Dockerfile:koreid:."
    "KoreValues.Module/Dockerfile:korevalues:."
    "KoreDoctor.Module/Dockerfile:koredoctor:."
    "KoreOracle.Module/Dockerfile:koreoracle:."
    "KoreBridge.Module/Dockerfile:korebridge:."
    "KoreVault.Master/Dockerfile:korevault-master:."
    "KoreVaultDAO.Module/Dockerfile:korevaultdao:."
    "LICK.Module/Dockerfile:lick:."
    "Stablecoin.Module/Dockerfile:stablecoin:."
    "CardProcessor.Module/Dockerfile:cardprocessor:."
    "CardTokenVault.Module/Dockerfile:cardtokenvault:."
    "PaymentReconciliation.Module/Dockerfile:payment-reconciliation:."
    "LiquidityCard.Module/Dockerfile:liquiditycard:."
    "OnOffRamp.Module/Dockerfile:onofframp:."
    "BitcoinService.Module/Dockerfile:bitcoin-service:."
    "CryptoHostService.Module/Dockerfile:cryptohost:."
    "Escrow.Module/Dockerfile:escrow:."
    "Morrison.Module/Dockerfile:morrison:."
    "Tokenization.Module/Dockerfile:tokenization:."
    "FX.Module/Dockerfile:fx:."
    "UCC.Module/Dockerfile:ucc:."
    "ULL.Module/Dockerfile:ull:."
    "UFG.Module/Dockerfile:ufg:."
    "KCSA.Module/Dockerfile:kcsa:."
    "KoreNet.StripeWebhook/Dockerfile:stripehook:."
    "KoreNet.Blockchain/server/Dockerfile:korechain:."
)

total_builds=${#ALL_BUILDS[@]}
echo "Total modules to build: $total_builds"
echo ""

for ((i=0; i<total_builds; i+=MAX_CONCURRENT)); do
    batch_num=$((i/MAX_CONCURRENT + 1))
    batch_start=$i
    batch_end=$((i + MAX_CONCURRENT))
    if ((batch_end > total_builds)); then
        batch_end=$total_builds
    fi
    
    echo "========================================="
    echo "BATCH $batch_num: Building modules $((batch_start + 1)) to $batch_end of $total_builds"
    echo "========================================="
    
    pids=()
    build_specs=()
    
    for ((j=batch_start; j<batch_end; j++)); do
        IFS=':' read -r dockerfile repo context <<< "${ALL_BUILDS[$j]}"
        echo "Starting build: $repo"
        build_and_push "$dockerfile" "$repo" "$context" &
        pids+=($!)
        build_specs+=("${ALL_BUILDS[$j]}")
        sleep 0.3
    done
    
    echo "Waiting for batch $batch_num builds to complete..."
    for idx in "${!pids[@]}"; do
        pid="${pids[$idx]}"
        IFS=':' read -r dockerfile repo context <<< "${build_specs[$idx]}"
        
        wait "$pid" && exit_code=0 || exit_code=$?
        
        if [ $exit_code -eq 0 ]; then
            ((SUCCESS_COUNT++))
            echo "✓ $repo completed successfully"
        else
            ((FAILURE_COUNT++))
            FAILED_BUILDS+=("$repo")
            echo "✗ $repo failed"
        fi
    done
    
    echo "Batch $batch_num complete. Success: $SUCCESS_COUNT, Failed: $FAILURE_COUNT"
    echo ""
    sleep 1
done

echo "========================================="
echo "BUILD SUMMARY"
echo "========================================="
echo "Total Successful: $SUCCESS_COUNT"
echo "Total Failed: $FAILURE_COUNT"
echo "Completed at: $(date)"

if ((FAILURE_COUNT > 0)); then
    echo ""
    echo "Failed builds:"
    printf '%s\n' "${FAILED_BUILDS[@]}"
    echo ""
    echo "Check logs in /tmp/build_*.log"
fi

echo ""
if ((SUCCESS_COUNT == total_builds)); then
    echo "✅ All builds completed successfully!"
else
    echo "⚠️  Build completed with $SUCCESS_COUNT successes and $FAILURE_COUNT failures"
fi
