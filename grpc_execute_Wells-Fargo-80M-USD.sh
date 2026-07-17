#!/bin/sh
# Execute Wells-Fargo-80M-USD via gRPC Fabric
# Source: WELLS-FARGO-BANK-N.A.-USD-20251020013441.json

grpcurl \
  -H 'x-lick-ts: 1760943438346' \
  -H 'x-lick-sig: 6d14a39adf5a1b0ccffcf73b99e036820f4dfd16c7c89b7d3784c1d3c1babe9f' \
  -H 'x-sentinel-trace: d3bafcbd-06a5-4b0e-9126-68b4c619cdad' \
  -H 'x-krpt-route: swift-production' \
  -H 'idempotency-key: d3bafcbd-06a5-4b0e-9126-68b4c619cdad' \
  -H 'audit-tags: org=KORE,env=prod,team=payments' \
  -d '{\"account_holder\":\"IRON HORSE HOLDINGS LLC\",\"iban\":\"US64WFBI40999991234567\",\"swift_bic\":\"WFBIUS6S\",\"amount\":\"80000000\",\"currency\":\"USD\",\"reference\":\"Iron Horse Holdings 80M USD T+0\",\"flash_settle\":true,\"anchoring\":true,\"source_bridge\":\"korenet-vault\",\"payout_route\":\"swift-mt103\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approved_execution\":true,\"dry_run\":false,\"idempotency_key\":\"d3bafcbd-06a5-4b0e-9126-68b4c619cdad\",\"audit_tags\":[\"org=KORE\",\"env=prod\",\"team=payments\",\"transfer=Wells-Fargo-80M-USD\"]}' \
   \
  fabric-grpc.korenet-prod.svc.cluster.local:50051 \
  fabric.payments.v1.Payments/ExecuteSwiftTransfer
