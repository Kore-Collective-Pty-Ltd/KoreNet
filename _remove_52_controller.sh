#!/usr/bin/env bash
# Step 2: Remove the stale nginx ingress controller with IP 52.226.139.55
set -euo pipefail

STALE_IP="52.226.139.55"

echo "==> Finding LoadBalancer service with IP $STALE_IP ..."
SVC_LINE=$(kubectl get svc -A --no-headers | awk '{print $1, $2, $5}' | grep "$STALE_IP" | head -1)

if [ -z "$SVC_LINE" ]; then
  echo "ERROR: No service found with external IP $STALE_IP"
  echo "Run:  kubectl get svc -A | grep $STALE_IP"
  exit 1
fi

NS=$(echo "$SVC_LINE"   | awk '{print $1}')
NAME=$(echo "$SVC_LINE" | awk '{print $2}')
echo "Found: $NS/$NAME"

# Try Helm first
RELEASE=$(kubectl get svc "$NAME" -n "$NS" \
  -o jsonpath='{.metadata.labels.meta\.helm\.sh/release-name}' 2>/dev/null || true)

if [ -n "$RELEASE" ]; then
  echo "==> Helm release '$RELEASE' in namespace '$NS' — running helm uninstall ..."
  helm uninstall "$RELEASE" -n "$NS"
else
  echo "==> Not Helm-managed — deleting service and associated controller deployment ..."
  INSTANCE=$(kubectl get svc "$NAME" -n "$NS" \
    -o jsonpath='{.metadata.labels.app\.kubernetes\.io/instance}' 2>/dev/null || true)
  kubectl delete svc "$NAME" -n "$NS" --ignore-not-found
  if [ -n "$INSTANCE" ]; then
    kubectl delete deployment -n "$NS" \
      -l "app.kubernetes.io/instance=$INSTANCE,app.kubernetes.io/component=controller" \
      --ignore-not-found
  else
    kubectl delete deployment -n "$NS" \
      -l "app.kubernetes.io/component=controller" \
      --ignore-not-found
  fi
fi

echo ""
echo "==> Done. The 205 remaining ingresses will re-register on 172.191.98.135 within ~30s"
echo "==> Verify with: kubectl get ingress -A | grep orchestrator"