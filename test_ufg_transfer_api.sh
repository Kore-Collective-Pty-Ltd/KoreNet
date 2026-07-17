#!/bin/bash
set -e

echo "Testing UFG Gateway Transfer API..."
echo ""

# Generate JWT token
JWT_SECRET="KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
HEADER_B64=$(echo -n '{"alg":"HS256","typ":"JWT"}' | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')
PAYLOAD_B64=$(echo -n "{\"sub\":\"system-transfer\",\"roles\":\"transfers.write,korevault.write\",\"iss\":\"korenet.cloud\",\"aud\":\"api.korenet.cloud\",\"exp\":$(($(date +%s)+3600)),\"iat\":$(date +%s)}" | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')
SIGNATURE=$(echo -n "${HEADER_B64}.${PAYLOAD_B64}" | openssl dgst -sha256 -hmac "$JWT_SECRET" -binary | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')
TOKEN="${HEADER_B64}.${PAYLOAD_B64}.${SIGNATURE}"

# Generate transfer identifiers
TRACE_ID=$(uuidgen)
TRANSACTION_REF="BTC-100-$(date +%Y%m%d%H%M%S)"

echo "Transfer Details:"
echo "  Trace ID: $TRACE_ID"
echo "  Transaction Ref: $TRANSACTION_REF"
echo "  Destination: bc1qgsshpgnj6fny8ay66wufqd9hrvc9ey6tl7frw4"
echo ""

# Create transfer payload
PAYLOAD=$(cat <<PAYLOAD_JSON
{
  "traceId": "$TRACE_ID",
  "transactionReference": "$TRANSACTION_REF",
  "currency": "BTC",
  "amount": 100,
  "destinationAddress": "bc1qgsshpgnj6fny8ay66wufqd9hrvc9ey6tl7frw4",
  "network": "bitcoin_mainnet",
  "sourceAccount": "INVESTEC-NOSTRO-MARJORIE-20B",
  "route": {
    "bridge": "vale_multi_bank",
    "exchange": "ovex",
    "network": "bitcoin"
  },
  "valeBridgePartners": ["citibank", "capitec", "jpmorgan", "boc"],
  "payoutProcessor": "bank_of_china",
  "authorization": {
    "signers": ["bryan-maiden", "general-benjii"],
    "autoApprove": true,
    "productionMode": true
  },
  "monitoring": {
    "traceEnabled": true,
    "deliveryConfirmationRequired": true,
    "blockchainVerification": "enabled",
    "confirmationTarget": 6
  }
}
PAYLOAD_JSON
)

echo "Testing UFG Gateway endpoint..."
echo ""

# Try to call the API using a temporary pod with curl
kubectl run curl-test-$$-$RANDOM --image=curlimages/curl:latest --rm -i --restart=Never --timeout=30s -- \
  curl -v -X POST "http://ufg.korenet.svc.cluster.local:80/api/v1/transfers/crypto-external" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d "$PAYLOAD" 2>&1 | tee /tmp/ufg_response.log

echo ""
echo "Response saved to /tmp/ufg_response.log"
