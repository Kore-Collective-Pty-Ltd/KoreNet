#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="korenet"
TOKEN="${KORENET_PROD_TOKEN:-}"
CLIENT_HEADER="${KORENET_CLIENT_HEADER:-escrow-release/v7.7.7}"

echo "Namespace: ${NAMESPACE}"

echo "Ingress Controller:"
kubectl -n ingress-nginx get svc ingress-nginx-controller -o wide || true
EXTERNAL_IP="$(kubectl -n ingress-nginx get svc ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || true)"
if [ -z "$EXTERNAL_IP" ]; then
  EXTERNAL_IP="$(kubectl -n ingress-nginx get svc ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || true)"
fi
echo "External: ${EXTERNAL_IP}"

echo "Deployments:"
kubectl -n "${NAMESPACE}" get deploy -o wide || true

echo "Pods:"
kubectl -n "${NAMESPACE}" get pods -o wide || true

echo "Services:"
kubectl -n "${NAMESPACE}" get svc -o wide || true

echo "Ingress:"
kubectl -n "${NAMESPACE}" get ingress -o wide || true

echo "PVCs:"
kubectl -n "${NAMESPACE}" get pvc || true
BTC_PVC="$(kubectl -n "${NAMESPACE}" get pvc -o name 2>/dev/null | grep -i bitcoin || true)"
if [ -n "$BTC_PVC" ]; then
  echo "Bitcoin PVC details:"
  kubectl -n "${NAMESPACE}" describe "$BTC_PVC" | sed -n '1,120p' || true
fi

hosts=( \
  "api.korenet.cloud/health" \
  "command.korenet.cloud/health" \
  "koreTreasury.korenet.cloud/health" \
  "watchdog.korenet.cloud/health" \
  "doctor.korenet.cloud/health" \
  "admin.korenet.cloud/health" \
  "vault.korenet.cloud/health" \
  "monitor.korenet.vip/health" \
  "explorer.korenet.cloud/health" \
  "bridge.korenet.cloud/health" \
  "chain.korenet.cloud/health" \
  "validators.korenet.cloud/health" \
  "contracts.korenet.cloud/health" \
)

curl_opts=(--max-time 10 -s -k -S -D -)
if [ -n "$TOKEN" ]; then
  curl_opts+=(-H "Authorization: Bearer ${TOKEN}" -H "X-KoreNet-Client: ${CLIENT_HEADER}")
fi

echo "Health checks:"
for h in "${hosts[@]}"; do
  url="https://${h}"
  echo "==> ${url}"
  set +e
  resp="$(curl "${curl_opts[@]}" "$url" -o /tmp/resp_body.$$ 2>/tmp/resp_err.$$; echo $?)"
  code="$(grep -Eo '^HTTP/[0-9.]+ [0-9]+' /tmp/resp_body.$$ 2>/dev/null | tail -n1 | awk '{print $2}')"
  if [ -z "$code" ]; then
    code="$(head -n1 /tmp/resp_err.$$ | awk '{print $2}')"
  fi
  echo "HTTP: ${code:-unknown}"
  echo "Body:"
  sed -n '1,200p' /tmp/resp_body.$$
  rm -f /tmp/resp_body.$$ /tmp/resp_err.$$
  set -e
done

if [ -n "$EXTERNAL_IP" ]; then
  echo "DNS resolution:"
  for d in api.korenet.cloud command.korenet.cloud koreTreasury.korenet.cloud watchdog.korenet.cloud doctor.korenet.cloud admin.korenet.cloud vault.korenet.cloud explorer.korenet.cloud bridge.korenet.cloud chain.korenet.cloud monitor.korenet.vip; do
    printf "%-28s -> " "$d"
    dig +short "$d" | tr '\n' ' '; echo ""
  done
fi
