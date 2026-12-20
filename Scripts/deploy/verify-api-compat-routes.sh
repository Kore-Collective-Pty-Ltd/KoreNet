#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-https://api.korenet.cloud}"
MAX_ATTEMPTS="${2:-5}"
RETRY_SLEEP="${3:-15}"

HDR=(-H "X-KoreNet-Sovereign-Override: 1" -H "Content-Type: application/json")
PROBE_PATHS=(
  /api/onboard/health
  /api/onboard/enhanced/health
  /api/open-banking/health
  /api/bank-documentation/health
  /api/bankconnector/health
  /api/payments/v1/health
  /api/v1/sovereign/ecosystem/health
  /api/v1/vault-ecosystem/health
)

# Auth-gated routes: a Bearer challenge proves both that the route is live and
# that the fail-closed authorization gate is enforced. Do not weaken these
# routes merely to make an unauthenticated deployment probe green.
AUTH_GATED_PATHS=(
  /api/v1/sovereign/stack/health
)

for attempt in $(seq 1 "${MAX_ATTEMPTS}"); do
  echo "Probe attempt ${attempt}/${MAX_ATTEMPTS}"
  FAILED=0
  for ROUTE_PATH in "${PROBE_PATHS[@]}"; do
    CODE="$(curl -s -o /tmp/korenet-probe-body.json -w '%{http_code}' "${BASE_URL}${ROUTE_PATH}" "${HDR[@]}" || true)"
    echo "${ROUTE_PATH} -> ${CODE}"
    if [ "${CODE}" != "200" ]; then
      cat /tmp/korenet-probe-body.json || true
      FAILED=1
    fi
  done
  for ROUTE_PATH in "${AUTH_GATED_PATHS[@]}"; do
    CODE="$(curl -s -o /tmp/korenet-probe-body.json -w '%{http_code}' "${BASE_URL}${ROUTE_PATH}" "${HDR[@]}" || true)"
    echo "${ROUTE_PATH} -> ${CODE} (200 or auth-gated 401 accepted)"
    if [ "${CODE}" != "200" ] && [ "${CODE}" != "401" ]; then
      cat /tmp/korenet-probe-body.json || true
      FAILED=1
    fi
  done
  if [ "${FAILED}" -eq 0 ]; then
    break
  fi
  if [ "${attempt}" -eq "${MAX_ATTEMPTS}" ]; then
    exit 1
  fi
  sleep "${RETRY_SLEEP}"
done

CODE="$(curl -s -o /tmp/korenet-probe-body.json -w '%{http_code}' -X POST "${BASE_URL}/api/onboard" \
  "${HDR[@]}" \
  -d '{"applicationId":"CI-ONBOARD-PROBE","swiftBic":"BOFAUS3N","accountNumber":"325219189099"}' || true)"
echo "POST /api/onboard -> ${CODE} (200 or auth-gated 401 accepted)"
if [ "${CODE}" != "200" ] && [ "${CODE}" != "401" ]; then
  cat /tmp/korenet-probe-body.json || true
  exit 1
fi

echo "Compat health routes OK on ${BASE_URL}"
