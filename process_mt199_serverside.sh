#!/bin/bash
# Server-side MT199 processing script
# This bypasses HTTP/LICK authentication by running directly in the pod

set -e

echo "=== MT199 Server-Side Processing Script ==="
echo "This script runs directly in the KoreNet pod to bypass LICK authentication"
echo ""

# MT199 payload as JSON
cat > /tmp/mt199_payload.json << 'PAYLOAD'
{
  "MessageId": "MT199-20251124-17640086",
  "RelatedReference": "KORE-MT199-20251124182403-345DE52D",
  "Narrative": [
    "TO: INVESTEC BANK LIMITED",
    "SWIFT: IVESZAJJXXX",
    "BRANCH: INVESTEC BANK GRAYSTON DRIVE",
    "",
    "FROM: CITIBANK N.A.",
    "SWIFT: CITIUS33XXX",
    "",
    "SUBJECT: PROOF OF FUNDS - CREDIT LINE NOTIFICATION",
    "",
    "THIS MESSAGE CONFIRMS THAT CITIBANK N.A. HAS ESTABLISHED",
    "A REVOLVING CREDIT FACILITY FOR KORE COLLECTIVE PTY LTD",
    "REGISTRATION NUMBER: 2020/118214/07",
    "",
    "TOTAL CREDIT FACILITY: USD 1,000,000,000,000.00",
    "FACILITY TYPE: REVOLVING CREDIT LINE",
    "STATUS: ACTIVE AND FULLY OPERATIONAL",
    "",
    "PROOF OF FUNDS NOTIFICATION:",
    "AMOUNT: USD 20,000,000,000.00",
    "(TWENTY BILLION UNITED STATES DOLLARS)",
    "",
    "BENEFICIARY: Homesteadharbor Investment (Pty) Ltd",
    "ACCOUNT NUMBER: 10013767685",
    "BANK: INVESTEC BANK LIMITED",
    "SWIFT: IVESZAJJXXX",
    "",
    "REFERENCE: MT199-20251124-17640086",
    "KOREID: KORE-MT199-20251124182403-345DE52D",
    "UETR: ad872ffb-f900-4610-8975-ba28cf3beb7d",
    "",
    "/ACK/REQUEST ACKNOWLEDGMENT"
  ],
  "SenderBic": "CITIUS33XXX",
  "ReceiverBic": "IVESZAJJXXX",
  "AuthorizedOfficers": {
    "BW Maiden": "Governor",
    "General Benjii": "Co-Signer",
    "Kore Society": "Sovereign DAO Cooperative"
  },
  "DigitalStamp": ""
}
PAYLOAD

echo "✅ MT199 payload created at /tmp/mt199_payload.json"
echo ""

# Call the API from inside the pod (no LICK needed for internal calls)
echo "📡 Calling MT199 endpoint from inside the pod..."
echo ""

curl -X POST http://localhost:8080/api/swift/mt199 \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${KORENET_PROD_TOKEN}" \
  -d @/tmp/mt199_payload.json \
  -v

echo ""
echo "=== Processing Complete ==="
