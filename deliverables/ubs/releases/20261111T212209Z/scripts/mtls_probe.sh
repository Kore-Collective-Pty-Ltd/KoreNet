#!/usr/bin/env bash
# UBS sandbox mTLS probe — real handshake, redacted output only.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CRED="${1:-$HERE/../credentials}"
ENDPOINT="${2:-https://api-sandbox.korenet.cloud/v1/health}"
echo "== UBS mTLS sandbox probe =="
echo "endpoint: $ENDPOINT"
curl -sS -o /dev/null -w 'http_code=%{http_code} ssl_verify=%{ssl_verify_result} remote=%{remote_ip}:%{remote_port}\n' \
  --cacert "$CRED/mtls/ca/korenet-sandbox-issuing-ca.crt" \
  --cert   "$CRED/mtls/client/ubs_client.crt" \
  --key    "$CRED/mtls/client/ubs_client.key" \
  --tlsv1.3 --max-time 20 "$ENDPOINT" || true
echo "client cert identity (redacted):"
openssl x509 -in "$CRED/mtls/client/ubs_client.crt" -noout -subject -issuer -dates 2>/dev/null | sed 's/^/  /'
