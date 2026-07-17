#!/bin/bash
set -e

IMAGES=(
    "korenetsacr.azurecr.io/koreorchestrator:7.7.7"
    "korenetsacr.azurecr.io/extensions:7.7.7"
    "korenetsacr.azurecr.io/integrations:7.7.7"
    "korenetsacr.azurecr.io/monitoring:7.7.7"
    "korenetsacr.azurecr.io/validation:7.7.7"
    "korenetsacr.azurecr.io/smartcontracts:7.7.7"
    "korenetsacr.azurecr.io/azureaifoundry:7.7.7"
)

echo "Pushing 7 images to ACR in parallel..."
for img in "${IMAGES[@]}"; do
    docker push "$img" &
    docker push "${img%:*}:latest" &
done

# Wait for all pushes to complete
wait

echo ""
echo "✅ All 7 images successfully pushed!"
echo "Ready for deployment to AKS!"
