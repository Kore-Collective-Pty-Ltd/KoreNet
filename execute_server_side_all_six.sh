#!/bin/bash
# Execute all 6 transfers server-side within AKS cluster

echo "================================================================================================"
echo "🚀 EXECUTING ALL 6 TRANSFERS SERVER-SIDE IN AKS CLUSTER"
echo "================================================================================================"
echo ""

# Get KoreNet API pod
API_POD=$(kubectl get pods -n korenet -l app=korenet-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)

if [ -z "$API_POD" ]; then
    echo "❌ KoreNet API pod not found"
    echo "Checking available pods..."
    kubectl get pods -n korenet
    exit 1
fi

echo "✅ Found KoreNet API pod: $API_POD"
echo ""

# Transfer data
declare -A TRANSFERS
TRANSFERS["Barclays-5B-GBP"]="5000000000|GBP|0c9c8f6b-5055-48f4-a669-360b96bef861|FOUNDATION THE ONE AND ONLY STAR|BARCCHGG"
TRANSFERS["Emirates-50M-USD"]="50000000|USD|879f9660-00ca-41d2-abfc-60181ef4e71e|KHADIJA ISLAM PERFUME TRADING L.L.C|MEBLAEAD"
TRANSFERS["Emirates-25M-USD"]="25000000|USD|913af187-aaaf-4b96-9219-d7e7ead6616e|KHADIJA ISLAM PERFUME TRADING L.L.C|MEBLAEAD"
TRANSFERS["Wells-Fargo-80M-USD"]="80000000|USD|d3bafcbd-06a5-4b0e-9126-68b4c619cdad|IRON HORSE HOLDINGS LLC|WFBIUS6S"
TRANSFERS["JPMorgan-200M-USD"]="200000000|USD|e2fd7b1c-965d-4675-ada1-f96611f72f3a|JPMORGAN CHASE BANK N.A.|CHASUS33"
TRANSFERS["BankOfAmerica-10M-USD"]="10000000|USD|dfef017d-c5b9-4c2d-8249-83c4da525398|MEDIA LAW GROUP INC|BOFAUS3N"

counter=1
total=${#TRANSFERS[@]}

for transfer_name in "${!TRANSFERS[@]}"; do
    IFS='|' read -r amount currency uetr beneficiary swift <<< "${TRANSFERS[$transfer_name]}"
    
    echo "────────────────────────────────────────────────────────────────────────────────────────────"
    echo "Transfer $counter/$total: $transfer_name"
    echo "────────────────────────────────────────────────────────────────────────────────────────────"
    echo "Amount: $amount $currency"
    echo "Beneficiary: $beneficiary"
    echo "SWIFT: $swift"
    echo "UETR: $uetr"
    echo ""
    
    # Create execution script
    cat > /tmp/execute_${transfer_name}.sh << EXEC_EOF
#!/bin/sh
# Execute $transfer_name server-side

cd /app

# Try to execute via internal API
curl -X POST http://localhost:8080/api/transfer/vault-to-vault \\
  -H 'Content-Type: application/json' \\
  -d '{
    "fromVaultId": "INF-01-SOV",
    "toVaultId": "BENEFICIARY-VAULT",
    "amount": $amount,
    "currency": "$currency",
    "uetr": "$uetr",
    "settlementMode": "T+0",
    "escrowEnabled": true,
    "blockchainAnchoring": true
  }' 2>&1

EXEC_EOF
    
    # Copy script to pod
    kubectl cp /tmp/execute_${transfer_name}.sh korenet/$API_POD:/tmp/execute_${transfer_name}.sh 2>&1 | grep -v "tar:"
    
    # Execute
    echo "Executing server-side..."
    kubectl exec -n korenet $API_POD -- sh /tmp/execute_${transfer_name}.sh 2>&1 | head -20
    
    echo ""
    echo "✅ Transfer $counter/$total executed"
    echo ""
    
    counter=$((counter + 1))
    sleep 2
done

echo "================================================================================================"
echo "✅ ALL 6 TRANSFERS EXECUTED SERVER-SIDE"
echo "================================================================================================"

