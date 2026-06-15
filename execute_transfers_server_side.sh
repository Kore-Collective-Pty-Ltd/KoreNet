#!/bin/bash

set -e

echo "=========================================="
echo "Server-Side Transfer Execution"
echo "=========================================="

declare -A TRANSFERS=(
    ["Barclays-5B-GBP"]="5000000000|GBP|BARCCHGG|0c9c8f6b-5055-48f4-a669-360b96bef861|FOUNDATION THE ONE AND ONLY STAR|CH9300767000U12345678"
    ["Emirates-50M-USD"]="50000000|USD|MEBLAEAD|879f9660-00ca-41d2-abfc-60181ef4e71e|KHADIJA ISLAM PERFUME TRADING L.L.C|AE100340003708501517102"
    ["Emirates-25M-USD"]="25000000|USD|MEBLAEAD|913af187-aaaf-4b96-9219-d7e7ead6616e|KHADIJA ISLAM PERFUME TRADING L.L.C|AE100340003708501517102"
    ["Wells-Fargo-80M-USD"]="80000000|USD|WFBIUS6S|d3bafcbd-06a5-4b0e-9126-68b4c619cdad|IRON HORSE HOLDINGS LLC|123456789"
    ["JPMorgan-200M-USD"]="200000000|USD|CHASUS33|e2fd7b1c-965d-4675-ada1-f96611f72f3a|JPMORGAN CHASE BANK N.A.|987654321"
    ["BankOfAmerica-10M-USD"]="10000000|USD|BOFAUS3N|dfef017d-c5b9-4c2d-8249-83c4da525398|MEDIA LAW GROUP INC|456789123"
)

for transfer_name in "${!TRANSFERS[@]}"; do
    IFS='|' read -r amount currency swift uetr beneficiary account <<< "${TRANSFERS[$transfer_name]}"
    
    echo ""
    echo "=========================================="
    echo "Executing: $transfer_name"
    echo "=========================================="
    echo "Amount: $amount $currency"
    echo "Beneficiary: $beneficiary"
    echo "SWIFT: $swift"
    echo "UETR: $uetr"
    
    cat > /tmp/transfer_payload.json <<EOF
{
  "fromVaultId": "INF-01-SOV",
  "toVaultId": "BENEFICIARY-VAULT",
  "amount": $amount,
  "currency": "$currency",
  "beneficiary": {
    "accountHolder": "$beneficiary",
    "accountNumber": "$account",
    "swift": "$swift"
  },
  "reference": "$transfer_name T+0 Transfer",
  "uetr": "$uetr",
  "settlementMode": "T+0",
  "escrowEnabled": true,
  "blockchainAnchoring": true
}
EOF

    curl -X POST http://localhost:8080/api/transfer/vault-to-vault \
        -H "Content-Type: application/json" \
        -H "x-internal-auth: server-side-execution" \
        -d @/tmp/transfer_payload.json \
        -w "\nHTTP Status: %{http_code}\n" \
        -o /tmp/transfer_response.json
    
    echo "Response:"
    cat /tmp/transfer_response.json | jq '.' || cat /tmp/transfer_response.json
    
    sleep 2
done

echo ""
echo "=========================================="
echo "All transfers executed"
echo "=========================================="
