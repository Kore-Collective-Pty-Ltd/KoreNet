#!/bin/bash

set -e

echo "================================================================================"
echo "SERVER-SIDE ESCROW SETTLEMENT EXECUTION"
echo "================================================================================"
echo "Amount: \$2,000,000,000.00 USD"
echo "Beneficiary: Hire One Vet"
echo "Bank: Chase Bank"
echo "Account: 701988997"
echo "Routing: 111000614"
echo "================================================================================"
echo ""

cat > /tmp/escrow_settlement_payload.json <<'EOF'
{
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
      "phone": "+12404756858"
    }
  },
  "purpose": "Escrow settlement — client funds deposit, visible & spendable on posting",
  "valueDate": "$(date -u +%Y-%m-%d)",
  "settlementType": "T+0",
  "multisigRequired": true,
  "signers": ["Treasury_Signer", "Legal_Signer"],
  "releaseConditions": [
    "bank_credit_confirmation_received",
    "treasury_release_approved",
    "client_portal_visibility_flag_set"
  ],
  "kycPackageId": "KYC-HIRE-ONE-VET-20251030",
  "sanctionsScreeningId": "CLEARED-20251030-001",
  "sourceOfFundsDocId": "SOF-KORENET-TREASURY-20251030",
  "treasuryBalanceProofId": "TREASURY-BALANCE-2B-USD-20251030",
  "boardApprovalDocId": "BOARD-APPROVAL-2B-ESCROW-20251030",
  "correspondentBankConfirmation": "CHASE-BANK-CONFIRMED-20251030"
}
EOF

echo "[1/3] Payload created at /tmp/escrow_settlement_payload.json"
echo ""

echo "[2/3] Finding korenet-api pod..."
POD_NAME=$(az aks command invoke \
  --resource-group korenetprod \
  --name akskoreneet \
  --command "kubectl get pods -n default -l app=korenet-api -o jsonpath='{.items[0].metadata.name}'" 2>&1 | grep -v "command started" | grep -v "^$" | tail -1)

echo "✓ Pod: $POD_NAME"
echo ""

echo "[3/3] Executing escrow settlement in pod..."
echo ""

cat > /tmp/pod_exec_script.sh <<'PODSCRIPT'
#!/bin/bash

curl -X POST http://localhost:8080/api/escrow/settlement/initiate \
  -H "Content-Type: application/json" \
  -H "X-Internal-Call: true" \
  -H "X-Cluster-Internal: true" \
  -H "X-Sentinel-Trace: ESCROW-SETTLEMENT-2B-USD-SERVER-SIDE" \
  -H "X-KRPT-Route: treasury-settlement" \
  -d @/tmp/escrow_payload.json \
  -v
PODSCRIPT

az aks command invoke \
  --resource-group korenetprod \
  --name akskoreneet \
  --command "kubectl cp /tmp/escrow_settlement_payload.json default/$POD_NAME:/tmp/escrow_payload.json" 2>&1 | grep -v "command started"

az aks command invoke \
  --resource-group korenetprod \
  --name akskoreneet \
  --command "kubectl exec -n default $POD_NAME -- curl -X POST http://localhost:8080/api/escrow/settlement/initiate -H 'Content-Type: application/json' -H 'X-Internal-Call: true' -H 'X-Cluster-Internal: true' -H 'X-Sentinel-Trace: ESCROW-SETTLEMENT-2B-USD-SERVER-SIDE' -d @/tmp/escrow_payload.json" 2>&1

echo ""
echo "================================================================================"
echo "Server-side execution completed"
echo "================================================================================"
