#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

: "${JWT_SECRET:?JWT_SECRET environment variable must be set}"
: "${ABSA_ACCOUNT_NUMBER:?ABSA_ACCOUNT_NUMBER environment variable must be set}"

export KORENET_API_ENDPOINT="${KORENET_API_ENDPOINT:-https://api.korenet.cloud}"
export ABSA_SWIFT_CODE="${ABSA_SWIFT_CODE:-ABSAZAJJ}"
export ABSA_BRANCH_CODE="${ABSA_BRANCH_CODE:-632005}"

printf 'Absa KoreNation integration wrapper\n'
printf 'API endpoint: %s\n' "$KORENET_API_ENDPOINT"
printf 'SWIFT: %s\n' "$ABSA_SWIFT_CODE"
printf 'Branch: %s\n' "$ABSA_BRANCH_CODE"

python3 "$SCRIPT_DIR/pair_absa_vault.py"
