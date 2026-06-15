#!/usr/bin/env bash
# Capture Azure DevOps PAT into gitignored .env.local (and optionally Key Vault).
# Never commit the PAT. Do not paste PAT into chat or logs.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_LOCAL="${REPO_ROOT}/.env.local"
KV_NAME="${ADO_PAT_KEYVAULT:-koreconfigsa}"
KV_SECRET="${ADO_PAT_SECRET_NAME:-AZURE-DEVOPS-EXT-PAT}"

echo "Azure DevOps PAT capture (Build: Read & execute)"
echo "Create at: https://dev.azure.com/KoreNet/_usersSettings/tokens"
echo ""

if [[ -n "${AZURE_DEVOPS_EXT_PAT:-}" ]]; then
  PAT="${AZURE_DEVOPS_EXT_PAT}"
  echo "Using AZURE_DEVOPS_EXT_PAT already set in environment."
else
  read -r -s -p "Paste PAT (hidden): " PAT
  echo ""
fi

if [[ -z "${PAT}" ]]; then
  echo "ERROR: Empty PAT." >&2
  exit 1
fi

# Validate PAT (does not print value)
export AZURE_DEVOPS_EXT_PAT="${PAT}"
ORG="${ADO_ORG:-https://dev.azure.com/KoreNet}"
PROJECT="${ADO_PROJECT:-KoreNet}"

if ! command -v az >/dev/null 2>&1; then
  echo "WARN: az not found; skipping PAT validation."
else
  if ! az extension show --name azure-devops >/dev/null 2>&1; then
    az extension add --name azure-devops --yes
  fi
  az devops configure --defaults organization="${ORG}" project="${PROJECT}" >/dev/null
  if ! az devops project show --project "${PROJECT}" >/dev/null 2>&1; then
    echo "ERROR: PAT validation failed (cannot read DevOps project)." >&2
    exit 2
  fi
  echo "PAT validated against ${ORG}/${PROJECT}."
fi

# Write .env.local (merge; preserve other keys)
touch "${ENV_LOCAL}"
chmod 600 "${ENV_LOCAL}"
if grep -q '^AZURE_DEVOPS_EXT_PAT=' "${ENV_LOCAL}" 2>/dev/null; then
  sed -i '/^AZURE_DEVOPS_EXT_PAT=/d' "${ENV_LOCAL}"
fi
printf 'AZURE_DEVOPS_EXT_PAT=%s\n' "${PAT}" >> "${ENV_LOCAL}"
echo "Saved to ${ENV_LOCAL} (gitignored, mode 600)."

# Optional Key Vault upload
if [[ "${CAPTURE_ADO_PAT_TO_KEYVAULT:-}" == "true" ]] && command -v az >/dev/null 2>&1; then
  if az account show >/dev/null 2>&1; then
    az keyvault secret set \
      --vault-name "${KV_NAME}" \
      --name "${KV_SECRET}" \
      --value "${PAT}" \
      --output none
    echo "Stored in Key Vault ${KV_NAME}/${KV_SECRET}."
  else
    echo "WARN: az not logged in; skipped Key Vault upload. Run: az login && CAPTURE_ADO_PAT_TO_KEYVAULT=true $0"
  fi
fi

echo ""
echo "Run deploy trigger:"
echo "  ./Scripts/trigger-ado-go-live-korenet-api.sh"
echo ""
echo "Cursor Cloud Agent: add AZURE_DEVOPS_EXT_PAT as an environment secret (not in repo)."
