#!/bin/bash

set -e

JWT_TOKEN="${JWT_TOKEN:-}"
WISE_API_TOKEN="${WISE_API_TOKEN:-}"
WISE_PROFILE_ID="${WISE_PROFILE_ID:-70201339}"
LICK_TIMESTAMP="${LICK_TIMESTAMP:-}"
LICK_SIGNATURE="${LICK_SIGNATURE:-}"

BITCOIN_SERVICE="http://korenet-bitcoinservice:80"
KORENET_API="http://korenet-api:80"
WISE_API="https://api.transferwise.com"

echo "================================================================================"
echo "SARAH THOMPSON EMERGENCY PAYMENTS - SERVER-SIDE EXECUTION"
echo "================================================================================"
echo ""

echo "💰 PAYMENT 1: 2,500 BTC to Fidelity Crypto (3696XiiWCSGm76H8SYEdLFuVbL5L2FTApz)"
echo "--------------------------------------------------------------------------------"
echo "📊 Checking Bitcoin node status..."
curl -s -H "Authorization: Bearer $JWT_TOKEN" \
  "$BITCOIN_SERVICE/btc/node/status" || echo "Node status check failed"

echo ""
echo "📡 Attempting Bitcoin transfer..."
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
  "$BITCOIN_SERVICE/btc/send" || echo "Bitcoin transfer failed"

echo ""
echo ""

echo "💰 PAYMENT 2: 10 BTC to Binance (1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr)"
echo "--------------------------------------------------------------------------------"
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
  "$BITCOIN_SERVICE/btc/send" || echo "Bitcoin transfer failed"

echo ""
echo ""

echo "💰 PAYMENT 3: 0.5 BTC to Binance (1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr)"
echo "--------------------------------------------------------------------------------"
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
  "$BITCOIN_SERVICE/btc/send" || echo "Bitcoin transfer failed"

echo ""
echo ""

echo "💳 PAYMENT 4: \$20,000 USD to Wise (458148146692943)"
echo "--------------------------------------------------------------------------------"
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

echo "$RECIPIENT_RESPONSE"
RECIPIENT_ID=$(echo "$RECIPIENT_RESPONSE" | grep -o '"id":[0-9]*' | head -1 | cut -d':' -f2)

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
  
  echo "$QUOTE_RESPONSE"
  QUOTE_ID=$(echo "$QUOTE_RESPONSE" | grep -o '"id":"[^"]*"' | head -1 | cut -d'"' -f4)
  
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
    
    echo "$TRANSFER_RESPONSE"
  fi
else
  echo "❌ Failed to create recipient"
fi

echo ""
echo ""

echo "🏦 PAYMENT 5: \$9,000,000 USD to Fidelity (466024726988, SWIFT: BOFAUS3N)"
echo "--------------------------------------------------------------------------------"
echo "📡 Attempting nostro transfer..."

BODY_JSON='{"sourceVaultId":"emergency-vault-001","destinationVaultId":"fidelity-vault-001","accountHolder":"Sarah B Thompson","accountNumber":"466024726988","swiftBic":"BOFAUS3N","bankName":"Fidelity","currency":"USD","amount":9000000.0,"reference":"Institutional","flashSettle":true,"superadminOverride":true,"productionMode":true}'

curl -s -X POST \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: $LICK_TIMESTAMP" \
  -H "x-lick-sig: $LICK_SIGNATURE" \
  -H "x-sentinel-trace: $(cat /proc/sys/kernel/random/uuid)" \
  -H "idempotency-key: $(cat /proc/sys/kernel/random/uuid)" \
  -d "$BODY_JSON" \
  "$KORENET_API/api/transfer/nostro-transfer" || echo "Nostro transfer failed"

echo ""
echo ""
echo "================================================================================"
echo "📊 EXECUTION COMPLETE"
echo "================================================================================"
