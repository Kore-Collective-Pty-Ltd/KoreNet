#!/bin/sh
curl -v -X POST http://10.224.1.179:80/api/transfer/vault-to-vault \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGVzIjoic3VwZXJhZG1pbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sa29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImlhdCI6MTc2MDk0MjYwMSwiZXhwIjoxNzYxMDI5MDAxLCJuYmYiOjE3NjA5NDI2MDEsImp0aSI6InByb2QtMTc2MDk0MjYwMSJ9.t1a6fNK-0dR8O4eXZpKEUGbznCPQ1gCp5Dxq8gfPyJo' \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: 1760942601187' \
  -H 'x-lick-sig: 8969c2131ad0f55a2e7e7810cbbfd8789ac0bff4fa7a7cb27fa9db4defd2d0fb' \
  -H 'x-sentinel-trace: 913af187-aaaf-4b96-9219-d7e7ead6616e' \
  -H 'x-korenet-client: swift-transfer/v2.0' \
  -H 'idempotency-key: 913af187-aaaf-4b96-9219-d7e7ead6616e' \
  -d '{\"fromVaultId\":\"INF-01-SOV\",\"toVaultId\":\"3708501517102\",\"amount\":25000000.0,\"currency\":\"USD\",\"reference\":\"Emirates Islamic 25M USD ITT\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"uetr\":\"913af187-aaaf-4b96-9219-d7e7ead6616e\",\"settlementMode\":\"T+0\",\"paymentRail\":\"SWIFT\",\"messageType\":\"MT103\",\"superadminOverride\":true}' \
  --connect-timeout 30 \
  --max-time 60