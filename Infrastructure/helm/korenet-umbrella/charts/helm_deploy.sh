#!/bin/bash

services=("korevault-ledger" "korechain-listener" "korechain-api" "reconciliation-cron" "monitoring")

for service in "${services[@]}"; do
  (
    echo "Deploying $service with Helm..."
    helm upgrade --install $service ./$service \
      --namespace default \
      --create-namespace \
      --wait --timeout 5m
    echo "✓ $service deployed"
  ) &
done

wait
echo "All services deployed successfully!"
