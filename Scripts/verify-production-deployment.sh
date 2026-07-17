#!/bin/bash

set -e

NAMESPACE=${NAMESPACE:-korenet}
TIMEOUT=${TIMEOUT:-300}

echo "🔍 Verifying Bitcoin Service Production Deployment"
echo "Namespace: $NAMESPACE"
echo "Timeout: $TIMEOUT seconds"
echo ""

echo "📊 Checking deployment status..."
kubectl get deployments -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE

echo ""
echo "🏥 Checking pod health..."
kubectl get pods -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE

echo ""
echo "🔑 Verifying secrets..."
REQUIRED_SECRETS=("bitcoin-credentials" "compliance-secrets" "external-api-secrets" "bitcoin-service-secrets" "postgresql-credentials")
for secret in "${REQUIRED_SECRETS[@]}"; do
  if kubectl get secret $secret -n $NAMESPACE >/dev/null 2>&1; then
    echo "✅ Secret $secret exists"
  else
    echo "❌ Secret $secret missing"
  fi
done

echo ""
echo "🌐 Checking ingress..."
kubectl get ingress -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE

echo ""
echo "📈 Checking HPA..."
kubectl get hpa -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE

echo ""
echo "⏳ Waiting for deployment to be ready..."
kubectl wait --for=condition=available --timeout=${TIMEOUT}s deployment -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE

echo ""
echo "🏥 Testing health endpoint..."
INGRESS_IP=$(kubectl get ingress -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE -o jsonpath='{.items[0].status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "")

if [ -n "$INGRESS_IP" ]; then
  echo "Testing health endpoint at IP: $INGRESS_IP"
  if curl -f -s --max-time 10 "http://$INGRESS_IP/health" > /dev/null; then
    echo "✅ Health endpoint responding"
  else
    echo "⚠️  Health endpoint not responding (may still be starting)"
  fi
else
  echo "⚠️  Ingress IP not available yet"
fi

echo ""
echo "🌐 Testing domain endpoint..."
if curl -f -s -k --max-time 10 "https://btc.korenet.cloud/health" > /dev/null; then
  echo "✅ Domain endpoint https://btc.korenet.cloud/health responding"
else
  echo "⚠️  Domain endpoint not responding (DNS/TLS may still be propagating)"
fi

echo ""
echo "📋 Deployment Summary:"
echo "- Deployment: $(kubectl get deployment -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE --no-headers | wc -l) found"
echo "- Pods: $(kubectl get pods -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE --no-headers | wc -l) running"
echo "- Services: $(kubectl get svc -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE --no-headers | wc -l) found"
echo "- Ingress: $(kubectl get ingress -l app.kubernetes.io/name=bitcoin-service -n $NAMESPACE --no-headers | wc -l) found"

echo ""
echo "🎉 Bitcoin Service Production Deployment Verification Complete!"
