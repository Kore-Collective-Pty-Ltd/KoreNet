# Sample Bank Permission: Vault as Common-Account Subledger

**Document reference:** KRN-BANK-VAULT-SUBLEDGER-PERMISSION-20260826-001  
**Prepared:** 26 August 2026  
**Bank:** [Bank legal name]  
**KCPL entity:** [Correct Kore Collective legal entity]  
**Status:** Advisory sample requiring bank, KCPL and legal approval

This document is a sample authorization only. It does not open an account, create a
deposit, acknowledge receipt of funds, evidence a bank balance, designate a common
account, or authorize placement, withdrawal, payment, transfer or settlement. It becomes
effective only when completed, approved under each party's internal authority process,
and signed by authorized human signatories.

## 1. Parties

This authorization is entered into between:

- **Bank:** [Full legal name, registration, regulator and jurisdiction] (the **Bank**).
- **KCPL:** [Correct Kore Collective entity, registration and jurisdiction] (**KCPL**).

The parties record the following proposed relationship:

| Field | Agreed value |
| --- | --- |
| Common account legal holder | |
| Common account masked identifier / IBAN | |
| Account currency or currencies | |
| Account-holding branch | |
| Governing account agreement | |
| KoreNet/KCPL vault identifier | |
| Vault purpose | |
| Effective date | |
| Review/expiry date | |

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

## 4. Nature of the subledger

The vault subledger is a segregated accounting representation. It is not a separate bank
account unless the Bank expressly confirms otherwise in a signed account-opening instrument.

KoreNet records must carry the label KCPL subledger record, subject to Bank
reconciliation until the amount is matched to a corresponding Bank core-ledger entry
and authenticated Bank-issued evidence.

## 5. Legal and beneficial ownership

For every vault-attributed amount, the records must identify:

- Legal account holder.
- Beneficial owner or owners.
- KCPL's legal capacity and authority.
- Whether the Bank, KCPL or another approved party provides custody.
- Purpose, currency and applicable restrictions or encumbrances.
- Party bearing operational, fraud, credit, custody and insolvency risk.

No legal or beneficial title transfers merely because an amount is attributed to the
vault. Any trust, escrow, custody, fiduciary, nominee, agency, pledge or security interest
must be separately and expressly established in writing.

## 6. Segregation and no commingling

KCPL must maintain distinct vault records for each beneficial owner, purpose, currency
and restriction. Vault-attributed amounts must not be pooled, netted, substituted or used
for another person or purpose except where expressly permitted by the Bank, KCPL and the
relevant beneficial owner.

If physical segregation within the common account is not technically available, the
parties acknowledge that subledger segregation is administrative only. It must not be
described as legal segregation unless applicable law and Bank counsel support that status.

## 7. No double counting

An amount may be recognized once only across the common account, vault, treasury,
custody, settlement, collateral and customer reporting records.

The same Bank ledger amount must not be reported simultaneously as unrestricted Bank
cash, vault cash, collateral, settlement cover or another asset unless each classification,
ownership interest and encumbrance is clearly disclosed and does not duplicate value.

## 8. No fabricated Bank balance

KCPL and KoreNet must not issue, display or imply a Bank balance, proof of funds, Bank
confirmation, statement or funds-availability representation that was not issued or
expressly verified by the Bank.

HTTP responses, API delivery, SFTP file presence, ACK control files, UETRs, KoreNet
receipts and local ledger rows are not Bank balance evidence.

## 9. No payment or debit authority

This authorization grants no authority to:

- Debit the common account or vault-attributed amount.
- Initiate or approve payments or settlements.
- Add or alter beneficiaries.
- Create standing instructions or direct debits.
- Release blocked, restricted or disputed funds.
- Bind the Bank or a beneficial owner.

Any payment or debit authority requires a separate Bank mandate executed under the
Bank's signing, authentication, maker-checker and transaction-control procedures.

## 10. Bank statements and ACK evidence

The Bank must provide authenticated evidence for all funds attributed to the vault:

| Message | Required use |
| --- | --- |
| MT940 or camt.053 | End-of-day account statement and resulting balance |
| camt.052 | Supplemental intraday balance and entry reporting where available |
| camt.054 or MT910 | Supplemental debit or credit advice |
| pain.002 or pacs.002 | Payment instruction or interbank status where applicable |

The evidence must include the masked account identifier, legal owner, amount, currency,
debit/credit indicator, booking and value date/time, time zone, immutable Bank reference,
statement-entry ID, UETR/end-to-end ID where applicable, status, reason code, holds,
restrictions, charges, reversals and sequence/integrity information.

A camt.054 or MT910 may evidence an individual entry but does not replace MT940 or
camt.053 evidence of the account and resulting balance.

## 11. Reconciliation

KCPL must reconcile the vault subledger against Bank-issued MT940 or camt.053 statements
at least [daily/agreed frequency]. Intraday and notification messages remain provisional
unless the Bank identifies them as final under the governing message contract.

Unmatched, duplicated, reversed, stale, corrected or disputed items must be quarantined
from available-balance reporting and escalated under the agreed exception procedure.

The reconciliation record must preserve:

- Raw Bank message and cryptographic/integrity evidence.
- Bank reference, statement sequence and source channel.
- KoreID, correlation ID, instruction ID and vault mapping.
- Exact decimal amount and currency without rounding or silent correction.
- Maker, checker, timestamps and exception disposition.

## 12. Maker-checker and access controls

Creation or amendment of vault mappings, beneficial-owner records, reconciliation
adjustments, release instructions and reporting classifications requires maker-checker
approval by two appropriately authorized persons with segregated roles.

No person may create and approve the same material instruction or adjustment. The Bank
and KCPL must record approval limits, authentication requirements, emergency procedures,
access reviews and revocation processes in the operating schedule.

## 13. Set-off, lien and combination of accounts

The Bank must disclose any account terms, statutory rights, liens, security interests,
combination-of-accounts rights or set-off rights that may affect the common account or
vault-attributed amounts.

This authorization creates no additional set-off right. Any contractual set-off must be
expressly agreed and must identify the affected obligations and beneficial interests.

| Required Bank position | Agreed wording/reference |
| --- | --- |
| Set-off rights | |
| Lien/security interest | |
| Combination of accounts | |
| Restricted/blocked balances | |
| Beneficial-owner protection | |

## 14. Insolvency and depositor-protection treatment

The parties must obtain jurisdiction-specific advice concerning insolvency, resolution,
administration, liquidation, business rescue or receivership of the Bank, KCPL, account
holder, custodian or beneficial owner.

This authorization does not represent that administrative subledger segregation creates
proprietary protection, trust status, bankruptcy remoteness, depositor preference or
exclusion from an insolvent estate.

The agreed treatment must be documented in the executed custody/insolvency schedule.

## 15. Records, audit and reporting

Each party must retain complete, immutable and time-stamped records of instructions,
approvals, Bank messages, reconciliations, adjustments, access events and disputes for
[retention period].

Reports must distinguish:

- Bank-confirmed amounts.
- Reconciled KCPL subledger amounts.
- Pending or provisional entries.
- Restricted or encumbered amounts.
- Disputed or unreconciled items.

Authorized Bank and external auditors may inspect relevant records subject to
confidentiality, data-protection, banking-secrecy and access-control requirements. Audit
access grants no transaction authority.

## 16. Compliance and confidentiality

Each party remains responsible for its own legal, regulatory, AML/CFT, sanctions, KYC,
privacy, records-management, outsourcing, operational-resilience and reporting duties.

Information may be used only for the authorized purpose and disclosed only as permitted
by applicable law and executed confidentiality and data-processing agreements.

## 17. Suspension and revocation

The Bank may suspend or revoke this permission immediately for fraud risk, sanctions
concerns, legal prohibition, security incident, unauthorized representation, control
failure or material reconciliation failure, or on [notice period] for convenience.

Suspension or revocation terminates representational permission. It does not itself move
funds or determine ownership.

## 18. Termination and final reconciliation

Either party may terminate on [number] days' written notice. Before termination, the
parties must:

1. Complete final Bank-ledger reconciliation.
2. Preserve all records and evidence.
3. Resolve or list all outstanding exceptions.
4. Revoke technical access and credentials.
5. Record a jointly acknowledged closing position where practicable.

Termination does not authorize automatic transfer, release or distribution of funds.

## 19. Disputes and errors

A party disputing an entry must notify the other within [period], identifying the Bank
reference, date, amount, currency and grounds. The disputed amount remains restricted
from conclusive or available-balance reporting pending resolution.

Escalation proceeds through [Bank/KCPL operations], [legal and compliance], and then
[court or arbitration forum]. A unilateral subledger adjustment does not bind the Bank.

## 20. Governing law and document priority

This authorization is governed by the laws of [jurisdiction]. The courts of [place] have
[exclusive/non-exclusive] jurisdiction, subject to [arbitration/regulatory provisions].

This authorization must be read with:

- Bank account terms.
- Custody or safeguarding agreement, if applicable.
- Data-processing and confidentiality agreements.
- Technical and operating schedule.
- Reconciliation and incident-management schedule.

If records conflict, the Bank's core ledger controls the existence and amount of the
Bank's liability. Separately executed ownership and custody documents control legal and
beneficial entitlement.

## 21. Information required from the Bank

- Full legal entity, regulator, jurisdiction and account-holding branch.
- Common account holder, masked identifier/IBAN, currency, type and governing terms.
- Core-ledger posting, value-date, finality, reversal and availability rules.
- Supported MT940/camt formats, channels, identifiers, signatures and delivery times.
- Legal or administrative effect of subledger segregation.
- Set-off, lien, insolvency, depositor-protection and custody treatment.
- Payment mandate, signatories, limits and maker-checker requirements.
- Reconciliation contacts, exception SLAs, audit, retention and termination procedures.
- AML/KYC, sanctions, privacy, outsourcing and regulatory requirements.

## 22. Information required from KCPL

- Correct contracting entity, registration, licenses and board authority.
- Vault identifier, purpose, currencies, projected flows and transaction profile.
- Legal account holder, beneficial owners and source-of-funds evidence.
- KCPL's capacity and custody/technology responsibilities.
- Subledger data model, allocation, segregation and anti-double-counting controls.
- Reconciliation, exception, maker-checker, access, audit and incident design.
- Customer disclosures, privacy arrangements and termination plan.

## 23. Authorization checklist

| Required approval/evidence | Status/reference |
| --- | --- |
| Bank common-account designation | |
| Bank product and legal approval | |
| KCPL board/authorized-signatory approval | |
| Beneficial-owner and source-of-funds evidence | |
| Legal ownership/custody schedule | |
| Insolvency and set-off analysis | |
| MT940/camt statement certification | |
| Reconciliation and exception UAT | |
| Maker-checker and access-control UAT | |
| Security, privacy and incident approval | |
| Named production approvers | |

No production use begins while any applicable item is incomplete.

## 24. Signatures

### For the Bank

| Field | Details |
| --- | --- |
| Legal entity | |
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

### Legal/compliance review

| Reviewer | Details |
| --- | --- |
| Bank counsel/compliance | |
| KCPL external counsel | |
| Governing-law opinion/reference | |
| Review date | |

This sample was prepared with an advisory legal-control review. It is not qualified
legal advice and carries no execution authority until finalized and executed by the
required authorized humans.