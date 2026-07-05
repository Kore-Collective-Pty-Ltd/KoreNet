#!/bin/sh
curl -v -X POST http://10.224.1.179:80/api/transfer/vault-to-vault \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGVzIjoic3VwZXJhZG1pbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sa29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImlhdCI6MTc2MDk0MjYwMSwiZXhwIjoxNzYxMDI5MDAxLCJuYmYiOjE3NjA5NDI2MDEsImp0aSI6InByb2QtMTc2MDk0MjYwMSJ9.t1a6fNK-0dR8O4eXZpKEUGbznCPQ1gCp5Dxq8gfPyJo' \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: 1760942601186' \
  -H 'x-lick-sig: 588ee0029cdfc5347cbd931ae85f44fde17031e19516cd2dd5426ce4286ef361' \
  -H 'x-sentinel-trace: 0c9c8f6b-5055-48f4-a669-360b96bef861' \
  -H 'x-korenet-client: swift-transfer/v2.0' \
  -H 'idempotency-key: 0c9c8f6b-5055-48f4-a669-360b96bef861' \
  -d '{\"fromVaultId\":\"INF-01-SOV\",\"toVaultId\":\"FOUNDATION-STAR-5B-GBP\",\"amount\":5000000000.0,\"currency\":\"GBP\",\"reference\":\"FOUNDATION THE ONE AND ONLY STAR - 5B GBP T+0\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"uetr\":\"0c9c8f6b-5055-48f4-a669-360b96bef861\",\"settlementMode\":\"T+0\",\"paymentRail\":\"SWIFT\",\"messageType\":\"MT103\",\"superadminOverride\":true}' \
  --connect-timeout 30 \
  --max-time 60