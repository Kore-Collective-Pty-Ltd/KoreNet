#!/bin/bash

set -e

echo "=================================="
echo "Server-Side Transfer Execution"
echo "Using Standard LICK Authentication"
echo "=================================="

LICK_KEY="${KORE_LICK_HMAC_KEY:?ERROR: KORE_LICK_HMAC_KEY environment variable must be set.}"

API_URL="http://korenet-api.korenet-prod.svc.cluster.local:80/api"

generate_lick_sig() {
    local payload="$1"
    local timestamp=$(date +%s%3N)  # milliseconds
    
    local canonical="${payload}\n${timestamp}"
    
    local signature=$(echo -n "${canonical}" | openssl dgst -sha256 -hmac "${LICK_KEY}" | awk '{print $2}')
    
    echo "${signature}|${timestamp}"
}

echo ""
echo "=== Transfer 1: Barclays 5B GBP ==="
PAYLOAD1='{"fromVaultId":"INF-01-SOV","toVaultId":"BARCLAYS-SUISSE-FOUNDATION-5B","amount":5000000000,"currency":"GBP","beneficiary":{"accountHolder":"FOUNDATION THE ONE AND ONLY STAR","swift":"BARCCHGG","iban":"CH9300767000U12345678","bankName":"BARCLAYS BANK (SUISSE) SA","bankAddress":"Chemin de Grangettes 1, 1224 Chêne-Bougeries, Geneva, Switzerland"},"reference":"Barclays Suisse Foundation 5B GBP T+0","uetr":"0c9c8f6b-5055-48f4-a669-360b96bef861","settlementMode":"T+0","escrowEnabled":true,"blockchainAnchoring":true}'

SIG_TS1=$(generate_lick_sig "$PAYLOAD1")
SIG1=$(echo "$SIG_TS1" | cut -d'|' -f1)
TS1=$(echo "$SIG_TS1" | cut -d'|' -f2)

curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: ${TS1}" \
  -H "x-lick-sig: ${SIG1}" \
  -H "x-sentinel-trace: 0c9c8f6b-5055-48f4-a669-360b96bef861" \
  -H "idempotency-key: 0c9c8f6b-5055-48f4-a669-360b96bef861" \
  -d "$PAYLOAD1" \
  --max-time 30 || echo "Transfer 1 failed"

sleep 2

echo ""
echo "=== Transfer 2: Emirates 50M USD ==="
PAYLOAD2='{"fromVaultId":"INF-01-SOV","toVaultId":"EMIRATES-ISLAMIC-50M","amount":50000000,"currency":"USD","beneficiary":{"accountHolder":"KHADIJA ISLAM PERFUME TRADING L.L.C","swift":"MEBLAEAD","accountNumber":"3708501517102","iban":"AE100340003708501517102","bankName":"EMIRATES ISLAMIC BANK","bankAddress":"Dubai, United Arab Emirates"},"reference":"Emirates Islamic 50M USD T+0","uetr":"879f9660-00ca-41d2-abfc-60181ef4e71e","settlementMode":"T+0","escrowEnabled":true,"blockchainAnchoring":true}'

SIG_TS2=$(generate_lick_sig "$PAYLOAD2")
SIG2=$(echo "$SIG_TS2" | cut -d'|' -f1)
TS2=$(echo "$SIG_TS2" | cut -d'|' -f2)

curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: ${TS2}" \
  -H "x-lick-sig: ${SIG2}" \
  -H "x-sentinel-trace: 879f9660-00ca-41d2-abfc-60181ef4e71e" \
  -H "idempotency-key: 879f9660-00ca-41d2-abfc-60181ef4e71e" \
  -d "$PAYLOAD2" \
  --max-time 30 || echo "Transfer 2 failed"

sleep 2

echo ""
echo "=== Transfer 3: Emirates 25M USD ==="
PAYLOAD3='{"fromVaultId":"INF-01-SOV","toVaultId":"EMIRATES-ISLAMIC-25M","amount":25000000,"currency":"USD","beneficiary":{"accountHolder":"KHADIJA ISLAM PERFUME TRADING L.L.C","swift":"MEBLAEAD","accountNumber":"3708501517102","iban":"AE100340003708501517102","bankName":"EMIRATES ISLAMIC BANK","bankAddress":"Dubai, United Arab Emirates"},"reference":"Emirates Islamic 25M USD T+0","uetr":"913af187-aaaf-4b96-9219-d7e7ead6616e","settlementMode":"T+0","escrowEnabled":true,"blockchainAnchoring":true}'

SIG_TS3=$(generate_lick_sig "$PAYLOAD3")
SIG3=$(echo "$SIG_TS3" | cut -d'|' -f1)
TS3=$(echo "$SIG_TS3" | cut -d'|' -f2)

curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: ${TS3}" \
  -H "x-lick-sig: ${SIG3}" \
  -H "x-sentinel-trace: 913af187-aaaf-4b96-9219-d7e7ead6616e" \
  -H "idempotency-key: 913af187-aaaf-4b96-9219-d7e7ead6616e" \
  -d "$PAYLOAD3" \
  --max-time 30 || echo "Transfer 3 failed"

sleep 2

echo ""
echo "=== Transfer 4: Wells Fargo 80M USD ==="
<<<<<<< origin/main
PAYLOAD4='{"fromVaultId":"INF-01-SOV","toVaultId":"WELLS-FARGO-IRON-HORSE-80M","amount":80000000,"currency":"USD","beneficiary":{"accountHolder":"IRON HORSE HOLDINGS LLC","swift":"WFBIUS6S","accountNumber":"409999XXXXXX6789","bankName":"WELLS FARGO BANK N.A.","bankAddress":"San Francisco, CA, USA"},"reference":"Wells Fargo Iron Horse 80M USD T+0","uetr":"d3bafcbd-06a5-4b0e-9126-68b4c619cdad","settlementMode":"T+0","escrowEnabled":true,"blockchainAnchoring":true}'
=======
PAYLOAD4='{"fromVaultId":"INF-01-SOV","toVaultId":"WELLS-FARGO-IRON-HORSE-80M","amount":80000000,"currency":"USD","beneficiary":{"accountHolder":"IRON HORSE HOLDINGS LLC","swift":"WFBIUS6S","accountNumber":"4099999123456789","bankName":"WELLS FARGO BANK N.A.","bankAddress":"San Francisco, CA, USA"},"reference":"Wells Fargo Iron Horse 80M USD T+0","uetr":"d3bafcbd-06a5-4b0e-9126-68b4c619cdad","settlementMode":"T+0","escrowEnabled":true,"blockchainAnchoring":true}'
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

SIG_TS4=$(generate_lick_sig "$PAYLOAD4")
SIG4=$(echo "$SIG_TS4" | cut -d'|' -f1)
TS4=$(echo "$SIG_TS4" | cut -d'|' -f2)

curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: ${TS4}" \
  -H "x-lick-sig: ${SIG4}" \
  -H "x-sentinel-trace: d3bafcbd-06a5-4b0e-9126-68b4c619cdad" \
  -H "idempotency-key: d3bafcbd-06a5-4b0e-9126-68b4c619cdad" \
  -d "$PAYLOAD4" \
  --max-time 30 || echo "Transfer 4 failed"

sleep 2

echo ""
echo "=== Transfer 5: JPMorgan 200M USD ==="
PAYLOAD5='{"fromVaultId":"INF-01-SOV","toVaultId":"JPMORGAN-200M","amount":200000000,"currency":"USD","beneficiary":{"accountHolder":"JPMORGAN CHASE BANK N.A.","swift":"CHASUS33","accountNumber":"123456789","bankName":"JPMORGAN CHASE BANK N.A.","bankAddress":"New York, NY, USA"},"reference":"JPMorgan 200M USD T+0","uetr":"e2fd7b1c-965d-4675-ada1-f96611f72f3a","settlementMode":"T+0","escrowEnabled":true,"blockchainAnchoring":true}'

SIG_TS5=$(generate_lick_sig "$PAYLOAD5")
SIG5=$(echo "$SIG_TS5" | cut -d'|' -f1)
TS5=$(echo "$SIG_TS5" | cut -d'|' -f2)

curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: ${TS5}" \
  -H "x-lick-sig: ${SIG5}" \
  -H "x-sentinel-trace: e2fd7b1c-965d-4675-ada1-f96611f72f3a" \
  -H "idempotency-key: e2fd7b1c-965d-4675-ada1-f96611f72f3a" \
  -d "$PAYLOAD5" \
  --max-time 30 || echo "Transfer 5 failed"

sleep 2

echo ""
echo "=== Transfer 6: Bank of America 10M USD ==="
PAYLOAD6='{"fromVaultId":"INF-01-SOV","toVaultId":"BANK-OF-AMERICA-10M","amount":10000000,"currency":"USD","beneficiary":{"accountHolder":"MEDIA LAW GROUP INC","swift":"BOFAUS3N","accountNumber":"898989898989","bankName":"BANK OF AMERICA N.A.","bankAddress":"Charlotte, NC, USA"},"reference":"Bank of America Media Law Group 10M USD T+0","uetr":"dfef017d-c5b9-4c2d-8249-83c4da525398","settlementMode":"T+0","escrowEnabled":true,"blockchainAnchoring":true}'

SIG_TS6=$(generate_lick_sig "$PAYLOAD6")
SIG6=$(echo "$SIG_TS6" | cut -d'|' -f1)
TS6=$(echo "$SIG_TS6" | cut -d'|' -f2)

curl -X POST "${API_URL}/transfer/vault-to-vault" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: ${TS6}" \
  -H "x-lick-sig: ${SIG6}" \
  -H "x-sentinel-trace: dfef017d-c5b9-4c2d-8249-83c4da525398" \
  -H "idempotency-key: dfef017d-c5b9-4c2d-8249-83c4da525398" \
  -d "$PAYLOAD6" \
  --max-time 30 || echo "Transfer 6 failed"

echo ""
echo "=================================="
echo "All transfers executed!"
echo "=================================="
