# RB-ZAR-BATCH-RAIL-DISPATCH-001 — Bank-Side Provisioning Request

**Date:** 2026-10-08
**Runbook:** `RB-ZAR-BATCH-RAIL-DISPATCH-001`
**Status:** All six legs approved (dual sign-off + owner+treasury), dispatch attempted via rail dispatcher on in-cluster bank-agent egress — **all three sender rails failed closed at the bank boundary. No instruction was submitted to any bank.**

The dispatch machinery, gating, idempotency, and evidence chain all work. The gap is bank-side provisioning on each corridor. This document is the per-bank ask.

---

## 1. Investec — 4× ZAR 7,777,777.77 (SAMOS RTGS)

**Legs:** MAIDEN-BRYAN, KORE-CHAIN-PTY-LTD, RANA-BHAVIR, KORE-COLLECTIVE-PTY-LTD
**Debtor:** Investec nostro `50023258486` (a Citi-owned account held at Investec — CITIUS33/IVESZAJJ)

**Verified working:**
- OAuth2 to `openapi.investec.com` succeeds from the bank-agent egress (token issued, `expires_in=1799`)

**Blockers:**
1. The provisioned client credentials are scoped to a **personal Private-Banking profile** ("Mr FD Hawman", accounts `10012696544`, `1100318506540`…). `GET /za/pb/v1/accounts` shows the nostro `50023258486` is **not visible** to these credentials — they cannot debit it.
2. The connector's submission path `POST /za/pb/v1/payments/beneficiary` returns **HTTP 404** from the bank gateway ("Unable to identify proxy"). The real Open API payment verb is `POST /za/pb/v1/accounts/{accountId}/paymultiple`.

**Request to bank/treasury:**
- Issue **institutional Open API credentials** (or Citi-side equivalent) scoped to account `50023258486` with payment/debit permission, or confirm the designated submission channel for this account (it may be Citi book-transfer rather than the Investec Open API — the nostro is Citi-owned).
- Confirm allowed egress IPs (the SAN bank-agent cluster NAT).

## 2. Standard Bank — 1× ZAR 7,777,777.77 (SWIFT MT103 + MT202COV)

**Leg:** BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001 (Delta Resorts, Bank of Ceylon Male `6320339633`)
**Debtor:** Std Bank nostro `421058796` (owner-directed)

**Blocker:** The configured endpoint `api.standardbank.co.za` **does not exist in DNS** (NXDOMAIN, confirmed on public resolver and in-cluster). OAuth probes against `api.standardbank.com` reach a live host but return 404 on all conventional token paths. H2H credential set (`StandardBankApi__H2H__*`) exists but its host is the same non-resolving name.

**Request to bank/treasury:**
- Provide the correct **H2B/API submission endpoint + auth host** for Business Online / host-to-host SWIFT MT103 origination (may be a MultiCash/SFTP file channel rather than REST — if so, provide SFTP host/credentials and file format spec).

## 3. Citibank — 1× USD 7,777,777.77 (Fedwire / pacs.008)

**Leg:** BEN-BOFA-138135116634 (Media Law Group IOLTA, BofA `138135116634`, routing `026009593`)
**Debtor:** Citi NY treasury `1095827401` (CITIUS33)

**Verified working:** Connector builds PACS.008, LICK-signs, UETR pre-anchors in the Citidirect registry, operator-approval signature generated (`bryan@korenet.cloud`, scope `RB-ZAR-BATCH-RAIL-DISPATCH-001`).

**Blocker:** `api.citi.com/oauth2/token` returns **Akamai HTTP 503** even with the KoreNet superadmin mTLS client cert presented. The KoreNet cert is not a Citi-enrolled credential.

**Request to bank/treasury:**
- Complete **CitiConnect developer enrollment** for the KoreNet client: a Citi-issued/enrolled mTLS client certificate, the production OAuth path, and the client_id/secret pair bound to the enrolled cert.

## 4. KoreSwiftNet outbound (platform gap � applies to all SWIFT legs)

Investigated as the "international bank connector" alternative. Findings:

- `POST /api/v1/swift/live-dispatch` on korenet-api chains pain.001 ->
  `KoreSwiftNet api/SwiftNet/pain001` -> transform -> `api/SwiftNet/pacs008`
  -> `TransmitOutboundIso20022Async` � real outbound machinery, fail-closed
  on endpoint failure.
- **Disarmed by design:** `SWIFT_LIVE_OUTBOUND` is not set on the deployed
  `koreswiftnet` � value-bearing outbound transmit is skipped (message
  receipt returns success; nothing goes to the network).
- **Endpoint unreachable:** `SwiftNet__Endpoint` =
  `https://dserver.internal/api/payments/inbound/iso20022` �
  `dserver.internal` does **not resolve** from the `koreswiftnet` pod itself
  (curl 000). Even armed, transmit would fail-closed at connect.
- **MT199 != transmit:** `POST /api/v1/swift/mt199` persists a
  `StagedTransactionEntity` + audit entry only
  (`SwiftMessageService.ProcessMT199Async`). Earlier evidence claiming an
  MT199 was "handed to IVESZAJJXXX on the SWIFT network" is overstated �
  it was internal storage.
- **Alliance Lite2 service** is FIN<->JSON format conversion only; no
  AMH/FIN socket layer exists.

**Request to platform/bank:** a real SWIFT network attachment (Alliance
Access/SAG endpoint or payment-hub adapter) reachable as `SwiftNet:Endpoint`,
DNS-resolvable in-cluster, then deliberate `SWIFT_LIVE_OUTBOUND` arming under
runbook governance. Until then KoreNet has **no live outbound rail to any
bank network** � every corridor terminates at a bank REST API.

## Re-verification

Once each bank confirms provisioning, re-run the readiness gate (no money moves):

```
python Scripts/rb_rail_readiness_check_001.py
```

Expected PASS output per rail: `connector_construct=ok; oauth_connect=ok` (+ `nostro_visible=ok` for Investec, `mtls_loaded=ok` for Citi). Then re-run `RB-ZAR-BATCH-RAIL-DISPATCH-001` — idempotency keys are deterministic (`<runbook>:<uetr>`), so re-dispatch of the same legs is safe.

**Evidence:** `deployments/sovereign_evidence/dispatch/RB-ZAR-BATCH-RAIL-DISPATCH-001/dispatch-result.json`
