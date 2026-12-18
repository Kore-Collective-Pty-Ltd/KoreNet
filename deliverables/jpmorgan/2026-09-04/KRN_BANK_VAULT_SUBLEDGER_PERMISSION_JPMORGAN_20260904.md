# Bank Permission: Vault as Common-Account Subledger (JPMorgan)

**Document reference:** KRN-BANK-VAULT-SUBLEDGER-PERMISSION-JPMORGAN-20260904-001
**Prepared:** 4 September 2026
**Bank:** JPMorgan Chase Bank, N.A.
**KCPL entity:** [Correct Kore Collective legal entity - to be confirmed]
**Status:** Advisory draft requiring Bank, KCPL and legal approval. Not executed. Confers
no authority until completed and signed by authorized human signatories of both parties.

This document is a sample authorization only. It does not open an account, create a
deposit, acknowledge receipt of funds, evidence a bank balance, designate a common
account, or authorize placement, withdrawal, payment, transfer or settlement.

## Field provenance (accuracy statement)

Every field below is marked with its source. Fields marked **KoreNet internal reference**
come from `config/accounts/jpmorgan.yaml` and are KoreNet's own system identifiers, not
Bank-confirmed data. Fields marked **to be confirmed by JPMorgan** are blank pending the
Bank's own written confirmation and must not be filled from any other source, including
this document's own prior artifacts. No compliance-status field is populated here: the
existing config's `kycStatus: VERIFIED` / `amlStatus: CLEARED` / `sanctionsScreening:
CLEARED` values are unverified self-asserted config literals with no screening provider,
date, or reference attached, and are not treated as evidence in this document.

## 1. Parties

- **Bank:** JPMorgan Chase Bank, N.A. — SWIFT/BIC `CHASUS33` (KoreNet internal reference,
  matches the public SWIFT BIC directory entry for this institution). Registration,
  regulator and jurisdiction: **to be confirmed by JPMorgan**.
- **KCPL:** [Correct Kore Collective entity, registration and jurisdiction - to be
  confirmed internally before this document is issued].

| Field | Value | Source |
| --- | --- | --- |
| Common account legal holder | | to be confirmed by JPMorgan |
| Common account masked identifier / IBAN | | to be confirmed by JPMorgan |
| Account currency or currencies | USD | KoreNet internal reference (config/accounts/jpmorgan.yaml `baseCurrency`) |
| Account-holding branch | | to be confirmed by JPMorgan |
| Governing account agreement | | to be confirmed by JPMorgan |
| KoreNet/KCPL vault identifier | `CHASUS33_CORRIDOR` | KoreNet internal reference (config/accounts/jpmorgan.yaml `corridorVaultId`) |
| KoreNet internal account reference | `SOV-CHASUS33-595097828` | KoreNet internal reference (config/accounts/jpmorgan.yaml `accountId`) - this is KoreNet's own identifier, not a Bank-issued account number |
| Vault purpose | Treasury corridor (per internal `accountClass: TREASURY`) | KoreNet internal reference |
| Effective date | | not yet set |
| Review/expiry date | | not yet set |

## 2. Permission and limited purpose

Subject to this authorization and the governing bank agreements, the Bank permits the
identified KoreNet/KCPL vault to be represented operationally as a segregated memorandum
subledger beneath the identified common account.

The permission is limited to:

- Attribution of bank-confirmed entries to the agreed vault.
- Reconciliation against Bank-issued statements and transaction advice.
- Reporting, custody administration and audit.
- Recording restrictions, beneficial ownership and approved purpose.

This permission does not independently create a bank account, deposit liability,
payment mandate, custody relationship, trust, security interest or settlement authority.

## 3. Bank ledger remains authoritative

The Bank's core banking ledger and Bank-issued account records remain the sole
authoritative system of record for funds actually received, held, transferred, returned,
blocked, reversed or released by the Bank.

The vault subledger is subordinate to the Bank's records. It must not:

- Create, override, amend or manufacture a Bank ledger entry.
- Establish a cleared, available, current or closing balance independently.
- Be represented as Bank-issued proof of funds or a Bank statement.
- Convert a pending or provisional entry into a final entry.
- Override the Bank's value-date, finality, reversal or availability rules.

Every KoreNet report must identify whether an amount is Bank-confirmed, reconciled,
pending, restricted, disputed or unreconciled.

## 4. No fabricated Bank balance

KCPL and KoreNet must not issue, display or imply a Bank balance, proof of funds, Bank
confirmation, statement or funds-availability representation that was not issued or
expressly verified by the Bank.

HTTP responses, API delivery, SFTP file presence, ACK control files, UETRs, KoreNet
receipts and local ledger rows are not Bank balance evidence. This applies to any prior
JPMorgan-referencing artifacts in KoreNet's records that assert a balance, transfer
completion, or account confirmation without an authenticated Bank-issued source - none
of those artifacts are treated as evidence by this document.

## 5. Bank statements and ACK evidence required

The Bank must provide authenticated evidence for all funds attributed to the vault:

| Message | Required use |
| --- | --- |
| MT940 or camt.053 | End-of-day account statement and resulting balance |
| camt.052 | Supplemental intraday balance and entry reporting where available |
| camt.054 or MT910 | Supplemental debit or credit advice |
| pain.002 or pacs.002 | Payment instruction or interbank status where applicable |

## 6. No payment or debit authority

This authorization grants no authority to debit the common account or vault-attributed
amount, initiate or approve payments or settlements, add or alter beneficiaries, create
standing instructions or direct debits, release blocked/restricted/disputed funds, or
bind the Bank or a beneficial owner. Any payment or debit authority requires a separate
Bank mandate executed under the Bank's signing, authentication, maker-checker and
transaction-control procedures.

## 7. Compliance status - explicitly not asserted here

The following are **not confirmed by this document** and must be independently obtained
before this permission is relied upon for any purpose:

- KYC status of the KCPL entity with JPMorgan.
- AML and sanctions-screening status of this specific relationship.
- Source-of-funds and beneficial-ownership evidence.

Any prior configuration value (`kycStatus`, `amlStatus`, `sanctionsScreening`) asserting
"VERIFIED" or "CLEARED" for this relationship is a KoreNet internal config literal, not
Bank or third-party screening-provider evidence, and must not be relied upon until
independently confirmed and evidenced.

## 8. Authorization checklist

| Required approval/evidence | Status |
| --- | --- |
| Bank common-account designation | Not started |
| Bank product and legal approval | Not started |
| KCPL board/authorized-signatory approval | Not started |
| Beneficial-owner and source-of-funds evidence | Not started |
| Legal ownership/custody schedule | Not started |
| Insolvency and set-off analysis | Not started |
| MT940/camt statement certification | Not started |
| Reconciliation and exception UAT | Not started |
| Maker-checker and access-control UAT | Not started |
| Security, privacy and incident approval | Not started |
| Named production approvers | Not started |
| Independent KYC/AML/sanctions screening (Section 7) | Not started |

No production use begins while any item above is incomplete.

## 9. Signatures

### For the Bank (JPMorgan Chase Bank, N.A.)

| Field | Details |
| --- | --- |
| Authorized signatory | |
| Title | |
| Authority/mandate reference | |
| Signature | |
| Date | |

### For KCPL

| Field | Details |
| --- | --- |
| Legal entity | |
| Authorized signatory | |
| Title | |
| Authority/mandate reference | |
| Signature | |
| Date | |

This document was prepared from KoreNet's own internal configuration records only. It
does not incorporate, and does not rely upon, any JPMorgan-referencing artifact in
KoreNet's records other than `config/accounts/jpmorgan.yaml`. It is not qualified legal
advice and carries no execution authority until the checklist in Section 8 is complete
and the document is executed by authorized humans of both parties.
