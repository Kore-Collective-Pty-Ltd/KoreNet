#!/bin/sh
curl -v -X POST http://10.224.1.179:80/api/v1/transfer/execute \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGVzIjoic3VwZXJhZG1pbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sa29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImlhdCI6MTc2MDk0MjM1NSwiZXhwIjoxNzYxMDI4NzU1LCJuYmYiOjE3NjA5NDIzNTUsImp0aSI6InByb2QtMTc2MDk0MjM1NSJ9.b0gL2jteYSzJ94ilfIXtapR_yq2aSG6tjZB05VvYm6A' \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: 1760942355589' \
  -H 'x-lick-sig: 9e5e0483c3905eb99b941f83d4d8349e16dd42ac939f7dac334ef537504b3898' \
  -H 'x-sentinel-trace: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -H 'x-korenet-client: swift-transfer/v2.0' \
  -H 'idempotency-key: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -H 'audit-tags: org=KORE,env=prod,team=payments,user=bryan@korenet.cloud' \
  -d '{\"amount\":50000000.0,\"currency\":\"USD\",\"beneficiary\":{\"accountHolder\":\"KHADIJA ISLAM PERFUME TRADING L.L.C\",\"accountNumber\":\"3708501517102\",\"iban\":\"AE100340003708501517102\",\"swift\":\"MEBLAEAD\",\"bankName\":\"Emirates Islamic Bank\",\"bankAddress\":\"Dubai, United Arab Emirates\",\"currency\":\"USD\",\"amount\":50000000.0},\"settlementMode\":\"T+0\",\"reference\":\"Emirates Islamic 50M USD T+0 Settlement\",\"uetr\":\"879f9660-00ca-41d2-abfc-60181ef4e71e\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approvedExecution\":true,\"flashSettle\":true,\"realTimeSettlement\":true,\"paymentRail\":\"SWIFT\",\"messageType\":\"MT103\",\"user\":\"bryan@korenet.cloud\",\"superadminOverride\":true}' \
  --connect-timeout 30 \
  --max-time 60