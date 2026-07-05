#!/bin/bash

set -e

echo "🧪 Testing CryptoHost Service Deployment"
echo "======================================="

NAMESPACE=${NAMESPACE:-korenet}
SERVICE_URL=${SERVICE_URL:-https://cryptohost.korenet.cloud}

echo "Namespace: $NAMESPACE"
echo "Service URL: $SERVICE_URL"
echo ""

echo "📋 Checking CryptoHost pod status..."
kubectl get pods -l app.kubernetes.io/name=cryptohost-service -n $NAMESPACE || echo "No CryptoHost pods found"

echo ""
echo "📋 Checking CryptoHost service..."
kubectl get service -l app.kubernetes.io/name=cryptohost-service -n $NAMESPACE || echo "No CryptoHost service found"

echo ""
echo "📋 Checking CryptoHost ingress..."
kubectl get ingress -l app.kubernetes.io/name=cryptohost-service -n $NAMESPACE || echo "No CryptoHost ingress found"

echo ""
echo "🔍 Testing CryptoHost endpoints..."

echo "1. Testing health endpoint..."
if curl -f -s "$SERVICE_URL/health" > /dev/null; then
    echo "   ✅ Health endpoint accessible"
    curl -s "$SERVICE_URL/health" | jq .
else
    echo "   ❌ Health endpoint not accessible"
fi

echo ""
echo "2. Testing service info endpoint..."
if curl -f -s "$SERVICE_URL/" > /dev/null; then
    echo "   ✅ Service info endpoint accessible"
    curl -s "$SERVICE_URL/" | jq .
else
    echo "   ❌ Service info endpoint not accessible"
fi

echo ""
echo "3. Testing authentication endpoint..."
if curl -f -s -H "Authorization: Bearer test_superadmin_token_bryan_korenet_cloud" "$SERVICE_URL/api/v1/cryptohost/auth-status" > /dev/null; then
    echo "   ✅ Authentication endpoint accessible"
    curl -s -H "Authorization: Bearer test_superadmin_token_bryan_korenet_cloud" "$SERVICE_URL/api/v1/cryptohost/auth-status" | jq .
else
    echo "   ❌ Authentication endpoint not accessible"
fi

echo ""
echo "4. Testing KoreHost status endpoint..."
if curl -f -s "$SERVICE_URL/api/korehost/status" > /dev/null; then
    echo "   ✅ KoreHost status endpoint accessible"
    curl -s "$SERVICE_URL/api/korehost/status" | jq .
else
    echo "   ❌ KoreHost status endpoint not accessible"
fi

echo ""
echo "🔍 Checking CryptoHost logs..."
echo "Recent logs from CryptoHost pods:"
kubectl logs -l app.kubernetes.io/name=cryptohost-service -n $NAMESPACE --tail=10 || echo "No logs available"

echo ""
echo "🎉 CryptoHost deployment test completed!"
