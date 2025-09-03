#!/usr/bin/env bash
set -euo pipefail

VAULT_NAME="${VAULT_NAME:-koreconfigsa}"
SECRET_TOKEN_NAME="${SECRET_TOKEN_NAME:-JWT-API-Key}"
SECRET_HMAC_NAME="${SECRET_HMAC_NAME:-KORE_LICK_HMAC_KEY}"
SECRET_API_URL_NAME="${SECRET_API_URL_NAME:-KORE_LICK_API_URL}"

have_az="false"
if command -v az >/dev/null 2>&1; then
  have_az="true"
fi

if [ -z "${API_BASE:-}" ] && [ "$have_az" = "true" ]; then
  API_BASE="$(az keyvault secret show --vault-name "${VAULT_NAME}" --name "${SECRET_API_URL_NAME}" --query value -o tsv 2>/dev/null || true)"
fi
API_BASE="${API_BASE:-https://api.korenet.cloud}"
API_PATH="${API_PATH:-/api/transfer/capitec-transfer}"

if [ -z "${TOKEN:-}" ] && [ "$have_az" = "true" ]; then
  TOKEN="$(az keyvault secret show --vault-name "${VAULT_NAME}" --name "${SECRET_TOKEN_NAME}" --query value -o tsv 2>/dev/null || true)"
fi
if [ -z "${TOKEN:-}" ]; then
  echo "TOKEN env var required"; exit 1
fi

VAULT_ID="${VAULT_ID:-151225/01-02-ZAR-A1B2-C3D4-E5F6789012AB}"
AMOUNT="${AMOUNT:-10000}"
CURRENCY="${CURRENCY:-ZAR}"
PURPOSE="${PURPOSE:-loan}"

BEN_NAME="${BEN_NAME:-Bryan Wayne Maiden}"
BEN_ADDR1="${BEN_ADDR1:-169 Trichardts Road}"
BEN_ADDR2="${BEN_ADDR2:-Parkrand}"
BEN_CITY="${BEN_CITY:-Boksburg}"
BEN_POSTAL="${BEN_POSTAL:-1459}"
BEN_COUNTRY="${BEN_COUNTRY:-ZA}"

CAPITEC_ACCOUNT="${CAPITEC_ACCOUNT:-1560706447}"

APPROVED_EXECUTION="${APPROVED_EXECUTION:-true}"
DRY_RUN="${DRY_RUN:-false}"

REQ_BODY="$(python3 - <<PY
import json, os, sys
body = {
  "vaultId": os.environ.get("VAULT_ID"),
  "amount": float(os.environ.get("AMOUNT","0")),
  "currency": os.environ.get("CURRENCY"),
  "purpose": os.environ.get("PURPOSE"),
  "beneficiary": {
    "name": os.environ.get("BEN_NAME"),
    "addressLine1": os.environ.get("BEN_ADDR1"),
    "addressLine2": os.environ.get("BEN_ADDR2"),
    "city": os.environ.get("BEN_CITY"),
    "postalCode": os.environ.get("BEN_POSTAL"),
    "country": os.environ.get("BEN_COUNTRY")
  },
  "bank": {
    "name": "Capitec Bank",
    "swift": "CABLZAJJ",
    "accountNumber": os.environ.get("CAPITEC_ACCOUNT")
  },
  "signers": ["General Benjii","BW Maiden"],
  "approvedExecution": os.environ.get("APPROVED_EXECUTION","true").lower() == "true",
  "dryRun": os.environ.get("DRY_RUN","false").lower() == "true"
}
sys.stdout.write(json.dumps(body, separators=(",",":")))
PY
)"

ts_header=""
sig_header=""
if [ "${USE_LICK_HMAC:-1}" != "0" ]; then
  if [ -z "${LICK_HMAC_KEY:-}" ] && [ "$have_az" = "true" ]; then
    LICK_HMAC_KEY="$(az keyvault secret show --vault-name "${VAULT_NAME}" --name "${SECRET_HMAC_NAME}" --query value -o tsv 2>/dev/null || true)"
  fi
  if [ -n "${LICK_HMAC_KEY:-}" ]; then
    ts_header="$(date -u +%s)"
    sig_header="$(python3 - "$REQ_BODY" "$ts_header" "$LICK_HMAC_KEY" <<'PY'
import sys, hmac, hashlib
body=sys.argv[1]
ts=sys.argv[2]
key=sys.argv[3].encode()
print(hmac.new(key,(body+ts).encode(),hashlib.sha256).hexdigest())
PY
)"
  fi
fi

EXTRA_HEADERS=()
if [ -n "${SENTINEL_TRACE:-}" ]; then
  EXTRA_HEADERS+=(-H "x-sentinel-trace: ${SENTINEL_TRACE}")
fi
if [ -n "${KRPT_ROUTE:-}" ]; then
  EXTRA_HEADERS+=(-H "x-krpt-route: ${KRPT_ROUTE}")
fi
if [ -n "${IDEMPOTENCY_KEY:-}" ]; then
  EXTRA_HEADERS+=(-H "Idempotency-Key: ${IDEMPOTENCY_KEY}")
fi
if [ -n "${AUDIT_TAGS:-}" ]; then
  EXTRA_HEADERS+=(-H "audit_tags: ${AUDIT_TAGS}")
fi

if [ -n "${CURL_EXTRA_ARGS:-}" ]; then
  EXTRA_CURL_ARGS=(${CURL_EXTRA_ARGS})
else
  EXTRA_CURL_ARGS=()
fi

mkdir -p /home/ubuntu/mt103_artifacts
curl -sS -X POST "${API_BASE}${API_PATH}" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  ${ts_header:+-H "x-lick-ts: ${ts_header}"} \
  ${sig_header:+-H "x-lick-sig: ${sig_header}"} \
  "${EXTRA_HEADERS[@]}" \
  "${EXTRA_CURL_ARGS[@]}" \
  --data "${REQ_BODY}" | tee /home/ubuntu/mt103_artifacts/capitec_mt103_response.json
