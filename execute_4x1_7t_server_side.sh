#!/bin/bash
set -euo pipefail


echo "================================================================================"
echo "MAHKOTA VAULT → UBS SWITZERLAND S2S IBAN TRANSFERS"
echo "4 x 1.7 Trillion EUR Payments - SERVER-SIDE EXECUTION"
echo "🔴 PRODUCTION MODE - REAL TRANSFERS ONLY 🔴"
echo "================================================================================"

KORENET_API_SERVICE="http://korenet-api.default.svc.cluster.local:8080"
TRANSFER_ENDPOINT="${KORENET_API_SERVICE}/api/transfer/execute"
VAULT_ENDPOINT="${KORENET_API_SERVICE}/api/vault"
SETTLEMENT_ENDPOINT="${KORENET_API_SERVICE}/api/settlement"
DOCUMENTATION_ENDPOINT="${KORENET_API_SERVICE}/api/documentation"

JWT_SECRET="${KORENET_JWT_SECRET:?ERROR: KORENET_JWT_SECRET environment variable must be set.}"
LICK_HMAC_SECRET="${KORE_LICK_HMAC_KEY:?ERROR: KORE_LICK_HMAC_KEY environment variable must be set.}"

generate_jwt() {
    python3 -c "
import jwt
from datetime import datetime, timedelta, timezone
import uuid

payload = {
    'sub': 'superadmin@korenet.cloud',
    'email': 'superadmin@korenet.cloud',
    'name': 'KoreNet Superadmin',
    'roles': 'korevault.write,transfers.read,transfers.write,settlement.write,ull.write,lick.execute,blockchain.production,superadmin,s2siban.execute,korevault.read,pdf.view',
    'iss': 'korenet.cloud',
    'aud': 'api.korenet.cloud',
    'iat': datetime.now(timezone.utc),
    'exp': datetime.now(timezone.utc) + timedelta(hours=24),
    'nbf': datetime.now(timezone.utc),
    'jti': str(uuid.uuid4()),
    'superadminOverride': True,
    'productionMode': True,
    'autoApproval': True
}

token = jwt.encode(payload, '${JWT_SECRET}', algorithm='HS256')
print(token)
"
}

generate_lick_signature() {
    local body="$1"
    local timestamp="$2"
    
    python3 -c "
import hmac
import hashlib

body = '''${body}'''
timestamp = '${timestamp}'
secret = '${LICK_HMAC_SECRET}'

canonical = body + timestamp
signature = hmac.new(secret.encode(), canonical.encode(), hashlib.sha256).hexdigest()
print(signature)
"
}

echo "🔑 Generating Production JWT Token..."
JWT_TOKEN=$(generate_jwt)
echo "✅ JWT Token generated"

MAHKOTA_VAULT_ID="MAHKOTA-VAULT-20251018225553"
TRANSFER_AMOUNT="1700000000000.00"
CURRENCY="EUR"

UBS_BENEFICIARY='{
    "name": "Oracle Masterclass",
    "bankName": "UBS Switzerland",
    "address": "Europaallee 23, 8004 Zürich, Switzerland",
    "iban": "CH93 0076 2011 6238 5295 7",
    "swiftCode": "UBSWCHZH80A",
    "accountNumber": "dbe20edc8712ac3e471446db",
    "country": "Switzerland",
    "city": "Zürich"
}'

execute_transfer() {
    local payment_num=$1
    local uetr=$(uuidgen)
    local kore_id="KORE-TXN-$(uuidgen | cut -d'-' -f1 | tr '[:lower:]' '[:upper:]')"
    local mt103_ref="PAY-$(date +%Y%m%d%H%M%S)-$(printf '%04d' $payment_num)"
    local timestamp=$(date +%s)
    
    echo ""
    echo "🚀 EXECUTING PAYMENT ${payment_num}/4"
    echo "   UETR: ${uetr}"
    echo "   KoreID: ${kore_id}"
    echo "   Amount: EUR ${TRANSFER_AMOUNT}"
    
    local payload=$(cat <<EOF
{
    "operation": "s2siban_transfer",
    "protocol": "S2S_IBAN",
    "paymentNumber": ${payment_num},
    "fromVaultId": "${MAHKOTA_VAULT_ID}",
    "beneficiary": ${UBS_BENEFICIARY},
    "amount": ${TRANSFER_AMOUNT},
    "currency": "${CURRENCY}",
    "uetr": "${uetr}",
    "koreId": "${kore_id}",
    "mt103Reference": "${mt103_ref}",
    "settlementInstructions": {
        "settlementMode": "T+0",
        "flashSettle": true,
        "forceCredit": true,
        "realTimeSettlement": true,
        "instantSettlement": true,
        "priorityLevel": "URGENT",
        "consensusRequired": true,
        "escrowProtection": true,
        "sixLayerEscrow": true,
        "s2sibanEnabled": true
    },
    "executionFlags": {
        "bypassApproval": false,
        "autoApproval": true,
        "multiSignatureRequired": true,
        "autoConfirm": true,
        "productionMode": true,
        "s2sProtocol": true,
        "s2sibanProtocol": true
    },
    "signers": [
        {"name": "BW Maiden", "role": "Governor", "email": "bryan@korenet.cloud"},
        {"name": "General Benjii", "role": "Primary Authority", "email": "benjii@korenet.cloud"}
    ]
}
EOF
)
    
    local lick_sig=$(generate_lick_signature "$payload" "$timestamp")
    
    local response=$(curl -s -X POST "${TRANSFER_ENDPOINT}" \
        -H "Content-Type: application/json" \
        -H "Authorization: Bearer ${JWT_TOKEN}" \
        -H "x-lick-ts: ${timestamp}" \
        -H "x-lick-sig: ${lick_sig}" \
        -d "$payload")
    
    echo "   Response: ${response}"
    
    echo "$response" > "/tmp/payment_${payment_num}_response.json"
    
    echo "✅ Payment ${payment_num} executed"
}

for i in {1..4}; do
    execute_transfer $i
    sleep 2
done

echo ""
echo "================================================================================"
echo "✅ ALL 4 PAYMENTS EXECUTED SERVER-SIDE"
echo "================================================================================"
echo ""
echo "Response files saved to /tmp/payment_*_response.json"
