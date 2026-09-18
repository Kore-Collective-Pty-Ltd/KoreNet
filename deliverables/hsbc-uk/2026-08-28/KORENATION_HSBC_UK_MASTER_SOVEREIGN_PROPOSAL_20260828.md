# KoreNation HSBC UK Master-Sovereign Proposal & Integration Atlas

> A bespoke proposal for HSBC UK: commercial model, accounts, topology,
> credentials, ACKs, statements, operating controls, formal requests, sample vault
> permission and KoreNet evidence-assessment certificate in one review document.

**Edition:** MASTER SOVEREIGN EDITION  
**Document reference:** KRN-HSBC-UK-MS-PROPOSAL-20260828-001  
**Prepared:** 28 August 2026  
**Proponent:** Kore Collective (Pty) Ltd, registration 2020/118214/07  
**Bank:** HSBC UK Bank plc / HSBC to confirm contracting entity  
**BIC:** `HBUKGB4B / HSBC to confirm applicable BIC`  
**Branch/reference:** `PENDING HSBC CONFIRMATION`  
**Relationship:** UK Corporate, Treasury & Ledger Gateway  
**Status:** Confidential proposal; subject to Bank review and definitive agreements

This document is issued by Kore Collective/KoreNet, not by HSBC UK Bank plc / HSBC to confirm contracting entity. It does not
open an account, prove a balance, issue a credential, approve a card programme, establish
a subledger or authorize movement of value.

## 1. Executive proposal

KCPL proposes a controlled, prefunded relationship with HSBC UK covering:

- UK corporate and institutional transaction banking, GBP CHAPS/SWIFT settlement, multi-currency treasury, account and statement reporting, cards, a controlled ledger gateway capped at GBP 250 million, and common-account vault-subledger review.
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
| Bank allocation | 15% × F | Proposed HSBC UK commercial allocation |
| Kore allocation | 15% × F | Proposed KCPL/Kore allocation |
| Total initial funding | 130% × F | Operational funding plus both allocations |

Each allocation is calculated on F unless the executed agreement states otherwise. No
benefit activates until the Bank issues authenticated MT940 or camt.053 evidence and the
position reconciles exactly.

### Proposed GBP 250 million ledger gateway

KCPL requests a controlled HSBC ledger gateway with a hard GBP 250,000,000 aggregate gross outstanding exposure cap. Read/evidence access is requested; payment submission remains separately selectable, mandate-controlled and inactive until HSBC signs the companion authorization. The cap grants no overdraft, credit, funding commitment or balance representation.

### Optional Bank drawdown

HSBC UK may evaluate a separately documented drawdown facility. If a flat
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
| GBP | `HSBC-CORR-HUB-GBP-001` | 3,000,000,000 | 3 | active=True; reconciled=True | 2026/05/06 09:52:30 |
| GBP | `HSBC-POSTQ-GBP-001` | 0 | 1 | active=True; reconciled=True | 2026/05/06 09:52:49 |
| GBP | `HSBC-SETTLE-CHAPS-001` | 1,000,000,000 | 3 | active=True; reconciled=True | 2026/05/06 09:52:42 |
| GBP | `HSBC-SPV-30B-GBP-001` | 30,000,000,000 | 7 | active=True; reconciled=True | 2026/05/06 09:52:23 |
| GBP | `HSBC-SUSPENSE-GBP-001` | 0 | 1 | active=True; reconciled=True | 2026/05/06 09:52:46 |
| GBP | `HSBC-TREAS-GBP-FX` | 1,000,000,000 | 3 | active=True; reconciled=True | 2026/05/06 09:52:35 |
| GBP | `HSBC-TREAS-GBP-RESERVE` | 3,000,000,000 | 3 | active=True; reconciled=True | 2026/05/06 09:52:34 |
| GBP | `HSBC-VOSTRO-GBP-001` | 10,000,000,000 | 3 | active=True; reconciled=True | 2026/05/06 09:52:11 |
| USD | `HSBC-USD-NOSTRO-001` | 10,000,000,000 | 1 | active=True; reconciled=True | 2026/05/05 21:37:12 |
| USD | `HSBC-VOSTRO-USD-001` | 5,000,000,000 | 3 | active=True; reconciled=True | 2026/05/06 09:52:09 |

Internal currency totals:
- GBP: 48,000,000,000
- USD: 15,000,000,000

These are exact sums from the supplied KoreNet export, not estimates and not Bank-confirmed balances. The internal `reconciled` flag does not prove reconciliation against a Bank-originated statement.


No estimate is added where the source does not provide a value. Bank-confirmed balances
cannot be determined until authenticated Bank statements or API responses are supplied.

## 4. Connectivity and topology


| Coordinate | Current evidence |
| --- | --- |
| Proposed gateway | `edge-hsbc-uk-westeurope` |
| Dedicated production IPv4 | Pending a verified dedicated public-IP resource and Bank allowlist reference. |
| Target namespace | Not declared in the seven-bank edge rollout |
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
| Channels | Open Banking API, Host-to-Host, Managed File Transfer, HSBCnet, CHAPS, SWIFT |
| Connector | No approved connector path recorded |
| API base | `https://api.hsbc.com/open-banking/v3.1` |
| OAuth/auth URL | Bank-confirmed endpoint required |
| BIC scope | `HBUKGB4B / HSBC to confirm applicable BIC` |

Configured endpoint values are integration defaults, not proof that the Bank issued or
approved them. The Bank must return authoritative UAT and production coordinates.

## 6. Credential and certificate requests

- HSBC-issued OAuth 2.0 client ID
- HSBC-issued client secret or approved private-key authentication
- HSBC-approved mTLS client certificate
- HSBC channel/application identifier
- Account consent and entitlement identifiers
- SSH and PGP public-key registrations where applicable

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

KCPL asks HSBC UK to confirm whether it can act as issuer, BIN/IIN sponsor or
programme manager and to provide supported schemes, products, processors, authorization
interfaces, EMV/personalization, HSM ceremonies, tokenization, 3-D Secure, PCI boundaries,
fraud, clearing, settlement, reserves, refunds, disputes and chargeback arrangements.

No live issuance is represented or authorized by this proposal.

## 9. Our formal requests to HSBC UK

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

Subject to definitive account, custody, data and operating agreements, HSBC UK Bank plc / HSBC to confirm contracting entity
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

## 14. Companion authorization request

The separate `SAMPLE_HSBC_UK_LEDGER_GATEWAY_AUTHORISATION_GBP250M_20260828.pdf` defines the requested functions, hard-cap computation, no-netting rule, GBP-only default, no-overdraft boundary, maker-checker, ACK/finality, reconciliation, UAT, suspension and signature schedule. It is a sample until HSBC and KCPL execute it.

## 15. KoreNet evidence-assessment certificate

**Certificate:** `KRN-HSBC-UK-INTEGRATION-ASSESSMENT-20260828-001`  
**Issuer:** Kore Collective (Pty) Ltd / KoreNet  
**Subject:** HSBC UK proposal and integration evidence surface  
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

## 16. Evidence sources and conclusion

- `Scripts/generate_sa_bank_handoff_packs.py`
- `config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml`
- `deliverables/nostro-vostro/2026-08-26/korenet-nostro-vostro-accounts-20260826.csv`
- Applicable `config/banks/*.yaml` profile or registry declaration
- Bank-specific connector and onboarding documents where listed

The proposal is ready for HSBC UK discovery and review. Production readiness
cannot be claimed until Bank-originated accounts, credentials, allowlisting, statements,
UAT certification, mandates and approvals are supplied and independently validated.
