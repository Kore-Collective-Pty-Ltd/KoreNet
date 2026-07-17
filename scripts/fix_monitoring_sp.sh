#!/usr/bin/env bash
set -euo pipefail

RG="${1:-}"; AKS="${2:-}"; LAW_ID="${3:-}"; SUB="${4:-}"
if [[ -z "$RG" || -z "$AKS" || -z "$LAW_ID" || -z "$SUB" ]]; then
  echo "Usage: $0 <RESOURCE_GROUP> <AKS_NAME> <LOG_ANALYTICS_WORKSPACE_RESOURCE_ID> <SUBSCRIPTION_ID>"
  exit 1
fi

echo "Fetching AKS identity info..."
AKS_JSON=$(az aks show -g "$RG" -n "$AKS" -o json)

PRINCIPAL_OBJECT_ID=$(echo "$AKS_JSON" | jq -r '.identityProfile.kubeletidentity.objectId // empty')
PRINCIPAL_CLIENT_ID=$(echo "$AKS_JSON" | jq -r '.identityProfile.kubeletidentity.clientId // empty')
if [[ -n "$PRINCIPAL_OBJECT_ID" ]]; then
  echo "Found kubelet managed identity objectId: $PRINCIPAL_OBJECT_ID"
  echo "Assign 'Monitoring Metrics Publisher' at subscription scope..."
  az role assignment create --assignee-object-id "$PRINCIPAL_OBJECT_ID" --assignee-principal-type ServicePrincipal --role "Monitoring Metrics Publisher" --scope "/subscriptions/$SUB" || true

  echo "Assign 'Log Analytics Contributor' on LAW..."
  az role assignment create --assignee-object-id "$PRINCIPAL_OBJECT_ID" --assignee-principal-type ServicePrincipal --role "Log Analytics Contributor" --scope "$LAW_ID" || true
else
  SP_APP_ID=$(echo "$AKS_JSON" | jq -r '.servicePrincipalProfile.clientId // empty')
  if [[ -n "$SP_APP_ID" ]]; then
    echo "Found AKS service principal clientId: $SP_APP_ID -- resolving objectId..."
    SP_OBJ_ID=$(az ad sp show --id "$SP_APP_ID" --query "id" -o tsv)
    az role assignment create --assignee-object-id "$SP_OBJ_ID" --assignee-principal-type ServicePrincipal --role "Monitoring Metrics Publisher" --scope "/subscriptions/$SUB" || true
    az role assignment create --assignee-object-id "$SP_OBJ_ID" --assignee-principal-type ServicePrincipal --role "Log Analytics Contributor" --scope "$LAW_ID" || true
  else
    echo "No managed identity or SP found for AKS kubelet profile. Exiting."
    exit 1
  fi
fi

echo "Restarting monitoring pods..."
kubectl delete pod -n kube-system -l "agentpool" --ignore-not-found || true
kubectl delete pod -n kube-system -l component=oms-agent --ignore-not-found || true
kubectl delete pod -n kube-system -l rsName=ama-logs --ignore-not-found || true

echo "Done. Validate metrics in Azure Monitor and run 'kubectl top nodes' after a few minutes."
