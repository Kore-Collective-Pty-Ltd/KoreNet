#!/bin/bash
echo "🔍 Verifying JWT Authentication..."
echo ""

# Load environment
source .env.production

# Test API with JWT token
echo "Testing vault-to-vault endpoint..."
curl -s -X POST https://api.korenet.cloud/api/transfer/vault-to-vault \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "fromVaultId": "TEST",
    "toVaultId": "TEST",
    "amount": 1,
    "signers": ["bryan-maiden"]
  }' | jq -r '.message // .error // .'

echo ""
echo "✅ Verification complete"
