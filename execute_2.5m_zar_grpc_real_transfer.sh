#!/bin/bash

set -e

KORE_ID="KORE-TXN-$(date -u +%Y%m%d)-$(openssl rand -hex 4 | tr '[:lower:]' '[:upper:]')"

echo "================================================================================"
echo "R2.5M ZAR PAYMENT TO DR LI STRYDOM AT ABSA"
echo "Real Treasury Transfer via fabric-data:7.7.7 gRPC Service"
echo "================================================================================"
echo ""
echo "🆔 Generated KoreID: $KORE_ID"
echo ""
echo "🎯 Transaction Details:"
echo "   Amount: R2,500,000.00 ZAR"
echo "   Source: INVESTEC-NOSTRO-MARJORIE-20B"
echo "   Beneficiary: Dr Li Strydom"
echo "   Account: 4051895797"
echo "   Bank: ABSA Bank (ABSAZAJJ)"
echo "   Branch: 632005"
echo "   Settlement: T+0 Universal Flash via SARB SAMOS → ABSA"
echo ""
echo "📡 Executing gRPC call to fabric-data.default.svc.cluster.local:50051"
echo ""

az aks command invoke \
  --resource-group korenetprod \
  --name akskoreneet \
  --command "kubectl run grpcurl-2-5m-zar-dr-li-strydom --image=fullstorydev/grpcurl:latest --rm -i --restart=Never -- \
    -plaintext \
    -d '{
      \"fromVaultId\": \"INVESTEC-NOSTRO-MARJORIE-20B\",
      \"toRecipientCode\": \"ABSA-ZA\",
      \"accountHolder\": \"Dr Li Strydom\",
      \"accountNumber\": \"4051895797\",
      \"swiftBic\": \"ABSAZAJJ\",
      \"bankName\": \"ABSA Bank\",
      \"currency\": \"ZAR\",
      \"amount\": 2500000.00,
      \"reference\": \"R2.5M ZAR Payment - Dr Li Strydom ABSA Account - $KORE_ID\",
      \"flashSettle\": true,
      \"anchoring\": true,
      \"sourceBridge\": \"investec-nostro\",
      \"payoutRoute\": \"sarb-samos->absa\",
      \"signers\": [\"bryan-maiden\", \"general-benjii\"],
      \"approvedExecution\": true,
      \"dryRun\": false,
      \"transferType\": \"NOSTRO_BANK_TRANSFER\"
    }' \
    fabric-data.default.svc.cluster.local:50051 \
    fabric.payments.v1.Payments/ExecuteTreasuryTransfer"

echo ""
echo "================================================================================"
echo "✅ gRPC EXECUTION COMPLETE"
echo "================================================================================"
