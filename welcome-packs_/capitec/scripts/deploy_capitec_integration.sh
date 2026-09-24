#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

: "${JWT_SECRET:?JWT_SECRET environment variable must be set}"
: "${CAPITEC_ACCOUNT_NUMBER:?CAPITEC_ACCOUNT_NUMBER environment variable must be set}"

export KORENET_API_ENDPOINT="${KORENET_API_ENDPOINT:-https://api.korenet.cloud}"
export CAPITEC_SWIFT_CODE="${CAPITEC_SWIFT_CODE:-CABLZAJJ}"
export CAPITEC_BRANCH_CODE="${CAPITEC_BRANCH_CODE:-470010}"

printf 'Capitec KoreNation integration wrapper\n'
printf 'API endpoint: %s\n' "$KORENET_API_ENDPOINT"
printf 'SWIFT: %s\n' "$CAPITEC_SWIFT_CODE"
printf 'Branch: %s\n' "$CAPITEC_BRANCH_CODE"

python3 "$SCRIPT_DIR/pair_capitec_master_vault.py"
