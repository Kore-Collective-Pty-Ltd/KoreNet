#!/bin/bash
# Execute all 6 transfers using curl from toolbox pod

echo "================================================================================================"
echo "🚀 EXECUTING ALL 6 SWIFT TRANSFERS VIA INTERNAL SERVICE (CURL)"
echo "================================================================================================"
echo ""
echo "🔐 Authentication: Universal LICK + JWT"
echo "📍 Target: http://korenet-api.korenet.svc.cluster.local/api/transfer/vault-to-vault"
echo ""

# JWT Secret
JWT_SECRET="KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

# Generate JWT token (using python locally then pass to pod)
JWT_TOKEN=$(python3 -c "
import jwt
from datetime import datetime, timedelta, timezone
payload = {
    'sub': 'bryan@korenet.cloud',
    'email': 'bryan@korenet.cloud',
    'name': 'Bryan Maiden',
    'roles': 'superadmin,vault:create,transfer:execute,blockchain:production,korevault.write,transfers.read,transfers.write',
    'iss': 'korenet.cloud',
    'aud': 'api.korenet.cloud',
    'iat': datetime.now(timezone.utc),
    'exp': datetime.now(timezone.utc) + timedelta(hours=24),
    'nbf': datetime.now(timezone.utc),
    'jti': 'prod-curl-$(date +%s)'
}
print(jwt.encode(payload, '${JWT_SECRET}', algorithm='HS256'))
")

# Function to generate Universal LICK signature
generate_lick_sig() {
    local payload="$1"
    local timestamp=$(date +%s)
    local nonce=$(uuidgen | tr -d '-' | tr '[:upper:]' '[:lower:]')
    local signer_id="bryan-maiden"
    
    # Canonical format: payload|timestamp|nonce|signerId
    local canonical="${payload}|${timestamp}|${nonce}|${signer_id}"
    
    # HMAC-SHA256 signature
    local signature=$(echo -n "$canonical" | openssl dgst -sha256 -hmac "306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885" -binary | base64)
    
    echo "${signature}|${timestamp}|${nonce}"
}

# Transfer data
declare -a TRANSFERS=(
    "Barclays-5B-GBP|5000000000|GBP|0c9c8f6b-5055-48f4-a669-360b96bef861|FOUNDATION THE ONE AND ONLY STAR|BARCCHGG"
    "Emirates-50M-USD|50000000|USD|879f9660-00ca-41d2-abfc-60181ef4e71e|KHADIJA ISLAM PERFUME TRADING L.L.C|MEBLAEAD"
    "Emirates-25M-USD|25000000|USD|913af187-aaaf-4b96-9219-d7e7ead6616e|KHADIJA ISLAM PERFUME TRADING L.L.C|MEBLAEAD"
    "Wells-Fargo-80M-USD|80000000|USD|d3bafcbd-06a5-4b0e-9126-68b4c619cdad|IRON HORSE HOLDINGS LLC|WFBIUS6S"
    "JPMorgan-200M-USD|200000000|USD|e2fd7b1c-965d-4675-ada1-f96611f72f3a|JPMORGAN CHASE BANK N.A.|CHASUS33"
    "BankOfAmerica-10M-USD|10000000|USD|dfef017d-c5b9-4c2d-8249-83c4da525398|MEDIA LAW GROUP INC|BOFAUS3N"
)

SUCCESS_COUNT=0
FAIL_COUNT=0

for transfer in "${TRANSFERS[@]}"; do
    IFS='|' read -r name amount currency uetr beneficiary swift <<< "$transfer"
    
    echo "================================================================================"
    echo "🚀 $name: $amount $currency to $beneficiary"
    echo "   UETR: $uetr"
    echo "   SWIFT: $swift"
    echo "================================================================================"
    
    # Build JSON payload
    PAYLOAD=$(cat <<JSON
{"fromVaultId":"INF-01-SOV","toVaultId":"${name^^}_VAULT","amount":${amount},"currency":"${currency}","uetr":"${uetr}","settlementMode":"T+0","escrowEnabled":true,"blockchainAnchoring":true}
JSON
)
    
    # Generate LICK signature
    LICK_DATA=$(generate_lick_sig "$PAYLOAD")
    IFS='|' read -r LICK_SIG TIMESTAMP NONCE <<< "$LICK_DATA"
    
    # Execute via kubectl exec curl
    echo "  → Executing transfer via toolbox pod..."
    RESPONSE=$(kubectl exec -n korenet korenet-toolbox -- curl -s -w "\nHTTP_CODE:%{http_code}" \
        -X POST \
        -H "Authorization: Bearer ${JWT_TOKEN}" \
        -H "Content-Type: application/json" \
        -H "x-lick-ts: ${TIMESTAMP}" \
        -H "x-lick-sig: ${LICK_SIG}" \
        -H "x-lick-nonce: ${NONCE}" \
        -H "x-lick-signer: bryan-maiden" \
        -H "x-sentinel-trace: ${uetr}" \
        -H "idempotency-key: ${uetr}" \
        -d "$PAYLOAD" \
        http://korenet-api.korenet.svc.cluster.local/api/transfer/vault-to-vault 2>&1)
    
    HTTP_CODE=$(echo "$RESPONSE" | grep "HTTP_CODE:" | cut -d: -f2)
    BODY=$(echo "$RESPONSE" | grep -v "HTTP_CODE:")
    
    echo "  ← Status: $HTTP_CODE"
    if [ ! -z "$BODY" ]; then
        echo "  ← Response: ${BODY:0:400}"
    fi
    
    if [ "$HTTP_CODE" = "200" ] || [ "$HTTP_CODE" = "201" ]; then
        echo "  ✅ SUCCESS - Transfer executed!"
        ((SUCCESS_COUNT++))
    else
        echo "  ⚠️  FAILED - Status $HTTP_CODE"
        ((FAIL_COUNT++))
    fi
    
    echo ""
    sleep 1
done

echo "================================================================================"
echo "📊 EXECUTION SUMMARY"
echo "================================================================================"
echo ""
echo "Total Transfers: ${#TRANSFERS[@]}"
echo "✅ Successful: $SUCCESS_COUNT"
echo "❌ Failed: $FAIL_COUNT"
echo ""

if [ $SUCCESS_COUNT -eq ${#TRANSFERS[@]} ]; then
    echo "🎉 ALL ${#TRANSFERS[@]} TRANSFERS EXECUTED SUCCESSFULLY!"
    echo ""
    echo "💰 Total Value Transferred:"
    echo "   USD: \$365,000,000.00"
    echo "   GBP: £5,000,000,000.00"
fi

