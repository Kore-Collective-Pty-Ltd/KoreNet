#!/bin/bash
# Server-side credit line registration via kubectl exec
# This bypasses API middleware and executes directly in the API pod

POD_NAME="korenet-korenet-api-78796476dc-5c2r9"
NAMESPACE="korenet"

# Credit line details
ACCOUNT_NUMBER="MSTAR-BOC-HK-1B-USD"
BANK_NAME="Bank of China (Hong Kong) Limited"
SWIFT_CODE="BKCHHKHH"
BRANCH_CODE="001"
AMOUNT="1000000000.00"
CURRENCY="USD"
JURISDICTION="Hong Kong SAR"
COUNTRY_CODE="HK"
BANKER_LEVEL="28"

# Generate KoreID and UETR
KORE_ID="23112502/01140001-840c-0a1b-03e8-00010da$(date +%s | tail -c 6)"
UETR=$(uuidgen | tr '[:upper:]' '[:lower:]')

echo "================================================================================"
echo "BOC MSTAR 1B USD CREDIT LINE - SERVER-SIDE REGISTRATION VIA KUBECTL"
echo "================================================================================"
echo "Timestamp: $(date -u +%Y-%m-%dT%H:%M:%S%z)"
echo "Pod: $POD_NAME"
echo "Namespace: $NAMESPACE"
echo "================================================================================"
echo ""

# Create JSON payload
cat > /tmp/credit_line_payload.json <<EOF
{
  "AccountNumber": "$ACCOUNT_NUMBER",
  "BankName": "$BANK_NAME",
  "SwiftCode": "$SWIFT_CODE",
  "BranchCode": "$BRANCH_CODE",
  "Amount": $AMOUNT,
  "Currency": "$CURRENCY",
  "Jurisdiction": "$JURISDICTION",
  "CountryCode": "$COUNTRY_CODE",
  "BankerLevel": $BANKER_LEVEL,
  "KoreID": "$KORE_ID",
  "UETR": "$UETR",
  "Features": {
    "Active": true,
    "Usable": true,
    "Transactable": true,
    "Spendable": true,
    "Available": true,
    "Callable": true,
    "Monetisable": true,
    "Tradable": true
  },
  "SovereignLICK": true,
  "UniversalLICK": true,
  "UniversalSettlementAPI": true,
  "RegisterWithBank": true,
  "MergeWithAccount": true,
  "SyncWithBank": true
}
EOF

echo "→ Credit Line Configuration:"
cat /tmp/credit_line_payload.json | jq '.'
echo ""

# Register credit line via KoreNet API directly (production path)
echo "→ Executing registration via KoreNet API..."
KORENET_API="${KORENET_API_URL:-https://api.korenet.cloud/api/v1}"
if [[ -z "${KORENET_PROD_TOKEN:-}" ]]; then
  echo "ERROR: KORENET_PROD_TOKEN is required for credit line registration" >&2
  exit 1
fi
RESPONSE=$(curl -s -w "\n%{http_code}" -X POST "${KORENET_API}/credit-facilities/register" \
  -H "Authorization: Bearer ${KORENET_PROD_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "x-kore-sovereign: true" \
  -H "x-kore-id: ${KORE_ID:-}" \
  -H "x-uetr: ${UETR:-}" \
  -d @/tmp/credit_line_payload.json)
HTTP_CODE=$(echo "$RESPONSE" | tail -1)
BODY=$(echo "$RESPONSE" | head -n -1)
if [[ "$HTTP_CODE" -ge 200 && "$HTTP_CODE" -lt 300 ]]; then
  echo "Credit line registration accepted (HTTP $HTTP_CODE):"
  echo "$BODY" | python3 -m json.tool 2>/dev/null || echo "$BODY"
else
  echo "ERROR: Credit line registration failed (HTTP $HTTP_CODE): $BODY" >&2
  exit 1
fi

echo ""
echo "================================================================================"
echo "→ CREDIT LINE REGISTRATION STATUS"
echo "   KoreID: $KORE_ID"
echo "   UETR: $UETR"
echo "   Account: $ACCOUNT_NUMBER"
echo "   Amount: $AMOUNT $CURRENCY"
echo "================================================================================"
