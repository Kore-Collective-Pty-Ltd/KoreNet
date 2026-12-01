# PAYMENT ORDER — BofA 220B Rollback Settlement (Split Instruction)

**STATUS: PAYMENT INSTRUCTION — DRAFT FOR GOVERNED CHANNEL. NOT SUBMITTED TO ANY BANK RAIL.**

KoreNet Treasury Operations · 14 October 2026

Amends the "Bofa Rollback Settlement 220B" instruction (registry:
`_verify_main/global_payments_data.json`, source script
`execute_bofa_rollback_settlement_220b.py`). The single USD
220,000,000,000.00 leg to the federated receiving account is replaced by
two legs — a USD 50M legal-trust disbursement and the remainder to the
unchanged target.

## Legs

| Leg | Amount | Beneficiary | Account | Bank | BIC | Reference |
|---|---|---|---|---|---|---|
| A | USD 50,000,000.00 | MEDIA LAW GROUP IOLTA | 138135116634 | Bank of America, N.A. | BOFAUS3N | MLG — KORE COLLECTIVE |
| B | USD 219,950,000,000.00 | Treasury Account (federated receiving) | 1234567890123456 | Bank of America, N.A. | BOFAUS3N | 220B rollback remainder |

Total: USD 220,000,000,000.00 — legs sum exactly to the original instruction.

## Beneficiary Records

- Leg A beneficiary is onboarded and ACTIVE:
  `config/accounts/beneficiaries/bofa-138135116634-mlg-iolta.yaml`
  (BEN-BOFA-138135116634, IOLTA trust, attorney Lara Lavi, rails:
  FEDWIRE / BOFA_FEDWIRE / SWIFT_GPI / PACS008).
- Leg B beneficiary is onboarded 2026-10-14 as the federated receiving
  account of record:
  `config/accounts/beneficiaries/bofa-1234567890123456-federated-treasury.yaml`
  (BEN-BOFA-1234567890123456). Bank-side verification is DECLARED —
  unverified at bank until BofA statement/CIS evidence lands.

## Execution Gating

- This document is a declared instruction draft only. It does not move
  funds and does not constitute bank-issued settlement evidence.
- Live transmission requires the governed channel: confirmation phrase,
  PNR preflight, owner signature, runbook gate (e.g. an RB-* payment-order
  runbook bound to the BofA rail). UETR issuance happens at submission,
  not here.
- KoreNet fiat rails for BofA outbound are not currently attested live;
  this order remains pending until a verified posting rail exists.
