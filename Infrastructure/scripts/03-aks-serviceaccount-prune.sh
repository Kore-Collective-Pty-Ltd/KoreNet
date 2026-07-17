#!/usr/bin/env bash
# 03-aks-serviceaccount-prune.sh
# Reviews Kubernetes service accounts, roles and rolebindings for KoreNet clusters.
# Requires: kubectl context pointed at the correct AKS cluster.

set -euo pipefail

NAMESPACES=("default" "korenet" "fabric-core" "sentinel" "payments" "korevault")

for ns in "${NAMESPACES[@]}"; do
  echo "=== Namespace: $ns ==="
  kubectl get serviceaccounts -n "$ns"
  kubectl get roles,rolebindings -n "$ns"
  echo
done

echo "Review the above output and explicitly delete only unused/legacy accounts, e.g.:"
echo "  kubectl delete serviceaccount <name> -n <namespace>"
