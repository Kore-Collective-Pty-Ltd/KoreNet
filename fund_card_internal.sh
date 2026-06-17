#!/bin/bash

CARD_ID="44e679c7-30d4-4352-a8d0-cf8a0754f43b"
VAULT_ID="550e8400-e29b-41d4-a716-446655440000"
AMOUNT=5000000.00
CURRENCY="ZAR"

echo "=================================="
echo "Internal Card Funding Execution"
echo "=================================="
echo "Card ID: $CARD_ID"
echo "Vault ID: $VAULT_ID"
echo "Amount: $AMOUNT $CURRENCY"
echo "=================================="

echo ""
echo "Attempting card funding via localhost:8080..."

curl -X POST "http://localhost:8080/api/Vault/$VAULT_ID/card-transaction" \
  -H "Content-Type: application/json" \
  -d "{
    \"cardId\": \"$CARD_ID\",
    \"amount\": $AMOUNT,
    \"currency\": \"$CURRENCY\",
    \"transactionType\": \"LOAD\",
    \"merchantName\": \"Kore Collective - Initial Funding\",
    \"authorizedSigners\": [\"bryan-maiden\", \"system-auto-approve\"]
  }" \
  -w "\nHTTP_CODE: %{http_code}\n"

echo ""
echo "=================================="
echo "Verifying card status..."

curl -X GET "http://localhost:8080/api/Morrison/cards/$CARD_ID" \
  -H "Content-Type: application/json" \
  -w "\nHTTP_CODE: %{http_code}\n"

echo ""
echo "=================================="
echo "Funding execution completed"
echo "=================================="
