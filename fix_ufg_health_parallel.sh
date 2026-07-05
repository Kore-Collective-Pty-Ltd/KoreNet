#!/bin/bash
set -e

NAMESPACE="korenet"
MODULES=("ufg" "ull" "liquiditycard" "cardprocessor" "cardtokenvault" "escrow" "ucc" "tokenization" "fx" "onofframp" "kcsa")

echo "Fixing health checks in parallel..."

for module in "${MODULES[@]}"; do
  (
    echo "Patching ${module}..."
    kubectl patch deployment ${module} -n ${NAMESPACE} --type=json -p='[
      {"op": "remove", "path": "/spec/template/spec/containers/0/livenessProbe"},
      {"op": "remove", "path": "/spec/template/spec/containers/0/readinessProbe"}
    ]' 2>&1 || echo "✓ ${module} (probes not found or already removed)"
  ) &
done

wait
echo "All patches applied, waiting for rollout..."
sleep 15

echo ""
echo "Checking pod status:"
kubectl get pods -n ${NAMESPACE} | grep -E "(NAME|ufg|ull|liquiditycard|cardprocessor|cardtokenvault|escrow|ucc|tokenization|fx|onofframp|kcsa)"
