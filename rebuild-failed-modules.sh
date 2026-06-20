#!/bin/bash
set -euo pipefail

ACR_NAME="korenetsacr.azurecr.io"
TAG="7.7.7"
REPO_ROOT="/home/ubuntu/repos/KoreNet"
MAX_CONCURRENT=8
LOG_FILE="/tmp/rebuild_failed_$(date +%s).log"

echo "=== Rebuilding Failed Modules ===" | tee "$LOG_FILE"
echo "Building with tag: $TAG" | tee -a "$LOG_FILE"
echo "Max concurrent builds: $MAX_CONCURRENT" | tee -a "$LOG_FILE"
echo "Started at: $(date)" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

az acr login --name korenetsacr

SUCCESS_COUNT=0
FAILURE_COUNT=0
declare -a FAILED_BUILDS

build_and_push() {
    local dockerfile="$1"
    local repo="$2"
    local context="$3"
    local full_image="${ACR_NAME}/${repo}:${TAG}"
    local log_file="/tmp/rebuild_${repo//\//_}_$(date +%s).log"
    
    echo "[$repo] Building $full_image" | tee -a "$LOG_FILE"
    
    if docker build -f "$REPO_ROOT/$dockerfile" -t "$full_image" "$REPO_ROOT/$context" > "$log_file" 2>&1; then
        echo "[$repo] Build successful, pushing..." | tee -a "$LOG_FILE"
        if docker push "$full_image" >> "$log_file" 2>&1; then
            echo "[$repo] ✅ SUCCESS" | tee -a "$LOG_FILE"
            return 0
        else
            echo "[$repo] ❌ PUSH FAILED" | tee -a "$log_file"
            cat "$log_file" | tail -50 | tee -a "$LOG_FILE"
            return 1
        fi
    else
        echo "[$repo] ❌ BUILD FAILED" | tee -a "$log_file"
        cat "$log_file" | tail -50 | tee -a "$LOG_FILE"
        return 1
    fi
}

declare -a FAILED_MODULES=(
    "KoreNet.API/Dockerfile:korenet-api:."
    "KoreRouter.Module/Dockerfile:korerouter:."
    "KoreVaultDAO.Module/Dockerfile:korevaultdao:."
    "Escrow.Module/Dockerfile:escrow:."
    "Tokenization.Module/Dockerfile:tokenization:."
    "FX.Module/Dockerfile:fx:."
    "UCC.Module/Dockerfile:ucc:."
    "ULL.Module/Dockerfile:ull:."
    "UFG.Module/Dockerfile:ufg:."
    "KCSA.Module/Dockerfile:kcsa:."
    "KoreNet.StripeWebhook/Dockerfile:stripehook:."
    "CardProcessor.Module/Dockerfile:cardprocessor:."
    "CardTokenVault.Module/Dockerfile:cardtokenvault:."
    "LiquidityCard.Module/Dockerfile:liquiditycard:."
    "OnOffRamp.Module/Dockerfile:onofframp:."
    "PaymentReconciliation.Module/Dockerfile:payment-reconciliation:."
)

total_builds=${#FAILED_MODULES[@]}
echo "Total modules to rebuild: $total_builds" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

for ((i=0; i<total_builds; i+=MAX_CONCURRENT)); do
    batch_num=$((i/MAX_CONCURRENT + 1))
    batch_start=$i
    batch_end=$((i + MAX_CONCURRENT))
    if ((batch_end > total_builds)); then
        batch_end=$total_builds
    fi
    
    echo "=========================================" | tee -a "$LOG_FILE"
    echo "BATCH $batch_num: Building modules $((batch_start + 1)) to $batch_end of $total_builds" | tee -a "$LOG_FILE"
    echo "=========================================" | tee -a "$LOG_FILE"
    
    pids=()
    build_specs=()
    
    for ((j=batch_start; j<batch_end; j++)); do
        IFS=':' read -r dockerfile repo context <<< "${FAILED_MODULES[$j]}"
        echo "Starting build: $repo" | tee -a "$LOG_FILE"
        build_and_push "$dockerfile" "$repo" "$context" &
        pids+=($!)
        build_specs+=("${FAILED_MODULES[$j]}")
        sleep 0.3
    done
    
    echo "Waiting for batch $batch_num builds to complete..." | tee -a "$LOG_FILE"
    for idx in "${!pids[@]}"; do
        pid="${pids[$idx]}"
        IFS=':' read -r dockerfile repo context <<< "${build_specs[$idx]}"
        
        if wait "$pid" 2>/dev/null; then
            ((SUCCESS_COUNT++))
            echo "✓ $repo completed successfully" | tee -a "$LOG_FILE"
        else
            ((FAILURE_COUNT++))
            FAILED_BUILDS+=("$repo")
            echo "✗ $repo failed" | tee -a "$LOG_FILE"
        fi
    done
    
    echo "Batch $batch_num complete. Success: $SUCCESS_COUNT, Failed: $FAILURE_COUNT" | tee -a "$LOG_FILE"
    echo "" | tee -a "$LOG_FILE"
    sleep 1
done

echo "=========================================" | tee -a "$LOG_FILE"
echo "REBUILD SUMMARY" | tee -a "$LOG_FILE"
echo "=========================================" | tee -a "$LOG_FILE"
echo "Total Successful: $SUCCESS_COUNT" | tee -a "$LOG_FILE"
echo "Total Failed: $FAILURE_COUNT" | tee -a "$LOG_FILE"
echo "Completed at: $(date)" | tee -a "$LOG_FILE"

if ((FAILURE_COUNT > 0)); then
    echo "" | tee -a "$LOG_FILE"
    echo "Failed builds:" | tee -a "$LOG_FILE"
    printf '%s\n' "${FAILED_BUILDS[@]}" | tee -a "$LOG_FILE"
    echo "" | tee -a "$LOG_FILE"
    echo "Check logs in /tmp/rebuild_*.log" | tee -a "$LOG_FILE"
    exit 1
fi

echo "" | tee -a "$LOG_FILE"
echo "✅ All rebuilds completed successfully!" | tee -a "$LOG_FILE"
