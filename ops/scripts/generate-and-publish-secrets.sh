#!/usr/bin/env bash
set -euo pipefail

RG="${RG:-korenet-prod}"
NS="${NS:-korenet-prod}"
KV_SECRETS="${KV_SECRETS:-koreconfigsa}"
APP="${APP:-korenetapi-prod}"

if ! command -v az >/dev/null 2>&1; then
  echo "Azure CLI not found" >&2
  exit 1
fi
if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl not found" >&2
  exit 1
fi
if ! az account show >/dev/null 2>&1; then
  echo "Azure CLI not logged in. Run: az login --service-principal -u <APP_ID> -p <PASSWORD> --tenant <TENANT>" >&2
  exit 1
fi

SENTINEL_BEARER="${SENTINEL_BEARER:-}"
if [[ -z "${SENTINEL_BEARER}" ]]; then
  SENTINEL_BEARER="$(openssl rand -base64 48)"
fi

echo "Storing SENTINEL_BEARER in Key Vault: ${KV_SECRETS} (stored as SENTINEL-BEARER due to KV naming rules)"
az keyvault secret set --vault-name "${KV_SECRETS}" --name "SENTINEL-BEARER" --value "${SENTINEL_BEARER}" >/dev/null

echo "Creating/Updating k8s secret in namespace ${NS}"
kubectl -n "${NS}" create secret generic sentinel-secrets \
  --from-literal=SENTINEL_BEARER="${SENTINEL_BEARER}" \
  --dry-run=client -o yaml | kubectl apply -f -

if [[ -f "./ops/scripts/set-appservice-settings.sh" ]]; then
  echo "Updating App Service settings to reference Key Vault secrets"
  RG="${RG}" APP="${APP}" KV="${KV_SECRETS}" ./ops/scripts/set-appservice-settings.sh
else
  echo "App Service settings script not found; skipping"
fi

echo "Done. Verify:"
echo " - az keyvault secret show --vault-name ${KV_SECRETS} --name SENTINEL_BEARER"
echo " - kubectl -n ${NS} get secret sentinel-secrets -o yaml | grep SENTINEL_BEARER -n"
