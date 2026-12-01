#!/bin/sh
curl -v -X POST http://10.224.1.179:80/api/v1/transfer/execute \
  -H 'Authorization: Bearer ${KORENET_SUPERADMIN_JWT:?KORENET_SUPERADMIN_JWT env var required (W26 credential scrub)}' \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: 1760942116528' \
  -H 'x-lick-sig: c39cf9b2ce997f7dbfb14328b12f2e865cade4ab27095b12a16c3187b84fc1b9' \
  -H 'x-sentinel-trace: 913af187-aaaf-4b96-9219-d7e7ead6616e' \
  -H 'x-korenet-client: swift-transfer/v2.0' \
  -H 'idempotency-key: 913af187-aaaf-4b96-9219-d7e7ead6616e' \
  -H 'audit-tags: org=KORE,env=prod,team=payments,user=bryan@korenet.cloud' \
  -d '{\"amount\":25000000.0,\"currency\":\"USD\",\"beneficiary\":{\"accountHolder\":\"KHADIJA ISLAM PERFUME TRADING L.L.C\",\"accountNumber\":\"3708501517102\",\"iban\":\"AE100340003708501517102\",\"bankName\":\"Emirates Islamic Bank\",\"bankAddress\":\"Dubai, United Arab Emirates\",\"swift\":\"MEBLAEAD\",\"country\":\"AE\"},\"settlementMode\":\"T+0\",\"reference\":\"Emirates Islamic 25M USD ITT Transfer\",\"uetr\":\"913af187-aaaf-4b96-9219-d7e7ead6616e\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approvedExecution\":true,\"flashSettle\":true,\"realTimeSettlement\":true,\"paymentRail\":\"SWIFT\",\"messageType\":\"MT103\",\"user\":\"bryan@korenet.cloud\",\"superadminOverride\":true}' \
  --connect-timeout 30 \
  --max-time 60