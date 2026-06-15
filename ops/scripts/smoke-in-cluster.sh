#!/usr/bin/env bash
set -euo pipefail

NS="${NS:-korenet-prod}"

echo "[In-cluster smoke: DNS, API HEADs, Fabric ALPN h2]"
set +e
kubectl -n "${NS}" run smoke-verify --image=curlimages/curl:8.9.1 --restart=Never --command -- sh -lc '
set -e
echo "DNS lookups:"
nslookup api.korenet.cloud || true
nslookup fabric.korenet.cloud || true

echo "API HEADs:"
for p in /api/v1/workflows/kip-resync /api/v1/workflows/release /api/v1/workflows/global-release /api/v1/postpaymentreport; do
  echo "== $p"
  curl -sS -m 15 -I https://api.korenet.cloud"$p" || true
done

echo "Fabric ALPN h2 check:"
apk add --no-cache openssl >/dev/null 2>&1 || true
openssl s_client -alpn h2 -connect fabric.korenet.cloud:443 -servername fabric.korenet.cloud -brief </dev/null 2>/dev/null | head -n 20 || true
sleep 2
' >/dev/null 2>&1

kubectl -n "${NS}" logs pod/smoke-verify || true
kubectl -n "${NS}" delete pod smoke-verify --ignore-not-found=true >/dev/null 2>&1 || true
set -e
