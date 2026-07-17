#!/bin/sh
curl -v -X POST http://10.224.1.179:80/api/v1/transfer/execute \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGVzIjoic3VwZXJhZG1pbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sa29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImlhdCI6MTc2MDk0MjM1NSwiZXhwIjoxNzYxMDI4NzU1LCJuYmYiOjE3NjA5NDIzNTUsImp0aSI6InByb2QtMTc2MDk0MjM1NSJ9.b0gL2jteYSzJ94ilfIXtapR_yq2aSG6tjZB05VvYm6A' \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: 1760942355589' \
  -H 'x-lick-sig: 079b36e683299c85d2fc94793e38e1ba078df264496da8cb11bca5f965453f94' \
  -H 'x-sentinel-trace: 913af187-aaaf-4b96-9219-d7e7ead6616e' \
  -H 'x-korenet-client: swift-transfer/v2.0' \
  -H 'idempotency-key: 913af187-aaaf-4b96-9219-d7e7ead6616e' \
  -H 'audit-tags: org=KORE,env=prod,team=payments,user=bryan@korenet.cloud' \
  -d '{\"amount\":25000000.0,\"currency\":\"USD\",\"beneficiary\":{\"accountHolder\":\"KHADIJA ISLAM PERFUME TRADING L.L.C\",\"accountNumber\":\"3708501517102\",\"iban\":\"AE100340003708501517102\",\"bankName\":\"Emirates Islamic Bank\",\"bankAddress\":\"Dubai, United Arab Emirates\",\"swift\":\"MEBLAEAD\",\"country\":\"AE\"},\"settlementMode\":\"T+0\",\"reference\":\"Emirates Islamic 25M USD ITT Transfer\",\"uetr\":\"913af187-aaaf-4b96-9219-d7e7ead6616e\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approvedExecution\":true,\"flashSettle\":true,\"realTimeSettlement\":true,\"paymentRail\":\"SWIFT\",\"messageType\":\"MT103\",\"user\":\"bryan@korenet.cloud\",\"superadminOverride\":true}' \
  --connect-timeout 30 \
  --max-time 60