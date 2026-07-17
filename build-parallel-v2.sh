#!/bin/bash
set -e

ACR_NAME="korenetsacr.azurecr.io"
TAG="7.7.7"
MAX_CONCURRENT=8
REPO_ROOT="/home/ubuntu/repos/KoreNet"

echo "=== KoreNet Container Image Build Script v2 ==="
echo "Building all modules with tag: $TAG"
echo "Max concurrent builds: $MAX_CONCURRENT"
echo ""

echo "=== Logging into Azure Container Registry ==="
az acr login --name korenetsacr

SUCCESS_COUNT=0
FAILURE_COUNT=0
declare -a FAILED_BUILDS

build_image() {
    local dockerfile_path=$1
    local repo_name=$2
    local build_context=$3
    local full_image="${ACR_NAME}/${repo_name}:${TAG}"
    
    echo "Building: $full_image"
    echo "  Dockerfile: $dockerfile_path"
    echo "  Context: $build_context"
    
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

echo "=== PHASE 1: Building Critical Infrastructure (Sequential) ==="
echo ""

CRITICAL_BUILDS=(
    "Fabric.Data/Dockerfile:fabric-data:."
)

for build_spec in "${CRITICAL_BUILDS[@]}"; do
    IFS=':' read -r dockerfile repo context <<< "$build_spec"
    echo "Building critical: $repo"
    if build_image "$dockerfile" "$repo" "$context"; then
        ((SUCCESS_COUNT++))
    else
        ((FAILURE_COUNT++))
        FAILED_BUILDS+=("$dockerfile -> $repo")
    fi
    echo ""
done

echo "Phase 1 complete. Success: $SUCCESS_COUNT, Failures: $FAILURE_COUNT"
echo ""

echo "=== PHASE 2: Building .NET Modules (Parallel, 8 at a time) ==="
echo ""

DOTNET_BUILDS=(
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
    "BitcoinService.Module/Dockerfile:bitcoin-service:."
    "CryptoHostService.Module/Dockerfile:cryptohost:."
    "CardProcessor.Module/Dockerfile:cardprocessor:."
    "CardTokenVault.Module/Dockerfile:cardtokenvault:."
    "PaymentReconciliation.Module/Dockerfile:payment-reconciliation:."
    "LiquidityCard.Module/Dockerfile:liquiditycard:."
    "OnOffRamp.Module/Dockerfile:onofframp:."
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

total_builds=${#DOTNET_BUILDS[@]}
for ((i=0; i<total_builds; i+=MAX_CONCURRENT)); do
    batch_num=$((i/MAX_CONCURRENT + 1))
    batch_start=$i
    batch_end=$((i + MAX_CONCURRENT))
    if ((batch_end > total_builds)); then
        batch_end=$total_builds
    fi
    
    echo "=== BATCH $batch_num: Building .NET modules $((batch_start + 1)) to $batch_end of $total_builds ==="
    
    pids=()
    batch_dockerfiles=()
    batch_repos=()
    
    for ((j=batch_start; j<batch_end; j++)); do
        IFS=':' read -r dockerfile repo context <<< "${DOTNET_BUILDS[$j]}"
        build_image "$dockerfile" "$repo" "$context" &
        pids+=($!)
        batch_dockerfiles+=("$dockerfile")
        batch_repos+=("$repo")
        sleep 0.5
    done
    
    echo "Waiting for batch $batch_num to complete..."
    for idx in "${!pids[@]}"; do
        pid="${pids[$idx]}"
        if wait "$pid"; then
            ((SUCCESS_COUNT++))
        else
            ((FAILURE_COUNT++))
            FAILED_BUILDS+=("${batch_dockerfiles[$idx]} -> ${batch_repos[$idx]}")
        fi
    done
    
    echo "Batch $batch_num complete. Total Success: $SUCCESS_COUNT, Total Failures: $FAILURE_COUNT"
    echo ""
    
    sleep 2
done

echo "=== PHASE 3: Building Node.js/Frontend Modules ==="
echo ""

NODEJS_BUILDS=(
    "GlobalMesh.Dashboard/Dockerfile:korenet/globalmesh-dashboard:GlobalMesh.Dashboard"
    "Dockerfile.ledger-watcher:korenet/ledger-watcher:."
    "Dockerfile.dashboard:treasury-dashboard:."
)

for build_spec in "${NODEJS_BUILDS[@]}"; do
    IFS=':' read -r dockerfile repo context <<< "$build_spec"
    echo "Building Node.js: $repo"
    if build_image "$dockerfile" "$repo" "$context"; then
        ((SUCCESS_COUNT++))
    else
        ((FAILURE_COUNT++))
        FAILED_BUILDS+=("$dockerfile -> $repo")
    fi
    echo ""
done

echo "=== PHASE 4: Building Supporting Services ==="
echo ""

SUPPORT_BUILDS=(
    "services/external_integrations/Dockerfile:external-integrations:services/external_integrations"
    "services/external_integrations/webhooks/Dockerfile:webhook-router:services/external_integrations/webhooks"
    "services/external_integrations/vale/Dockerfile:vale:services/external_integrations/vale"
    "Infrastructure/koredoctor_bundle/Docker/Dockerfile.health-adapter:health-adapter:Infrastructure/koredoctor_bundle"
    "Infrastructure/koredoctor_bundle/Docker/Dockerfile.koredoctor:koredoctor-bundle:Infrastructure/koredoctor_bundle"
    "Infrastructure/koredoctor_bundle/Docker/Dockerfile.backlog-healer:backlog-healer:Infrastructure/koredoctor_bundle"
)

for build_spec in "${SUPPORT_BUILDS[@]}"; do
    IFS=':' read -r dockerfile repo context <<< "$build_spec"
    if [ -f "$REPO_ROOT/$dockerfile" ]; then
        echo "Building support service: $repo"
        if build_image "$dockerfile" "$repo" "$context"; then
            ((SUCCESS_COUNT++))
        else
            ((FAILURE_COUNT++))
            FAILED_BUILDS+=("$dockerfile -> $repo")
        fi
        echo ""
    else
        echo "⚠️  Skipping $dockerfile (not found)"
    fi
done

echo "=== PHASE 5: Building Standalone Root Images ==="
echo ""

ROOT_BUILDS=(
    "Dockerfile.korenet-api:korenet-api:."
    "Dockerfile.korenet-integrated:korenet-integrated:."
    "Dockerfile.v13:v13api:."
    "Dockerfile.koreid:koreid-standalone:."
    "Dockerfile.korenow:korenow:."
    "Dockerfile.korevault:korevault-standalone:."
)

for build_spec in "${ROOT_BUILDS[@]}"; do
    IFS=':' read -r dockerfile repo context <<< "$build_spec"
    if [ -f "$REPO_ROOT/$dockerfile" ]; then
        echo "Building root image: $repo"
        if build_image "$dockerfile" "$repo" "$context"; then
            ((SUCCESS_COUNT++))
        else
            ((FAILURE_COUNT++))
            FAILED_BUILDS+=("$dockerfile -> $repo")
        fi
        echo ""
    else
        echo "⚠️  Skipping $dockerfile (not found)"
    fi
done

echo "========================================="
echo "=== BUILD SUMMARY ==="
echo "========================================="
echo "Total Successful: $SUCCESS_COUNT"
echo "Total Failed: $FAILURE_COUNT"

if ((FAILURE_COUNT > 0)); then
    echo ""
    echo "Failed builds:"
    printf '%s\n' "${FAILED_BUILDS[@]}"
    echo ""
    echo "⚠️  Some builds failed. Check logs in /tmp/build_*.log"
    exit 1
fi

echo ""
echo "✅ All builds completed successfully!"
echo "All images tagged with: $TAG"
