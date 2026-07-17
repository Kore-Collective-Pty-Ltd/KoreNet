#!/bin/bash
# Server-side registration of Spartan Global Barclays account via kubectl exec

set -e

echo "================================================================================"
echo "Spartan Global Inc - Server-Side Barclays Account Registration"
echo "================================================================================"
echo ""

# Configuration
VAULT_ID="BARC-INSTITUTIONAL-7C2D4E6F"
BANK_NAME="Barclays Plc London"
SWIFT_CODE="BARCGB22"
SORT_CODE="200000"
ACCOUNT_NUMBER="PENDING-ASSIGNMENT"
IBAN="PENDING-ASSIGNMENT"
ENTITY_NAME="Spartan Global Inc"
ACCOUNT_TYPE="Elite Corporate"
JURISDICTION="Barclays"

echo "📋 Registration Details:"
echo "   Vault ID: $VAULT_ID"
echo "   Bank: $BANK_NAME"
echo "   SWIFT: $SWIFT_CODE"
echo "   Sort Code: $SORT_CODE"
echo "   Account Number: $ACCOUNT_NUMBER"
echo "   IBAN: $IBAN"
echo "   Entity: $ENTITY_NAME"
echo "   Account Type: $ACCOUNT_TYPE"
echo ""

# Find a running KoreNet API pod
echo "🔍 Finding KoreNet API pod..."
API_POD=$(kubectl get pods -n korenet -l app=korenet-api --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)

if [ -z "$API_POD" ]; then
    echo "❌ No running KoreNet API pod found"
    exit 1
fi

echo "✅ Found API pod: $API_POD"
echo ""

# Create JSON payload
PAYLOAD=$(cat <<PAYLOAD_EOF
{
  "vaultId": "$VAULT_ID",
  "bankName": "$BANK_NAME",
  "swiftCode": "$SWIFT_CODE",
  "routingNumber": "$SORT_CODE",
  "iban": "$IBAN",
  "accountNumber": "$ACCOUNT_NUMBER",
  "authorizedSigners": ["Craig Ard", "Spartan Global Inc"],
  "jurisdiction": "$JURISDICTION"
}
PAYLOAD_EOF
)

echo "📡 Executing registration via server-side API call..."
echo ""

# Execute curl from within the pod to call localhost API
kubectl exec -n korenet "$API_POD" -- curl -s -X POST \
  http://localhost:8080/api/BankRegistration/register-bank-account \
  -H "Content-Type: application/json" \
  -H "X-KoreNet-Client: spartan-global-registration/v1.0" \
  -d "$PAYLOAD" > /tmp/spartan_registration_result.json

RESULT_CODE=$?

if [ $RESULT_CODE -eq 0 ]; then
    echo "✅ Registration completed"
    echo ""
    echo "📄 Response:"
    cat /tmp/spartan_registration_result.json | jq '.' 2>/dev/null || cat /tmp/spartan_registration_result.json
    echo ""
    
    # Save result
    mkdir -p docs/kyc/spartan_global
    cp /tmp/spartan_registration_result.json docs/kyc/spartan_global/barclays_registration_result.json
    echo "💾 Result saved to: docs/kyc/spartan_global/barclays_registration_result.json"
else
    echo "❌ Registration failed with code: $RESULT_CODE"
    cat /tmp/spartan_registration_result.json 2>/dev/null
    exit 1
fi

echo ""
echo "================================================================================"
echo "✅ Spartan Global Barclays Account Registration Complete"
echo "================================================================================"
