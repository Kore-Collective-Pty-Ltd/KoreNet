#!/usr/bin/env bash
# Read-only identity and Dev Box diagnostic. Uses existing Azure CLI user session.
set -euo pipefail
export AZURE_CORE_COLLECT_TELEMETRY=no
export AZURE_EXTENSION_USE_DYNAMIC_INSTALL=no
command -v az >/dev/null || { echo "Azure CLI unavailable" >&2; exit 2; }
: "${EXPECTED_TENANT_ID:?Set EXPECTED_TENANT_ID to the approved Entra tenant GUID}"
: "${EXPECTED_USER_OBJECT_ID:?Set EXPECTED_USER_OBJECT_ID to the intended operator object GUID}"
: "${AZURE_SUBSCRIPTION_ID:?Set AZURE_SUBSCRIPTION_ID to the approved subscription GUID}"
tenant="$(az account show --subscription "$AZURE_SUBSCRIPTION_ID" --query tenantId -o tsv --only-show-errors)"
[[ "${tenant,,}" == "${EXPECTED_TENANT_ID,,}" ]] || { echo "Tenant mismatch; stopping" >&2; exit 3; }
oid="$(az ad signed-in-user show --query id -o tsv --only-show-errors)"
[[ "${oid,,}" == "${EXPECTED_USER_OBJECT_ID,,}" ]] || { echo "Signed-in operator mismatch; stopping" >&2; exit 3; }
az account show --subscription "$AZURE_SUBSCRIPTION_ID" --query '{tenantId:tenantId,subscription:id,state:state}' -o json --only-show-errors
az ad signed-in-user show --query '{id:id,userPrincipalName:userPrincipalName,accountEnabled:accountEnabled}' -o json --only-show-errors
az resource list --subscription "$AZURE_SUBSCRIPTION_ID" --resource-type Microsoft.DevCenter/projects --query '[].{name:name,resourceGroup:resourceGroup,location:location}' -o json --only-show-errors
az resource list --subscription "$AZURE_SUBSCRIPTION_ID" --resource-type Microsoft.ContainerService/managedClusters --query '[].{name:name,resourceGroup:resourceGroup,location:location}' -o json --only-show-errors
if [[ -n "${DEV_CENTER_ENDPOINT:-}" || -n "${DEV_CENTER_PROJECT:-}" ]]; then
  : "${DEV_CENTER_ENDPOINT:?Both endpoint and project required}"
  : "${DEV_CENTER_PROJECT:?Both endpoint and project required}"
  [[ "$DEV_CENTER_ENDPOINT" =~ ^https://[a-zA-Z0-9.-]+\.devcenter\.azure\.com/?$ ]] || { echo "Unapproved Dev Center endpoint format" >&2; exit 3; }
  az extension show --name devcenter --only-show-errors >/dev/null || { echo "Dev Center extension missing; use approved installation process" >&2; exit 4; }
  az devcenter dev dev-box list --endpoint "$DEV_CENTER_ENDPOINT" --project-name "$DEV_CENTER_PROJECT" --user-id "$oid" --query '[].{name:name,provisioningState:provisioningState,powerState:powerState}' -o json --only-show-errors
else
  echo "Dev Box user inventory not checked: supply approved DEV_CENTER_ENDPOINT and DEV_CENTER_PROJECT" >&2
fi
echo "Read-only checks completed; sign-in logs, conditional access, RDP and execution entitlements require separate evidence."
