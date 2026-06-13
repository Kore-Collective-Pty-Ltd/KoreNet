#!/bin/bash
set -euo pipefail

PHONE_NUMBER=""
VAULT_ID=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --phone-number)
      PHONE_NUMBER="$2"; shift 2 ;;
    --vault-id)
      VAULT_ID="$2"; shift 2 ;;
    *)
      echo "Unknown argument: $1"; exit 1 ;;
  esac
done

if [[ -z "$PHONE_NUMBER" || -z "$VAULT_ID" ]]; then
  echo "Usage: $0 --phone-number <number> --vault-id <vault-id>"
  exit 1
fi

echo "Capitec mobile activation request captured"
echo "Phone: $PHONE_NUMBER"
echo "Vault: $VAULT_ID"
echo "Status: queued for secure activation workflow"
