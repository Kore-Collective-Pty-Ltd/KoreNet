#!/bin/sh
API="http://localhost:8080"
JWT_SECRET="$JWT__SecretKey"
LICK="$LICK__HmacKey"
[ -z "$LICK" ] && LICK="$KORE_LICK_HMAC_KEY"
b64url() { openssl enc -base64 -A | tr '+/' '-_' | tr -d '='; }
KEYHEX=$(printf '%s' "$JWT_SECRET" | openssl dgst -sha256 -binary | od -An -tx1 | tr -d ' \n')
NOW=$(date +%s)
H=$(printf '%s' '{"alg":"HS256","typ":"JWT"}' | b64url)
P=$(printf '%s' "{\"sub\":\"superadmin\",\"email\":\"bryan@korenet.cloud\",\"role\":[\"superadmin\",\"swift:send\",\"account.write\",\"transfers.write\"],\"roles\":\"swift:send,transfers.write,account.write\",\"permissions\":[\"swift:send\",\"account:write\",\"transfers:execute\"],\"iss\":\"korenet.cloud\",\"aud\":\"api.korenet.cloud\",\"iat\":$NOW,\"exp\":$((NOW+3600))}" | b64url)
SIG=$(printf '%s' "$H.$P" | openssl dgst -sha256 -mac HMAC -macopt "hexkey:$KEYHEX" -binary | b64url)
TOKEN="$H.$P.$SIG"

send_mt199() {
  MID="$1"; NARR="$2"; RELATED="$3"
  BODY=$(printf '{"messageId":"%s","narrative":[%s],"relatedReference":"%s","senderBic":"KORENETHAXXX","receiverBic":"SMBCJPJTXXX","authorizedOfficers":{"settlementIdentity":"bryan@korenet.cloud","beneficialOwner":"Bryan Wayne Maiden","ops":"acbops@korenet.cloud"},"digitalStamp":"JPN-SWEEP-RECALL-20261219"}' "$MID" "$NARR" "$RELATED")
  TS=$(date +%s)
  echo "=== $MID -> SMBCJPJTXXX (ts=$TS)"
  curl -s -m 60 -X POST "$API/api/v1/swift/mt199" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -H "X-Idempotency-Key: $(cat /proc/sys/kernel/random/uuid)" \
    -H "x-lick-ts: $TS" -H "x-lick-variant: omega-celestial-sovereign-quantum" \
    -H "X-KoreID: SWIFTNET-MT199-$MID" \
    --data-binary "$BODY" | head -c 1500
  echo
}

NARR_MF='"REQUEST FOR CANCELLATION - SUPERSEDED PAYMENT INSTRUCTION. Payment EUR 100000000000000 to MARINE FOUNDATION account 4108061, payment INTL-SMBC-D622C3D96FB14269 (UETR 8d5f962e-12fc-4f86-8cc9-f8f3492b9fdc) is SUPERSEDED and must not be executed - it declared an unfunded debtor account. The AUTHORITATIVE instruction is pacs.008 payment INTL-ABNA-0C1C0ECF67EF4BCB (UETR 2E5A4E37-4B5F-4F3F-8E44-D280BB1C36B0) drawn on ABN AN AMRO EUR nostro NL91ABNA0417164300 (ABNANL2A) funded from CSRB-EUR-ALLOC-001. Please cancel INTL-SMBC-D622C3D96FB14269 and confirm by MT199/MT292 or pacs.002 RJCT."'
NARR_KT='"REQUEST FOR CANCELLATION - SUPERSEDED PAYMENT INSTRUCTION. Payment EUR 100000000000000 to KUOCHI TSUDA account 3004005003, payment INTL-SMBC-C9B36F0876F1423E (UETR f9137dbc-7158-4560-b092-092bd8ef455a) is SUPERSEDED and must not be executed - it declared an unfunded debtor account. The AUTHORITATIVE instruction is pacs.008 payment INTL-ABNA-C1209C5D9B8E4F2B (UETR D4269447-3CDA-40C3-9B71-67B05E5A53D8) drawn on ABN AMRO EUR nostro NL91ABNA0417164300 (ABNANL2A) funded from CSRB-EUR-ALLOC-001. Please cancel INTL-SMBC-C9B36F0876F1423E and confirm by MT199/MT292 or pacs.002 RJCT."'

send_mt199 "MT199-RECALL-SMBC-MF-20261219-001" "$NARR_MF" "JPN-SWEEP-MARINE-FOUNDATION-100T-ABN-20261219"
send_mt199 "MT199-RECALL-SMBC-KT-20261219-001" "$NARR_KT" "JPN-SWEEP-KUOCHI-TSUDA-100T-ABN-20261219"
