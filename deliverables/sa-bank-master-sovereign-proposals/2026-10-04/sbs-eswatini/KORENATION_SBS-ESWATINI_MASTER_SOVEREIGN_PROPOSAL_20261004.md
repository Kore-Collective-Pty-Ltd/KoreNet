# KoreNation SBS Bank Eswatini Master-Sovereign Proposal & Integration Atlas

> A bespoke proposal for SBS Bank Eswatini: commercial model, accounts, topology,
> credentials, ACKs, statements, operating controls, formal requests, sample vault
> permission and KoreNet evidence-assessment certificate in one review document.

**Edition:** MASTER SOVEREIGN EDITION  
**Document reference:** KRN-SBS-ESWATINI-MS-PROPOSAL-20261004-001  
**Prepared:** 4 October 2026  
**Proponent:** Kore Collective (Pty) Ltd, registration 2020/118214/07  
**Bank:** SBS Bank Eswatini (formerly Swaziland Building Society)  
**BIC:** `SBSWSZMB`  
**Branch/reference:** `PENDING`  
**Relationship:** Investment & Institutional Banking  
**Status:** Confidential proposal; subject to Bank review and definitive agreements

This document is issued by Kore Collective/KoreNet, not by SBS Bank Eswatini (formerly Swaziland Building Society). It does not
open an account, prove a balance, issue a credential, approve a card programme, establish
a subledger or authorize movement of value.

## 1. Executive proposal

KCPL proposes a controlled, prefunded relationship with SBS Bank Eswatini covering:

- Strategic investment participation in SBS Bank Eswatini alongside a controlled, prefunded institutional relationship covering SZL and ZAR transaction banking, payments, bond-call cover, statements and exact reconciliation.
- Corporate and approved individual/account-holder services where eligible.
- Authenticated API, H2H, file, callback and portal channels.
- MT940/camt statements, transaction advice and exact reconciliation.
- Optional card issuer/BIN sponsor or programme-manager capability.
- Optional Bank drawdown and common-account vault-subledger structures under separate agreements.

### Commercial funding model

Let **F** be the operational amount required to remain available.

| Component | Formula | Proposed purpose |
| --- | --- | --- |
| Operational funding | F | Approved payments, cards, fees and authenticated KCPL obligations |
| Bank allocation | 15% × F | Proposed SBS Bank Eswatini commercial allocation |
| Kore allocation | 15% × F | Proposed KCPL/Kore allocation |
| Total initial funding | 130% × F | Operational funding plus both allocations |

Each allocation is calculated on F unless the executed agreement states otherwise. No
benefit activates until the Bank issues authenticated MT940 or camt.053 evidence and the
position reconciles exactly.

### Optional Bank drawdown

SBS Bank Eswatini may evaluate a separately documented drawdown facility. If a flat
15% cost is agreed on drawdown D, the illustrative repayment is 115% × D. The definitive
facility must state pricing basis, tenor, repayment, security, priority, set-off,
prudential, accounting and tax treatment. This proposal grants no drawdown authority.

### Proposed investment in the Bank

KCPL proposes to evaluate an investment in SBS Bank Eswatini — a newly licensed,
medium-sized commercial bank converted from the Swaziland Building Society — by way of
equity participation and/or a qualifying capital instrument, on terms to be set out in a
definitive subscription or investment agreement. Any investment remains subject to:

- Central Bank of Eswatini (CBE) approval of the shareholding, and beneficial-ownership and fit-and-proper requirements of the CBE and Financial Services Regulatory Authority (FSRA);
- KCPL board approval and the Bank's board and shareholder approvals;
- completion of KCPL due diligence on the Bank's licence conditions, capital adequacy, audited financials, conversion instruments and legacy building-society obligations; and
- executed subscription, shareholder and regulatory documentation.

This proposal requests information; it does not commit KCPL to subscribe, and it grants
the Bank no authority to allot shares or record an investment.

### Held funds against payment and bond-call obligations

KCPL proposes to hold dedicated funds at the Bank covering:

- approved payment obligations (the prefunded operational amount **F** above); and
- bond calls — calls under performance, guarantee, mortgage-bond or other bond-backed obligations issued or administered by the Bank — each evidenced by a Bank-authenticated call notice.

Held cover funds remain deposits on the Bank's core ledger, remain visible on
MT940/camt.053 statements, and may be released only against an authenticated call
document within the executed mandate and authenticated human maker-checker release. No
agent, adapter or automated process may release held funds. Unreleased cover remains
KCPL funds subject to the executed deposit, set-off and insolvency terms.

### Information and permissions required — investment and held funds

| Item | Required from / approval |
| --- | --- |
| Licence conditions, conversion certificate and public-company registration | Bank / CBE / FSRA |
| Audited financials, capital adequacy, share register and shareholder approvals | Bank |
| Shareholding limits, beneficial-ownership and fit-and-proper criteria | CBE / FSRA |
| Subscription/investment process, instrument terms and allotment timetable | Bank / counsel |
| Bond and guarantee call standards, call-notice format and authentication | Bank |
| Deposit, set-off, lien, insolvency and depositor-protection terms | Bank / counsel |
| Hold-and-release mandate: authorised signatories, maker-checker, limits, call verification | Bank / KCPL |
| KCPL board resolution authorising the investment and funding | KCPL |

No investment entry, allotment or hold-release is effective until executed by authorised
humans and evidenced on Bank-issued records.

## 2. Requested account and product structure

| Requested account/product | Purpose |
| --- | --- |
| Primary SZL corporate transactional | Receipts, approved payments, fees and statements |
| Operational prefunding | Maintain F for approved use |
| Bank allocation | Separately identify the Bank's agreed allocation |
| Kore allocation | Separately identify Kore's allocation |
| Collections and reconciliation | Top-ups, refunds, reversals and references |
| Payroll and bulk disbursement | Maker-checker salary and bulk-payment processing |
| Treasury liquidity | Approved call, notice, fixed deposit, FX and reserve products |
| Foreign-currency transactional | Approved international currencies |
| Settlement/correspondent | RTGS, EFT, SWIFT and approved clearing/correspondent flows |
| Card funding, settlement and reserve | Scheme settlement, fees, refunds and chargebacks |
| Bank drawdown facility | Separately governed Bank self-use |
| Common-account vault subledger | Administrative vault attribution and reconciliation |
| Escrow/safeguarding/trust | Protected-purpose funds where legally approved |

The Bank must determine product names, eligibility, ownership, segregation, account
identifiers, mandates, limits, fees, set-off and insolvency treatment.

## 3. Current internal account evidence

Primary source SHA-256: `74A11C2058E18875833B8AFBC354C4AC7CAF622E7B40D78B239F4BFCB701DDD8`

No bank-matching row was found in the 26 August internal nostro/vostro export. A Bank-confirmed account and balance register is required.


No estimate is added where the source does not provide a value. Bank-confirmed balances
cannot be determined until authenticated Bank statements or API responses are supplied.

## 4. Connectivity and topology


| Coordinate | Current evidence |
| --- | --- |
| Proposed gateway | `sbs.edge.korenet.cloud` |
| Dedicated production IPv4 | Pending a verified dedicated public-IP resource and Bank allowlist reference. |
| Target namespace | `bank-sbswszmb` |
| Shared UAT egress candidates | `48.216.145.180`, `48.216.137.226`, `13.92.69.153`, `135.237.67.215`, `4.156.232.176`, `128.203.68.11` |
| Entra tenant | `c44685be-fd01-4433-a3b6-c46d3e11b82c` |
| Target region | South Africa North |

Shared IPs may be used only when expressly approved for temporary UAT. Production should
use a dedicated egress, mTLS, immutable image digest, transactionally published DNS and a
Bank-issued allowlist reference.


### Proposed per-Bank topology

`Bank channel → dedicated allowlisted mTLS edge → read-only Bank adapter → KoreNation policy → rail router → settlement/ledger → vault/subledger → ACK ingestor → reconciliation → audit`

Target design for edge-rollout banks: edge observer, read-only BIC-scoped Bank server and
mTLS gateway, minimum two replicas each, EndpointSlice readiness, immutable ACR digests,
PostgreSQL Entra principal, TLS/client-CA bindings and scoped API-token reference.

## 5. Channels, connector and endpoints

| Field | Current proposal/evidence |
| --- | --- |
| Channels | API, Host-to-Host, Managed File Transfer, Bank Portal |
| Connector | No approved connector path recorded |
| API base | Bank-confirmed endpoint required |
| OAuth/auth URL | Bank-confirmed endpoint required |
| BIC scope | `SBSWSZMB` |

Configured endpoint values are integration defaults, not proof that the Bank issued or
approved them. The Bank must return authoritative UAT and production coordinates.

## 6. Credential and certificate requests

- SBS Bank-issued credentials
- mTLS certificate
- SFTP/PGP keys

The Bank must also provide token audience/scopes, certificate profile, CA chain, SAN/EKU,
rotation, revocation, callback verification, SSH host-key and PGP fingerprints, and an
approved secure exchange channel. No secret or private-key value belongs in this PDF,
email or chat.

## 7. ACK, statement and reconciliation contract

| Evidence | Minimum interpretation |
| --- | --- |
| HTTP 2xx | HTTP transport receipt only |
| SFTP ACK/file presence | File transport receipt only |
| pain.002 / pacs.002 | Status represented by the Bank/scheme code |
| camt.054 / MT910 | Individual debit or credit advice |
| camt.052 | Intraday account report |
| camt.053 / MT940 | Account statement and resulting balance |

Required fields include masked account, legal owner, exact amount/currency, debit-credit
sign, booking/value timestamps and timezone, immutable Bank reference, statement-entry ID,
UETR/end-to-end ID, status/reason, restrictions, charges, reversals, sequence and integrity.

Missing or unreconciled statements keep allocations, operational use, cards, drawdowns,
treasury placements and vault-subledger benefits inactive.

## 8. Card issuing request

KCPL asks SBS Bank Eswatini to confirm whether it can act as issuer, BIN/IIN sponsor or
programme manager and to provide supported schemes, products, processors, authorization
interfaces, EMV/personalization, HSM ceremonies, tokenization, 3-D Secure, PCI boundaries,
fraud, clearing, settlement, reserves, refunds, disputes and chargeback arrangements.

No live issuance is represented or authorized by this proposal.

## 9. Our formal requests to SBS Bank Eswatini

### Business and legal

- Nominate relationship, product, legal, technical, security, operations and incident owners.
- Confirm contracting entity, branch, regulator and approved product structure.
- Supply KYC/FICA, beneficial ownership, board resolution and signatory requirements.
- Review the 130% funding waterfall, optional drawdown and subledger permission.
- Provide pricing, limits, cut-offs, value dates, mandates, set-off, custody and insolvency terms.
- Confirm licence status and conditions with the Central Bank of Eswatini and FSRA, including the building-society conversion.
- Provide the investment/subscription process, share register, shareholding limits and required regulatory approvals.
- Define the bond-call/guarantee-call process, call-notice format, authentication and held-funds mandate.

### Technical and security

- Supply UAT/production API, OAuth, SFTP, callback and DR endpoints.
- Provide Bank source CIDRs and requirements for allowlisting the selected KoreNet egress.
- Issue allowlist and mTLS onboarding references.
- Supply OpenAPI, ISO 20022/file schemas, test data and certification cases.
- Issue separate UAT and production credentials through the secure channel.

### Statements and operations

- Provide MT940/camt.053 for all in-scope funds plus camt.052/camt.054 where supported.
- Define status/reason codes, duplicate, correction, return, reversal and timeout rules.
- Certify non-value UAT and exact statement reconciliation.
- Name the UAT and production approvers and incident escalation contacts.

## 10. Delivery and UAT roadmap

| Phase | Deliverable | Exit evidence |
| --- | --- | --- |
| Business/legal | KYC, term sheet, product/account design | Named owners and review mandate |
| Technical design | IPs, endpoints, credentials, schemas, DR | Approved design |
| UAT | Positive/negative transport, ACK and statement tests | Bank-signed UAT certificate |
| Production prep | Dedicated edge, production credentials, monitoring | Bank/KCPL approvals |
| Controlled pilot | Statements first, limited non-value/value scope as authorized | Exact reconciliation |
| Scale | Additional currencies, cards, subledger, drawdown | Separate approvals |

## 11. Runbooks and operational boundary

Applicable repository controls include the ACTIVE shadow-only
`RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001`, database infrastructure/bootstrap runbooks,
mTLS rotation, credential identity provisioning where available, statement/reconciliation
procedures and Bank-specific H2H validation where registered.

Runbook presence grants no execution authority. Live state changes require the registered
executor, exact human confirmation, PNR preflight, clear kill switch, signed approval
envelope, audit and rollback. Financial actions additionally require the Bank mandate and
authenticated human maker-checker controls.

## 12. Sample permission: vault under common account

Subject to definitive account, custody, data and operating agreements, SBS Bank Eswatini (formerly Swaziland Building Society)
permits vault **[vault ID]** to be represented as a segregated memorandum subledger under
common account **[Bank-issued masked identifier]** solely for attribution,
reconciliation, reporting, custody administration and audit.

The parties agree:

- The Bank core ledger and Bank-issued statements remain authoritative.
- The subledger cannot create or alter a deposit, balance, availability or proof of funds.
- It is not a separate account unless the Bank expressly confirms otherwise.
- Legal/beneficial owners, KCPL capacity, custody, restrictions and risk bearer are recorded.
- Administrative segregation is not represented as legal segregation without counsel approval.
- No amount is double counted across account, vault, treasury, collateral or settlement.
- No debit, payment, beneficiary, settlement or standing-instruction authority is granted.
- MT940/camt.053 controls end-of-day reconciliation; unresolved entries are quarantined.
- Set-off, lien, insolvency, depositor protection and termination require executed schedules.

### Permission information and signatures

| Field | Bank/KCPL response |
| --- | --- |
| Common-account holder and masked identifier | |
| Vault ID, purpose, currency and beneficial owner | |
| KCPL legal capacity and custody responsibility | |
| Set-off/lien and insolvency treatment | |
| Statement format and reconciliation SLA | |
| Governing law and termination | |
| Bank authorized signatory/title/date | |
| KCPL authorized signatory/title/date | |
| Bank and KCPL counsel review | |

This sample grants no authority until finalized and signed by required authorized humans.

## 13. Requested Bank response pack

| Response item | Bank response/reference |
| --- | --- |
| Relationship and product owners | |
| Legal entity, branch and regulator | |
| Secure onboarding channel | |
| Account/product structure | |
| Commercial model comments | |
| Network/allowlist coordinates | |
| Credential/certificate process | |
| ACK/statement specifications | |
| Card capability | |
| Subledger review | |
| Licence/conversion status and regulator approvals | |
| Investment/subscription terms and process | |
| Bond-call and held-funds mandate terms | |
| UAT and production approvers | |

## 14. KoreNet evidence-assessment certificate

**Certificate:** `KRN-SBS-ESWATINI-INTEGRATION-ASSESSMENT-20261004-001`  
**Issuer:** Kore Collective (Pty) Ltd / KoreNet  
**Subject:** SBS Bank Eswatini proposal and integration evidence surface  
**Classification:** KoreNet evidence assessment; not Bank-issued

KoreNet certifies only that the examined repository contains this proposal, the stated
bank identity/BIC configuration, the disclosed internal account rows (if any), the
declared channels/topology and the relevant onboarding/runbook contracts. It does not
certify Bank account ownership, balance, funds availability, connectivity, settlement,
licensing, card approval, custody or authority to transact.

| Reviewer | Name/title | Signature | Date |
| --- | --- | --- | --- |
| KCPL authorized reviewer | | | |
| Independent evidence reviewer | | | |
| Bank representative, if independently confirming | | | |

## 15. Evidence sources and conclusion

- `Scripts/generate_sa_bank_handoff_packs.py`
- `config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml`
- `deliverables/nostro-vostro/2026-08-26/korenet-nostro-vostro-accounts-20260826.csv`
- Applicable `config/banks/*.yaml` profile or registry declaration
- Bank-specific connector and onboarding documents where listed

The proposal is ready for SBS Bank Eswatini discovery and review. Production readiness
cannot be claimed until Bank-originated accounts, credentials, allowlisting, statements,
UAT certification, mandates and approvals are supplied and independently validated.
