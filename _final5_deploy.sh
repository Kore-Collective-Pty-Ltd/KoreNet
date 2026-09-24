#!/usr/bin/env bash
set -euo pipefail
declare -A P=( [aei]=AEI [api]=API [dr]=DR [res2]=RES2 [sec]=SEC )
for a in "${!P[@]}"; do
  k="${P[$a]}_LICK_KEY"
  kubectl get secret "omega20-$a-secrets" -n default >/dev/null 2>&1 || \
    kubectl create secret generic "omega20-$a-secrets" -n default --from-literal="$k=$(openssl rand -hex 32)"
done
kubectl apply -f _final5_bootstrap.yaml
echo "=== waiting for rollout ==="
for n in access-intelligence api-contract-intelligence dr-intelligence resilience-intelligence secrets-intelligence; do
  kubectl rollout status "deployment/omega20-$n" -n default --timeout=180s
  kubectl rollout status "deployment/mcp-$n" -n default --timeout=120s
done
echo "=== ROLLOUT COMPLETE ==="
kubectl get deploy -n default -o wide --no-headers | grep -E 'omega20-(access|api-contract|dr|resilience|secrets)|mcp-(access|api-contract|dr|resilience|secrets)' | awk '{print $1"\t"$2}'
