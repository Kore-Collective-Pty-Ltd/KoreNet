#!/bin/bash

set -e

VERSION="7.7.7"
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
echo "Building all 11 UFG container images"
echo "Version: ${VERSION}"
echo "Registry: ${REGISTRY}"
echo "Building from repo root"
echo "========================================="
echo ""

build_module() {
  local image_name=$1
  local dir_name=$2
  local tag="${REGISTRY}/${image_name}:${VERSION}"
  
  echo "[${image_name}] Building ${tag}..."
  
  docker build -t ${tag} -f ${dir_name}/Dockerfile.root ${dir_name} > /tmp/build_${image_name}.log 2>&1
  
  if [ $? -eq 0 ]; then
    echo "[${image_name}] ✓ Build successful, pushing..."
    docker push ${tag} >> /tmp/build_${image_name}.log 2>&1
    if [ $? -eq 0 ]; then
      echo "[${image_name}] ✓ Push successful"
      echo "SUCCESS" > /tmp/status_${image_name}.txt
    else
      echo "[${image_name}] ✗ Push failed"
      echo "PUSH_FAILED" > /tmp/status_${image_name}.txt
    fi
  else
    echo "[${image_name}] ✗ Build failed"
    echo "BUILD_FAILED" > /tmp/status_${image_name}.txt
  fi
}

echo "Starting parallel builds..."
echo ""

for module_def in "${MODULES[@]}"; do
  image_name="${module_def%%:*}"
  dir_name="${module_def##*:}"
  build_module ${image_name} ${dir_name} &
done

wait

echo ""
echo "========================================="
echo "Build Summary"
echo "========================================="

for module_def in "${MODULES[@]}"; do
  image_name="${module_def%%:*}"
  status=$(cat /tmp/status_${image_name}.txt 2>/dev/null || echo "UNKNOWN")
  
  if [ "${status}" = "SUCCESS" ]; then
    echo "✓ ${image_name}"
  else
    echo "✗ ${image_name} (${status})"
  fi
done

echo ""
echo "Check individual logs at /tmp/build_*.log"
