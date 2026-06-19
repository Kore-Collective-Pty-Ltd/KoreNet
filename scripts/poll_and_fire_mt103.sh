#!/usr/bin/env bash
set -euo pipefail

API_DOMAIN="${API_DOMAIN:-https://api.korenet.cloud}"
CHECK_PATH="${CHECK_PATH:-/}"
SLEEP_SECONDS="${SLEEP_SECONDS:-10}"

: "${VAULT_ID:?}"
: "${AMOUNT:?}"
: "${CURRENCY:?}"
: "${PURPOSE:?}"
: "${BEN_NAME:?}"
: "${BEN_ADDR1:?}"
: "${BEN_ADDR2:?}"
: "${BEN_CITY:?}"
: "${BEN_POSTAL:?}"
: "${BEN_COUNTRY:?}"
: "${CAPITEC_ACCOUNT:?}"
: "${TOKEN:?}"

attempt=0
while :; do
  attempt=$((attempt+1))
  code="$(curl -sS -o /dev/null -w "%{http_code}" "${API_DOMAIN}${CHECK_PATH}" || echo 000)"
  if [ "$code" != "503" ] && [ "$code" != "000" ] && [ "$code" != "404" ]; then
    API_BASE="$API_DOMAIN" \
    VAULT_ID="$VAULT_ID" AMOUNT="$AMOUNT" CURRENCY="$CURRENCY" PURPOSE="$PURPOSE" \
    BEN_NAME="$BEN_NAME" BEN_ADDR1="$BEN_ADDR1" BEN_ADDR2="$BEN_ADDR2" \
    BEN_CITY="$BEN_CITY" BEN_POSTAL="$BEN_POSTAL" BEN_COUNTRY="$BEN_COUNTRY" \
    CAPITEC_ACCOUNT="$CAPITEC_ACCOUNT" TOKEN="$TOKEN" \
    bash "$(dirname "$0")/run_capitec_mt103.sh"
    exit 0
  fi
  sleep "$SLEEP_SECONDS"
done
