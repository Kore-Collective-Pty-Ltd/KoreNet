#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

: "${JWT_SECRET:?JWT_SECRET environment variable must be set}"
: "${STANBIC_BANK_UGANDA_ACCOUNT_NUMBER:?STANBIC_BANK_UGANDA_ACCOUNT_NUMBER environment variable must be set}"

export KORENET_API_ENDPOINT="${KORENET_API_ENDPOINT:-https://api.korenet.cloud}"
export STANBIC_BANK_UGANDA_SWIFT_CODE="${STANBIC_BANK_UGANDA_SWIFT_CODE:-SBICUGKX}"
export STANBIC_BANK_UGANDA_BRANCH_CODE="${STANBIC_BANK_UGANDA_BRANCH_CODE:-000230}"

printf 'Stanbic Bank Uganda integration wrapper\n'
printf 'API endpoint: %s\n' "$KORENET_API_ENDPOINT"
printf 'SWIFT: %s\n' "$STANBIC_BANK_UGANDA_SWIFT_CODE"
printf 'Branch: %s\n' "$STANBIC_BANK_UGANDA_BRANCH_CODE"

python3 "$SCRIPT_DIR/pair_stanbic_bank_uganda_vault.py"
