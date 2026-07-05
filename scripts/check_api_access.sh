#!/usr/bin/env bash
set -euo pipefail

API="${KORENET_API_BASE:-https://api.korenet.cloud}"
HOST="${KORENET_API_HOST:-api.korenet.cloud}"
IP="${KORENET_API_IP:-4.236.240.87}"
VERIFY="${KORENET_VERIFY_TLS:-1}"
TOKEN="${KORENET_PROD_TOKEN:-${JWT_BEARER:-}}"
TOKEN_FILE="${1:-}"
OUT="${CHECK_API_OUT:-/tmp/check_api_health.out}"

if [[ -z "${TOKEN}" && -n "${TOKEN_FILE}" && -f "${TOKEN_FILE}" ]]; then
  TOKEN="$(cat "${TOKEN_FILE}")"
fi

curl_opts=()
if [[ "$VERIFY" == "0" || "$VERIFY" == "false" ]]; then
  curl_opts+=("-k")
fi

{
  echo "GET ${API%/}/health"
  curl "${curl_opts[@]}" -sS "${API%/}/health" || true
  echo

  echo "GET ${API%/}/api/version"
  curl "${curl_opts[@]}" -sS "${API%/}/api/version" || true
  echo
  echo "OpenSSL SAN check for ${HOST}"
  echo | openssl s_client -connect "${HOST}:443" -servername "${HOST}" 2>/dev/null | openssl x509 -noout -text | grep -E "Subject:|DNS:" || true

  echo
  echo "GET IP ${IP} /health with Host ${HOST}"
  curl "${curl_opts[@]}" -sS -H "Host: ${HOST}" "https://${IP}/health" || true
  echo

  echo "GET IP ${IP} /api/vault/health with Host ${HOST}"
  curl "${curl_opts[@]}" -sS -H "Host: ${HOST}" "https://${IP}/api/vault/health" || true
  echo

  if [[ -n "${TOKEN}" ]]; then
    echo "GET Auth ${API%/}/api/vault/health"
    curl "${curl_opts[@]}" -sS -H "Authorization: Bearer ${TOKEN}" "${API%/}/api/vault/health" || true
    echo
  fi
} | tee "${OUT}"
echo "Saved health check output to ${OUT}"
