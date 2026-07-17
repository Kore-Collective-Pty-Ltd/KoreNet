#!/bin/sh
curl -v -X POST http://10.224.1.179:80/api/transfer/vault-to-vault \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGVzIjoic3VwZXJhZG1pbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sa29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImlhdCI6MTc2MDk0MjYwMSwiZXhwIjoxNzYxMDI5MDAxLCJuYmYiOjE3NjA5NDI2MDEsImp0aSI6InByb2QtMTc2MDk0MjYwMSJ9.t1a6fNK-0dR8O4eXZpKEUGbznCPQ1gCp5Dxq8gfPyJo' \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: 1760942601186' \
  -H 'x-lick-sig: e5e4d5f52a1cd08aca7813029cc9fe6f96b5d490a6de5a88199bf41dd9db4821' \
  -H 'x-sentinel-trace: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -H 'x-korenet-client: swift-transfer/v2.0' \
  -H 'idempotency-key: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -d '{\"fromVaultId\":\"INF-01-SOV\",\"toVaultId\":\"3708501517102\",\"amount\":50000000.0,\"currency\":\"USD\",\"reference\":\"Emirates Islamic 50M USD T+0\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"uetr\":\"879f9660-00ca-41d2-abfc-60181ef4e71e\",\"settlementMode\":\"T+0\",\"paymentRail\":\"SWIFT\",\"messageType\":\"MT103\",\"superadminOverride\":true}' \
  --connect-timeout 30 \
  --max-time 60