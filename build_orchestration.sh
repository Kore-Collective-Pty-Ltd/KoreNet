#!/bin/bash
set -e

echo "Building Enterprise.Orchestration.Module container image..."

# Build from root context to include Common.Fabric
docker build \
  -f Enterprise.Orchestration.Module/Dockerfile \
  -t korenetsacr.azurecr.io/enterprise-orchestration:7.7.7 \
  .

echo "Pushing image to ACR..."
docker push korenetsacr.azurecr.io/enterprise-orchestration:7.7.7

echo "Build and push complete!"
