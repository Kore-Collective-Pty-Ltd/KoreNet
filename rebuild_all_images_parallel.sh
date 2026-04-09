#!/bin/bash
# Rebuild all 11 UFG container images in parallel with fixed Dockerfiles

set -e

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"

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

echo "========================================="
echo "Rebuilding all 11 UFG container images"
echo "========================================="
echo "Version: ${VERSION}"
echo "Registry: ${REGISTRY}"
echo ""

# Login to ACR (using existing credentials)
docker login $REGISTRY 2>/dev/null || echo "Using cached ACR credentials"

echo "Starting parallel builds..."
echo ""

for module_pair in "${MODULES[@]}"; do
  (
    IFS=':' read -r image_name module_dir <<< "$module_pair"
    IMAGE_FULL="${REGISTRY}/${image_name}:${VERSION}"
    
    echo "[${image_name}] Building..."
    
    docker build -t ${IMAGE_FULL} -f ${module_dir}/Dockerfile . > /tmp/rebuild_${image_name}.log 2>&1
    
    if [ $? -eq 0 ]; then
      echo "[${image_name}] ✓ Build successful"
      
      docker push ${IMAGE_FULL} > /tmp/repush_${image_name}.log 2>&1
      
      if [ $? -eq 0 ]; then
        echo "[${image_name}] ✓ Push successful"
      else
        echo "[${image_name}] ✗ Push failed"
        tail -10 /tmp/repush_${image_name}.log
      fi
    else
      echo "[${image_name}] ✗ Build failed"
      tail -20 /tmp/rebuild_${image_name}.log
    fi
  ) &
done

wait

echo ""
echo "========================================="
echo "Build Summary"
echo "========================================="

SUCCESS=0
FAILED=0

for module_pair in "${MODULES[@]}"; do
  IFS=':' read -r image_name module_dir <<< "$module_pair"
  
  if grep -q "✓ Push successful" /tmp/rebuild_${image_name}.log 2>/dev/null || \
     docker images | grep -q "${REGISTRY}/${image_name}.*${VERSION}"; then
    echo "✓ ${image_name}"
    ((SUCCESS++))
  else
    echo "✗ ${image_name}"
    ((FAILED++))
  fi
done

echo ""
echo "Success: ${SUCCESS}/11"
echo "Failed: ${FAILED}/11"
echo ""

if [ $FAILED -eq 0 ]; then
  echo "✓ All 11 images built and pushed successfully!"
else
  echo "⚠ Some images failed to build"
fi
