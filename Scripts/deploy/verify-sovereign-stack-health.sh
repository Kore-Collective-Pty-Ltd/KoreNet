#!/usr/bin/env bash
set -euo pipefail

# The production vault holds the approved read-only probe identity's bearer token.
token=$(az keyvault secret show --vault-name "${HEALTH_PROBE_VAULT:?}" \
  --name "${HEALTH_PROBE_SECRET:?}" --query value --output tsv --only-show-errors)
if [[ ! "$token" =~ ^[A-Za-z0-9._~+/-]+=*$ ]]; then
  echo "Missing or malformed health probe credential" >&2
  exit 1
fi
body=$(mktemp)
trap 'rm -f "$body"' EXIT
for attempt in 1 2 3 4 5; do
  code=$(printf 'Authorization: Bearer %s\n' "$token" | curl -q -sS \
    --proto '=https' --connect-timeout 5 --max-time 20 --header @- \
    --output "$body" --write-out '%{http_code}' \
    https://api.korenet.cloud/api/v1/sovereign/stack/health) || code=000
  if [[ "$code" == 200 ]] && jq -e '.service == "SovereignGlobalStack" and .success == true and .status == "healthy" and .checks.database == "connected"' "$body" >/dev/null; then
    echo "Authenticated sovereign stack health passed"
    exit 0
  fi
  echo "Sovereign stack health failed on attempt $attempt (HTTP $code)" >&2
  if [[ "$code" == 401 || "$code" == 403 || "$attempt" == 5 ]]; then exit 1; fi
  sleep 15
done
