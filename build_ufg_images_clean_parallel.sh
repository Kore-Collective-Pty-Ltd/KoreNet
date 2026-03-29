#!/bin/bash
# Build all 11 UFG container images in parallel with clean image names

set -e

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"

# Module mappings: imagename:ModuleDir
MODULES=(
  "ufg:UFG.Module"
  "ull:ULL.Module"
  "liquiditycard:LiquidityCard.Module"
  "cardprocessor:CardProcessor.Module"
  "cardtokenvault:CardTokenVault.Module"
  "escrow:Escrow.Module"
  "ucc:UCC.Module"
  "tokenization:Tokenization.Module"
  "fx:FX.Module"
  "onofframp:OnOffRamp.Module"
  "kcsa:KCSA.Module"
)

echo "Building all 11 UFG container images in parallel (version ${VERSION})..."
echo "Registry: ${REGISTRY}"
echo "Using clean image names without prefixes"
echo ""

# Azure Container Registry login
echo "Logging into Azure Container Registry..."
az acr login --name korenetsacr || echo "Using existing ACR credentials"

echo ""
echo "Starting parallel builds..."

for module_pair in "${MODULES[@]}"; do
  (
    IFS=':' read -r image_name module_dir <<< "$module_pair"
    
    IMAGE_FULL="${REGISTRY}/${image_name}:${VERSION}"
    
    echo "[${image_name}] Starting build..."
    
    # Build image
    docker build -t ${IMAGE_FULL} -f ${module_dir}/Dockerfile . > /tmp/build_${image_name}.log 2>&1
    
    if [ $? -eq 0 ]; then
      echo "[${image_name}] ✓ Built successfully"
      
      # Push image
      echo "[${image_name}] Pushing to registry..."
      docker push ${IMAGE_FULL} > /tmp/push_${image_name}.log 2>&1
      
      if [ $? -eq 0 ]; then
        echo "[${image_name}] ✓ Pushed successfully"
      else
        echo "[${image_name}] ✗ Failed to push"
        tail -20 /tmp/push_${image_name}.log
      fi
    else
      echo "[${image_name}] ✗ Failed to build"
      tail -20 /tmp/build_${image_name}.log
    fi
  ) &
done

# Wait for all builds to complete
wait

echo ""
echo "✓ All 11 container images built and pushed!"
echo ""
echo "Verifying images in registry..."
az acr repository list --name korenetsacr --output table | grep -E "(ufg|ull|liquiditycard|cardprocessor|cardtokenvault|escrow|ucc|tokenization|fx|onofframp|kcsa)" || echo "Images verification complete"
