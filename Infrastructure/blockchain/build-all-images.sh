#!/bin/bash
set -e

REGISTRY="korenetsacr.azurecr.io"
TAG="7.7.7"

echo "Building all universal infrastructure images with tag $TAG..."

# Build universal-validator
echo "Building universal-validator..."
docker build -f Dockerfile.universal-validator -t $REGISTRY/universal-validator:$TAG . &
PID1=$!

# Build universal-services
echo "Building universal-services..."
docker build -f Dockerfile.universal-services -t $REGISTRY/universal-services:$TAG . &
PID2=$!

# Build universal-node
echo "Building universal-node..."
docker build -f Dockerfile.universal-node -t $REGISTRY/universal-node:$TAG . &
PID3=$!

# Build universal-core
echo "Building universal-core..."
docker build -f Dockerfile.universal-core -t $REGISTRY/universal-core:$TAG . &
PID4=$!

# Build global-mesh
echo "Building global-mesh..."
docker build -f Dockerfile.global-mesh -t $REGISTRY/global-mesh:$TAG . &
PID5=$!

# Build infinity-mesh
echo "Building infinity-mesh..."
docker build -f Dockerfile.infinity-mesh -t $REGISTRY/infinity-mesh:$TAG . &
PID6=$!

# Build satellite-network
echo "Building satellite-network..."
docker build -f Dockerfile.satellite-network -t $REGISTRY/satellite-network:$TAG . &
PID7=$!

# Wait for all builds to complete
echo "Waiting for all builds to complete..."
wait $PID1 && echo "✓ universal-validator built" || echo "✗ universal-validator failed"
wait $PID2 && echo "✓ universal-services built" || echo "✗ universal-services failed"
wait $PID3 && echo "✓ universal-node built" || echo "✗ universal-node failed"
wait $PID4 && echo "✓ universal-core built" || echo "✗ universal-core failed"
wait $PID5 && echo "✓ global-mesh built" || echo "✗ global-mesh failed"
wait $PID6 && echo "✓ infinity-mesh built" || echo "✗ infinity-mesh failed"
wait $PID7 && echo "✓ satellite-network built" || echo "✗ satellite-network failed"

echo "All builds completed!"
