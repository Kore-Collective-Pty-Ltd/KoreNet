#!/bin/bash
set -e

echo "Creating cryptohost-service-secrets for USDT TRC20 transfers..."

# Create secrets for Cryptohost service
# W26 credential scrub: secrets must come from env / Azure Key Vault —
# never literals. Fail closed when unset.
: "${KORENET_JWT_SECRET:?KORENET_JWT_SECRET env var is required (W26 - no hardcoded fallback)}"
: "${KORE_LICK_HMAC_KEY:?KORE_LICK_HMAC_KEY env var is required (W26 - no hardcoded fallback)}"
kubectl create secret generic cryptohost-service-secrets -n korenet \
  --from-literal=TRON_NETWORK=mainnet \
  --from-literal=TRON_GRID_API_KEY="${TRON_GRID_API_KEY:?TRON_GRID_API_KEY env var is required (W26)}" \
  --from-literal=USDT_TRC20_CONTRACT=TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t \
  --from-literal=PRODUCTION_MODE=true \
  --from-literal=BLOCKCHAIN_MODE=PRODUCTION \
  --from-literal=FORCE_TRON_PRODUCTION=true \
  --from-literal=JWT_SECRET="$KORENET_JWT_SECRET" \
  --from-literal=LICK_HMAC_KEY="$KORE_LICK_HMAC_KEY" \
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
