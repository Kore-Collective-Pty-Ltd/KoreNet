#!/bin/bash
set -euo pipefail

NAMESPACE="${ESSL_NAMESPACE:-korenet}"
RELEASE_NAME="${ESSL_RELEASE:-essl}"
CHART_DIR="$(cd "$(dirname "$0")/essl-umbrella" && pwd)"
VALUES_FILE="${1:-$CHART_DIR/values.yaml}"
TIMEOUT="${HELM_TIMEOUT:-600s}"
MAX_RETRIES=3

echo "=== ESSL Deployment ==="
echo "Namespace: $NAMESPACE"
echo "Release: $RELEASE_NAME"
echo "Chart: $CHART_DIR"
echo "Values: $VALUES_FILE"

kubectl get namespace "$NAMESPACE" >/dev/null 2>&1 || kubectl create namespace "$NAMESPACE"

for attempt in $(seq 1 $MAX_RETRIES); do
    echo "Deployment attempt $attempt/$MAX_RETRIES..."

    if helm upgrade --install "$RELEASE_NAME" "$CHART_DIR" \
        --namespace "$NAMESPACE" \
        --values "$VALUES_FILE" \
        --timeout "$TIMEOUT" \
        --wait \
        --atomic; then
        echo "Deployment successful!"
        break
    else
        echo "Attempt $attempt failed."
        if [ "$attempt" -eq "$MAX_RETRIES" ]; then
            echo "All attempts failed. Uninstalling stuck release..."
            helm uninstall "$RELEASE_NAME" --namespace "$NAMESPACE" 2>/dev/null || true
            exit 1
        fi
        echo "Retrying in 30 seconds..."
        sleep 30
    fi
done

echo ""
echo "=== Deployment Status ==="
kubectl get pods -n "$NAMESPACE" -l "app.kubernetes.io/instance=$RELEASE_NAME"
echo ""
kubectl get svc -n "$NAMESPACE" -l "app.kubernetes.io/instance=$RELEASE_NAME"
echo ""
kubectl get ingress -n "$NAMESPACE" 2>/dev/null || true
