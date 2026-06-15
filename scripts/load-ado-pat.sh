#!/usr/bin/env bash
# Load AZURE_DEVOPS_EXT_PAT without echoing it. Sources (in order):
#   1. AZURE_DEVOPS_EXT_PAT (or alias ADO_PAT / AZURE_DEVOPS_PAT)
#   2. Cursor runtime secrets listed in CLOUD_AGENT_INJECTED_SECRET_NAMES
#   3. Repo-root .env.local
#   4. Key Vault koreconfigsa / AZURE-DEVOPS-EXT-PAT (requires az login)
set -euo pipefail

_normalize_pat_aliases() {
  if [[ -z "${AZURE_DEVOPS_EXT_PAT:-}" ]]; then
    AZURE_DEVOPS_EXT_PAT="${ADO_PAT:-${AZURE_DEVOPS_PAT:-}}"
  fi
  if [[ -n "${AZURE_DEVOPS_EXT_PAT:-}" ]]; then
    export AZURE_DEVOPS_EXT_PAT
  fi
}

_normalize_pat_aliases
if [[ -n "${AZURE_DEVOPS_EXT_PAT:-}" ]]; then
  return 0 2>/dev/null || exit 0
fi

if [[ -n "${CLOUD_AGENT_INJECTED_SECRET_NAMES:-}" ]]; then
  IFS=',' read -ra _secret_names <<< "${CLOUD_AGENT_INJECTED_SECRET_NAMES}"
  for _name in "${_secret_names[@]}"; do
    _name="${_name// /}"
    [[ -z "${_name}" ]] && continue
    _val="${!_name:-}"
    if [[ -n "${_val}" ]]; then
      case "${_name}" in
        AZURE_DEVOPS_EXT_PAT|ADO_PAT|AZURE_DEVOPS_PAT|AZURE_DEVOPS_PAT_TOKEN)
          export AZURE_DEVOPS_EXT_PAT="${_val}"
          return 0 2>/dev/null || exit 0
          ;;
      esac
    fi
  done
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
