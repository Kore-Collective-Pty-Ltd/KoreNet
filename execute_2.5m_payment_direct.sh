#!/bin/bash

set -e

echo "=========================================="
echo "R2.5M ZAR PAYMENT EXECUTION"
echo "Beneficiary: Dr Li Strydom"
echo "Bank: ABSA Bank"
echo "Account: 4051895797"
echo "Amount: R2,500,000.00 ZAR"
echo "=========================================="
echo ""

if [ -z "$JWT_SECRET" ]; then
    echo "❌ JWT_SECRET environment variable not set"
    echo "Please set JWT_SECRET before running this script"
    exit 1
fi

echo "🔑 Generating production JWT token..."
export KORENET_PROD_TOKEN=$(python3 tools/gen_korenet_token.py "$JWT_SECRET" "bryan@korenet.cloud")

if [ -z "$KORENET_PROD_TOKEN" ]; then
    echo "❌ Failed to generate JWT token"
    exit 1
fi

echo "✅ JWT token generated successfully"
echo ""

echo "💰 Executing R2.5M ZAR payment via gRPC..."
echo ""

kubectl run grpcurl-absa-2-5m-payment --image=fullstorydev/grpcurl:latest --rm -i --restart=Never -- \
  -plaintext \
  -d '{
    "from_vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "to_recipient_code": "ABSA-ZA",
    "account_holder": "Dr Li Strydom",
    "account_number": "4051895797",
    "swift_bic": "ABSAZAJJ",
    "bank_name": "ABSA Bank",
    "currency": "ZAR",
    "amount": "2500000.00",
    "reference": "R2.5M ZAR Payment - Dr Li Strydom ABSA Account",
    "flash_settle": true,
    "anchoring": true,
    "source_bridge": "investec-nostro",
    "payout_route": "sarb-samos->absa",
    "signers": ["bryan-maiden", "general-benjii"],
    "approved_execution": true,
    "dry_run": false,
    "transfer_type": "NOSTRO_BANK_TRANSFER"
  }' \
  fabric-data.default.svc.cluster.local:50051 \
  fabric.payments.v1.Payments/ExecuteTreasuryTransfer

echo ""
echo "=========================================="
echo "✅ PAYMENT EXECUTION COMPLETE"
echo "=========================================="
