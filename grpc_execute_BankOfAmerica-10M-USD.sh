#!/bin/sh
# Execute BankOfAmerica-10M-USD via gRPC Fabric
# Source: BANK-OF-AMERICA-N.A.-USD-20251020014143.json

grpcurl \
  -H 'x-lick-ts: 1760943438346' \
  -H 'x-lick-sig: 81d82b8bdf5b6b536c75c9d58735f329cf49338b890f73a94ecf116e4b83e8be' \
  -H 'x-sentinel-trace: dfef017d-c5b9-4c2d-8249-83c4da525398' \
  -H 'x-krpt-route: swift-production' \
  -H 'idempotency-key: dfef017d-c5b9-4c2d-8249-83c4da525398' \
  -H 'audit-tags: org=KORE,env=prod,team=payments' \
  -d '{\"account_holder\":\"MEDIA LAW GROUP INC\",\"iban\":\"\",\"swift_bic\":\"BOFAUS3N\",\"amount\":\"10000000\",\"currency\":\"USD\",\"reference\":\"Media Law Group 10M USD T+0\",\"flash_settle\":true,\"anchoring\":true,\"source_bridge\":\"korenet-vault\",\"payout_route\":\"swift-mt103\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approved_execution\":true,\"dry_run\":false,\"idempotency_key\":\"dfef017d-c5b9-4c2d-8249-83c4da525398\",\"audit_tags\":[\"org=KORE\",\"env=prod\",\"team=payments\",\"transfer=BankOfAmerica-10M-USD\"]}' \
   \
  fabric-grpc.korenet-prod.svc.cluster.local:50051 \
  fabric.payments.v1.Payments/ExecuteSwiftTransfer
