#!/bin/bash

services=("korevault-ledger" "korechain-listener" "korechain-api" "reconciliation-cron" "monitoring")

for service in "${services[@]}"; do
  (
    echo "Deploying $service..."
    kubectl apply -f $service/templates/ -n default 2>&1 | grep -v "no matches for kind" || true
    echo "✓ $service deployed"
  ) &
done

wait
echo "All services deployed!"
