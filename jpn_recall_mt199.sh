#!/bin/sh
# MT199 cancellation notices for the 4 superseded Japan-sweep dispatches.
API="http://localhost:8080"
JWT_SECRET="$JWT__SecretKey"
LICK="$LICK__HmacKey"
[ -z "$LICK" ] && LICK="$KORE_LICK_HMAC_KEY"

b64url() { openssl enc -base64 -A | tr '+/' '-_' | tr -d '='; }
hexkey() {
  # $1 = secret; base64-decode if possible else raw utf8
  D=$(printf '%s' "$1" | base64 -d 2>/dev/null)
  if [ -n "$D" ]; then printf '%s' "$D" | xxd -p -c 256; else printf '%s' "$1" | xxd -p -c 256; fi
}

KEYHEX=$(printf '%s' "$JWT_SECRET" | openssl dgst -sha256 -binary | xxd -p -c 256)
NOW=$(date +%s)
H=$(printf '%s' '{"alg":"HS256","typ":"JWT"}' | b64url)
P=$(printf '%s' "{\"sub\":\"superadmin\",\"email\":\"bryan@korenet.cloud\",\"role\":[\"superadmin\",\"swift:send\",\"account.write\",\"transfers.write\"],\"roles\":\"swift:send,transfers.write,account.write\",\"permissions\":[\"swift:send\",\"account:write\",\"transfers:execute\"],\"iss\":\"korenet.cloud\",\"aud\":\"api.korenet.cloud\",\"iat\":$NOW,\"exp\":$((NOW+3600))}" | b64url)
SIG=$(printf '%s' "$H.$P" | openssl dgst -sha256 -mac HMAC -macopt "hexkey:$KEYHEX" -binary | b64url)
TOKEN="$H.$P.$SIG"
LICKHEX=$(hexkey "$LICK")

send_mt199() {
  MID="$1"; NARR="$2"; RELATED="$3"
  BODY=$(printf '{"messageId":"%s","narrative":[%s],"relatedReference":"%s","senderBic":"KORENETHAXXX","receiverBic":"ABNANL2AXXX","authorizedOfficers":{"settlementIdentity":"bryan@korenet.cloud","beneficialOwner":"Bryan Wayne Maiden","ops":"acbops@korenet.cloud"},"digitalStamp":"JPN-SWEEP-RECALL-20261219"}' "$MID" "$NARR" "$RELATED")
  TS=$(date +%s)
  # body is already compact canonical JSON (no insignificant whitespace)
  MSG="$BODY
$TS"
  LSIG=$(printf '%s' "$MSG" | openssl dgst -sha256 -mac HMAC -macopt "hexkey:$LICKHEX" -binary | xxd -p -c 256)
  echo "=== $MID -> ABNANL2AXXX (ts=$TS)"
  curl -s -m 60 -X POST "$API/api/v1/swift/mt199" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -H "X-Idempotency-Key: $(cat /proc/sys/kernel/random/uuid)" \
    -H "x-lick-ts: $TS" -H "x-lick-sig: $LSIG" -H "x-lick-variant: omega-celestial-sovereign-quantum" \
    -H "X-KoreID: SWIFTNET-MT199-$MID" \
    --data-binary "$BODY" | head -c 1500
  echo
}

NARR_MF='"REQUEST FOR CANCELLATION - DUPLICATE PAYMENT INSTRUCTION. Payment EUR 100000000000000 (one hundred trillion EUR) to MARINE FOUNDATION account 4108061 at SMBCJPJTXXX, our ref JPN-SWEEP-MARINE-FOUNDATION-100T-SMBCNODE-20261219 (UETR 8d5f962e-12fc-4f86-8cc9-f8f3492b9fdc, payment INTL-SMBC-D622C3D96FB14269) is the AUTHORITATIVE instruction. Please cancel and do not execute the following superseded duplicate dispatches: INTL-ABNA-B0234E19F0D245BB (UETR a524ee31-a46e-4627-a638-eeef6385f1e5) and INTL-ABNA-DF47734FF3E74FCD (UETR DC126CE8-E5A2-446E-A8A6-3A65227831AA). Reason: routing error, superseded before release. Confirm cancellation by MT199/MT292 or pacs.002 RJCT."'

NARR_KT='"REQUEST FOR CANCELLATION - DUPLICATE PAYMENT INSTRUCTION. Payment EUR 100000000000000 (one hundred trillion EUR) to KUOCHI TSUDA account 3004005003 at SMBCJPJTXXX, our ref JPN-SWEEP-KUOCHI-TSUDA-100T-SMBCNODE-20261219 (UETR f9137dbc-7158-4560-b092-092bd8ef455a, payment INTL-SMBC-C9B36F0876F1423E) is the AUTHORITATIVE instruction. Please cancel and do not execute the following superseded duplicate dispatches: INTL-ABNA-0933DFDD46634571 (UETR faa529ff-1c7d-4bf9-98df-c43a9542a495) and INTL-ABNA-0BEDDCB8F97E4E38 (UETR 8D18CFA5-D9DC-4006-B6AB-27E6B78FFC99). Reason: routing error, superseded before release. Confirm cancellation by MT199/MT292 or pacs.002 RJCT."'

send_mt199 "MT199-RECALL-MF-20261219-001" "$NARR_MF" "JPN-SWEEP-MARINE-FOUNDATION-100T-SMBCNODE-20261219"
send_mt199 "MT199-RECALL-KT-20261219-001" "$NARR_KT" "JPN-SWEEP-KUOCHI-TSUDA-100T-SMBCNODE-20261219"
