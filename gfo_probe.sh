BASE=http://10.224.0.152:8080
echo eyJjb3JyZWxhdGlvbklkIjoiZDg3OTdiZGUtM2Q1MS00ZjdkLTllYWItNDNlNzYyYjkxMTcwIiwiZW50aXR5SWQiOiJETEFNSU5JLU5GIiwidWV0ciI6ImRlOTdhZTY3LThmZDgtNTVhMy05MzQ0LTk3OGZiYjhlMDc3NiIsImtvcmVJZCI6IkRMQU1JTkktTkYiLCJwcm9kdWN0aW9uTW9kZSI6dHJ1ZX0= | base64 -d > /tmp/gfo_body.json
echo eyJwYXlsb2FkIjoie1wiY29ycmVsYXRpb25JZFwiOlwiZDg3OTdiZGUtM2Q1MS00ZjdkLTllYWItNDNlNzYyYjkxMTcwXCIsXCJlbnRpdHlJZFwiOlwiRExBTUlOSS1ORlwiLFwidWV0clwiOlwiZGU5N2FlNjctOGZkOC01NWEzLTkzNDQtOTc4ZmJiOGUwNzc2XCIsXCJrb3JlSWRcIjpcIkRMQU1JTkktTkZcIixcInByb2R1Y3Rpb25Nb2RlXCI6dHJ1ZX0iLCJzaWduZXJJZCI6ImxlZGdlci13b3JrZXIifQ== | base64 -d > /tmp/signreq.json
RESP=$(curl -sS --max-time 60 -X POST $BASE/api/omniview/lick/sign -H 'Content-Type: application/json' -d @/tmp/signreq.json)
echo "sign:$RESP" | head -c 200; echo
TS=$(printf '%s' "$RESP" | grep -o '"timestamp":"[0-9]*"' | cut -d'"' -f4)
SIG=$(printf '%s' "$RESP" | grep -o '"signature":"[a-f0-9]*"' | cut -d'"' -f4)
NONCE=$(printf '%s' "$RESP" | grep -o '"nonce":"[^"]*"' | cut -d'"' -f4)
echo "ts=$TS nonce=$NONCE siglen=${#SIG}"
curl -s -m 280 -X POST $BASE/api/v1/ledger-sync/gfo/execute -H 'Content-Type: application/json' -H "x-lick-ts: $TS" -H "x-lick-sig: $SIG" -H 'x-lick-variant: universal' -H "x-lick-nonce: $NONCE" -H 'x-lick-signer: ledger-worker' -H 'X-Correlation-ID: d8797bde-3d51-4f7d-9eab-43e762b91170' -d @/tmp/gfo_body.json -o /tmp/gfo_out.json -w 'gfo:%{http_code} t:%{time_total}
'
head -c 600 /tmp/gfo_out.json; echo
