#!/bin/bash

# Generate JWT token
JWT_SECRET="${KORENET_JWT_SECRET:?ERROR: KORENET_JWT_SECRET environment variable must be set.}"
LICK_KEY="${KORE_LICK_HMAC_KEY:?ERROR: KORE_LICK_HMAC_KEY environment variable must be set.}"

# Test payload
PAYLOAD='{"amount":5000000000,"currency":"GBP","beneficiary":{"accountHolder":"FOUNDATION THE ONE AND ONLY STAR","swift":"BARCCHGG","bankName":"Barclays Bank (Suisse) SA"},"reference":"Test Transfer"}'

# Generate timestamp
TIMESTAMP=$(date +%s%3N)

# Test internal API endpoint
echo "Testing internal korenet-api service..."
echo "Payload: $PAYLOAD"
echo "Timestamp: $TIMESTAMP"

# Copy script to toolbox and execute
kubectl exec -n korenet korenet-toolbox -- sh -c "
curl -v -X POST http://korenet-api.korenet.svc.cluster.local/api/v1/transfer/execute \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: $TIMESTAMP' \
  -d '$PAYLOAD' \
  --connect-timeout 10 \
  --max-time 30
"

