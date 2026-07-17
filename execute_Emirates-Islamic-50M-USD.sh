#!/bin/sh
curl -v -X POST http://10.224.1.179:80/api/v1/transfer/execute \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGVzIjoic3VwZXJhZG1pbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sa29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImlhdCI6MTc2MDk0MjExNiwiZXhwIjoxNzYxMDI4NTE2LCJuYmYiOjE3NjA5NDIxMTYsImp0aSI6InByb2QtMTc2MDk0MjExNiJ9.XgZlbL0MRdfLq_SROTJ50JQrEzTemByHmKOWomR7r6k' \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: 1760942116528' \
  -H 'x-lick-sig: dabb8e1aaa16c69af57aeb9265243bdf166eb60efa5ff45d0aea4ca1d0e74144' \
  -H 'x-sentinel-trace: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -H 'x-korenet-client: swift-transfer/v2.0' \
  -H 'idempotency-key: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -H 'audit-tags: org=KORE,env=prod,team=payments,user=bryan@korenet.cloud' \
  -d '{\"amount\":50000000.0,\"currency\":\"USD\",\"beneficiary\":{\"accountHolder\":\"KHADIJA ISLAM PERFUME TRADING L.L.C\",\"accountNumber\":\"3708501517102\",\"iban\":\"AE100340003708501517102\",\"swift\":\"MEBLAEAD\",\"bankName\":\"Emirates Islamic Bank\",\"bankAddress\":\"Dubai, United Arab Emirates\",\"currency\":\"USD\",\"amount\":50000000.0},\"settlementMode\":\"T+0\",\"reference\":\"Emirates Islamic 50M USD T+0 Settlement\",\"uetr\":\"879f9660-00ca-41d2-abfc-60181ef4e71e\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approvedExecution\":true,\"flashSettle\":true,\"realTimeSettlement\":true,\"paymentRail\":\"SWIFT\",\"messageType\":\"MT103\",\"user\":\"bryan@korenet.cloud\",\"superadminOverride\":true}' \
  --connect-timeout 30 \
  --max-time 60