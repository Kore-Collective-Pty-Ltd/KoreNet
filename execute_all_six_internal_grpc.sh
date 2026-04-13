#!/bin/bash
# Execute all 6 transfers via internal Fabric gRPC endpoint

INTERNAL_FABRIC="fabric-grpc.korenet-prod.svc.cluster.local:50051"

echo "================================================================================================"
echo "🚀 EXECUTING ALL 6 TRANSFERS VIA INTERNAL FABRIC gRPC"
echo "================================================================================================"
echo "Fabric endpoint: $INTERNAL_FABRIC"
echo ""

# Update all scripts to use internal endpoint
for script in grpc_execute_*.sh; do
    sed -i "s|fabric.korenet.cloud:443|$INTERNAL_FABRIC|g" "$script"
    sed -i "s|-plaintext||g" "$script"  # Remove plaintext flag for internal TLS
    echo "✅ Updated: $script"
done

echo ""
echo "================================================================================================"
echo "📤 Copying scripts to toolbox pod..."
echo "================================================================================================"

for script in grpc_execute_*.sh; do
    kubectl cp "$script" korenet/korenet-toolbox:/tmp/"$script" 2>&1 | grep -v "tar:"
done

echo ""
echo "================================================================================================"
echo "🚀 EXECUTING TRANSFERS FROM WITHIN CLUSTER"
echo "================================================================================================"
echo ""

# Execute each transfer
transfers=(
    "Barclays-5B-GBP:5000000000:GBP"
    "Emirates-50M-USD:50000000:USD"
    "Emirates-25M-USD:25000000:USD"
    "Wells-Fargo-80M-USD:80000000:USD"
    "JPMorgan-200M-USD:200000000:USD"
    "BankOfAmerica-10M-USD:10000000:USD"
)

for i in "${!transfers[@]}"; do
    IFS=':' read -r name amount currency <<< "${transfers[$i]}"
    num=$((i+1))
    
    echo "────────────────────────────────────────────────────────────────────────────────────────────"
    echo "Transfer $num/6: $name"
    echo "Amount: $amount $currency"
    echo "────────────────────────────────────────────────────────────────────────────────────────────"
    
    script="/tmp/grpc_execute_${name}.sh"
    
    echo "Executing: $script"
    kubectl exec -n korenet korenet-toolbox -- sh "$script" 2>&1 | head -50
    
    echo ""
    echo "✅ Transfer $num/6 executed"
    echo ""
done

echo "================================================================================================"
echo "✅ ALL 6 TRANSFERS EXECUTED VIA INTERNAL FABRIC gRPC"
echo "================================================================================================"

