#!/bin/bash
# Build all 11 UFG container images in parallel

set -e

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"

MODULES=(
  "ufg"
  "ull"
  "liquiditycard"
  "cardprocessor"
  "cardtokenvault"
  "escrow"
  "ucc"
  "tokenization"
  "fx"
  "onofframp"
  "kcsa"
)

echo "Building all 11 UFG container images in parallel (version ${VERSION})..."
echo "Registry: ${REGISTRY}"
echo ""

# Azure Container Registry login
echo "Logging into Azure Container Registry..."
az acr login --name korenetsacr

for module in "${MODULES[@]}"; do
  (
    MODULE_NAME=$(echo ${module} | awk '{print toupper(substr($0,1,1)) tolower(substr($0,2))}')
    if [ "$module" = "ufg" ]; then MODULE_DIR="UFG.Module"; fi
    if [ "$module" = "ull" ]; then MODULE_DIR="ULL.Module"; fi
    if [ "$module" = "liquiditycard" ]; then MODULE_DIR="LiquidityCard.Module"; fi
    if [ "$module" = "cardprocessor" ]; then MODULE_DIR="CardProcessor.Module"; fi
    if [ "$module" = "cardtokenvault" ]; then MODULE_DIR="CardTokenVault.Module"; fi
    if [ "$module" = "escrow" ]; then MODULE_DIR="Escrow.Module"; fi
    if [ "$module" = "ucc" ]; then MODULE_DIR="UCC.Module"; fi
    if [ "$module" = "tokenization" ]; then MODULE_DIR="Tokenization.Module"; fi
    if [ "$module" = "fx" ]; then MODULE_DIR="FX.Module"; fi
    if [ "$module" = "onofframp" ]; then MODULE_DIR="OnOffRamp.Module"; fi
    if [ "$module" = "kcsa" ]; then MODULE_DIR="KCSA.Module"; fi
    
    IMAGE_NAME="${REGISTRY}/${module}:${VERSION}"
    
    echo "Building ${module}:${VERSION}..."
    
    docker build -t ${IMAGE_NAME} -f ${MODULE_DIR}/Dockerfile . > /tmp/build_${module}.log 2>&1
    
    if [ $? -eq 0 ]; then
      echo "✓ Built ${IMAGE_NAME}"
      docker push ${IMAGE_NAME} > /tmp/push_${module}.log 2>&1
      if [ $? -eq 0 ]; then
        echo "✓ Pushed ${IMAGE_NAME}"
      else
        echo "✗ Failed to push ${IMAGE_NAME}"
        cat /tmp/push_${module}.log
      fi
    else
      echo "✗ Failed to build ${IMAGE_NAME}"
      cat /tmp/build_${module}.log
    fi
  ) &
done

# Wait for all background jobs
wait

echo ""
echo "✓ All 11 container images built and pushed!"
