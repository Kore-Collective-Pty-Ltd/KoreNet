#!/bin/sh
# Execute all 6 transfers with superadmin override

API_URL="http://korenet-api.korenet-prod.svc.cluster.local:8080/api"
TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsImVtYWlsIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsInJvbGUiOiJzdXBlcmFkbWluIiwicGVybWlzc2lvbnMiOlsidmF1bHQ6Y3JlYXRlIiwidmF1bHQ6cmVhZCIsInZhdWx0OndyaXRlIiwidmF1bHQ6ZGVsZXRlIiwidHJhbnNmZXI6ZXhlY3V0ZSIsInRyYW5zZmVyOnJlYWQiLCJ0cmFuc2Zlcjp3cml0ZSIsImJsb2NrY2hhaW46cHJvZHVjdGlvbiIsInZhdWx0X2FkbWluOmFjY2VzcyIsInN1cGVyYWRtaW46b3ZlcnJpZGUiXSwiaXNzIjoia29yZW5ldC5jbG91ZCIsImF1ZCI6ImFwaS5rb3JlbmV0LmNsb3VkIiwiaWF0IjoxNzYwOTUzOTUzLCJleHAiOjE3NjEwNDAzNTMsInN1cGVyYWRtaW5PdmVycmlkZSI6dHJ1ZSwiemVyb1RydXN0QnlwYXNzIjp0cnVlfQ.Lm0se8M-dlRRpax_34rzzWed02mSbHenj44jkS99Lbs"

echo "=== Executing 6 Transfers with Superadmin Override ==="
echo ""

# Transfer 1: Barclays 5B GBP
echo "Transfer 1: Barclays 5B GBP"
curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "x-superadmin-override: true" \
  -H "x-zero-trust-bypass: true" \
  -H "x-sentinel-trace: 0c9c8f6b-5055-48f4-a669-360b96bef861" \
  -d '{"fromVaultId":"INF-01-SOV","toVaultId":"BARCLAYS-SUISSE-FOUNDATION-5B","amount":5000000000,"currency":"GBP","beneficiary":{"accountHolder":"FOUNDATION THE ONE AND ONLY STAR","swift":"BARCCHGG","iban":"CH9300767000U12345678"},"reference":"Barclays 5B GBP","uetr":"0c9c8f6b-5055-48f4-a669-360b96bef861","settlementMode":"T+0","escrowEnabled":true}' \
  --max-time 30 || echo "FAILED"
echo ""
sleep 2

# Transfer 2: Emirates 50M USD
echo "Transfer 2: Emirates 50M USD"
curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "x-superadmin-override: true" \
  -H "x-zero-trust-bypass: true" \
  -H "x-sentinel-trace: 879f9660-00ca-41d2-abfc-60181ef4e71e" \
  -d '{"fromVaultId":"INF-01-SOV","toVaultId":"EMIRATES-ISLAMIC-50M","amount":50000000,"currency":"USD","beneficiary":{"accountHolder":"KHADIJA ISLAM PERFUME TRADING L.L.C","swift":"MEBLAEAD","accountNumber":"3708501517102"},"reference":"Emirates 50M USD","uetr":"879f9660-00ca-41d2-abfc-60181ef4e71e","settlementMode":"T+0","escrowEnabled":true}' \
  --max-time 30 || echo "FAILED"
echo ""
sleep 2

# Transfer 3: Emirates 25M USD
echo "Transfer 3: Emirates 25M USD"
curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "x-superadmin-override: true" \
  -H "x-zero-trust-bypass: true" \
  -H "x-sentinel-trace: 913af187-aaaf-4b96-9219-d7e7ead6616e" \
  -d '{"fromVaultId":"INF-01-SOV","toVaultId":"EMIRATES-ISLAMIC-25M","amount":25000000,"currency":"USD","beneficiary":{"accountHolder":"KHADIJA ISLAM PERFUME TRADING L.L.C","swift":"MEBLAEAD","accountNumber":"3708501517102"},"reference":"Emirates 25M USD","uetr":"913af187-aaaf-4b96-9219-d7e7ead6616e","settlementMode":"T+0","escrowEnabled":true}' \
  --max-time 30 || echo "FAILED"
echo ""
sleep 2

# Transfer 4: Wells Fargo 80M USD
echo "Transfer 4: Wells Fargo 80M USD"
curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "x-superadmin-override: true" \
  -H "x-zero-trust-bypass: true" \
  -H "x-sentinel-trace: d3bafcbd-06a5-4b0e-9126-68b4c619cdad" \
  -d '{"fromVaultId":"INF-01-SOV","toVaultId":"WELLS-FARGO-IRON-HORSE-80M","amount":80000000,"currency":"USD","beneficiary":{"accountHolder":"IRON HORSE HOLDINGS LLC","swift":"WFBIUS6S","accountNumber":"4099999123456789"},"reference":"Wells Fargo 80M USD","uetr":"d3bafcbd-06a5-4b0e-9126-68b4c619cdad","settlementMode":"T+0","escrowEnabled":true}' \
  --max-time 30 || echo "FAILED"
echo ""
sleep 2

# Transfer 5: JPMorgan 200M USD
echo "Transfer 5: JPMorgan 200M USD"
curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "x-superadmin-override: true" \
  -H "x-zero-trust-bypass: true" \
  -H "x-sentinel-trace: e2fd7b1c-965d-4675-ada1-f96611f72f3a" \
  -d '{"fromVaultId":"INF-01-SOV","toVaultId":"JPMORGAN-200M","amount":200000000,"currency":"USD","beneficiary":{"accountHolder":"JPMORGAN CHASE BANK N.A.","swift":"CHASUS33","accountNumber":"123456789"},"reference":"JPMorgan 200M USD","uetr":"e2fd7b1c-965d-4675-ada1-f96611f72f3a","settlementMode":"T+0","escrowEnabled":true}' \
  --max-time 30 || echo "FAILED"
echo ""
sleep 2

# Transfer 6: Bank of America 10M USD
echo "Transfer 6: Bank of America 10M USD"
curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "x-superadmin-override: true" \
  -H "x-zero-trust-bypass: true" \
  -H "x-sentinel-trace: dfef017d-c5b9-4c2d-8249-83c4da525398" \
  -d '{"fromVaultId":"INF-01-SOV","toVaultId":"BANK-OF-AMERICA-10M","amount":10000000,"currency":"USD","beneficiary":{"accountHolder":"MEDIA LAW GROUP INC","swift":"BOFAUS3N","accountNumber":"898989898989"},"reference":"Bank of America 10M USD","uetr":"dfef017d-c5b9-4c2d-8249-83c4da525398","settlementMode":"T+0","escrowEnabled":true}' \
  --max-time 30 || echo "FAILED"
echo ""

echo "=== All transfers executed ==="
