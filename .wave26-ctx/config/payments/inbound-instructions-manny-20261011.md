# INBOUND WIRE INSTRUCTIONS — for Emanuel Portes
## To send funds INTO KoreNet via pacs.008 / server-to-server channel

**Reference:** RB-CHINA-FACILITY-001 ingestion · sender = Emanuel Portes / Cell-MLS, LLC
**Date:** 11 October 2026

---

Mr. Portes — to remit funds into the KoreNet platform, instruct **your bank**
(Deutsche Bank AG, per the account referenced in your KYC document) to send a
credit transfer to the following receiving coordinates:

## Receiving coordinates (OUR side — do not change)

| Field | Value |
|---|---|
| Creditor agent (receiving bank BIC) | **IVESZAJJ** — Investec Bank Limited, Johannesburg |
| Creditor name | First National Bank — nostro for further credit to KCSA Master / KoreNet |
| Creditor account | **50023258486** |
| Further credit / final beneficiary | KCSA MASTER VAULT — KoreNet central liquidity pool |
| Payment reference | `CHINA-FACILITY-INGEST-<tranche-id>` + your remitter name |
| Currency | Per tranche instruction (USD unless otherwise agreed) |

## What we need from you

1. **Your bank sends the wire** — we cannot pull funds; the instruction must
   originate from your account-holding institution.
2. **UETR + IMAD/Fed reference** once sent — supply the end-to-end reference so
   our receiving desk can trace it.
3. **No fees, codes, or "release" charges are payable by KoreNet on receipt.**
   If your bank or any intermediary tells you a charge is needed to release
   the funds, that is not a requirement from us — flag it before paying anything.

## Our receipt discipline (what happens on arrival)

- Funds are credited to the platform **only on bank-confirmed receipt** at
  Investec — sender documentation, account statements, or transaction codes
  do not create availability. A confirmed credit is the only funding event.
- On confirmed receipt, the amount is recorded to the central liquidity pool
  and your remittance is receipted against `MANNY-USDT-001` / the facility
  tranche reference.

## Sender checklist for your bank (pacs.008)

- [ ] Instructing agent: your bank's BIC (DEUTDEFF if Deutsche Bank AG Frankfurt)
- [ ] Debtor account: your account 947259564 (EUR — confirm currency conversion
      to the tranche currency before sending)
- [ ] Creditor agent: IVESZAJJ
- [ ] Creditor account: 50023258486
- [ ] Charges: OUR (sender bears — we do not net-receive reduced amounts)
- [ ] Include remittance line: `CHINA-FACILITY-INGEST-<tranche-id>`
