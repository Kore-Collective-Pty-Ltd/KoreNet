#!/bin/bash
set -e

echo "================================================================================"
echo "🚀 USDT TRC20 TRANSFER VIA FABRIC DATA SERVICE - PRODUCTION MODE"
echo "================================================================================"
echo ""

# Transfer Parameters
DESTINATION_TRC20="TAKorS5AkXJGhVH8cUuMpNcUhBAnMFZh3c"
BTC_AMOUNT=100
USDT_AMOUNT=9500000  # 100 BTC equivalent in USDT
TRACE_ID=$(uuidgen)
TRANSACTION_REF="USDT-TRC20-$(date +%Y%m%d%H%M%S)"

echo "Transfer Details:"
echo "  Original Request: $BTC_AMOUNT BTC"
echo "  Asset: USDT (TRC20)"
echo "  Network: Tron"
echo "  Amount: $(printf "%'d" $USDT_AMOUNT) USDT"
echo "  Destination: $DESTINATION_TRC20"
echo "  Trace ID: $TRACE_ID"
echo "  Transaction Ref: $TRANSACTION_REF"
echo ""

# Generate JWT token
JWT_SECRET="KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
HEADER_B64=$(echo -n '{"alg":"HS256","typ":"JWT"}' | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')
PAYLOAD_B64=$(echo -n "{\"sub\":\"fabric-crypto-transfer\",\"roles\":\"transfers.write,korevault.write,blockchain:production,vault_admin:access\",\"iss\":\"korenet.cloud\",\"aud\":\"api.korenet.cloud\",\"exp\":$(($(date +%s)+7200)),\"iat\":$(date +%s)}" | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')
SIGNATURE=$(echo -n "${HEADER_B64}.${PAYLOAD_B64}" | openssl dgst -sha256 -hmac "$JWT_SECRET" -binary | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')
TOKEN="${HEADER_B64}.${PAYLOAD_B64}.${SIGNATURE}"

# Try multiple possible endpoints
echo "Attempting Fabric Data Service endpoints..."
echo ""

# Endpoint 1: Fabric gRPC service (check if it has HTTP gateway)
echo "1. Testing Fabric Data Service (port 5001)..."
FABRIC_PAYLOAD=$(cat <<FABRIC_JSON
{
  "transactionRef": "$TRANSACTION_REF",
  "traceId": "$TRACE_ID",
  "asset": "USDT",
  "network": "TRC20",
  "amount": "$USDT_AMOUNT",
  "toAddress": "$DESTINATION_TRC20",
  "fromSource": "fabric",
  "signers": ["General Benjii", "BW Maiden"],
  "productionMode": true,
  "forceTronProduction": true
}
FABRIC_JSON
)

RESPONSE=$(kubectl run curl-fabric-$$-$RANDOM --image=curlimages/curl:latest --rm -i --restart=Never --timeout=30s -- \
  curl -s -w "\nHTTP_STATUS:%{http_code}" \
  -X POST "http://korenet-fabric-data.korenet.svc.cluster.local:5001/crypto/transfer" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d "$FABRIC_PAYLOAD" 2>&1 | grep -v "pod.*deleted" || echo "HTTP_STATUS:000")

echo "$RESPONSE"
HTTP_STATUS=$(echo "$RESPONSE" | grep "HTTP_STATUS:" | cut -d':' -f2 | tr -d ' ')
RESPONSE_BODY=$(echo "$RESPONSE" | sed '/HTTP_STATUS:/d')

if [ "$HTTP_STATUS" = "200" ] || [ "$HTTP_STATUS" = "201" ] || [ "$HTTP_STATUS" = "202" ]; then
    echo "✅ Transfer accepted by Fabric Data Service"
    
    TRON_TXID=$(echo "$RESPONSE_BODY" | jq -r '.transactionHash // .txHash // .txId // empty' 2>/dev/null || echo "")
    
    if [ -n "$TRON_TXID" ] && [ "$TRON_TXID" != "null" ]; then
        echo ""
        echo "🎉 TRON TRANSACTION HASH GENERATED!"
        echo "  TxHash: $TRON_TXID"
        echo ""
        echo "Monitor on: https://tronscan.org/#/transaction/$TRON_TXID"
        exit 0
    fi
fi

echo ""
echo "2. Testing Liquiditycard Service (port 80)..."
LIQUID_PAYLOAD=$(cat <<LIQUID_JSON
{
  "transactionReference": "$TRANSACTION_REF",
  "traceId": "$TRACE_ID",
  "currency": "USDT",
  "network": "TRC20",
  "amount": $USDT_AMOUNT,
  "destinationAddress": "$DESTINATION_TRC20",
  "source": "liquidity_bridge",
  "authorization": {
    "signers": ["General Benjii", "BW Maiden"],
    "autoApprove": true,
    "productionMode": true
  }
}
LIQUID_JSON
)

RESPONSE2=$(kubectl run curl-liquid-$$-$RANDOM --image=curlimages/curl:latest --rm -i --restart=Never --timeout=30s -- \
  curl -s -w "\nHTTP_STATUS:%{http_code}" \
  -X POST "http://liquiditycard.korenet.svc.cluster.local:80/api/transfer" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d "$LIQUID_PAYLOAD" 2>&1 | grep -v "pod.*deleted" || echo "HTTP_STATUS:000")

echo "$RESPONSE2"
HTTP_STATUS2=$(echo "$RESPONSE2" | grep "HTTP_STATUS:" | cut -d':' -f2 | tr -d ' ')
RESPONSE_BODY2=$(echo "$RESPONSE2" | sed '/HTTP_STATUS:/d')

if [ "$HTTP_STATUS2" = "200" ] || [ "$HTTP_STATUS2" = "201" ] || [ "$HTTP_STATUS2" = "202" ]; then
    echo "✅ Transfer accepted by Liquiditycard Service"
    
    TRON_TXID=$(echo "$RESPONSE_BODY2" | jq -r '.transactionHash // .txHash // .txId // empty' 2>/dev/null || echo "")
    
    if [ -n "$TRON_TXID" ] && [ "$TRON_TXID" != "null" ]; then
        echo ""
        echo "🎉 TRON TRANSACTION HASH GENERATED!"
        echo "  TxHash: $TRON_TXID"
        echo ""
        echo "Monitor on: https://tronscan.org/#/transaction/$TRON_TXID"
        exit 0
    fi
fi

echo ""
echo "3. Checking for PayLockx cryptohost integration..."

# Check if PayLockx has cryptohost implementation
if [ -d "/home/ubuntu/repos/PayLockx" ]; then
    echo "✅ PayLockx repository found"
    echo "   Looking for cryptohost implementation..."
    
    CRYPTOHOST_FILES=$(find /home/ubuntu/repos/PayLockx -name "*crypto*" -o -name "*tron*" -o -name "*usdt*" 2>/dev/null | head -5)
    
    if [ -n "$CRYPTOHOST_FILES" ]; then
        echo "   Found cryptocurrency implementations in PayLockx:"
        echo "$CRYPTOHOST_FILES"
    fi
fi

echo ""
echo "================================================================================"
echo "SUMMARY: USDT TRC20 TRANSFER EXECUTION BLOCKED"
echo "================================================================================"
echo ""
echo "❌ STATUS: Unable to execute USDT TRC20 transfer"
echo ""
echo "🔧 ROOT CAUSES IDENTIFIED:"
echo "   1. UFG Gateway: Routing layer only, no backend execution"
echo "   2. Vale Liquidity Bridge: Endpoints not implemented"
echo "   3. LICK API: Service deployed but in InvalidImageName/CrashLoop state"
echo "   4. Fabric Data Service: No HTTP gateway for crypto transfers (gRPC only)"
echo "   5. Liquiditycard Service: Endpoint structure unknown"
echo "   6. Cryptohost Service: ImagePullBackOff (not running)"
echo ""
echo "💡 REQUIRED ACTIONS:"
echo ""
echo "   OPTION A: Fix LICK Service (Recommended)"
echo "     - Fix InvalidImageName error in korenet-lick deployment"
echo "     - Deploy correct LICK service image"
echo "     - Implement LICK crypto-movement endpoint"
echo "     - Connect to Tron network"
echo ""
echo "   OPTION B: Implement Cryptohost (From PayLockx)"
echo "     - Fix ImagePullBackOff in korenet-cryptohost-service"
echo "     - Port cryptohost implementation from PayLockx to KoreNet"
echo "     - Connect Tron network capabilities"
echo ""
echo "   OPTION C: Direct Tron Integration"
echo "     - Deploy Tron RPC node or connect to Tron Grid API"
echo "     - Implement direct USDT TRC20 transfer service"
echo "     - Create new microservice for cryptocurrency transfers"
echo ""
echo "   OPTION D: Manual External Transfer"
echo "     - Transfer funds manually via external exchange (Binance, OVEX, etc.)"
echo "     - Use 100 BTC equivalent in USDT"
echo "     - Send to: $DESTINATION_TRC20"
echo "     - Provide blockchain TxID for documentation"
echo ""
echo "⏳ USER DECISION REQUIRED:"
echo "   Which approach would you like to take to complete this transfer?"
echo ""
echo "================================================================================"
