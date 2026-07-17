#!/bin/bash

set -e

echo "🔍 Testing Helm Configuration for Bitcoin Service"
echo "================================================"

cd "$(dirname "$0")/../.."

echo "📋 Validating bitcoin-service chart..."
helm lint ./Infrastructure/helm/korenet-umbrella/charts/bitcoin-service

echo ""
echo "📋 Validating umbrella chart with bitcoin-service enabled..."
helm lint ./Infrastructure/helm/korenet-umbrella

echo ""
echo "🔄 Updating Helm dependencies..."
helm dependency update ./Infrastructure/helm/korenet-umbrella

echo ""
echo "🧪 Testing Helm template rendering..."
helm template test-bitcoin ./Infrastructure/helm/korenet-umbrella \
  --values ./Infrastructure/helm/prod-values-akskoreneet.yaml \
  --set bitcoin-service.enabled=true \
  --set bitcoin-service.image.tag=test \
  --debug > /tmp/bitcoin-service-helm-test.yaml

echo "✅ Helm template rendered successfully"
echo "Template output saved to: /tmp/bitcoin-service-helm-test.yaml"

echo ""
echo "🔍 Checking for bitcoin-service resources in template..."
grep -c "bitcoin-service" /tmp/bitcoin-service-helm-test.yaml || echo "No bitcoin-service resources found"

echo ""
echo "🔍 Checking for required secrets in template..."
grep -c "bitcoin-credentials\|compliance-secrets\|external-api-secrets\|bitcoin-service-secrets\|postgresql-credentials" /tmp/bitcoin-service-helm-test.yaml || echo "No secret references found"

echo ""
echo "🔍 Checking for ingress configuration..."
grep -A 10 -B 5 "btc.korenet.cloud" /tmp/bitcoin-service-helm-test.yaml || echo "No ingress configuration found"

echo ""
echo "🎉 Helm configuration test completed!"
