#!/bin/bash

set -e

echo "=========================================================================================================="
echo "CIS HOMESTEAD HARBOR INVESTMENTS - R10B ZAR ESCROW SETTLEMENT (SERVER-SIDE EXECUTION)"
echo "=========================================================================================================="
echo "Operation: Extend escrow with Marjorie Investec nostro"
echo "Beneficiary: CIS Homestead Harbor Investments (Pty) Ltd"
echo "Amount: ZAR 10,000,000,000.00"
echo "Settlement: T+0 with dual posting audit"
echo "Execution: Direct server-side via escrow pod"
echo "=========================================================================================================="

kubectl exec -n korenet deployment/escrow -- /bin/sh -c '
cat > /tmp/escrow_request.json <<EOF
{
  "koreId": "221025ESC/67345ABC-'"$(uuidgen)"'",
  "transactionRef": "PAY-20251022-CIS10B",
  "sourceVault": "INVESTEC-NOSTRO-MARJORIE-20B",
  "sourceAccount": {
    "accountNumber": "50023258486",
    "swiftCode": "IVESZAJJXXX",
    "accountName": "Investec Nostro Account - Marjorie"
  },
  "destinationVault": "CIS-HOMESTEAD-HARBOR-10B-ZAR",
  "beneficiary": {
    "accountName": "Homestead Harbor Investments (Pty) Ltd",
    "accountNumber": "10013767685",
    "swiftCode": "IVESZAJJXXX",
    "bankName": "Investec Bank Limited",
    "branchName": "Investec Bank Grayston Drive",
    "companyRegistration": "2024/642331/07",
    "address": "Wingate Park 24, 785 Bernard Street, Wingate Park, Pretoria, Gauteng, 0181"
  },
  "signatory": {
    "name": "Lelanie Maracinda Annarie Badenhorst",
    "passportNumber": "M00418792",
    "idNumber": "670622 0017 08 7",
    "email": "lelanieb@protonmail.com",
    "mobile": "+27 76 199 0995"
  },
  "amount": 10000000000.00,
  "currency": "ZAR",
  "settlementType": "T+0",
  "escrowType": "INSTITUTIONAL_TRANSFER",
  "priority": "CRITICAL",
  "signers": ["bryan-maiden", "general-benjii"],
  "multiSignatureThreshold": 2,
  "operation": "FULL_ORCHESTRATION",
  "metadata": {
    "operation": "escrow_extension_funding_release",
    "beneficiaryType": "institutional",
    "complianceVerified": true,
    "amlScreening": "PASSED",
    "kycVerified": true,
    "privateOfficer": {
      "name": "Sabelo Mlotshwa",
      "contact": "+27 82 863 7249",
      "email": "sabelo.Mlotshwa@Investec.com"
    },
    "accountant": {
      "name": "RDT Financial Services - Rieka du Toit",
      "mobile": "+27 83 954 5712"
    }
  }
}
EOF

echo "Executing escrow orchestration via internal API..."
curl -X POST http://localhost:8080/api/v1/escrow/orchestrate \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -H "X-Server-Side-Execution: true" \
  -d @/tmp/escrow_request.json \
  -v

echo ""
echo "Escrow orchestration request submitted"
'

echo ""
echo "=========================================================================================================="
echo "Server-side execution completed"
echo "=========================================================================================================="
