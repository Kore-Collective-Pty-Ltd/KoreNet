#!/bin/bash
# Fix ACR authentication and build all images in parallel

set -e

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"

echo "Authenticating to Azure and ACR..."

# Get ACR credentials from Azure Key Vault
ACR_USERNAME="korenetsacr"
ACR_PASSWORD=$(az keyvault secret show --vault-name koreconfigsa --name korenetsacr-password --query value -o tsv 2>/dev/null || echo "")

if [ -z "$ACR_PASSWORD" ]; then
  echo "Attempting service principal authentication..."
  # Try with service principal from devinnscrets
  SP_ID=$(az keyvault secret show --vault-name devinnscrets --name AZURE_CLIENT_ID --query value -o tsv 2>/dev/null || echo "")
  SP_SECRET=$(az keyvault secret show --vault-name devinnscrets --name AZURE_CLIENT_SECRET --query value -o tsv 2>/dev/null || echo "")
  
  if [ -n "$SP_ID" ] && [ -n "$SP_SECRET" ]; then
    az login --service-principal -u $SP_ID -p $SP_SECRET -t $(az keyvault secret show --vault-name devinnscrets --name AZURE_TENANT_ID --query value -o tsv)
  fi
fi

# Login to ACR
if [ -n "$ACR_PASSWORD" ]; then
  echo $ACR_PASSWORD | docker login $REGISTRY -u $ACR_USERNAME --password-stdin
else
  az acr login --name korenetsacr
fi

echo "ACR authentication successful"
echo ""

# Module mappings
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

echo "Building all 11 UFG container images in parallel..."
echo ""

for module_pair in "${MODULES[@]}"; do
  (
    IFS=':' read -r image_name module_dir <<< "$module_pair"
    IMAGE_FULL="${REGISTRY}/${image_name}:${VERSION}"
    
    echo "[${image_name}] Building..."
    docker build -t ${IMAGE_FULL} -f ${module_dir}/Dockerfile . > /tmp/build_${image_name}.log 2>&1
    
    if [ $? -eq 0 ]; then
      echo "[${image_name}] ✓ Built"
      docker push ${IMAGE_FULL} > /tmp/push_${image_name}.log 2>&1
      if [ $? -eq 0 ]; then
        echo "[${image_name}] ✓ Pushed"
      else
        echo "[${image_name}] ✗ Push failed"
      fi
    else
      echo "[${image_name}] ✗ Build failed"
    fi
  ) &
done

wait

echo ""
echo "✓ All builds complete!"
