# PAYMENT INSTRUCTION — OPERATOR PLACEMENT REQUIRED

**Runbook:** RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001
**Generated:** 2026-09-26 (UTC)
**Mode:** Manual bank placement — KoreNet transmits no bank instruction.
**Status:** INSTRUCTION PREPARED — awaiting authorised operator placement at Investec and pacs.002 evidence.

## Instruction

| Field | Value |
|---|---|
| Ordering institution | Investec Bank Limited (IVESZAJJ) |
| Debit account (nostro) | 50023258486 |
| Debit treasury ref | SOV-IVESZAJJ-50023258486 |
| Source vault | kcsa_vault (KCSA Institutional Vault, custodian Investec Bank Limited) |
| Pairing | PAIR-KCSA-INVESTEC-NOSTRO-58486 |
| Amount | ZAR 7,777,777.77 |
| Rail | SAMOS RTGS (SARB) — PayShap excluded (low-value rail) |
| Beneficiary name | Kore Collective Pty Ltd |
| Beneficiary bank | First National Bank (FIRNZAJJ) |
| Beneficiary account | 63193789155 |
| Beneficiary Kore ID | KORE-COLLECTIVE-PTY-LTD |
| Payment reference | KORE COLLECTIVE ENTERPRISE DISBURSEMENT |
| Purpose code | SALA |

## Execution contract (fail-closed)

1. Authorised operator places the SAMOS instruction at Investec (dual approval required).
2. KoreNet records reserve-before-instruction on the vault ledger.
3. Commit only on credit evidence: Investec debit advice AND FNB credit advice AND bank-issued UETR.
4. Timeout or ambiguous response = UNKNOWN — requires bank inquiry, never auto-commit.
5. No settlement document may be produced before credit confirmation.
6. Evidence recorded via `/api/v1/investec/iso20022/inbound/pacs002`.

## Known limitation

No live Investec beneficiary-payment endpoint exists in KoreNet
(`RB-INVESTEC-ZA-PAYMENT-TEST-001` is registration-only: production OAuth 401,
service targets same-owner `transfermultiple`, not `paymultiple`). This payment
cannot be transmitted by KoreNet automation. Placement is a human action at the
bank; KoreNet's role is reservation, recording, and evidence intake.
