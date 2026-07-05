#!/bin/bash
# Execute all 6 transfers via gRPC Fabric ExecuteTreasuryTransfer

echo "================================================================================================"
echo "🚀 EXECUTING ALL 6 SWIFT TRANSFERS VIA gRPC FABRIC"
echo "================================================================================================"
echo ""
echo "🔐 Method: ExecuteTreasuryTransfer via fabric.payments.v1.Payments"
echo "📍 Target: common-fabric.korenet.svc.cluster.local:50051"
echo ""

# Check if grpcurl is available in toolbox
echo "Checking for grpcurl in toolbox..."
if kubectl exec -n korenet korenet-toolbox -- which grpcurl >/dev/null 2>&1; then
    echo "✅ grpcurl found in toolbox"
else
    echo "⚠️  grpcurl not found, installing..."
    kubectl exec -n korenet korenet-toolbox -- sh -c "wget -q https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz && tar -xzf grpcurl_1.8.9_linux_x86_64.tar.gz && mv grpcurl /usr/local/bin/ && chmod +x /usr/local/bin/grpcurl"
fi

# Copy proto files to toolbox
echo "Copying proto files to toolbox..."
kubectl cp Fabric.Data/Protos/payments.proto korenet/korenet-toolbox:/tmp/payments.proto

# Transfer data
declare -a TRANSFERS=(
    "Barclays-5B-GBP|5000000000|GBP|0c9c8f6b-5055-48f4-a669-360b96bef861|FOUNDATION THE ONE AND ONLY STAR|BARCCHGG|CH9300767000U12345678"
    "Emirates-50M-USD|50000000|USD|879f9660-00ca-41d2-abfc-60181ef4e71e|KHADIJA ISLAM PERFUME TRADING L.L.C|MEBLAEAD|AE100340003708501517102"
    "Emirates-25M-USD|25000000|USD|913af187-aaaf-4b96-9219-d7e7ead6616e|KHADIJA ISLAM PERFUME TRADING L.L.C|MEBLAEAD|AE100340003708501517102"
    "Wells-Fargo-80M-USD|80000000|USD|d3bafcbd-06a5-4b0e-9126-68b4c619cdad|IRON HORSE HOLDINGS LLC|WFBIUS6S|WELLS-FARGO-IRON-HORSE-80M"
    "JPMorgan-200M-USD|200000000|USD|e2fd7b1c-965d-4675-ada1-f96611f72f3a|JPMORGAN CHASE BANK N.A.|CHASUS33|JPMORGAN-200M"
    "BankOfAmerica-10M-USD|10000000|USD|dfef017d-c5b9-4c2d-8249-83c4da525398|MEDIA LAW GROUP INC|BOFAUS3N|BANK-OF-AMERICA-10M"
)

SUCCESS_COUNT=0
FAIL_COUNT=0

for transfer in "${TRANSFERS[@]}"; do
    IFS='|' read -r name amount currency uetr beneficiary swift account <<< "$transfer"
    
    echo "================================================================================"
    echo "🚀 $name: $amount $currency to $beneficiary"
    echo "   UETR: $uetr"
    echo "   SWIFT: $swift"
    echo "   Account: $account"
    echo "================================================================================"
    
    # Build gRPC request JSON
    REQUEST=$(cat <<JSON
{
  "from_vault_id": "INF-01-SOV",
  "to_recipient_code": "${swift}",
  "account_holder": "${beneficiary}",
  "account_number": "${account}",
  "swift_bic": "${swift}",
  "bank_name": "${beneficiary}",
  "currency": "${currency}",
  "amount": ${amount},
  "reference": "${name} T+0 UETR:${uetr}",
  "flash_settle": true,
  "anchoring": true,
  "source_bridge": "korenet-vault",
  "payout_route": "swift-mt103",
  "signers": ["bryan-maiden", "general-benjii"],
  "approved_execution": true,
  "dry_run": false,
  "transfer_type": "SWIFT_MT103"
}
JSON
)
    
    echo "  → Executing via gRPC Fabric..."
    
    # Execute gRPC call from toolbox
    RESPONSE=$(kubectl exec -n korenet korenet-toolbox -- grpcurl \
        -plaintext \
        -import-path /tmp \
        -proto /tmp/payments.proto \
        -d "$REQUEST" \
        common-fabric.korenet.svc.cluster.local:50051 \
        fabric.payments.v1.Payments/ExecuteTreasuryTransfer 2>&1)
    
    echo "  ← Response: ${RESPONSE:0:500}"
    
    if echo "$RESPONSE" | grep -q "transfer_id"; then
        TRANSFER_ID=$(echo "$RESPONSE" | grep -oP '"transfer_id":\s*"\K[^"]+')
        echo "  ✅ SUCCESS - Transfer ID: $TRANSFER_ID"
        ((SUCCESS_COUNT++))
    else
        echo "  ⚠️  FAILED"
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
    echo "🎉 ALL ${#TRANSFERS[@]} TRANSFERS EXECUTED SUCCESSFULLY VIA gRPC FABRIC!"
    echo ""
    echo "💰 Total Value Transferred:"
    echo "   USD: \$365,000,000.00"
    echo "   GBP: £5,000,000,000.00"
fi

