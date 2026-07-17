#!/bin/bash
set -euo pipefail

NAMESPACE="${NAMESPACE:-korenet}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🔐 Deploying certificate updater to namespace: $NAMESPACE"

kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -

echo "📋 Creating service account and RBAC..."
kubectl apply -f "$SCRIPT_DIR/cert-updater-rbac.yaml"

echo "🔑 Creating Azure credentials secret..."
echo "⚠️  Please update the clientSecret in azure-credentials-secret.yaml before applying"
kubectl apply -f "$SCRIPT_DIR/azure-credentials-secret.yaml" --dry-run=client -o yaml

echo "📄 Creating ConfigMap with certificate updater script..."
kubectl apply -f "$SCRIPT_DIR/cert-updater-configmap.yaml"

echo "⏰ Creating CronJob..."
kubectl apply -f "$SCRIPT_DIR/cert-updater-cronjob.yaml"

echo "✅ Certificate updater deployed successfully!"
echo ""
echo "Next steps:"
echo "1. Update the Azure client secret in azure-credentials-secret.yaml"
echo "2. Apply the secret: kubectl apply -f $SCRIPT_DIR/azure-credentials-secret.yaml"
echo "3. Verify deployment: kubectl get cronjob,configmap,secret,sa -n $NAMESPACE"
echo "4. Test manually: kubectl create job --from=cronjob/cert-updater cert-updater-test -n $NAMESPACE"
