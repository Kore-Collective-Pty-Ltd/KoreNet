#!/usr/bin/env bash
set -euo pipefail
FABRIC_TOKEN="${FABRIC_TOKEN:?FABRIC_TOKEN required}"
UETR="${UETR:-AUTO}"
OUT="${OUT:-/home/ubuntu/mt103_artifacts/sentinel_trace_$(date +%Y%m%d_%H%M%S).log}"
mkdir -p "$(dirname "$OUT")"
grpcurl -authority sentinel.korenet.cloud -cacert /etc/ssl/certs/ca-certificates.crt \
  -H "Authorization: Bearer ${FABRIC_TOKEN}" \
  -d "{\"uetr\":\"${UETR}\",\"tags\":[\"wise\",\"vale\",\"zar\",\"capitec\",\"vault-sync\"],\"levels\":[\"hummingbird:3\",\"ledger:deep\"]}" \
  sentinel.korenet.cloud:443 sentinel.traces.v1.Tracer/Monitor | tee "$OUT"
