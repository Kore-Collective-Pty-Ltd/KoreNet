#!/usr/bin/env bash
# G-P0-012 — Key Vault audit logging, declared as code.
#
# Wires an AuditEvent diagnostic setting named "korenet-tenant-audit" on every
# Key Vault in the subscription to the central audit workspace
# korenet-kv (korenetprod, 365-day retention; proven ingestion pipeline). Idempotent: a vault
# already carrying the setting is skipped. Re-run after any new vault is created.
#
# Usage:  ./enable-keyvault-audit.sh [--subscription <id>]
# Verify: ./enable-keyvault-audit.sh --verify
set -euo pipefail

SUBSCRIPTION=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --subscription) SUBSCRIPTION="$2"; shift 2 ;;
    --verify) VERIFY=1; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[[ -n "$SUBSCRIPTION" ]] && az account set --subscription "$SUBSCRIPTION"

WS_NAME="korenet-kv"
WS_RG="korenetprod"
SETTING_NAME="korenet-tenant-audit"
WS_ID="$(az monitor log-analytics workspace show -g "$WS_RG" -n "$WS_NAME" --query id -o tsv)"

missing=0
for VAULT_ID in $(az keyvault list --query '[].id' -o tsv); do
  VAULT_NAME="${VAULT_ID##*/}"
  HAVE="$(az monitor diagnostic-settings list --resource "$VAULT_ID" \
      --query "value[?name=='$SETTING_NAME'] | length(@)" -o tsv 2>/dev/null || echo 0)"
  if [[ "${VERIFY:-0}" == "1" ]]; then
    if [[ "$HAVE" == "0" ]]; then echo "MISSING  $VAULT_NAME"; missing=$((missing+1)); else echo "PRESENT  $VAULT_NAME"; fi
    continue
  fi
  [[ "$HAVE" != "0" ]] && { echo "SKIP     $VAULT_NAME (already wired)"; continue; }
  az monitor diagnostic-settings create \
    --name "$SETTING_NAME" \
    --resource "$VAULT_ID" \
    --workspace "$WS_ID" \
    --logs '[{"category":"AuditEvent","enabled":true}]' \
    -o none \
    && echo "WIRED    $VAULT_NAME" \
    || echo "FAILED   $VAULT_NAME" >&2
done
[[ "${VERIFY:-0}" == "1" ]] && { echo "missing=$missing"; exit "$missing"; }
echo "done"
