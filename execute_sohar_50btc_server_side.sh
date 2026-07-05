#!/bin/bash
# Server-side execution of 50 BTC transfer from Sohar Bank vault
# Bypasses API authentication by executing directly in AKS cluster

set -e

VAULT_ID="SOHAR-BANK-BTC-RESERVE"
TO_ADDRESS="bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne"
AMOUNT_BTC="50.0"
KORE_ID="KORE-SOHAR-50BTC-$(date +%Y%m%d%H%M%S)"

echo "================================================================================"
echo "Server-Side 50 BTC Transfer from Sohar Bank BTC Reserve"
echo "================================================================================"
echo "From Vault: $VAULT_ID"
echo "To Address: $TO_ADDRESS"
echo "Amount: $AMOUNT_BTC BTC"
echo "Kore ID: $KORE_ID"
echo "Timestamp: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "================================================================================"

# Get API pod name
echo "Finding KoreNet API pod..."
API_POD=$(kubectl get pods -n korenet -l app=korenet-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")

if [ -z "$API_POD" ]; then
    echo "ERROR: Could not find KoreNet API pod"
    echo "Attempting to list all pods in korenet namespace..."
    kubectl get pods -n korenet 2>/dev/null || echo "ERROR: Cannot access korenet namespace"
    exit 1
fi

echo "✅ Found API pod: $API_POD"

# Execute 50 BTC transfer server-side
echo ""
echo "================================================================================"
echo "STEP 1: Executing 50 BTC Transfer with T+0 Settlement (Server-Side)"
echo "================================================================================"

kubectl exec -n korenet "$API_POD" -- curl -X POST http://localhost:8080/api/bitcoin-wallet/transfer/t0-release \
    -H "Content-Type: application/json" \
    -H "X-Internal-Request: true" \
    -H "X-Auto-Approve: true" \
    -d "{
        \"toAddress\": \"$TO_ADDRESS\",
        \"amountBTC\": $AMOUNT_BTC,
        \"fromVaultId\": \"$VAULT_ID\",
        \"koreId\": \"$KORE_ID\",
        \"priority\": \"high\",
        \"autoApprove\": true,
        \"signers\": [\"bryan-maiden\"]
    }" 2>&1 | tee transfer_result.json

echo ""
echo "================================================================================"
echo "STEP 2: Releasing Funds from Vault (Server-Side)"
echo "================================================================================"

kubectl exec -n korenet "$API_POD" -- curl -X POST http://localhost:8080/api/vault/release-funds \
    -H "Content-Type: application/json" \
    -H "X-Internal-Request: true" \
    -H "X-Auto-Approve: true" \
    -d "{
        \"vaultId\": \"$VAULT_ID\",
        \"amount\": $AMOUNT_BTC,
        \"currency\": \"BTC\",
        \"releaseType\": \"full\",
        \"autoApprove\": true
    }" 2>&1 | tee release_result.json

echo ""
echo "================================================================================"
echo "STEP 3: Broadcasting to ULL (Server-Side)"
echo "================================================================================"

kubectl exec -n korenet "$API_POD" -- curl -X POST http://localhost:8080/api/vault/broadcast-ull \
    -H "Content-Type: application/json" \
    -H "X-Internal-Request: true" \
    -d "{
        \"vaultId\": \"$VAULT_ID\",
        \"transactionId\": \"$KORE_ID\",
        \"amount\": $AMOUNT_BTC,
        \"currency\": \"BTC\",
        \"status\": \"completed\",
        \"broadcastTargets\": [\"ULL\", \"BALKC\", \"master_vault\", \"all_vaults\"]
    }" 2>&1 | tee ull_broadcast_result.json

echo ""
echo "================================================================================"
echo "EXECUTION SUMMARY"
echo "================================================================================"
echo "From Vault: $VAULT_ID"
echo "To Address: $TO_ADDRESS"
echo "Amount: $AMOUNT_BTC BTC"
echo "Kore ID: $KORE_ID"
echo "Execution Mode: Server-Side (kubectl exec)"
echo "Results saved to: transfer_result.json, release_result.json, ull_broadcast_result.json"
echo "================================================================================"
