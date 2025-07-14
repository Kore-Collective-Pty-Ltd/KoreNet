#!/bin/bash


set -e

echo "🚀 KoreNet Enterprise Startup - Livinci Codex Compliant"
echo "======================================================="

sleep 3

if [ "$1" = "--build" ]; then
    echo "🐳 Building Docker images..."
    ./Infrastructure/helm/build-images.sh
fi

./Infrastructure/helm/deploy-umbrella.sh
