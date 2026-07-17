#!/bin/bash
set -euo pipefail

ACR_NAME="korenetsacr.azurecr.io"
TAG="7.7.7"
REPO_ROOT="/home/ubuntu/repos/KoreNet"
MAX_CONCURRENT=8
LOG_FILE="/tmp/build_all_v777_$(date +%s).log"

echo "=== Building All KoreNet Modules v7.7.7 ===" | tee "$LOG_FILE"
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
    local log_file="/tmp/build_${repo//\//_}_$(date +%s).log"
    
    echo "[$repo] Building $full_image" | tee -a "$LOG_FILE"
    
    if docker build -f "$REPO_ROOT/$dockerfile" -t "$full_image" "$REPO_ROOT/$context" > "$log_file" 2>&1; then
        echo "[$repo] Build successful, pushing..." | tee -a "$LOG_FILE"
        if docker push "$full_image" >> "$log_file" 2>&1; then
            echo "[$repo] ✅ SUCCESS" | tee -a "$LOG_FILE"
            return 0
        else
            echo "[$repo] ❌ PUSH FAILED" | tee -a "$LOG_FILE"
            tail -50 "$log_file" | tee -a "$LOG_FILE"
            return 1
        fi
    else
        echo "[$repo] ❌ BUILD FAILED" | tee -a "$LOG_FILE"
        tail -50 "$log_file" | tee -a "$LOG_FILE"
        return 1
    fi
}

declare -a ALL_MODULES=(
    "BitcoinService.Module/Dockerfile:bitcoin-service:."
    "CardProcessor.Module/Dockerfile:cardprocessor:."
    "CardTokenVault.Module/Dockerfile:cardtokenvault:."
    "CryptoHostService.Module/Dockerfile:cryptohost:."
    "Escrow.Module/Dockerfile:escrow:."
    "FX.Module/Dockerfile:fx:."
    "Fabric.Data/Dockerfile:fabric-data:."
    "GlobalMesh.Dashboard/Dockerfile:globalmesh-dashboard:."
    "KCSA.Module/Dockerfile:kcsa:."
    "KoreBridge.Module/Dockerfile:korebridge:."
    "KoreDoctor.Module/Dockerfile:koredoctor:."
    "KoreID.Module/Dockerfile:koreid:."
    "KoreNet.API/Dockerfile:korenet-api:."
    "KoreNet.Blockchain/server/Dockerfile:blockchain-server:."
    "KoreNet.StripeWebhook/Dockerfile:stripehook:."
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
    "Dockerfile.ledger-watcher:ledger-watcher:."
    "infra/Dockerfile:infra:."
    "services/external_integrations/Dockerfile:external-integrations:."
    "services/external_integrations/vale/Dockerfile:vale:."
    "services/external_integrations/webhooks/Dockerfile:webhooks:."
    "treasury-dashboard-build/Dockerfile:treasury-dashboard:."
    "v13api/Dockerfile:korenet-v13-api:."
)

total_builds=${#ALL_MODULES[@]}
echo "Total modules to build: $total_builds" | tee -a "$LOG_FILE"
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
        IFS=':' read -r dockerfile repo context <<< "${ALL_MODULES[$j]}"
        echo "Starting build: $repo" | tee -a "$LOG_FILE"
        build_and_push "$dockerfile" "$repo" "$context" &
        pids+=($!)
        build_specs+=("${ALL_MODULES[$j]}")
        sleep 0.5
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
    sleep 2
done

echo "=========================================" | tee -a "$LOG_FILE"
echo "BUILD SUMMARY" | tee -a "$LOG_FILE"
echo "=========================================" | tee -a "$LOG_FILE"
echo "Total Successful: $SUCCESS_COUNT / $total_builds" | tee -a "$LOG_FILE"
echo "Total Failed: $FAILURE_COUNT" | tee -a "$LOG_FILE"
echo "Completed at: $(date)" | tee -a "$LOG_FILE"

if ((FAILURE_COUNT > 0)); then
    echo "" | tee -a "$LOG_FILE"
    echo "Failed builds:" | tee -a "$LOG_FILE"
    printf '%s\n' "${FAILED_BUILDS[@]}" | tee -a "$LOG_FILE"
    echo "" | tee -a "$LOG_FILE"
    echo "Check detailed logs in /tmp/build_*.log" | tee -a "$LOG_FILE"
fi

echo "" | tee -a "$LOG_FILE"
if ((FAILURE_COUNT == 0)); then
    echo "✅ All builds completed successfully!" | tee -a "$LOG_FILE"
    exit 0
else
    echo "⚠️  Build completed with $FAILURE_COUNT failures" | tee -a "$LOG_FILE"
    exit 1
fi
