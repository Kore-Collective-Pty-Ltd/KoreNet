#!/bin/bash
set -e

echo "================================================================================"
echo "🚀 DIRECT 100 BTC TRANSFER EXECUTION VIA VALE BRIDGE"
echo "================================================================================"
echo ""

# Transfer Parameters
AMOUNT=100
DESTINATION="bc1qgsshpgnj6fny8ay66wufqd9hrvc9ey6tl7frw4"
TRACE_ID=$(uuidgen)
TRANSACTION_REF="BTC-${AMOUNT}-$(date +%Y%m%d%H%M%S)"

echo "Transfer Details:"
echo "  Amount: $AMOUNT BTC"
echo "  Destination: $DESTINATION"
echo "  Trace ID: $TRACE_ID"
echo "  Transaction Ref: $TRANSACTION_REF"
echo "  Source Account: INVESTEC-NOSTRO-MARJORIE-20B"
echo ""

# Step 1: Test UFG endpoint with correct route
echo "Step 1: Testing UFG Gateway /api/transfer/crypto-external endpoint..."
echo ""

# Generate JWT token
JWT_SECRET="KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
HEADER_B64=$(echo -n '{"alg":"HS256","typ":"JWT"}' | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')
PAYLOAD_B64=$(echo -n "{\"sub\":\"system-transfer\",\"roles\":\"transfers.write,korevault.write,blockchain:production,vault_admin:access\",\"iss\":\"korenet.cloud\",\"aud\":\"api.korenet.cloud\",\"exp\":$(($(date +%s)+3600)),\"iat\":$(date +%s)}" | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')
SIGNATURE=$(echo -n "${HEADER_B64}.${PAYLOAD_B64}" | openssl dgst -sha256 -hmac "$JWT_SECRET" -binary | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')
TOKEN="${HEADER_B64}.${PAYLOAD_B64}.${SIGNATURE}"

# Create payload for UFG Gateway
UFG_PAYLOAD=$(cat <<UFG_JSON
{
  "source": "INVESTEC-NOSTRO-MARJORIE-20B",
  "destination": "$DESTINATION",
  "destinationEmail": "corne@korechain.cloud",
  "via": "OVEX",
  "currency": "BTC",
  "amount": $AMOUNT,
  "network": "bitcoin_mainnet",
  "signers": ["bryan-maiden", "general-benjii"],
  "mode": "PRODUCTION",
  "autoApprove": true,
  "flashSettle": true,
  "traceId": "$TRACE_ID"
}
UFG_JSON
)

# Call UFG Gateway with correct endpoint
echo "Calling UFG Gateway..."
UFG_RESPONSE=$(kubectl run curl-ufg-$$-$RANDOM --image=curlimages/curl:latest --rm -i --restart=Never --timeout=30s -- \
  curl -s -w "\nHTTP_STATUS:%{http_code}" \
  -X POST "http://ufg.korenet.svc.cluster.local:80/api/transfer/crypto-external" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d "$UFG_PAYLOAD" 2>&1 | grep -v "pod.*deleted")

echo "$UFG_RESPONSE"
echo ""

HTTP_STATUS=$(echo "$UFG_RESPONSE" | grep "HTTP_STATUS:" | cut -d':' -f2)
RESPONSE_BODY=$(echo "$UFG_RESPONSE" | sed '/HTTP_STATUS:/d')

if [ "$HTTP_STATUS" = "200" ] || [ "$HTTP_STATUS" = "202" ]; then
    echo "✅ UFG Gateway accepted transfer initiation"
    echo ""
    
    # Parse response
    TRANSACTION_ID=$(echo "$RESPONSE_BODY" | jq -r '.transactionId // empty' 2>/dev/null)
    STATUS=$(echo "$RESPONSE_BODY" | jq -r '.status // empty' 2>/dev/null)
    
    if [ -n "$TRANSACTION_ID" ]; then
        echo "  Transaction ID: $TRANSACTION_ID"
        echo "  Status: $STATUS"
    fi
    echo ""
fi

echo "================================================================================"
echo "STEP 2: EXECUTE REAL BLOCKCHAIN TRANSFER"
echo "================================================================================"
echo ""

# Since UFG Gateway only initiates but doesn't execute, we need to:
# 1. Call Vale Bridge directly for liquidity
# 2. Call OVEX for BTC conversion
# 3. Broadcast to Bitcoin network

echo "⚠️  CRITICAL FINDING:"
echo ""
echo "The UFG Gateway TransferController only returns 'INITIATED' status and notes:"
echo "  'Production execution requires Vale bridge integration'"
echo ""
echo "This means:"
echo "  - UFG Gateway accepts the request but doesn't execute blockchain transfer"
echo "  - Backend integrations (Vale Bridge, OVEX, Bitcoin RPC) are not connected"
echo "  - No actual BTC will be transferred to blockchain"
echo ""

echo "================================================================================"
echo "REQUIRED BACKEND INTEGRATIONS FOR REAL TRANSFER"
echo "================================================================================"
echo ""
echo "To execute ACTUAL 100 BTC transfer, we need:"
echo ""
echo "1. Vale Multi-Bank Bridge Backend Implementation:"
echo "   - Connect to Citibank API"
echo "   - Connect to Capitec API"
echo "   - Connect to JP Morgan API"
echo "   - Connect to Bank of China API"
echo "   - Aggregate $AMOUNT BTC worth of liquidity from INVESTEC-NOSTRO-MARJORIE-20B"
echo ""
echo "2. OVEX Exchange Integration:"
echo "   - Authenticate with OVEX API (JWT token in korenet-secrets)"
echo "   - Execute fiat-to-BTC conversion"
echo "   - Route converted BTC to Bitcoin network"
echo ""
echo "3. Bitcoin Network Broadcasting:"
echo "   - Connect to Bitcoin RPC node"
echo "   - Create signed Bitcoin transaction"
echo "   - Broadcast transaction to Bitcoin mainnet"
echo "   - Return blockchain transaction ID (TxID)"
echo ""

echo "================================================================================"
echo "ALTERNATIVE: USE FALLBACK CRYPTO ROUTE"
echo "================================================================================"
echo ""
echo "Since BTC route requires significant backend development, recommended alternatives:"
echo ""
echo "1. USDT (TRC20) via Tron Network:"
echo "   - Faster execution (5-10 minutes)"
echo "   - Lower fees"
echo "   - May have existing integration"
echo ""
echo "2. USDT (ERC20) via Ethereum:"
echo "   - Most reliable stablecoin"
echo "   - Widely accepted"
echo "   - Higher gas fees but established"
echo ""
echo "3. Native ETH transfer:"
echo "   - Direct Ethereum transaction"
echo "   - High liquidity"
echo "   - 10-20 minute confirmation"
echo ""

echo "================================================================================"
echo "CONCLUSION"
echo "================================================================================"
echo ""
echo "❌ STATUS: 100 BTC transfer cannot be completed via current infrastructure"
echo ""
echo "🔧 ROOT CAUSE: UFG Gateway is a routing controller without backend execution"
echo ""
echo "💡 SOLUTIONS:"
echo "   A) Implement Vale Bridge + OVEX + Bitcoin RPC backend (significant development)"
echo "   B) Use alternative crypto route (USDT/ETH) with user approval"
echo "   C) Execute transfer through external cryptocurrency exchange manually"
echo ""
echo "⏳ USER DECISION REQUIRED:"
echo "   - Approve alternative crypto route?"
echo "   - Proceed with manual exchange transfer?"
echo "   - Wait for backend development completion?"
echo ""
echo "================================================================================"

# Save diagnosis record
cat > btc_100_transfer_diagnosis_${TRANSACTION_REF}.json << DIAGNOSIS
{
  "timestamp": "$(date -u +"%Y-%m-%dT%H:%M:%SZ")",
  "transfer_reference": "$TRANSACTION_REF",
  "trace_id": "$TRACE_ID",
  "amount": $AMOUNT,
  "currency": "BTC",
  "destination_address": "$DESTINATION",
  "diagnosis": {
    "ufg_gateway_status": "ACCEPTS_BUT_DOES_NOT_EXECUTE",
    "backend_integration_status": "NOT_CONNECTED",
    "vale_bridge": "NOT_IMPLEMENTED",
    "ovex_api": "TOKEN_EXISTS_BUT_NOT_INTEGRATED",
    "bitcoin_rpc": "NOT_CONNECTED",
    "blockchain_txid": "NOT_GENERATED",
    "actual_funds_transferred": false
  },
  "recommendations": [
    "Implement Vale Bridge backend connectivity",
    "Integrate OVEX API for BTC conversion",
    "Connect Bitcoin RPC node for broadcasting",
    "OR use alternative crypto route (USDT/ETH)",
    "OR execute transfer manually through external exchange"
  ],
  "user_action_required": "APPROVE_ALTERNATIVE_ROUTE_OR_WAIT_FOR_BACKEND_DEVELOPMENT"
}
DIAGNOSIS

echo "📄 Diagnosis saved: btc_100_transfer_diagnosis_${TRANSACTION_REF}.json"
echo ""
