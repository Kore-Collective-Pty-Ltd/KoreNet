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
  echo "Missing Bearer token. Pass KORENET_PROD_TOKEN or a token file path as arg."
  exit 1
fi

echo "GET ${API_BASE%/}/health"
code=$(curl -sS -o /dev/null -w "%{http_code}" -H "Authorization: Bearer ${TOKEN}" "${API_BASE%/}/health" || true)
echo "-> ${code}"

echo "GET ${API_BASE%/}/info"
code=$(curl -sS -o /dev/null -w "%{http_code}" -H "Authorization: Bearer ${TOKEN}" "${API_BASE%/}/info" || true)
echo "-> ${code}"
