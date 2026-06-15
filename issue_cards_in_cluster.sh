#!/bin/bash

JWT_TOKEN="$1"

if [ -z "$JWT_TOKEN" ]; then
    echo "Usage: $0 <JWT_TOKEN>"
    exit 1
fi

RECIPIENTS=(
    "Craig Ard:craig.ard@spartanglobal.com"
    "Robert Terhune:robert.terhune@korenet.cloud"
    "Guy Vandal:guy.vandal@korenet.cloud"
    "David A Ford:david.ford@korenet.cloud"
    "Zaheer Sheikh:zaheer.sheikh@korenet.cloud"
    "Brett A Riley:brett.riley@korenet.cloud"
    "General Benjii Nakamoto:benjii@korenet.cloud"
    "Luke Lee:luke.lee@korenet.cloud"
    "Lara Lavi:lara.lavi@korenet.cloud"
    "Erwin Mulder:erwin.mulder@korenet.cloud"
)

echo "=========================================="
echo "KoreOne Global Black Card Issuance"
echo "=========================================="
echo ""

SUCCESS_COUNT=0
FAIL_COUNT=0

for recipient_data in "${RECIPIENTS[@]}"; do
    IFS=':' read -r name email <<< "$recipient_data"
    
    echo "Issuing card to: $name"
    
    PAYLOAD=$(cat <<EOF
{
  "productId": "KOREONE-GLOBAL-BLACK-SERIES",
  "holderKoreId": "$name",
  "shippingAddress": {
    "line1": "KoreNet Headquarters",
    "line2": "Suite 100",
    "city": "Cape Town",
    "state": "Western Cape",
    "postalCode": "8001",
    "country": "ZA"
  },
  "currency": "USD",
  "metadata": {
    "cardSeries": "Black Series",
    "cardProduct": "KoreOne Global Black",
    "holderEmail": "$email",
    "issuedBy": "KoreNet Production System",
    "issuedAt": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "productionMode": "true"
  }
}
EOF
)
    
    RESPONSE=$(curl -s -w "\n%{http_code}" -X POST \
        http://korecard.korenet.svc.cluster.local:8080/v1/cards/issue/physical \
        -H "Authorization: Bearer $JWT_TOKEN" \
        -H "Content-Type: application/json" \
        -d "$PAYLOAD")
    
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | head -n-1)
    
    if [ "$HTTP_CODE" = "200" ]; then
        echo "  ✅ Success! Response: $BODY"
        SUCCESS_COUNT=$((SUCCESS_COUNT + 1))
    else
        echo "  ❌ Failed (HTTP $HTTP_CODE): $BODY"
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
    
    echo ""
done

echo "=========================================="
echo "Summary"
echo "=========================================="
echo "✅ Successful: $SUCCESS_COUNT/10"
echo "❌ Failed: $FAIL_COUNT/10"
