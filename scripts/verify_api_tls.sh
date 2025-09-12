#!/usr/bin/env bash
set -euo pipefail

HOST="${KORENET_API_HOST:-api.korenet.cloud}"
BASE="${KORENET_API_BASE:-https://${HOST}}"
OUT="${VERIFY_TLS_OUT:-/tmp/verify_tls.out}"

{
  echo "Checking certificate SAN for ${HOST}"
  openssl s_client -connect "${HOST}:443" -servername "${HOST}" </dev/null 2>/dev/null | openssl x509 -noout -text | grep -E "Subject:|DNS:" || true

  echo
  echo "GET ${BASE%/}/health"
  curl -fsS "${BASE%/}/health" | sed -e 's/[[:cntrl:]]//g' || true
  echo
  echo "GET ${BASE%/}/api/version"
  curl -fsS "${BASE%/}/api/version" | sed -e 's/[[:cntrl:]]//g' || true
  echo
  echo "GET ${BASE%/}/api/vault/health"
  curl -fsS "${BASE%/}/api/vault/health" | sed -e 's/[[:cntrl:]]//g' || true
  echo
} | tee "${OUT}"
echo "Saved verification output to ${OUT}"
