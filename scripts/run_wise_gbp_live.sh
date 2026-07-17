#!/usr/bin/env bash
set -euo pipefail

API_BASE="${KORENET_API_URL:-https://api.korenet.cloud/api}"
TOKEN="${KORENET_PROD_TOKEN:-}"
TOKEN_FILE="${1:-/tmp/korenet_prod_jwt.txt}"

if [[ -z "${TOKEN}" ]]; then
  if [[ -f "${TOKEN_FILE}" ]]; then
    TOKEN="$(cat "${TOKEN_FILE}")"
  fi
fi

if [[ -z "${TOKEN}" ]]; then
  echo "Missing Bearer token. Export KORENET_PROD_TOKEN or provide token file path as arg."
  exit 1
fi

PAYLOAD='{
  "AccountHolder":"BLACKSTONE UK INVESTMENTS LIMITED",
  "Iban":"GB13 TRWI 2308 0192 4614 00",
  "SwiftBic":"TRWIGB2LXXX",
  "AccountNumber":"92461400",
  "SortCode":"23-08-01",
  "BankName":"Wise Payments Limited",
  "BankAddress":"1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, United Kingdom",
  "Currency":"GBP",
  "Amount":250000,
  "Reference":"Blackstone UK Invest",
  "FlashSettle":true,
  "Anchoring":true,
  "SourceBridge":"vale",
  "PayoutRoute":"boc->wise-gbp",
  "Signers":["General Benjii","BW Maiden","settlement.executor@korenet.vip"],
  "ApprovedExecution":true,
  "DryRun":false
}'

URL="${API_BASE%/}/Transfer/wise-gbp"
resp="$(curl -sS -X POST "${URL}" -H "Authorization: Bearer ${TOKEN}" -H "Content-Type: application/json" --data "${PAYLOAD}")" || true
echo "${resp}"
code="$(jq -r '."statusCode" // .status // empty' <<< "${resp}" 2>/dev/null || true)"
transferId="$(jq -r '.transferId // .TransferId // .id // empty' <<< "${resp}" 2>/dev/null || true)"
if [[ -z "${transferId}" ]]; then
  transferId="$(grep -oE '"(transferId|TransferId|id)"\s*:\s*"[^"]+"' <<< "${resp}" | head -n1 | sed -E 's/.*"([^"]+)"\s*:\s*"([^"]+)".*/\2/' || true)"
fi

if [[ -n "${transferId}" ]]; then
  echo "transferId=${transferId}"
  exit 0
else
  echo "No transferId found; raw response above."
  exit 2
fi
