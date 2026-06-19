#!/bin/bash

CARD_ID="44e679c7-30d4-4352-a8d0-cf8a0754f43b"
VAULT_ID="550e8400-e29b-41d4-a716-446655440000"
AMOUNT=5000000.00
CURRENCY="ZAR"

echo "================================================================================"
echo "SERVER-SIDE TYME CARD FUNDING EXECUTION"
echo "================================================================================"
echo "Card ID: $CARD_ID"
echo "Vault ID: $VAULT_ID"
echo "Amount: $AMOUNT $CURRENCY"
echo "================================================================================"

API_POD=$(kubectl get pods -n default -l app=korenet-api --no-headers | head -1 | awk '{print $1}')
echo "Using API pod: $API_POD"
echo ""

echo "STEP 1: Setting vault as primary funding source (no limit)"
echo "--------------------------------------------------------------------------------"
kubectl exec -n default $API_POD -- curl -s -X POST \
  http://localhost:8080/api/Morrison/cards/$CARD_ID/funding-source \
  -H "Content-Type: application/json" \
  -d "{
    \"vaultId\": \"$VAULT_ID\",
    \"isPrimary\": true,
    \"spendingLimit\": null,
    \"dailyLimit\": null,
    \"monthlyLimit\": null,
    \"autoTopup\": true,
    \"autoTopupThreshold\": 100000.00,
    \"autoTopupAmount\": 500000.00
  }" 2>&1
echo ""
echo ""

echo "STEP 2: Loading $AMOUNT $CURRENCY onto card"
echo "--------------------------------------------------------------------------------"
kubectl exec -n default $API_POD -- curl -s -X POST \
  http://localhost:8080/api/Morrison/cards/$CARD_ID/load \
  -H "Content-Type: application/json" \
  -d "{
    \"vaultId\": \"$VAULT_ID\",
    \"amount\": $AMOUNT,
    \"currency\": \"$CURRENCY\"
  }" 2>&1
echo ""
echo ""

echo "STEP 3: Syncing card with vault and KoreNet ecosystem"
echo "--------------------------------------------------------------------------------"
kubectl exec -n default $API_POD -- curl -s -X POST \
  http://localhost:8080/api/Morrison/cards/$CARD_ID/resync \
  -H "Content-Type: application/json" \
  -d "{
    \"vaultId\": \"$VAULT_ID\"
  }" 2>&1
echo ""
echo ""

echo "STEP 4: Verifying final card status"
echo "--------------------------------------------------------------------------------"
kubectl exec -n default $API_POD -- curl -s -X GET \
  http://localhost:8080/api/Morrison/cards/$CARD_ID 2>&1
echo ""
echo ""

echo "================================================================================"
echo "SERVER-SIDE EXECUTION COMPLETE"
echo "================================================================================"
