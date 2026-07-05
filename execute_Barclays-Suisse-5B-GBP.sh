#!/bin/sh
curl -v -X POST http://10.224.1.179:80/api/v1/transfer/execute \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGVzIjoic3VwZXJhZG1pbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sa29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImlhdCI6MTc2MDk0MjExNiwiZXhwIjoxNzYxMDI4NTE2LCJuYmYiOjE3NjA5NDIxMTYsImp0aSI6InByb2QtMTc2MDk0MjExNiJ9.XgZlbL0MRdfLq_SROTJ50JQrEzTemByHmKOWomR7r6k' \
  -H 'Content-Type: application/json' \
  -H 'x-lick-ts: 1760942116527' \
  -H 'x-lick-sig: 97362cdde53590da8c0c19a4c4e310c5f617a48d2c6df262f31a272b781e6c88' \
  -H 'x-sentinel-trace: 0c9c8f6b-5055-48f4-a669-360b96bef861' \
  -H 'x-korenet-client: swift-transfer/v2.0' \
  -H 'idempotency-key: 0c9c8f6b-5055-48f4-a669-360b96bef861' \
  -H 'audit-tags: org=KORE,env=prod,team=payments,user=bryan@korenet.cloud' \
  -d '{\"amount\":5000000000.0,\"currency\":\"GBP\",\"beneficiary\":{\"accountHolder\":\"FOUNDATION THE ONE AND ONLY STAR\",\"accountNumber\":\"FOUNDATION-STAR-5B-GBP\",\"iban\":\"CH6108735628900000402\",\"swift\":\"BARCCHGG\",\"bankName\":\"Barclays Bank (Suisse) SA\",\"bankAddress\":\"Chemin de Grange Canal 18-20, P.O. Box 3941, 1211 Geneva, Switzerland\",\"city\":\"Geneva\",\"postalCode\":\"1211\",\"country\":\"Switzerland\"},\"settlementMode\":\"T+0\",\"reference\":\"FOUNDATION THE ONE AND ONLY STAR - 5B GBP T+0 Settlement\",\"uetr\":\"0c9c8f6b-5055-48f4-a669-360b96bef861\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approvedExecution\":true,\"flashSettle\":true,\"realTimeSettlement\":true,\"paymentRail\":\"SWIFT\",\"messageType\":\"MT103\",\"user\":\"bryan@korenet.cloud\",\"superadminOverride\":true}' \
  --connect-timeout 30 \
  --max-time 60