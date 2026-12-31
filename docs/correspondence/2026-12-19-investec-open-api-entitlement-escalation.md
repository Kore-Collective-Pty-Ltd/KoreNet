# Investec Open API — Entitlement Re-Establishment Escalation

- **Status:** SENT — awaiting Investec response
- **Sent:** 2026-12-19T01:15:50Z
- **From:** acbops@korenet.cloud
- **To:** developercommunity@investec.co.za (documented ZA developer support channel)
- **Graph correlation:** 8f2c1a4e-3b7d-4f0a-9e3d-5a1c2b6d8e9f

## Context

The KoreNet connector ledger has settled ZAR 896,568,968 to beneficiary
Mrs Johanna Elizabeth Struwig (Investec account 50019029211, branch 580105)
across two crossings:

- XNG-MXHC15Z3-95713622 — ZAR 50,000,000 (settled 2026-12-10)
- XNG-MXTORAUE-3792FA43 — ZAR 846,568,968 (settled 2026-12-19, ref INV-ZAR846568968-20261218-001)

All postings carry `settlementClass: CONNECTOR_LEDGER_ONLY`, `bankConfirmed: false`.
No funds have moved bank-side: the Investec Open API entitlement is dead
bank-side (OAuth token endpoint 401, all data endpoints 401, server-side 403).

## Asks to Investec

1. Reactivate the Open API subscription/entitlement for the client.
2. Issue fresh client credentials (client id / client secret / api key) —
   current credentials are rejected at token issuance (401).
3. Confirm `paymultiple` payments scope is included for third-party
   beneficiary payment 50023258486 → 50019029211.
4. Any re-verification steps required on KoreNet's side.

## Owner action pending (outside API control)

Beneficiary Mrs J. E. Struwig (50019029211, branch 580105) must be
registered in Investec Online by the account holder — the API cannot
create beneficiaries. Recommended to start now in parallel; cooling-off
is wall-clock time.
