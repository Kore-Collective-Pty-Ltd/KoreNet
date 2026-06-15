#!/usr/bin/env bash
# Load AZURE_DEVOPS_EXT_PAT without echoing it. Sources (in order):
#   1. Already exported AZURE_DEVOPS_EXT_PAT
#   2. Repo-root .env.local (AZURE_DEVOPS_EXT_PAT=...)
#   3. Azure Key Vault koreconfigsa secret AZURE-DEVOPS-EXT-PAT (requires az login)
set -euo pipefail

if [[ -n "${AZURE_DEVOPS_EXT_PAT:-}" ]]; then
  return 0 2>/dev/null || exit 0
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_LOCAL="${REPO_ROOT}/.env.local"

if [[ -f "${ENV_LOCAL}" ]]; then
  # shellcheck disable=SC1090
  set -a
  source "${ENV_LOCAL}"
  set +a
  if [[ -n "${AZURE_DEVOPS_EXT_PAT:-}" ]]; then
    export AZURE_DEVOPS_EXT_PAT
    return 0 2>/dev/null || exit 0
  fi
fi

KV_NAME="${ADO_PAT_KEYVAULT:-koreconfigsa}"
KV_SECRET="${ADO_PAT_SECRET_NAME:-AZURE-DEVOPS-EXT-PAT}"

if command -v az >/dev/null 2>&1 && az account show >/dev/null 2>&1; then
  PAT="$(az keyvault secret show \
    --vault-name "${KV_NAME}" \
    --name "${KV_SECRET}" \
    --query value -o tsv 2>/dev/null || true)"
  if [[ -n "${PAT}" ]]; then
    export AZURE_DEVOPS_EXT_PAT="${PAT}"
    return 0 2>/dev/null || exit 0
  fi
fi

return 1 2>/dev/null || exit 1
