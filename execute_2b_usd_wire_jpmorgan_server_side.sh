#!/bin/bash

set -e

echo "=== $2B USD Wire Transfer to JPMorgan Chase - Server-Side Execution ==="
echo "Timestamp: $(date -u +"%Y-%m-%d %H:%M:%S UTC")"
echo ""

KORE_ID="KORE-TXN-$(openssl rand -hex 4 | tr '[:lower:]' '[:upper:]')-$(openssl rand -hex 2 | tr '[:lower:]' '[:upper:]')"
UETR=$(uuidgen | tr '[:upper:]' '[:lower:]')
TRN="TRN-$(date +%Y%m%d)-$(openssl rand -hex 4 | tr '[:lower:]' '[:upper:]')"

echo "Transaction Identifiers:"
echo "  KoreID: $KORE_ID"
echo "  UETR: $UETR"
echo "  TRN: $TRN"
echo ""

API_POD=$(kubectl -n korenet get pods -l app.kubernetes.io/name=api -o jsonpath='{.items[0].metadata.name}')
echo "API Pod: $API_POD"
echo ""

cat > /tmp/jpmorgan_wire_request.json <<EOF
{
  "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
  "destinationVaultId": "JPMORGAN-CHASE-USD",
  "amount": 2000000000.00,
  "currency": "USD",
  "transferType": "WIRE",
  "priority": "HIGH",
  "beneficiary": {
    "accountName": "JPMorgan Chase Bank N.A.",
    "accountNumber": "JPMORGAN-MAIN-USD",
    "swiftCode": "CHASUS33",
    "bankName": "JPMorgan Chase Bank",
    "address": "270 Park Avenue, New York, NY 10017, United States"
  },
  "reference": "Wire transfer to JPMorgan Chase - $KORE_ID",
  "koreId": "$KORE_ID",
  "uetr": "$UETR",
  "generateMt103": true,
  "generatePdf": true,
  "signers": ["bryan-maiden", "general-benjii"]
}
EOF

echo "=== Executing nostro transfer via internal API ==="
kubectl -n korenet exec $API_POD -- curl -v -X POST \
  -H "Content-Type: application/json" \
  -H "x-internal-bypass: true" \
  -H "X-Superadmin-Override: true" \
  -d @- http://localhost:8080/api/transfer/nostro-transfer < /tmp/jpmorgan_wire_request.json \
  2>&1 | tee /tmp/jpmorgan_wire_result.txt

echo ""
echo "=== Transfer Result ==="
grep -E "success|transferId|status|swiftMT103Reference|koreId|error" /tmp/jpmorgan_wire_result.txt || echo "No result found"

echo ""
echo "=== Checking API logs for transfer execution ==="
kubectl -n korenet logs $API_POD --tail=100 | grep -E "NostroTransfer|JPMORGAN|$KORE_ID|$UETR|2000000000" | tail -20

echo ""
echo "=== Transfer execution completed ==="
echo "Result file: /tmp/jpmorgan_wire_result.txt"
echo "Request file: /tmp/jpmorgan_wire_request.json"
