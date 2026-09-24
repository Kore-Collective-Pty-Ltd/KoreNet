# KoreNet Bank Prefunding and Benefits Requirements

**Document reference:** KRN-BANK-PREFUND-REQ-20260826-001  
**Prepared:** 26 August 2026  
**Applicant and funding party:** Kore Collective Pty Ltd (KCPL)  
**Platform:** KoreNet  
**Status:** Requirements and commercial discussion document; subject to bank, legal, tax, accounting, regulatory and scheme approval

This document records the information, accounts, technical enablement, evidence and
commercial terms required from a participating bank. It is not a payment instruction,
proof of funds, bank acknowledgement, account-opening approval, card-program approval,
credit agreement or authority to move funds.

## 1. Funding model

Let **F** be the amount that must remain available for approved operational use.

| Component | Formula | Purpose |
| --- | --- | --- |
| Operational funding | F | Payments on KCPL's behalf, approved card costs and fees, and calling and honoring approved bonds or other documented obligations |
| Bank allocation | 15% x F | Commercial allocation to the participating bank, subject to the conditions in this document and the signed agreement |
| Kore allocation | 15% x F | Commercial allocation to KCPL/Kore, subject to the conditions in this document and the signed agreement |
| Total initial funding | 130% x F | Operational funding plus the two allocations |

For every 100 units of required operational funding, KCPL transfers 130 units: 100
units remain operationally available, 15 units are allocated to the bank, and 15
units are allocated to Kore. Each 15% is calculated on F, not on the 130% total,
unless a signed agreement expressly replaces this basis.

No allocation is earned, released, withdrawn or represented as available until the
statement-evidence activation condition in section 4 is satisfied.

## 2. Permitted use of operational funds

Subject to the signed mandate, approved limits and maker-checker controls, operational
funds may be used only for:

- Payments made by the bank on KCPL's behalf under authenticated instructions.
- Card issuing, processing, scheme settlement, interchange, card-production, token,
  3-D Secure, dispute, refund and chargeback costs approved under the card program.
- Other bank fees and third-party fees expressly listed in the product schedule.
- Calling and honoring KCPL bonds or other obligations that are authentic, legally
  binding, due, within mandate and supported by the required approval evidence.
- Returns, reversals and corrections required by the governing payment or card scheme.

Operational funds may not be treated as bank income, capital, collateral, reserve,
set-off property or unrestricted bank liquidity unless a separate signed agreement
expressly identifies the amount and the legal, accounting, prudential and repayment
treatment. The bank may not use the same balance simultaneously as operational funds
and as a bank drawdown.

## 3. Required account structure

The bank must confirm its exact product names, account numbers, currencies, ownership,
segregation and whether each item is a separate account, subaccount or ledger position.

| Account or ledger | Requirement | Purpose |
| --- | --- | --- |
| Primary corporate transactional | Required | KCPL receipts, payments, charges, statements and approved electronic-banking access |
| Operational prefunding | Required | Holds F and remains available for approved uses |
| Bank allocation | Required | Segregates the bank's 15% allocation from operational funds |
| Kore allocation | Required | Segregates Kore's 15% allocation from operational funds |
| Collections and reconciliation | Required | Receives top-ups, repayments, refunds, reversals and referenced collections |
| Payroll and bulk disbursement | Required if the bank requires separate control | Maker-checker payroll and bulk-payment funding and reconciliation |
| Card funding and scheme settlement | Required for card program | Card funding, scheme settlement, fees, refunds, disputes, chargebacks and reserves |
| Bank drawdown facility | Required before bank self-use | Separately records every amount drawn by the bank for its own use |
| Foreign-currency transactional | Per approved currency | Cross-border receipts and payments subject to bank and exchange-control requirements |
| Treasury liquidity | Conditional | Approved call, notice or fixed-deposit placement of surplus KCPL cash |
| Settlement or sponsorship | Conditional | Bank-sponsored clearing, settlement or scheme-participation arrangement |
| Escrow, safeguarding or trust | Conditional | Segregated third-party funds only where a governing agreement and legal approval require it |

For every account or ledger, the bank must provide the legal owner, beneficial-interest
treatment, BIC, branch identifier, currency, mandate, signatories, limits, fees, minimum
balance, interest treatment, insolvency treatment, set-off position and closure process.

## 4. Mandatory MT940 or camt statement activation condition

The bank is required to issue bank-originated statement evidence for all funds it
holds under this arrangement, including operational funds, both 15% allocations,
card reserves, settlement balances, top-ups, refunds, reversals and bank drawdowns.

Before any benefit is activated, the bank must provide one of the following complete
account-statement records from its system of record:

1. An authenticated **MT940** statement; or
2. An authenticated **camt.053** bank-to-customer statement.

Where supported, the bank must additionally provide:

- **camt.052** for intraday balance and entry reporting.
- **camt.054** for individual debit or credit advice.
- MT910 for credit advice or the bank's scheme-approved equivalent.
- `pain.002` or `pacs.002` for instruction and interbank status evidence.

A camt.054 or MT910 advice may prove a particular entry, but it does not replace MT940
or camt.053 evidence of all funds held and the resulting account balance.

The initial statement must show the complete 130% funding waterfall and resulting
balances. Thereafter, the bank must issue the agreed intraday and end-of-day statements
for every account holding an in-scope balance. Missing, incomplete, unauthenticated or
unreconciled required statements keep the affected benefit inactive and require human
review and cure under the signed agreement.

### Benefits subject to this condition

No affected benefit may activate until statement evidence is received, authenticated
and reconciled. This includes:

- Release or recognition of the bank's 15% allocation.
- Release or recognition of Kore's 15% allocation.
- Use of operational funds for payments, fees, cards or obligations.
- Bank drawdown rights.
- Card issuing, loading, settlement and reserve use.
- Treasury placement, settlement sponsorship or other product benefits.

Transport evidence is insufficient. HTTP 2xx, successful upload, remote-file presence,
an ACK control file, a UETR alone, a KoreNet-generated receipt or a local ledger row is
not evidence of funds held, cleared funds, unrestricted availability, beneficiary credit
or settlement finality.

### Required statement fields

The MT940 or camt record must contain, or be accompanied by bank-originated data that
unambiguously supplies:

- Masked account identifier, currency and legal account owner.
- Opening, closing, booked, available, cleared, pending and blocked balances as applicable.
- Exact amount, currency and debit or credit indicator for every entry.
- Booking date and time, value date and time, and source time zone.
- Immutable bank transaction or statement-entry reference and its uniqueness scope.
- UETR, end-to-end ID, instruction ID, batch ID and bank payment ID where applicable.
- Current bank state and reason code for pending, rejected, returned, reversed,
  cancelled, charged, corrected or restricted entries.
- Holds, liens, compliance reviews, release conditions and value-availability restrictions.
- Statement sequence, page, creation timestamp, account servicer and integrity control.
- Linkage among the funding transfer, allocation, top-up, expenditure, drawdown,
  repayment, refund, reversal and resulting balance.

## 5. Top-ups and replenishment

KCPL will replenish operational funds as approved expenditure reduces the available
balance. The signed agreement must define:

- The minimum operational balance and top-up trigger.
- Who calculates, reviews and authorizes a top-up.
- The bank account and immutable reference used for each top-up.
- The statement evidence required before the top-up is recognized.
- Whether a top-up attracts a further 30% addition. The default is **no additional 30%**
  unless the signed agreement expressly applies the funding waterfall to that top-up.
- Treatment of unspent funds, refunds, reversals, chargebacks and termination balances.

No automatic debit, sweep or top-up authority arises from this document.

## 6. Bank drawdown for own use

The bank may draw funds for its own use only under a separate executed facility that
does not reduce the required operational amount below F. Each drawdown must be separately
identified and must not be disguised as a payment, fee, allocation or operational use.

If the agreed cost is a flat 15% of a drawdown D, the amount repayable is 115% x D.
The executed facility must state whether the 15% is a flat charge, interest per annum,
period-based return or another calculation. No interpretation is implied by this document.

Before each drawdown, the bank must provide:

- Requested amount, currency, purpose and authorized bank officer.
- Drawdown date, maturity date, repayment schedule and 15% calculation basis.
- Funding source and confirmation that operational liquidity remains at or above F.
- Security, priority, set-off, default, cure, early repayment and termination terms.
- Tax, accounting, regulatory-capital and disclosure treatment.
- MT940 or camt evidence before and after the drawdown and after each repayment.

Every drawdown requires KCPL's authenticated human approval under the executed facility.
This document grants no drawdown authority.

## 7. Legal entity, mandate and onboarding information

The bank must nominate an authorized relationship owner, technical owner, security
contact, operations contact and incident-escalation contact, and provide written
confirmation of:

- The exact KCPL legal entity enrolled, registration details, customer/CIF number and
  electronic-banking organization or profile identifiers.
- Required KYC/FICA questionnaire and approved secure submission channel.
- Required CIPC records, memorandum of incorporation, director identification, address
  evidence, beneficial-ownership declaration, board resolution, tax-compliance evidence
  and bank references.
- Authorized signatories, preparers, releasers and administrators, with segregation of duties.
- Services enabled for each account and environment.
- Transaction and daily limits, approval rules, cut-offs, value-date rules, holiday
  calendars and compliance holds.
- Product contract, fee schedule, onboarding reference and bank UAT/production approvers.

## 8. IP allowlisting and network connectivity

The bank must provide separate UAT and production information for:

- Authoritative API, OAuth, SFTP, callback and disaster-recovery hostnames and ports.
- Bank source IP addresses or CIDRs used for callbacks and inbound connections.
- The exact KoreNet egress IP addresses the bank has allowlisted.
- The bank-issued allowlist ticket, policy or reference, approved environment and scope.
- VPN, private-link, AP/ASN, routing, DNS, WAF, proxy and TLS requirements.
- Timeout, retry, rate-limit, duplicate and ambiguous-outcome rules.
- Health/status channel, maintenance windows and incident-escalation process.

Network reachability is not proof of allowlist approval, authentication, account
entitlement, payment acceptance or production authorization.

## 9. Keys, certificates and credentials

Credentials and private material must be exchanged only through the bank-approved secure
channel. Passwords, client secrets, API secrets, token seeds, private keys, PGP private
keys and private certificates must not be sent by ordinary email or chat.

The bank must provide or confirm:

- OAuth client ID, client secret, API key and channel or application ID.
- Token endpoint, API base URL, grant type, scopes, audience, lifetime and clock skew.
- mTLS policy, certificate profile, issuing CA, complete trust chain, subject/SAN rules,
  key algorithm and size, renewal and revocation procedures.
- A bank-signed client certificate where required. KCPL retains its private key in its
  approved key-management boundary and submits only a CSR or public material.
- SFTP username/service identity, server SSH host-key algorithm and authenticated
  SHA-256 fingerprint, and registration of KCPL's SSH public key.
- Bank PGP public encryption key and fingerprint, registration of KCPL's public signing
  key, algorithms, expiry, rotation and revocation.
- Callback-signing public key or certificate, algorithm, replay window, event ID and
  key-rotation process.
- Separate sandbox/UAT and production credentials, certificates, accounts and approvals.

## 10. API, SFTP, callback and acknowledgement contract

The bank must supply the applicable OpenAPI specification, file schemas, implementation
guides, test data and certification cases for:

- `pain.001`, `pain.002`, `pacs.008`, `pacs.002`, `camt.052`, `camt.053` and `camt.054`.
- MT940, MT942, MT910 and bank-specific statement or acknowledgement formats.
- Correlation ID, request ID, idempotency key and immutable bank-reference fields.
- Receipt, validation, acceptance, processing, posting, beneficiary credit, rejection,
  return, reversal, cancellation and correction status meanings.
- Status-query endpoints, callback registration, signatures, retries, replay protection,
  duplicate events and dead-letter escalation.
- SFTP directories, permissions, naming, atomic delivery, encoding, checksums, sequence,
  retention, ACK files, rejection files and disaster recovery.

KoreNet will not automatically resend a payment after an ambiguous outcome. The bank
must provide the status-query and escalation procedure used before any replay decision.

## 11. Reconciliation, controls and audit

The bank and KCPL must reconcile exact decimal amounts without rounding or silent
correction. The operating contract must define:

- Statement frequency, delivery SLA, sequence-gap detection and historical backfill.
- Balance definitions, precision, pagination, cursors and correction rules.
- Duplicate, pending, reversed, returned, cancelled, charged and corrected entry handling.
- Daily account-to-instruction-to-statement reconciliation and exception ownership.
- Retention, immutable raw evidence, audit access and dispute evidence.
- Incident severity, acknowledgement and resolution targets, escalation tree and RCA.
- Business continuity, disaster recovery and channel-suspension procedures.
- Named human approval, maker-checker separation and audit evidence for all expenditures,
  card actions, obligation calls, allocations and bank drawdowns.

## 12. Card issuing requirements

No live card issuance or loading is authorized until the bank confirms and certifies:

- Its role as licensed issuer, BIN/IIN sponsor or approved program manager.
- Scheme, product, BIN/IIN ownership, range allocation and scheme registration.
- Issuer processor, authorization interface, ISO 8583 or API contract and controls.
- EMV profiles, personalization bureau, SCP03 and HSM key-ceremony responsibilities.
- Network tokenization, mobile-wallet provisioning and 3-D Secure/ACS ownership.
- Clearing, presentment, advice, reversal and reconciliation files.
- Funding, settlement, fees, reserves, refunds, disputes and chargebacks.
- Fraud, velocity, MCC, country and transaction controls and escalation.
- PCI DSS responsibility matrix, PAN boundary, tokenization and data retention.
- Card lifecycle for issue, activate, freeze, replace, renew, revoke and close.
- Non-value UAT, scheme certification, named approvers, production promotion, rollback
  and incident support.

The bank must issue MT940 or camt statement evidence for every card-program account and
reserve before card-program benefits activate.

## 13. Commercial and legal terms requiring express agreement

The executed agreement must define:

- F, the 130% transfer, and the exact base used for each 15% allocation.
- When each allocation is accrued, earned, vested, released, refundable or clawed back.
- Ownership, beneficial interest, safeguarding, trust, insolvency and set-off treatment.
- Permitted uses, prohibited uses, mandates, limits and approval evidence.
- Top-up treatment and whether any top-up attracts another 30% addition.
- Bank drawdown calculation, limit, maturity, repayment and default treatment.
- Card fees, interchange, scheme costs, reserves, chargebacks and losses.
- Bond or obligation eligibility, authenticity, due-date evidence and approval process.
- Taxes, VAT, withholding, accounting classification and reporting.
- Term, termination, return of unspent funds, dispute resolution and governing law.
- Consequences and cure process for missing statements or failed reconciliation.

## 14. Activation checklist

No benefit is active until all applicable items are complete:

| Gate | Required evidence | Status |
| --- | --- | --- |
| Executed legal agreement | Signed bank and KCPL agreement with complete commercial schedule | Pending |
| Legal and regulatory review | Written approvals applicable to the product and use | Pending |
| Accounts | Bank-issued account-opening confirmations and mandates | Pending |
| Secure exchange | Named secure credential and document exchange channel | Pending |
| IP allowlisting | Bank-issued references for UAT and production | Pending |
| Credentials | Bank-issued credentials/certificates installed through approved controls | Pending |
| Statement contract | Validated MT940 or camt.053 plus supplemental camt/MT messages | Pending |
| Initial funding evidence | Authenticated statement showing the complete 130% waterfall | Pending |
| Reconciliation | Exact independent reconciliation with no unresolved difference | Pending |
| UAT | Bank-certified non-value test cases and negative tests | Pending |
| Card certification | Issuer, scheme, processor, HSM, PCI, 3DS and chargeback evidence | Pending if applicable |
| Production approval | Named bank and KCPL human approvers | Pending |

## 15. Bank response schedule

The bank should complete the following response fields through its approved channel:

| Response item | Bank response |
| --- | --- |
| Bank legal name and BIC | |
| Relationship owner | |
| Technical and security owners | |
| Operations and incident contacts | |
| Onboarding and allowlist references | |
| Offered account product names | |
| Statement formats and delivery frequency | |
| Card issuer/sponsor capability | |
| Bank drawdown facility offered | Yes / No / Subject to credit approval |
| Commercial comments | |
| UAT approver | |
| Production approver | |

## 16. Acceptance boundary

Receipt or signature of this requirements document records discussion only. Binding
rights arise solely from definitive agreements executed by authorized human signatories.
No AI agent, integration, callback, statement, local ledger entry or technical operator
may independently approve or execute a payment, allocation, drawdown, card load, bond
call or other movement of value.

## 17. Source record

This document consolidates the commercial terms supplied by the KCPL owner on
26 August 2026 with the repository's bank onboarding requirements, including:

- `Scripts/generate_sa_bank_handoff_packs.py`
- `docs/bank-onboarding/STANDARD_BANK_OPS_REQUIREMENTS_FOR_PHEMELO_2026-08-08.md`
- `docs/partners/access-bank-south-africa/ONBOARDING_PACK_ACCESS_BANK_SA.md`
- `docs/partners/access-bank-south-africa/ENGAGEMENT_LETTER_ACCESS_BANK_SA_2026-08-11.md`
- `services/crm-portal/assets/templates/Payslip_Template.docx` from `origin/main`

Material bank-specific values remain pending until supplied by the bank through its
approved secure channel.