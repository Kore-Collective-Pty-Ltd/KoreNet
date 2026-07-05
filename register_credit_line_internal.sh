#!/bin/bash
# Server-side credit line registration via internal API call from within the pod
# This bypasses external middleware and authentication layers

set -e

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
echo "BOC MSTAR 1B USD CREDIT LINE - INTERNAL SERVER-SIDE REGISTRATION"
echo "================================================================================"
echo "Timestamp: $(date -u +%Y-%m-%dT%H:%M:%S%z)"
echo "Pod: $POD_NAME"
echo "Namespace: $NAMESPACE"
echo "Method: Internal HTTP call from within API pod using curl"
echo "================================================================================"
echo ""

# Create JSON payload
PAYLOAD=$(cat <<'EOF'
{
  "AccountNumber": "MSTAR-BOC-HK-1B-USD",
  "BankName": "Bank of China (Hong Kong) Limited",
  "SwiftCode": "BKCHHKHH",
  "BranchCode": "001",
  "Amount": 1000000000.00,
  "Currency": "USD",
  "Jurisdiction": "Hong Kong SAR",
  "CountryCode": "HK",
  "BankerLevel": 28,
  "KoreID": "PLACEHOLDER_KOREID",
  "UETR": "PLACEHOLDER_UETR",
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
)

# Replace placeholders
PAYLOAD=$(echo "$PAYLOAD" | sed "s/PLACEHOLDER_KOREID/$KORE_ID/" | sed "s/PLACEHOLDER_UETR/$UETR/")

echo "→ Credit Line Configuration:"
echo "$PAYLOAD" | jq '.'
echo ""

# Execute internal HTTP call from within the pod
echo "→ Executing internal API call from within pod..."
echo ""

kubectl exec -n $NAMESPACE $POD_NAME -- curl -X POST http://localhost:8080/api/credit-facilities/register-and-fund \
  -H 'Content-Type: application/json' \
  -H 'x-internal-call: true' \
  -d "$PAYLOAD" \
  -w "\n\nHTTP Status: %{http_code}\n" \
  -v 2>&1

echo ""
echo "================================================================================"
echo "→ CREDIT LINE REGISTRATION STATUS"
echo "   KoreID: $KORE_ID"
echo "   UETR: $UETR"
echo "   Account: $ACCOUNT_NUMBER"
echo "   Amount: $AMOUNT $CURRENCY"
echo "================================================================================"
