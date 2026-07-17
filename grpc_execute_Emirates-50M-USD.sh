#!/bin/sh
# Execute Emirates-50M-USD via gRPC Fabric
# Source: emirates_50m_usd_EMIRATES-USD-20251020005801.json

grpcurl \
  -H 'x-lick-ts: 1760943438345' \
  -H 'x-lick-sig: a0b9b1f2c9d59829310cf814fca46258539e02f52644669dd90f5486f81aef01' \
  -H 'x-sentinel-trace: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -H 'x-krpt-route: swift-production' \
  -H 'idempotency-key: 879f9660-00ca-41d2-abfc-60181ef4e71e' \
  -H 'audit-tags: org=KORE,env=prod,team=payments' \
  -d '{\"account_holder\":\"KHADIJA ISLAM PERFUME TRADING L.L.C\",\"iban\":\"AE100340003708501517102\",\"swift_bic\":\"MEBLAEAD\",\"amount\":\"50000000\",\"currency\":\"USD\",\"reference\":\"Emirates Islamic 50M USD T+0\",\"flash_settle\":true,\"anchoring\":true,\"source_bridge\":\"korenet-vault\",\"payout_route\":\"swift-mt103\",\"signers\":[\"bryan-maiden\",\"general-benjii\"],\"approved_execution\":true,\"dry_run\":false,\"idempotency_key\":\"879f9660-00ca-41d2-abfc-60181ef4e71e\",\"audit_tags\":[\"org=KORE\",\"env=prod\",\"team=payments\",\"transfer=Emirates-50M-USD\"]}' \
   \
  fabric-grpc.korenet-prod.svc.cluster.local:50051 \
  fabric.payments.v1.Payments/ExecuteSwiftTransfer
