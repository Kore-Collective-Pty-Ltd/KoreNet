#!/usr/bin/env bash
# UBS H2H reachability probe — parameters only, nothing is uploaded.
set -euo pipefail
SFTP_HOST="${1:-sftp-test.ubs.com}"
SFTP_PORT="${2:-22}"
API_BASE="${3:-https://api-test.ubs.com}"
echo "== UBS H2H reachability (bank-supplied endpoints) =="
echo "-- TCP $SFTP_HOST:$SFTP_PORT"
(timeout 10 bash -c "</dev/tcp/$SFTP_HOST/$SFTP_PORT" && echo "  reachable") || echo "  UNREACHABLE"
echo "-- SSH host key fingerprint (pin this on the capture page)"
ssh-keyscan -t rsa,ed25519 -T 10 "$SFTP_HOST" -p "$SFTP_PORT" 2>/dev/null | ssh-keygen -lf - 2>/dev/null || echo "  unavailable"
echo "-- API $API_BASE"
curl -sS -o /dev/null -w '  http_code=%{http_code} remote=%{remote_ip}:%{remote_port}\n' --max-time 15 "$API_BASE" || true
echo "Submit results at https://ubs.korenet.cloud/onboarding/h2h-credentials"
