#!/bin/sh
# Push the two dispatched SMBC payments to the smbc-agent-node as
# PAYMENT_INSTRUCTION observations (the dispatch leg — never credit evidence).
NODE="http://smbc-agent-node.korenet.svc.cluster.local:8080"
PAIR="BAP-SMBCJPJT-KORE-TREASURY-JP-001"

post() {
  wget -qO- --header="Content-Type: application/json" \
    --header="X-KoreNet-Pairing-Id: $PAIR" \
    --header="X-Correlation-Id: $6" \
    --post-data="$1" "$NODE/api/v1/bank/event"
  echo
}

# Marine Foundation leg
post '{"messageType":"PAYMENT_INSTRUCTION","instructionId":"INTL-SMBC-D622C3D96FB14269","paymentId":"INTL-SMBC-D622C3D96FB14269","uetr":"8d5f962e-12fc-4f86-8cc9-f8f3492b9fdc","endToEndId":"JPN-SWEEP-MARINE-FOUNDATION-100T-SMBCNODE-20261219","koreId":"JPN-SWEEP-MARINE-FOUNDATION-100T-SMBCNODE-20261219","amount":100000000000000,"currency":"EUR","debtorBic":"SMBCJPJT","debtorAccount":"SMBC-SOV-PERPETUAL-F61C0A2E","creditorBic":"SMBCJPJT","beneficiaryAccount":"4108061","account":"4108061" ,"beneficiaryName":"MARINE FOUNDATION","providerReference":"INTL-CNF-E157A004D6","reference":"JPN-SWEEP-MARINE-FOUNDATION-100T-SMBCNODE-20261219","observedAt":"2026-12-19T10:51:44Z"}' "cid-mf-001"

# Kuochi Tsuda leg
post '{"messageType":"PAYMENT_INSTRUCTION","instructionId":"INTL-SMBC-C9B36F0876F1423E","paymentId":"INTL-SMBC-C9B36F0876F1423E","uetr":"f9137dbc-7158-4560-b092-092bd8ef455a","endToEndId":"JPN-SWEEP-KUOCHI-TSUDA-100T-SMBCNODE-20261219","koreId":"JPN-SWEEP-KUOCHI-TSUDA-100T-SMBCNODE-20261219","amount":100000000000000,"currency":"EUR","debtorBic":"SMBCJPJT","debtorAccount":"SMBC-SOV-PERPETUAL-F61C0A2E","creditorBic":"SMBCJPJT","beneficiaryAccount":"3004005003","account":"3004005003","beneficiaryName":"KUOCHI TSUDA","providerReference":"INTL-CNF-A600B64A63","reference":"JPN-SWEEP-KUOCHI-TSUDA-100T-SMBCNODE-20261219","observedAt":"2026-12-19T10:51:45Z"}' "cid-kt-001"
