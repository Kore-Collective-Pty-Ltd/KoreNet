#!/usr/bin/env bash
set -euo pipefail
kubectl get secret omega20-res-secrets -n default >/dev/null 2>&1 || \
  kubectl create secret generic omega20-res-secrets -n default --from-literal=RES_LICK_KEY="$(openssl rand -hex 32)"
kubectl get secret omega20-sci-secrets -n default >/dev/null 2>&1 || \
  kubectl create secret generic omega20-sci-secrets -n default --from-literal=SCI_LICK_KEY="$(openssl rand -hex 32)"
kubectl apply -f _rs_bootstrap.yaml
echo "=== waiting for rollout ==="
kubectl rollout status deployment/omega20-residency-intelligence -n default --timeout=180s
kubectl rollout status deployment/mcp-residency-intelligence -n default --timeout=120s
kubectl rollout status deployment/omega20-supplychain-intelligence -n default --timeout=180s
kubectl rollout status deployment/mcp-supplychain-intelligence -n default --timeout=120s
echo "=== ROLLOUT COMPLETE ==="
kubectl get deploy omega20-residency-intelligence mcp-residency-intelligence omega20-supplychain-intelligence mcp-supplychain-intelligence -n default --no-headers
