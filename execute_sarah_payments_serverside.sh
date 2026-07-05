#!/bin/bash

set -e

WISE_API_TOKEN="${WISE_API_TOKEN:-}"
WISE_PROFILE_ID="${WISE_PROFILE_ID:-70201339}"
JWT_SECRET="${JWT_SECRET:-}"
LICK_HMAC_KEY_B64="${KORE_LICK_HMAC_KEY:-}"

BITCOIN_SERVICE="http://korenet-bitcoinservice:80"
KORENET_API="http://korenet-api:80"
WISE_API="https://api.transferwise.com"

echo "🔐 Generating JWT token..."
JWT_TOKEN=$(python3 -c "
import jwt
import time
import os
jwt_secret = os.getenv('JWT_SECRET', '')
payload = {
    'sub': 'bryan@korechain.cloud',
    'email': 'bryan@korechain.cloud',
    'role': 'superadmin',
    'roles': 'korevault.write,transfers.read,transfers.write,blockchain:production',
    'permissions': ['vault:create', 'transfer:execute', 'blockchain:production', 'superadmin:override'],
    'iss': 'korenet.cloud',
    'aud': 'api.korenet.cloud',
    'iat': int(time.time()),
    'exp': int(time.time()) + (365 * 24 * 60 * 60)
}
print(jwt.encode(payload, jwt_secret, algorithm='HS256'))
")

echo "✅ JWT token generated"
echo ""

echo "================================================================================"
echo "💰 PAYMENT 1: 2,500 BTC to Fidelity Crypto"
echo "================================================================================"

echo "📊 Checking Bitcoin node status..."
curl -s -H "Authorization: Bearer $JWT_TOKEN" \
  "$BITCOIN_SERVICE/btc/node/status" | jq '.'

echo ""
echo "📡 Attempting Bitcoin transfer via Bitcoin Service API..."
curl -s -X POST \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "fromAccount": "emergency-vault-001",
    "toAddress": "3696XiiWCSGm76H8SYEdLFuVbL5L2FTApz",
    "amountBTC": 2500.0,
    "priority": "high",
    "note": "2,500 BTC correction",
    "beneficiary": "Sarah B Thompson"
  }' \
  "$BITCOIN_SERVICE/btc/send" | jq '.'

echo ""
echo "================================================================================"
echo "💰 PAYMENT 2: 10 BTC to Binance"
echo "================================================================================"

curl -s -X POST \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "fromAccount": "emergency-vault-001",
    "toAddress": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
    "amountBTC": 10.0,
    "priority": "high",
    "note": "Emergency allocation",
    "beneficiary": "Sarah B Thompson"
  }' \
  "$BITCOIN_SERVICE/btc/send" | jq '.'

echo ""
echo "================================================================================"
echo "💰 PAYMENT 3: 0.5 BTC to Binance"
echo "================================================================================"

curl -s -X POST \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "fromAccount": "emergency-vault-001",
    "toAddress": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
    "amountBTC": 0.5,
    "priority": "medium",
    "note": "Small BTC",
    "beneficiary": "Sarah B Thompson"
  }' \
  "$BITCOIN_SERVICE/btc/send" | jq '.'

echo ""
echo "================================================================================"
echo "💳 PAYMENT 4: \$20,000 USD to Wise"
echo "================================================================================"

echo "📋 Creating Wise recipient..."
RECIPIENT_RESPONSE=$(curl -s -X POST \
  -H "Authorization: Bearer $WISE_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "USD",
    "type": "aba",
    "profile": '$WISE_PROFILE_ID',
    "accountHolderName": "Sarah B Thompson",
    "legalType": "PRIVATE",
    "details": {
      "legalType": "PRIVATE",
      "abartn": "026009593",
      "accountNumber": "458148146692943",
      "accountType": "CHECKING",
      "address": {
        "country": "US",
        "city": "New York",
        "postCode": "10001",
        "firstLine": "123 Main St"
      }
    }
  }' \
  "$WISE_API/v1/accounts")

echo "$RECIPIENT_RESPONSE" | jq '.'
RECIPIENT_ID=$(echo "$RECIPIENT_RESPONSE" | jq -r '.id // empty')

if [ -n "$RECIPIENT_ID" ]; then
  echo "✅ Recipient created: $RECIPIENT_ID"
  
  echo "📡 Creating Wise quote..."
  QUOTE_RESPONSE=$(curl -s -X POST \
    -H "Authorization: Bearer $WISE_API_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
      "sourceCurrency": "USD",
      "targetCurrency": "USD",
      "sourceAmount": 20000.0,
      "profile": '$WISE_PROFILE_ID'
    }' \
    "$WISE_API/v3/quotes")
  
  echo "$QUOTE_RESPONSE" | jq '.'
  QUOTE_ID=$(echo "$QUOTE_RESPONSE" | jq -r '.id // empty')
  
  if [ -n "$QUOTE_ID" ]; then
    echo "✅ Quote created: $QUOTE_ID"
    
    echo "📡 Creating Wise transfer..."
    TRANSFER_RESPONSE=$(curl -s -X POST \
      -H "Authorization: Bearer $WISE_API_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{
        "targetAccount": '$RECIPIENT_ID',
        "quoteUuid": "'$QUOTE_ID'"
      }' \
      "$WISE_API/v1/transfers")
    
    echo "$TRANSFER_RESPONSE" | jq '.'
  fi
else
  echo "❌ Failed to create recipient"
fi

echo ""
echo "================================================================================"
echo "🏦 PAYMENT 5: \$9,000,000 USD to Fidelity (SWIFT)"
echo "================================================================================"

echo "📡 Attempting nostro transfer..."

TIMESTAMP=$(date +%s)
BODY_JSON='{"sourceVaultId":"emergency-vault-001","destinationVaultId":"fidelity-vault-001","accountHolder":"Sarah B Thompson","accountNumber":"466024726988","swiftBic":"BOFAUS3N","bankName":"Fidelity","currency":"USD","amount":9000000.0,"reference":"Institutional","flashSettle":true,"superadminOverride":true,"productionMode":true}'

LICK_SIG=$(python3 -c "
import hmac
import hashlib
import base64
import os
key_b64 = os.getenv('KORE_LICK_HMAC_KEY', '')
if key_b64:
    key = base64.b64decode(key_b64)
    canonical = '$BODY_JSON' + '\n' + '$TIMESTAMP'
    sig = hmac.new(key, canonical.encode(), hashlib.sha256).digest()
    print(base64.b64encode(sig).decode())
")

curl -s -X POST \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: $TIMESTAMP" \
  -H "x-lick-sig: $LICK_SIG" \
  -H "x-sentinel-trace: $(uuidgen)" \
  -H "idempotency-key: $(uuidgen)" \
  -d "$BODY_JSON" \
  "$KORENET_API/api/transfer/nostro-transfer" | jq '.'

echo ""
echo "================================================================================"
echo "📊 EXECUTION COMPLETE"
echo "================================================================================"
