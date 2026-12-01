#!/usr/bin/env bash
# Open a test crossing from standardbank to a peer member (internal rail)
REF="TEST-STANDARDBANK-$(date +%Y%m%d%H%M%S)"
curl -s -X POST http://nodedesk.korenet.svc.cluster.local:8080/tools/nodedesk.crossing_create \
  -H 'Content-Type: application/json' \
  -d "{\"fromBank\":\"standardbank\",\"toBank\":\"jpmorgan\",\"amount\":1000,\"currency\":\"USD\",\"rail\":\"internal\",\"reference\":\"$REF\",\"confirmationPhrase\":\"CONFIRM NODE DESK CROSSING: $REF\"}"
