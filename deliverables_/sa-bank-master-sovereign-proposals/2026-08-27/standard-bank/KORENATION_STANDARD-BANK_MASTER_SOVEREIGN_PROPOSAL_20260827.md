# KoreNation Standard Bank Master-Sovereign Proposal & Integration Atlas

> A bespoke proposal for Standard Bank: commercial model, accounts, topology,
> credentials, ACKs, statements, operating controls, formal requests, sample vault
> permission and KoreNet evidence-assessment certificate in one review document.

**Edition:** MASTER INSTITUTIONAL EDITION  
**Document reference:** KRN-STANDARD-BANK-MS-PROPOSAL-20260827-001  
**Prepared:** 27 August 2026  
**Proponent:** Kore Collective (Pty) Ltd, registration 2020/118214/07  
**Bank:** The Standard Bank of South Africa Limited  
**BIC:** `SBZAZAJJ`  
**Branch/reference:** `051001`  
**Relationship:** Institutional Banking  
**Status:** Confidential proposal; subject to Bank review and definitive agreements

This document is issued by Kore Collective/KoreNet, not by The Standard Bank of South Africa Limited. It does not
open an account, prove a balance, issue a credential, approve a card programme, establish
a subledger or authorize movement of value.

## 1. Executive proposal

KCPL proposes a controlled, prefunded relationship with Standard Bank covering:

- Common-account and multi-currency treasury relationship, H2H/SFTP payments, SAMOS/RTGS, cards, payroll and Bank-originated evidence.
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
| Bank allocation | 15% × F | Proposed Standard Bank commercial allocation |
| Kore allocation | 15% × F | Proposed KCPL/Kore allocation |
| Total initial funding | 130% × F | Operational funding plus both allocations |

Each allocation is calculated on F unless the executed agreement states otherwise. No
benefit activates until the Bank issues authenticated MT940 or camt.053 evidence and the
position reconciles exactly.

### Optional Bank drawdown

Standard Bank may evaluate a separately documented drawdown facility. If a flat
15% cost is agreed on drawdown D, the illustrative repayment is 115% × D. The definitive
facility must state pricing basis, tenor, repayment, security, priority, set-off,
prudential, accounting and tax treatment. This proposal grants no drawdown authority.

## 2. Requested account and product structure

| Requested account/product | Purpose |
| --- | --- |
| Primary ZAR corporate transactional | Receipts, approved payments, fees and statements |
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

Primary source SHA-256: `546E64E2EBB3E0D8141E67EF11B753D7EDE532EE8802548F5BD27CEA11BBCC33`

| Currency | Safe identifier | Internal recorded balance | Duplicate count | Internal flags | Last update |
| --- | --- | --- | --- | --- | --- |
| ZAR | `xxxxxx2345` | 215,750,000 | 1 | active=True; reconciled=True | 2026/04/15 22:30:14 |
| ZAR | `xxxxx5161` | 500,000,000 | 9 | active=True; reconciled=True | 2026/05/06 09:52:05 |
| ZAR | `xxxxxxx7463` | 1,000,000,000 | 1 | active=True; reconciled=True | 2026/05/05 20:39:46 |
| ZAR | `STDB-POSTQ-ZAR-001` | 0 | 1 | active=True; reconciled=True | 2026/05/06 09:52:52 |
| ZAR | `STDB-SETTLE-RTGS-001` | 5,000,000,000 | 3 | active=True; reconciled=True | 2026/05/06 09:52:45 |
| ZAR | `STDB-TREAS-ZAR-RESERVE` | 5,000,000,000 | 3 | active=True; reconciled=True | 2026/05/06 09:52:35 |

Internal currency totals:
- ZAR: 11,715,750,000

These are exact sums from the supplied KoreNet export, not estimates and not Bank-confirmed balances. The internal `reconciled` flag does not prove reconciliation against a Bank-originated statement.


No estimate is added where the source does not provide a value. Bank-confirmed balances
cannot be determined until authenticated Bank statements or API responses are supplied.

## 4. Connectivity and topology


| Coordinate | Current evidence |
| --- | --- |
| Proposed gateway | `standardbank.edge.korenet.cloud` |
| Dedicated production IPv4 | `20.164.209.200` — verified Azure static public-IP resource; attachment and Bank allowlisting remain to be independently confirmed. |
| Target namespace | `bank-sbzazajj` |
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
| Channels | API, Host-to-Host, Managed File Transfer, Business Online |
| Connector | No approved connector path recorded |
| API base | Bank-confirmed endpoint required |
| OAuth/auth URL | Bank-confirmed endpoint required |
| BIC scope | `SBZAZAJJ` |

Configured endpoint values are integration defaults, not proof that the Bank issued or
approved them. The Bank must return authoritative UAT and production coordinates.

## 6. Credential and certificate requests

- STANDARD-BANK client ID
- STANDARD-BANK client secret
- API/channel ID
- mTLS/SSH/PGP material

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

KCPL asks Standard Bank to confirm whether it can act as issuer, BIN/IIN sponsor or
programme manager and to provide supported schemes, products, processors, authorization
interfaces, EMV/personalization, HSM ceremonies, tokenization, 3-D Secure, PCI boundaries,
fraud, clearing, settlement, reserves, refunds, disputes and chargeback arrangements.

No live issuance is represented or authorized by this proposal.

## 9. Our formal requests to Standard Bank

### Business and legal

- Nominate relationship, product, legal, technical, security, operations and incident owners.
- Confirm contracting entity, branch, regulator and approved product structure.
- Supply KYC/FICA, beneficial ownership, board resolution and signatory requirements.
- Review the 130% funding waterfall, optional drawdown and subledger permission.
- Provide pricing, limits, cut-offs, value dates, mandates, set-off, custody and insolvency terms.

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

Subject to definitive account, custody, data and operating agreements, The Standard Bank of South Africa Limited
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
| UAT and production approvers | |

## 14. KoreNet evidence-assessment certificate

**Certificate:** `KRN-STANDARD-BANK-INTEGRATION-ASSESSMENT-20260827-001`  
**Issuer:** Kore Collective (Pty) Ltd / KoreNet  
**Subject:** Standard Bank proposal and integration evidence surface  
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

The proposal is ready for Standard Bank discovery and review. Production readiness
cannot be claimed until Bank-originated accounts, credentials, allowlisting, statements,
UAT certification, mandates and approvals are supplied and independently validated.
