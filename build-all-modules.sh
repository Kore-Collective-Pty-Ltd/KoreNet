#!/bin/bash
set -e

ACR_NAME="korenetsacr.azurecr.io"
TAG="7.7.7"
MAX_CONCURRENT=8
REPO_ROOT="/home/ubuntu/repos/KoreNet"

echo "=== Logging into Azure Container Registry ==="
az acr login --name korenetsacr


declare -A BUILDS=(
    ["KoreNet.API/Dockerfile"]="korenet/api"
    ["Fabric.Data/Dockerfile"]="korenet/fabric-data"
    ["Dockerfile.korenet-api"]="korenet/korenet-api"
    ["Dockerfile.korenet-integrated"]="korenet/korenet-integrated"
    
    ["KoreRouter.Module/Dockerfile"]="korenet/korerouter"
    ["KorePulse.Module/Dockerfile"]="korenet/korepulse-module"
    ["KoreID.Module/Dockerfile"]="korenet/koreid-module"
    ["KoreValues.Module/Dockerfile"]="korenet/korevalues-module"
    ["KoreDoctor.Module/Dockerfile"]="korenet/koredoctor-module"
    ["KoreOracle.Module/Dockerfile"]="korenet/koreoracle-module"
    ["KoreBridge.Module/Dockerfile"]="korenet/korebridge-module"
    ["KoreVault.Master/Dockerfile"]="korenet/korevault-master"
    ["KoreVaultDAO.Module/Dockerfile"]="korenet/korevaultdao-module"
    ["LICK.Module/Dockerfile"]="korenet/lick-module"
    ["Stablecoin.Module/Dockerfile"]="korenet/stablecoin-module"
    ["BitcoinService.Module/Dockerfile"]="korenet/bitcoin-service"
    ["CryptoHostService.Module/Dockerfile"]="korenet/cryptohost-service"
    
    ["CardProcessor.Module/Dockerfile"]="cardprocessor"
    ["CardTokenVault.Module/Dockerfile"]="cardtokenvault"
    ["PaymentReconciliation.Module/Dockerfile"]="payment-reconciliation"
    ["LiquidityCard.Module/Dockerfile"]="liquiditycard"
    ["OnOffRamp.Module/Dockerfile"]="onofframp"
    
    ["Escrow.Module/Dockerfile"]="escrow"
    ["Morrison.Module/Dockerfile"]="morrison"
    ["Tokenization.Module/Dockerfile"]="tokenization"
    ["KoreSettlement.Module/Dockerfile"]="koresettlement"
    ["FX.Module/Dockerfile"]="fx"
    
    ["UCC.Module/Dockerfile"]="ucc"
    ["ULL.Module/Dockerfile"]="ull"
    ["UFG.Module/Dockerfile"]="ufg"
    ["KCSA.Module/Dockerfile"]="kcsa"
    
    ["GlobalMesh.Dashboard/Dockerfile"]="korenet/globalmesh-dashboard"
    ["Dockerfile.dashboard"]="treasury-dashboard"
    ["treasury-dashboard-build/Dockerfile"]="treasury-dashboard-build"
    
    ["Dockerfile.ledger-watcher"]="korenet/ledger-watcher"
    ["Dockerfile.korevault"]="korevault"
    ["Dockerfile.koreid"]="korenet/koreid"
    ["Dockerfile.korenow"]="korenet/korenow-module"
    ["Dockerfile.v13"]="korenet/v13api"
    ["v13api/Dockerfile"]="korenet/v13api"
    ["Dockerfile.symbolic"]="symbolic"
    
    ["services/external_integrations/Dockerfile"]="external-integrations"
    ["services/external_integrations/webhooks/Dockerfile"]="webhook-router"
    ["services/external_integrations/vale/Dockerfile"]="vale"
    
    ["charts/korenet-api/Dockerfile"]="korenet-api-chart"
    ["charts/stablecoin-module/Dockerfile"]="stablecoin-chart"
    ["charts/fabric-data/Dockerfile"]="fabric-data-chart"
    ["charts/koreid-module/Dockerfile"]="korenet-koreid-module"
    ["charts/korevalues-module/Dockerfile"]="korevalues-chart"
    ["charts/korerouter-module/Dockerfile"]="korerouter-chart"
    ["charts/koreoracle-module/Dockerfile"]="koreoracle-module"
    ["charts/cryptohost-service/Dockerfile"]="cryptohost-chart"
    ["charts/lick-module/Dockerfile"]="lick-chart"
    ["charts/korepulse-module/Dockerfile"]="korepulse-chart"
    ["charts/koredoctor-module/Dockerfile"]="korenet/koredoctor"
    ["charts/controlcenter/Dockerfile"]="controlcenter"
    
    ["Infrastructure/koredoctor_bundle/Docker/Dockerfile.health-adapter"]="kore-health-adapter"
    ["Infrastructure/koredoctor_bundle/Docker/Dockerfile.koredoctor"]="koredoctor"
    ["Infrastructure/koredoctor_bundle/Docker/Dockerfile.backlog-healer"]="backlog-healer"
    
    ["KoreNet.Blockchain/server/Dockerfile"]="korechain"
    
    ["KoreNet.StripeWebhook/Dockerfile"]="stripehook"
    
    ["infra/Dockerfile"]="infra"
)

SUCCESS_COUNT=0
FAILURE_COUNT=0
declare -a FAILED_BUILDS

build_image() {
    local dockerfile_path=$1
    local repo_name=$2
    local full_image="${ACR_NAME}/${repo_name}:${TAG}"
    local build_context=$(dirname "$dockerfile_path")
    
    if [[ "$dockerfile_path" == "Dockerfile"* ]] && [[ ! "$dockerfile_path" =~ "/" ]]; then
        build_context="."
    fi

    if [[ "$dockerfile_path" == "charts/cryptohost-service/Dockerfile" ]]; then
        build_context="."
    fi
    
    echo "Building: $full_image from $dockerfile_path (context: $build_context)"
    
    if docker build -f "$REPO_ROOT/$dockerfile_path" -t "$full_image" "$REPO_ROOT/$build_context" 2>&1 | tee "/tmp/build_${repo_name//\//_}.log"; then
        echo "Pushing: $full_image"
        if docker push "$full_image" 2>&1 | tee -a "/tmp/build_${repo_name//\//_}.log"; then
            echo "✅ SUCCESS: $full_image"
            return 0
        else
            echo "❌ PUSH FAILED: $full_image"
            return 1
        fi
    else
        echo "❌ BUILD FAILED: $full_image"
        return 1
    fi
}

export -f build_image
export ACR_NAME TAG REPO_ROOT

echo "=== Starting Parallel Build Process ==="
echo "Total builds: ${#BUILDS[@]}"
echo "Max concurrent: $MAX_CONCURRENT"
echo ""

DOCKERFILE_PATHS=()
REPO_NAMES=()
for dockerfile in "${!BUILDS[@]}"; do
    DOCKERFILE_PATHS+=("$dockerfile")
    REPO_NAMES+=("${BUILDS[$dockerfile]}")
done

total_builds=${#DOCKERFILE_PATHS[@]}
for ((i=0; i<total_builds; i+=MAX_CONCURRENT)); do
    batch_num=$((i/MAX_CONCURRENT + 1))
    batch_start=$i
    batch_end=$((i + MAX_CONCURRENT))
    if ((batch_end > total_builds)); then
        batch_end=$total_builds
    fi
    
    echo "=== BATCH $batch_num: Building images $((batch_start + 1)) to $batch_end of $total_builds ==="
    
    pids=()
    for ((j=batch_start; j<batch_end; j++)); do
        dockerfile="${DOCKERFILE_PATHS[$j]}"
        repo="${REPO_NAMES[$j]}"
        
        build_image "$dockerfile" "$repo" &
        pids+=($!)
        
        sleep 0.5
    done
    
    echo "Waiting for batch $batch_num to complete..."
    for pid in "${pids[@]}"; do
        if wait "$pid"; then
            ((SUCCESS_COUNT++))
        else
            ((FAILURE_COUNT++))
            for ((j=batch_start; j<batch_end; j++)); do
                FAILED_BUILDS+=("${DOCKERFILE_PATHS[$j]} -> ${REPO_NAMES[$j]}")
            done
        fi
    done
    
    echo "Batch $batch_num complete. Success: $SUCCESS_COUNT, Failures: $FAILURE_COUNT"
    echo ""
    
    sleep 2
done

echo "=== Build Summary ==="
echo "Total Successful: $SUCCESS_COUNT"
echo "Total Failed: $FAILURE_COUNT"

if ((FAILURE_COUNT > 0)); then
    echo ""
    echo "Failed builds:"
    printf '%s\n' "${FAILED_BUILDS[@]}"
    exit 1
fi

echo ""
echo "✅ All builds completed successfully!"
