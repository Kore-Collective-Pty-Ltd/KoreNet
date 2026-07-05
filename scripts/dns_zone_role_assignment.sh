#!/usr/bin/env bash
set -euo pipefail
SUB="$1"; DNS_RG="$2"; ZONE="$3"; ID="$4"

if [[ -z "$SUB" || -z "$DNS_RG" || -z "$ZONE" || -z "$ID" ]]; then
  echo "Usage: $0 <SUBSCRIPTION_ID> <DNS_ZONE_RG> <DNS_ZONE_NAME> <IDENTITY_CLIENT_ID_OR_APPID>"
  exit 1
fi

SCOPE="/subscriptions/${SUB}/resourceGroups/${DNS_RG}/providers/Microsoft.Network/dnszones/${ZONE}"
echo "Resolving assignee object id for '${ID}'..."
OBJ_ID=""
OBJ_ID=$(az identity list --query "[?clientId=='${ID}'].id | [0]" -o tsv 2>/dev/null || true)
if [[ -n "$OBJ_ID" ]]; then
  PRINCIPAL_ID=$(az identity show --ids "$OBJ_ID" --query "principalId" -o tsv)
else
  PRINCIPAL_ID=$(az ad sp show --id "$ID" --query "id" -o tsv 2>/dev/null || true)
fi

if [[ -z "$PRINCIPAL_ID" ]]; then
  echo "Could not resolve principal id for $ID. Exiting."
  exit 1
fi

echo "Assigning 'DNS Zone Contributor' to principal $PRINCIPAL_ID on scope $SCOPE"
az role assignment create --assignee-object-id "$PRINCIPAL_ID" --assignee-principal-type ServicePrincipal --role "DNS Zone Contributor" --scope "$SCOPE" || true
echo "Done."
