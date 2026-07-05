#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

SUBSCRIPTION_ID="${SUBSCRIPTION_ID:-5ebb02ce-71f3-409b-91d3-e33bd7352b03}"
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
AKS_NAME="${AKS_NAME:-akskoreneet}"
NODEPOOL_NAME="${NODEPOOL_NAME:-nodepool1}"
TARGET_NODES="${TARGET_NODES:-19}"
NAMESPACE="${NAMESPACE:-korenet}"
SCALE_TIMEOUT="${SCALE_TIMEOUT:-300}"

if [[ -n "${AZURE_SERVICE_PRINCIPAL_JSON:-}" ]]; then
  CLIENT_ID=$(jq -r '.clientId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  CLIENT_SECRET=$(jq -r '.clientSecret' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  TENANT_ID=$(jq -r '.tenantId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" >/dev/null
fi
az account set --subscription "$SUBSCRIPTION_ID"

az aks scale --resource-group "$RESOURCE_GROUP" --name "$AKS_NAME" --node-count "$TARGET_NODES" --nodepool-name "$NODEPOOL_NAME"
az aks get-credentials -g "$RESOURCE_GROUP" -n "$AKS_NAME" --overwrite-existing >/dev/null

for i in {1..120}; do
  READY=$(kubectl get nodes --no-headers 2>/dev/null | awk '$2=="Ready"{c++} END{print c+0}')
  if [[ "${READY:-0}" -ge "$TARGET_NODES" ]]; then
    break
  fi
  sleep 10
done

kubectl -n "$NAMESPACE" get hpa >/dev/null 2>&1 || true
for h in $(kubectl -n "$NAMESPACE" get hpa -o name 2>/dev/null || true); do
  kubectl -n "$NAMESPACE" patch "$h" --type merge -p "{\"spec\":{\"minReplicas\":${TARGET_NODES},\"maxReplicas\":${TARGET_NODES}}}" || true
done

for d in $(kubectl -n "$NAMESPACE" get deploy -o name); do
  kubectl -n "$NAMESPACE" scale "$d" --replicas="$TARGET_NODES" || true
done

end=$((SECONDS+SCALE_TIMEOUT))
for d in $(kubectl -n "$NAMESPACE" get deploy -o name); do
  kubectl -n "$NAMESPACE" rollout status "$d" --timeout="${SCALE_TIMEOUT}s" || true
  if (( SECONDS > end )); then
    true
  fi
done

kubectl -n "$NAMESPACE" get deploy -o custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas --no-headers | sort
kubectl -n "$NAMESPACE" get pods -o wide | egrep -i "ImagePullBackOff|CrashLoopBackOff|Pending" || true
