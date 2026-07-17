#!/bin/sh
# Execute Emirates-25M-USD via gRPC Fabric
# Source: EMIRATES-ISLAMIC-BANK-USD-20251020012722.json

grpcurl \
  -H 'x-lick-ts: 1760943438346' \
  -H 'x-lick-sig: 2f5320ba74bcb94b626bf43cfc14b5fcdfd75e7d107ac7e854050b11babb91d6' \
  -H 'x-sentinel-trace: 913af187-aaaf-4b96-9219-d7e7ead6616e' \
  -H 'x-krpt-route: swift-production' \
  -H 'idempotency-key: 913af187-aaaf-4b96-9219-d7e7ead6616e' \
  -H 'audit-tags: org=KORE,env=prod,team=payments' \
  -d '{\"account_holder\":\"KHADIJA ISLAM PERFUME TRADING L.L.C\",\"iban\":\"AE100340003708501517102\",\"swift_bic\":\"MEBLAEAD\",\"amount\":\"25000000\",\"currency\":\"USD\",\"reference\":\"Emirates Islamic 25M USD ITT\",\"flash_settle\":true,\"anchoring\":true,\"source_bridge\":\"korenet-vault\",\"payout_route\":\"swift-mt103\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approved_execution\":true,\"dry_run\":false,\"idempotency_key\":\"913af187-aaaf-4b96-9219-d7e7ead6616e\",\"audit_tags\":[\"org=KORE\",\"env=prod\",\"team=payments\",\"transfer=Emirates-25M-USD\"]}' \
   \
  fabric-grpc.korenet-prod.svc.cluster.local:50051 \
  fabric.payments.v1.Payments/ExecuteSwiftTransfer
