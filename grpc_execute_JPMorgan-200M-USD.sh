#!/bin/sh
# Execute JPMorgan-200M-USD via gRPC Fabric
# Source: JPMORGAN-CHASE-BANK-N.A.-USD-20251020014336.json

grpcurl \
  -H 'x-lick-ts: 1760943438346' \
  -H 'x-lick-sig: d95c36621a511695afe89692f6e15f49b7f10646e792a00bd5b15cb5e38e35e0' \
  -H 'x-sentinel-trace: e2fd7b1c-965d-4675-ada1-f96611f72f3a' \
  -H 'x-krpt-route: swift-production' \
  -H 'idempotency-key: e2fd7b1c-965d-4675-ada1-f96611f72f3a' \
  -H 'audit-tags: org=KORE,env=prod,team=payments' \
  -d '{\"account_holder\":\"JPMORGAN CHASE BANK N.A.\",\"iban\":\"US64CHAS9001234567890\",\"swift_bic\":\"CHASUS33\",\"amount\":\"200000000\",\"currency\":\"USD\",\"reference\":\"JPMorgan Chase 200M USD T+0\",\"flash_settle\":true,\"anchoring\":true,\"source_bridge\":\"korenet-vault\",\"payout_route\":\"swift-mt103\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approved_execution\":true,\"dry_run\":false,\"idempotency_key\":\"e2fd7b1c-965d-4675-ada1-f96611f72f3a\",\"audit_tags\":[\"org=KORE\",\"env=prod\",\"team=payments\",\"transfer=JPMorgan-200M-USD\"]}' \
   \
  fabric-grpc.korenet-prod.svc.cluster.local:50051 \
  fabric.payments.v1.Payments/ExecuteSwiftTransfer
