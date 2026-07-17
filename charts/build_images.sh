#!/bin/bash

# Build and push images in parallel
services=("korevault-ledger" "korechain-listener" "korechain-api" "reconciliation-cron" "monitoring")

for service in "${services[@]}"; do
  (
    echo "Building $service..."
    cd $service
    docker build -t korenetsacr.azurecr.io/$service:7.7.7 . && \
    docker push korenetsacr.azurecr.io/$service:7.7.7 && \
    echo "✓ $service completed"
  ) &
done

wait
echo "All images built and pushed successfully!"
