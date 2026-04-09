#!/bin/bash

set -e

ACR="korenetsacr.azurecr.io"
VERSION="77.7.7"

SERVICES=(
    "KoreOrchestrator.Module:koreorchestrator"
    "Extensions.Module:extensions"
    "Integrations.Module:integrations"
    "Monitoring.Module:monitoring"
    "Validation.Module:validation"
    "SmartContracts.Module:smartcontracts"
    "AzureAIFoundry.Module:azureaifoundry"
)

echo "======================================"
echo "Building 7 Enhancement Service Images"
echo "Version: $VERSION"
echo "======================================"

# Login to ACR
az acr login --name korenetsacr

# Build all images in parallel
for svc in "${SERVICES[@]}"; do
    DIR=$(echo $svc | cut -d: -f1)
    NAME=$(echo $svc | cut -d: -f2)
    
    echo "Building $NAME from $DIR..."
    (
        cd "$DIR"
        docker build -t "$ACR/$NAME:$VERSION" -t "$ACR/$NAME:latest" . &
    )
done

# Wait for all builds to complete
wait

echo ""
echo "======================================"
echo "Pushing All Images to ACR"
echo "======================================"

# Push all images in parallel
for svc in "${SERVICES[@]}"; do
    NAME=$(echo $svc | cut -d: -f2)
    
    echo "Pushing $NAME:$VERSION..."
    docker push "$ACR/$NAME:$VERSION" &
    docker push "$ACR/$NAME:latest" &
done

# Wait for all pushes
wait

echo ""
echo "======================================"
echo "✅ All 7 Images Built and Pushed!"
echo "======================================"

# List images
echo ""
echo "Pushed images:"
for svc in "${SERVICES[@]}"; do
    NAME=$(echo $svc | cut -d: -f2)
    echo "  - $ACR/$NAME:$VERSION"
done
