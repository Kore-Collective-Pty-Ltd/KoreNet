#!/usr/bin/env bash
# FNB emergency payroll go-live: BPM + visibility + health verification.
# Requires: KORE_LICK_HMAC_KEY, Bearer token (or KORENET_ADMIN_PASSWORD for login).
set -euo pipefail

BASE_URL="${BASE_URL:-https://api.korenet.cloud}"
PAYMENT_REF="${1:?payment_reference required}"
BANK_CODE="${2:-FNB}"
AMOUNT="${3:-0}"
CURRENCY="${4:-ZAR}"
ADMIN_USER="${KORENET_ADMIN_USER:-admin}"
ADMIN_PASS="${KORENET_ADMIN_PASSWORD:?KORENET_ADMIN_PASSWORD required}"

echo "=== FNB payroll go-live probe: ${PAYMENT_REF} ==="

TOKEN="$(curl -sf -X POST "${BASE_URL}/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"${ADMIN_USER}\",\"password\":\"${ADMIN_PASS}\"}" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")"

AUTH=(-H "Authorization: Bearer ${TOKEN}" -H "Content-Type: application/json" -H "X-KoreNet-Sovereign-Override: 1")

echo "--- Health ---"
for path in /health /api/unified/health /api/bpm/health /api/v1/bpm/health; do
  code="$(curl -s -o /dev/null -w '%{http_code}' "${BASE_URL}${path}" "${AUTH[@]}" || true)"
  echo "${path} -> ${code}"
done

echo "--- BPM payroll-visibility workflow ---"
curl -sf -X POST "${BASE_URL}/api/bpm/workflows/payroll-visibility" "${AUTH[@]}" \
  -d "{\"payment_reference\":\"${PAYMENT_REF}\",\"bank_code\":\"${BANK_CODE}\",\"amount\":${AMOUNT},\"currency\":\"${CURRENCY}\",\"restore_visibility\":true,\"enable_spendability\":true}" \
  | python3 -m json.tool

echo "--- Unified settlement summary ---"
curl -sf "${BASE_URL}/api/unified/settlement/summary" "${AUTH[@]}" | python3 -m json.tool

echo "--- Customer visibility settlements feed ---"
curl -sf "${BASE_URL}/api/v1/settlements" "${AUTH[@]}" | python3 -m json.tool | head -40

echo "Go-live payroll workflow submitted for ${PAYMENT_REF}"
