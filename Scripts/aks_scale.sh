#!/usr/bin/env bash
set -euo pipefail

RG="${1:-}"; AKS="${2:-}"; POOL="${3:-}"; COUNT="${4:-}"
if [[ -z "$RG" || -z "$AKS" || -z "$POOL" || -z "$COUNT" ]]; then
  echo "Usage: $0 <RESOURCE_GROUP> <AKS_NAME> <NODEPOOL> <COUNT>"
  exit 1
fi

echo "Scaling nodepool '$POOL' to $COUNT..."
az aks nodepool scale -g "$RG" --cluster-name "$AKS" -n "$POOL" --node-count "$COUNT" --no-wait
echo "Triggered scale; polling current node count..."
sleep 10
az aks nodepool show -g "$RG" --cluster-name "$AKS" -n "$POOL" --query "{name:name, count:count, powerState:powerState.code}" -o table
echo "Note: verify pod scheduling and wait for new nodes to be Ready with: kubectl get nodes"
