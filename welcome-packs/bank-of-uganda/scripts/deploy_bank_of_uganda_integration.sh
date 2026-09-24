#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

: "${JWT_SECRET:?JWT_SECRET environment variable must be set}"
: "${BANK_OF_UGANDA_ACCOUNT_NUMBER:?BANK_OF_UGANDA_ACCOUNT_NUMBER environment variable must be set}"

export KORENET_API_ENDPOINT="${KORENET_API_ENDPOINT:-https://api.korenet.cloud}"
export BANK_OF_UGANDA_SWIFT_CODE="${BANK_OF_UGANDA_SWIFT_CODE:-UGBAUGKA}"
export BANK_OF_UGANDA_BRANCH_CODE="${BANK_OF_UGANDA_BRANCH_CODE:-000001}"

printf 'Bank of Uganda integration wrapper\n'
printf 'API endpoint: %s\n' "$KORENET_API_ENDPOINT"
printf 'SWIFT: %s\n' "$BANK_OF_UGANDA_SWIFT_CODE"
printf 'Branch: %s\n' "$BANK_OF_UGANDA_BRANCH_CODE"

python3 "$SCRIPT_DIR/pair_bank_of_uganda_vault.py"
