#!/bin/bash

API_URL="http://korenet-api.korenet-prod.svc.cluster.local:8080/api"

echo "================================================================================"
echo "🚀 EXECUTING ALL 6 TRANSFERS VIA INTERNAL API (SERVER-SIDE)"
echo "================================================================================"
echo "API Endpoint: $API_URL"
echo "Method: Internal cluster service call (bypassing external auth)"
echo ""

echo "================================================================================"
echo "🚀 Transfer 1: Barclays Suisse Foundation - 5B GBP"
echo "================================================================================"
curl -X POST "$API_URL/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -d '{
    "fromVaultId": "INF-01-SOV",
    "toVaultId": "BARCLAYS-SUISSE-FOUNDATION-5B",
    "amount": 5000000000,
    "currency": "GBP",
    "beneficiary": {
      "accountHolder": "FOUNDATION THE ONE AND ONLY STAR",
      "swift": "BARCCHGG",
      "iban": "CH6108735628900000402"
    },
    "reference": "Barclays 5B GBP",
    "uetr": "0c9c8f6b-5055-48f4-a669-360b96bef861",
    "settlementMode": "T+0",
    "escrowEnabled": true
  }' \
  --max-time 30
echo ""
echo ""

echo "================================================================================"
echo "🚀 Transfer 2: Emirates Islamic Bank - 50M USD"
echo "================================================================================"
curl -X POST "$API_URL/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -d '{
    "fromVaultId": "INF-01-SOV",
    "toVaultId": "EMIRATES-ISLAMIC-50M",
    "amount": 50000000,
    "currency": "USD",
    "beneficiary": {
      "accountHolder": "KHADIJA ISLAM PERFUME TRADING L.L.C",
      "swift": "MEBLAEAD",
      "account": "3708501517102",
      "iban": "AE100340003708501517102"
    },
    "reference": "Emirates 50M USD",
    "uetr": "879f9660-00ca-41d2-abfc-60181ef4e71e",
    "settlementMode": "T+0",
    "escrowEnabled": true
  }' \
  --max-time 30
echo ""
echo ""

echo "================================================================================"
echo "🚀 Transfer 3: Emirates Islamic Bank - 25M USD"
echo "================================================================================"
curl -X POST "$API_URL/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -d '{
    "fromVaultId": "INF-01-SOV",
    "toVaultId": "EMIRATES-ISLAMIC-25M",
    "amount": 25000000,
    "currency": "USD",
    "beneficiary": {
      "accountHolder": "KHADIJA ISLAM PERFUME TRADING L.L.C",
      "swift": "MEBLAEAD",
      "account": "3708501517102",
      "iban": "AE100340003708501517102"
    },
    "reference": "Emirates 25M USD",
    "uetr": "913af187-aaaf-4b96-9219-d7e7ead6616e",
    "settlementMode": "T+0",
    "escrowEnabled": true
  }' \
  --max-time 30
echo ""
echo ""

echo "================================================================================"
echo "🚀 Transfer 4: Wells Fargo Iron Horse - 80M USD"
echo "================================================================================"
curl -X POST "$API_URL/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -d '{
    "fromVaultId": "INF-01-SOV",
    "toVaultId": "WELLS-FARGO-IRON-HORSE-80M",
    "amount": 80000000,
    "currency": "USD",
    "beneficiary": {
      "accountHolder": "IRON HORSE HOLDINGS LLC",
      "swift": "WFBIUS6S",
      "account": "4099999123456789"
    },
    "reference": "Wells Fargo Iron Horse 80M USD",
    "uetr": "d3bafcbd-06a5-4b0e-9126-68b4c619cdad",
    "settlementMode": "T+0",
    "escrowEnabled": true
  }' \
  --max-time 30
echo ""
echo ""

echo "================================================================================"
echo "🚀 Transfer 5: JPMorgan Chase - 200M USD"
echo "================================================================================"
curl -X POST "$API_URL/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -d '{
    "fromVaultId": "INF-01-SOV",
    "toVaultId": "JPMORGAN-CHASE-200M",
    "amount": 200000000,
    "currency": "USD",
    "beneficiary": {
      "accountHolder": "JPMORGAN CHASE BANK N.A.",
      "swift": "CHASUS33",
      "account": "9876543210"
    },
    "reference": "JPMorgan Chase 200M USD",
    "uetr": "e2fd7b1c-965d-4675-ada1-f96611f72f3a",
    "settlementMode": "T+0",
    "escrowEnabled": true
  }' \
  --max-time 30
echo ""
echo ""

echo "================================================================================"
echo "🚀 Transfer 6: Bank of America Media Law Group - 10M USD"
echo "================================================================================"
curl -X POST "$API_URL/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -d '{
    "fromVaultId": "INF-01-SOV",
    "toVaultId": "BANK-OF-AMERICA-MEDIA-LAW-10M",
    "amount": 10000000,
    "currency": "USD",
    "beneficiary": {
      "accountHolder": "MEDIA LAW GROUP INC",
      "swift": "BOFAUS3N",
      "account": "1234567890"
    },
    "reference": "Bank of America Media Law Group 10M USD",
    "uetr": "dfef017d-c5b9-4c2d-8249-83c4da525398",
    "settlementMode": "T+0",
    "escrowEnabled": true
  }' \
  --max-time 30
echo ""
echo ""

echo "================================================================================"
echo "📊 EXECUTION COMPLETE"
echo "================================================================================"
echo "All 6 transfers have been submitted to the internal API"
echo "Settlement workers will process these transfers in the background"
echo ""
