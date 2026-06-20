#!/bin/bash
set -e

echo "Creating cryptohost-service-secrets for USDT TRC20 transfers..."

# Create secrets for Cryptohost service
kubectl create secret generic cryptohost-service-secrets -n korenet \
  --from-literal=TRON_NETWORK=mainnet \
  --from-literal=TRON_GRID_API_KEY=default-tron-grid-key \
  --from-literal=USDT_TRC20_CONTRACT=TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t \
  --from-literal=PRODUCTION_MODE=true \
  --from-literal=BLOCKCHAIN_MODE=PRODUCTION \
  --from-literal=FORCE_TRON_PRODUCTION=true \
  --from-literal=JWT_SECRET=KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade \
  --from-literal=LICK_HMAC_KEY=KoreNet-LICK-HMAC-Production-Secret-2024 \
  --dry-run=client -o yaml | kubectl apply -f -

echo "✅ cryptohost-service-secrets created"

# Restart cryptohost deployment to pick up the secrets
kubectl rollout restart deployment/korenet-cryptohost-service -n korenet

echo "✅ Cryptohost deployment restarted"
echo ""
echo "Waiting for pods to be ready..."
kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=cryptohost-service -n korenet --timeout=180s || true

echo ""
echo "Current pod status:"
kubectl get pods -n korenet | grep cryptohost
