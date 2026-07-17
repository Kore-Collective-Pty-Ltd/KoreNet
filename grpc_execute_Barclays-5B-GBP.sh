#!/bin/sh
# Execute Barclays-5B-GBP via gRPC Fabric
# Source: BARCLAYS-BANK-(SUISSE)-SA-GBP-20251020020429.json

grpcurl \
  -H 'x-lick-ts: 1760943438345' \
  -H 'x-lick-sig: 20ed2db9ecca8d915e99fb41f9c4034cd1da6a976d17589b9d0fe1124559bd52' \
  -H 'x-sentinel-trace: 0c9c8f6b-5055-48f4-a669-360b96bef861' \
  -H 'x-krpt-route: swift-production' \
  -H 'idempotency-key: 0c9c8f6b-5055-48f4-a669-360b96bef861' \
  -H 'audit-tags: org=KORE,env=prod,team=payments' \
  -d '{\"account_holder\":\"FOUNDATION THE ONE AND ONLY STAR\",\"iban\":\"CH6108735628900000402\",\"swift_bic\":\"BARCCHGG\",\"amount\":\"5000000000\",\"currency\":\"GBP\",\"reference\":\"FOUNDATION THE ONE AND ONLY STAR - 5B GBP T+0\",\"flash_settle\":true,\"anchoring\":true,\"source_bridge\":\"korenet-vault\",\"payout_route\":\"swift-mt103\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approved_execution\":true,\"dry_run\":false,\"idempotency_key\":\"0c9c8f6b-5055-48f4-a669-360b96bef861\",\"audit_tags\":[\"org=KORE\",\"env=prod\",\"team=payments\",\"transfer=Barclays-5B-GBP\"]}' \
   \
  fabric-grpc.korenet-prod.svc.cluster.local:50051 \
  fabric.payments.v1.Payments/ExecuteSwiftTransfer
