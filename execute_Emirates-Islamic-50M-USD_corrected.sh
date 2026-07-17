#!/bin/sh
curl -v -X POST http://10.224.1.179:80/api/v1/transfer/execute \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGVzIjoic3VwZXJhZG1pbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sa29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImlhdCI6MTc2MDk0MjIyNCwiZXhwIjoxNzYxMDI4NjI0LCJuYmYiOjE3NjA5NDIyMjQsImp0aSI6InByb2QtMTc2MDk0MjIyNCJ9.g3d-6al1AEH1paE5iXQqV_DPqSSR0-krxqc4DeA_0_c' \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: 1760942224' \
  -H 'x-lick-sig: 55b73ab9c5d15fd4802386267b8fb41728e34b1df2dd53355a928ea11cc54cf1' \
  -H 'x-sentinel-trace: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -H 'x-korenet-client: swift-transfer/v2.0' \
  -H 'idempotency-key: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -H 'audit-tags: org=KORE,env=prod,team=payments,user=bryan@korenet.cloud' \
  -d '{\"amount\":50000000.0,\"currency\":\"USD\",\"beneficiary\":{\"accountHolder\":\"KHADIJA ISLAM PERFUME TRADING L.L.C\",\"accountNumber\":\"3708501517102\",\"iban\":\"AE100340003708501517102\",\"swift\":\"MEBLAEAD\",\"bankName\":\"Emirates Islamic Bank\",\"bankAddress\":\"Dubai, United Arab Emirates\",\"currency\":\"USD\",\"amount\":50000000.0},\"settlementMode\":\"T+0\",\"reference\":\"Emirates Islamic 50M USD T+0 Settlement\",\"uetr\":\"879f9660-00ca-41d2-abfc-60181ef4e71e\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approvedExecution\":true,\"flashSettle\":true,\"realTimeSettlement\":true,\"paymentRail\":\"SWIFT\",\"messageType\":\"MT103\",\"user\":\"bryan@korenet.cloud\",\"superadminOverride\":true}' \
  --connect-timeout 30 \
  --max-time 60