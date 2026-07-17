#!/bin/bash
set -euo pipefail

API_ENDPOINT="${KORENET_API_ENDPOINT:-https://api.korenet.cloud}"

printf 'Configuring Capitec card profile defaults (KoreNation baseline)\n'
printf 'API endpoint: %s\n' "$API_ENDPOINT"
printf 'Note: card issuance occurs via pair_capitec_master_vault.py and API calls in README.\n'

exit 0
