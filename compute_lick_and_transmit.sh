#!/bin/bash
# Compute LICK signature and transmit MT199 from inside the pod

set -e

# Get the LICK HMAC key from environment (should be set in pod)
LICK_KEY="${KORE_LICK_HMAC_KEY}"
if [ -z "$LICK_KEY" ]; then
    echo "ERROR: KORE_LICK_HMAC_KEY not set"
    exit 1
fi

# MT199 payload (PascalCase - server will canonicalize to camelCase)
PAYLOAD='{"MessageId":"MT199-20251124-17640086","RelatedReference":"KORE-MT199-20251124182403-345DE52D","Narrative":["TO: INVESTEC BANK LIMITED","SWIFT: IVESZAJJXXX","BRANCH: INVESTEC BANK GRAYSTON DRIVE","","FROM: CITIBANK N.A.","SWIFT: CITIUS33XXX","","SUBJECT: PROOF OF FUNDS - CREDIT LINE NOTIFICATION","","THIS MESSAGE CONFIRMS THAT CITIBANK N.A. HAS ESTABLISHED","A REVOLVING CREDIT FACILITY FOR KORE COLLECTIVE PTY LTD","REGISTRATION NUMBER: 2020/118214/07","","TOTAL CREDIT FACILITY: USD 1,000,000,000,000.00","FACILITY TYPE: REVOLVING CREDIT LINE","STATUS: ACTIVE AND FULLY OPERATIONAL","","PROOF OF FUNDS NOTIFICATION:","AMOUNT: USD 20,000,000,000.00","(TWENTY BILLION UNITED STATES DOLLARS)","","BENEFICIARY: Homesteadharbor Investment (Pty) Ltd","ACCOUNT NUMBER: 10013767685","BANK: INVESTEC BANK LIMITED","SWIFT: IVESZAJJXXX","","REFERENCE: MT199-20251124-17640086","KOREID: KORE-MT199-20251124182403-345DE52D","UETR: ad872ffb-f900-4610-8975-ba28cf3beb7d","","/ACK/REQUEST ACKNOWLEDGMENT"],"SenderBic":"CITIUS33XXX","ReceiverBic":"IVESZAJJXXX","AuthorizedOfficers":{"BW Maiden":"Governor","General Benjii":"Co-Signer","Kore Society":"Sovereign DAO Cooperative"},"DigitalStamp":""}'

# Generate timestamp
TIMESTAMP=$(date +%s)

# The server will canonicalize the PascalCase JSON to camelCase
# We need to compute the signature over the camelCase version
# For now, let's try using Python to compute it correctly

python3 << 'PYTHON_EOF'
import json
import hmac
import hashlib
import os
import sys
import base64

payload_str = os.environ['PAYLOAD']
timestamp = os.environ['TIMESTAMP']
lick_key_str = os.environ['LICK_KEY']

# Parse payload
payload_dict = json.loads(payload_str)

# Convert PascalCase to camelCase (matching C#'s JsonNamingPolicy.CamelCase)
def pascal_to_camel(key):
    if not key:
        return key
    return key[0].lower() + key[1:]

def convert_keys(obj):
    if isinstance(obj, dict):
        return {pascal_to_camel(k): convert_keys(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_keys(item) for item in obj]
    return obj

# Create camelCase version
camel_dict = convert_keys(payload_dict)
canonical = json.dumps(camel_dict, separators=(',', ':'), ensure_ascii=False)

# Decode LICK key
try:
    lick_key = base64.b64decode(lick_key_str)
except:
    lick_key = lick_key_str.encode('utf-8')

# Compute HMAC signature
message = canonical + "\n" + timestamp
signature = hmac.new(lick_key, message.encode('utf-8'), hashlib.sha256).hexdigest()

print(signature)
PYTHON_EOF

SIGNATURE=$(python3 << 'PYTHON_EOF'
import json
import hmac
import hashlib
import os
import base64

payload_str = os.environ['PAYLOAD']
timestamp = os.environ['TIMESTAMP']
lick_key_str = os.environ['LICK_KEY']

payload_dict = json.loads(payload_str)

def pascal_to_camel(key):
    return key[0].lower() + key[1:] if key else key

def convert_keys(obj):
    if isinstance(obj, dict):
        return {pascal_to_camel(k): convert_keys(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_keys(item) for item in obj]
    return obj

camel_dict = convert_keys(payload_dict)
canonical = json.dumps(camel_dict, separators=(',', ':'), ensure_ascii=False)

try:
    lick_key = base64.b64decode(lick_key_str)
except:
    lick_key = lick_key_str.encode('utf-8')

message = canonical + "\n" + timestamp
signature = hmac.new(lick_key, message.encode('utf-8'), hashlib.sha256).hexdigest()
print(signature)
PYTHON_EOF
)

echo "=== MT199 Server-Side Transmission with LICK Authentication ==="
echo "Timestamp: $TIMESTAMP"
echo "Signature: $SIGNATURE"
echo ""

# Transmit with LICK headers
curl -X POST http://localhost:8080/api/swift/mt199 \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: $TIMESTAMP" \
  -H "x-lick-sig: $SIGNATURE" \
  -H "x-lick-signer: bryan-maiden" \
  -d "$PAYLOAD" \
  -w "\n\nHTTP Status: %{http_code}\n" \
  -v

echo ""
echo "=== Transmission Complete ==="
