#!/usr/bin/env bash
set -euo pipefail

API_BASE="${KORENET_API_URL:-https://api.korenet.cloud/api}"
TOKEN="${KORENET_PROD_TOKEN:-}"
TRANSFER_ID="${1:-}"
OUT="${2:-/tmp/mt103_$(date +%s).pdf}"

if [[ -z "${TOKEN}" ]]; then
  if [[ -f "/tmp/korenet_prod_jwt.txt" ]]; then
    TOKEN="$(cat /tmp/korenet_prod_jwt.txt)"
  fi
fi

if [[ -z "${TOKEN}" || -z "${TRANSFER_ID}" ]]; then
  echo "Usage: KORENET_PROD_TOKEN=... $0 <transferId> [out.pdf]"
  exit 1
fi

candidates=(
  "${API_BASE%/}/Transfer/nostro/${TRANSFER_ID}/mt103-pdf"
  "${API_BASE%/}/Transfer/${TRANSFER_ID}/mt103-pdf"
  "${API_BASE%/}/KoreVaultMaster/swift/mt103?transferId=${TRANSFER_ID}"
)

for url in "${candidates[@]}"; do
  code=$(curl -sS -o /dev/null -w "%{http_code}" -H "Authorization: Bearer ${TOKEN}" "${url}" || true)
  if [[ "${code}" == "200" ]]; then
    curl -sS -H "Authorization: Bearer ${TOKEN}" "${url}" -o "${OUT}"
    echo "Saved ${OUT} from ${url}"
    exit 0
  fi
done

echo "MT103 PDF not available yet for ${TRANSFER_ID}"
exit 2
