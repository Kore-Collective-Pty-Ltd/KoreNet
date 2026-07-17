#!/bin/bash

set -e

echo "================================================================================"
echo "MAHKOTA VAULT → UBS SWITZERLAND S2S IBAN TRANSFERS"
echo "4 x 1.7 Trillion EUR Payments - Internal Execution with LICK Auth"
echo "================================================================================"
echo ""

INTERNAL_ENDPOINT="http://korenet-api.default.svc.cluster.local:8080/api/transfer/execute"

LICK_SECRET="306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885"

TRANSFER_AMOUNT=1700000000000
CURRENCY="EUR"
UBS_NAME="Oracle Masterclass"
UBS_ACCOUNT="dbe20edc8712ac3e471446db"
UBS_IBAN="CH93 0076 2011 6238 5295 7"
UBS_SWIFT="UBSWCHZH80A"
UBS_ADDRESS="Europaallee 23, 8004 Zurich, Switzerland"
SIGNERS='["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"]'

POD_NAME=$(kubectl get pods -n default -l app=korenet-api --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')

if [ -z "$POD_NAME" ]; then
    echo "❌ No running KoreNet API pods found"
    exit 1
fi

echo "✅ Using pod: $POD_NAME"
echo ""

for i in {1..4}; do
    echo "================================================================================"
    echo "🚀 EXECUTING PAYMENT $i/4"
    echo "================================================================================"
    
    UETR=$(uuidgen | tr '[:upper:]' '[:lower:]')
    KORE_ID="KORE-TXN-$(uuidgen | tr -d '-' | cut -c1-8 | tr '[:lower:]' '[:upper:]')-$(uuidgen | tr -d '-' | cut -c1-4 | tr '[:lower:]' '[:upper:]')"
    NONCE=$(uuidgen | tr '[:upper:]' '[:lower:]')
    TIMESTAMP=$(date +%s)
    SIGNER_ID="bryan-maiden"
    
    PAYLOAD=$(cat <<EOF
{"koreId":"$KORE_ID","uetr":"$UETR","amount":$TRANSFER_AMOUNT,"currency":"$CURRENCY","originatorName":"Mahkota Ledger Sovereign Perpetual Vault","originatorAccount":"INVESTEC-NOSTRO-MARJORIE-20B","beneficiaryName":"$UBS_NAME","beneficiaryAccount":"$UBS_ACCOUNT","beneficiaryIban":"$UBS_IBAN","beneficiarySwiftBic":"$UBS_SWIFT","beneficiaryAddress":"$UBS_ADDRESS","reference":"S2S IBAN Transfer $i/4 - Mahkota to UBS Switzerland - $KORE_ID","priority":"COMPLIANCE","requireAmlCheck":true,"requireSanctionsScreening":true,"useEscrow":false,"flashSettlement":true,"signers":$SIGNERS}
EOF
)
    
    SIGNATURE_PAYLOAD="${PAYLOAD}|${TIMESTAMP}|${NONCE}|${SIGNER_ID}"
    LICK_SIG=$(echo -n "$SIGNATURE_PAYLOAD" | openssl dgst -sha256 -hmac "$LICK_SECRET" -binary | base64)
    
    echo "   UETR: $UETR"
    echo "   KoreID: $KORE_ID"
    echo "   Amount: EUR $(printf "%'d" $TRANSFER_AMOUNT)"
    echo "   Beneficiary: $UBS_NAME"
    echo "   IBAN: $UBS_IBAN"
    echo "   LICK Timestamp: $TIMESTAMP"
    echo "   LICK Nonce: $NONCE"
    echo ""
    
    echo "📡 Executing transfer via internal endpoint with LICK auth..."
    
    RESULT=$(kubectl exec -n default $POD_NAME -- sh -c "
        curl -s -X POST '$INTERNAL_ENDPOINT' \
        -H 'Content-Type: application/json' \
        -H 'x-lick-ts: $TIMESTAMP' \
        -H 'x-lick-sig: $LICK_SIG' \
        -H 'x-lick-nonce: $NONCE' \
        -H 'x-lick-signer: $SIGNER_ID' \
        -H 'x-sentinel-trace: $(uuidgen)' \
        -H 'Idempotency-Key: $(uuidgen)' \
        -d '$PAYLOAD' \
        -w '\n%{http_code}'
    " 2>&1)
    
    HTTP_CODE=$(echo "$RESULT" | tail -1)
    RESPONSE=$(echo "$RESULT" | head -n -1)
    
    echo "📥 Response Status: $HTTP_CODE"
    
    if [ "$HTTP_CODE" = "200" ] || [ "$HTTP_CODE" = "201" ]; then
        echo "✅ PAYMENT $i SUCCESS"
        echo "$RESPONSE" | jq '.' 2>/dev/null || echo "$RESPONSE"
        echo "$RESPONSE" > "/tmp/payment_${i}_success.json"
    else
        echo "❌ PAYMENT $i FAILED"
        echo "$RESPONSE"
        echo "$RESPONSE" > "/tmp/payment_${i}_failed.json"
    fi
    
    echo ""
    
    if [ $i -lt 4 ]; then
        sleep 2
    fi
done

echo "================================================================================"
echo "EXECUTION SUMMARY"
echo "================================================================================"

SUCCESS_COUNT=$(ls /tmp/payment_*_success.json 2>/dev/null | wc -l)
FAILED_COUNT=$(ls /tmp/payment_*_failed.json 2>/dev/null | wc -l)

echo "✅ Successful: $SUCCESS_COUNT/4"
echo "❌ Failed: $FAILED_COUNT/4"
echo ""

if [ $SUCCESS_COUNT -gt 0 ]; then
    echo "✅ Successful Payments:"
    for file in /tmp/payment_*_success.json; do
        if [ -f "$file" ]; then
            PAYMENT_NUM=$(basename "$file" | sed 's/payment_\([0-9]\)_success.json/\1/')
            TRN=$(jq -r '.trn // "N/A"' "$file" 2>/dev/null)
            UETR=$(jq -r '.uetr // "N/A"' "$file" 2>/dev/null)
            echo "  Payment $PAYMENT_NUM: TRN=$TRN, UETR=$UETR"
        fi
    done
    echo ""
fi

if [ $FAILED_COUNT -gt 0 ]; then
    echo "❌ Failed Payments:"
    for file in /tmp/payment_*_failed.json; do
        if [ -f "$file" ]; then
            PAYMENT_NUM=$(basename "$file" | sed 's/payment_\([0-9]\)_failed.json/\1/')
            ERROR=$(cat "$file" | head -c 200)
            echo "  Payment $PAYMENT_NUM: $ERROR"
        fi
    done
fi

echo ""
echo "✅ Internal cluster execution with LICK authentication completed"
