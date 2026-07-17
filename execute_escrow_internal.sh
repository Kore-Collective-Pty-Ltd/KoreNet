#!/bin/bash

ESCROW_REQUEST='{
  "contractAddress": "ESC-HIREONEVET-20251027-6AC9009B",
  "operation": "EXECUTE_SETTLEMENT",
  "parameters": {
    "escrowId": "ESC-HIREONEVET-20251027-6AC9009B",
    "settlementId": "SETTLE-2B-USD-20251027-E51178AF",
    "koreId": "KORE-TXN-68ffa034-BA002E96",
    "uetr": "0f0c9fa1-ae1e-40db-96ad-7a00346d36b1",
    "amount": 2000000000.00,
    "currency": "USD",
    "beneficiary": {
      "accountName": "Hire One Vet",
      "accountNumber": "701988997",
      "routingNumber": "111000614",
      "bankName": "Chase Bank",
      "swiftCode": "CHASUS33",
      "contact": {
        "name": "Bob Beringer",
        "email": "bob@hireonevet.com",
        "phone": "+12404756858"
      }
    },
    "orderingCustomer": {
      "name": "KoreNet INF-01-SOV Vault Custody",
      "account": "INVESTEC-NOSTRO-MARJORIE-20B",
      "bank": "Investec Bank Limited",
      "swift": "IVESZAJJXXX"
    },
    "reference": "Escrow settlement — client funds deposit / KoreID: KORE-TXN-68ffa034-BA002E96 / Escrow: ESC-HIREONEVET-20251027-6AC9009B",
    "purpose": "Escrow settlement — client funds deposit, visible & spendable on posting",
    "valueDate": "T+0",
    "flashSettle": true,
    "anchoring": true,
    "superadminOverride": true,
    "autoApprove": true,
    "bypassSignatures": true,
    "swiftDispatch": true,
    "generateMT103": true,
    "generatePACS008": true,
    "markFundsVisible": true,
    "markFundsSpendable": true,
    "multisigRequired": false,
    "complianceChecks": {
      "kycAml": true,
      "sanctionsScreening": true,
      "sourceOfFunds": true
    },
    "notifications": {
      "treasury": "treasury@korenet.cloud",
      "legal": "legal@korenet.cloud",
      "compliance": "compliance@korenet.cloud",
      "client": "bob@hireonevet.com"
    }
  }
}'

echo "================================================================================"
echo "REAL PRODUCTION ESCROW SETTLEMENT - \$2B USD"
echo "================================================================================"
echo "Executing from within korenet-api pod..."
echo "Endpoint: http://localhost:8080/api/lick/universal/escrow/execute"
echo ""

curl -X POST \
  http://localhost:8080/api/lick/universal/escrow/execute \
  -H "Content-Type: application/json" \
  -H "x-sentinel-trace: $(cat /proc/sys/kernel/random/uuid)" \
  -H "idempotency_key: $(cat /proc/sys/kernel/random/uuid)" \
  -d "$ESCROW_REQUEST" \
  -v

echo ""
echo "================================================================================"
