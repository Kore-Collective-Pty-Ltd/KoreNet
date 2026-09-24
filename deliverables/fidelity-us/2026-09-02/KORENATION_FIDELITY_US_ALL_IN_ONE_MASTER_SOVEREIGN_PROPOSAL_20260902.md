# KoreNation Fidelity Institutional Master-Sovereign Proposal & Integration Atlas

> A bespoke proposal for Fidelity Institutional: commercial model, accounts, topology,
> credentials, ACKs, statements, operating controls, formal requests, sample vault
> permission and KoreNet evidence-assessment certificate in one review document.

**Edition:** MASTER SOVEREIGN EDITION  
**Document reference:** KRN-FIDELITY-US-MS-PROPOSAL-20260902-001  
**Prepared:** 2 September 2026  
**Proponent:** Kore Collective (Pty) Ltd, registration 2020/118214/07  
**Bank:** Fidelity Investments / Fidelity Institutional contracting entity to be confirmed  
**BIC:** `PENDING FIDELITY AND SETTLEMENT-BANK CONFIRMATION`  
**Branch/reference:** `Repository reference FIDEUS33 is unverified; confirmation required`  
**Relationship:** US Institutional Brokerage, Custody & Treasury  
**Status:** Confidential proposal; subject to Bank review and definitive agreements

This document is issued by Kore Collective/KoreNet, not by Fidelity Investments / Fidelity Institutional contracting entity to be confirmed. It does not
open an account, prove a balance, issue a credential, approve a card programme, establish
a subledger or authorize movement of value.

## 1. Executive proposal

KCPL proposes a controlled, prefunded relationship with Fidelity Institutional covering:

- US institutional brokerage and custody, corporate cash management, USD treasury, securities settlement, ACH/Fedwire disbursement through confirmed banking partners, multi-currency services, cards where eligible, and statement-led reconciliation.
- Corporate and approved individual/account-holder services where eligible.
- Authenticated API, H2H, file, callback and portal channels.
- MT940/camt statements, transaction advice and exact reconciliation.
- Optional card, cash-management or sponsor-bank capability where Fidelity and its identified banking partner confirm eligibility.
- Optional separately documented credit facility and custody-account memorandum subledger structures under definitive agreements.


## 1A. Counterparty identity and regulatory boundary

Fidelity Investments is a financial-services group, not a single depository bank. Before
contracting, Fidelity must identify the exact broker-dealer, custodian, clearing entity,
transfer agent and any FDIC-insured program or settlement bank relevant to each product.
The repository values `FIDEUS33`, `FMRCZAJJ` and `000000017` are not treated as verified
Fidelity banking coordinates and must not be used for value movement or allowlisting.

The definitive response must identify applicable SEC/FINRA registrations, SIPC coverage,
FDIC pass-through eligibility if any, customer-protection treatment, UCC Article 8 custody,
OFAC/BSA/AML obligations, data-residency terms and the authoritative ACH/Fedwire/SWIFT
routing instructions. Brokerage assets, bank deposits and memorandum subledgers must be
reported separately and must never be represented as interchangeable protections.

### Commercial funding model

Let **F** be the operational amount required to remain available.

| Component | Formula | Proposed purpose |
| --- | --- | --- |
| Operational funding | F | Approved payments, cards, fees and authenticated KCPL obligations |
| Bank allocation | 15% × F | Proposed Fidelity Institutional commercial allocation |
| Kore allocation | 15% × F | Proposed KCPL/Kore allocation |
| Total initial funding | 130% × F | Operational funding plus both allocations |

The 130% model is a commercial proposal only and is subject to Fidelity legal, regulatory, custody, capital, conflicts and product review. Each allocation is calculated on F unless the executed agreement states otherwise. No benefit activates until Fidelity and each relevant custodian or settlement bank issue authenticated statements and the position reconciles exactly.

### Optional separately underwritten credit facility

Fidelity Institutional may evaluate a separately documented drawdown facility. If a flat
15% cost is agreed on drawdown D, the illustrative repayment is 115% × D. The definitive
facility must state pricing basis, tenor, repayment, security, priority, set-off,
prudential, accounting and tax treatment. This proposal grants no credit or drawdown authority.

## 2. Requested account and product structure

| Requested account/product | Purpose |
| --- | --- |
| Primary USD corporate cash-management | Receipts, approved payments, fees and statements |
| Operational prefunding | Maintain F for approved use |
| Bank allocation | Separately identify the Bank's agreed allocation |
| Kore allocation | Separately identify Kore's allocation |
| Collections and reconciliation | Top-ups, refunds, reversals and references |
| Payroll and bulk disbursement | Maker-checker salary and bulk-payment processing |
| Treasury liquidity | Approved call, notice, fixed deposit, FX and reserve products |
| Foreign-currency transactional | Approved international currencies |
| Settlement/correspondent | ACH, Fedwire, CHIPS, SWIFT and approved clearing/correspondent flows |
| Card funding, settlement and reserve | Scheme settlement, fees, refunds and chargebacks |
| Credit or liquidity facility | Separately underwritten and governed, if offered |
| Custody-account memorandum subledger | Administrative attribution and reconciliation only |
| Escrow/safeguarding/trust | Protected-purpose funds where legally approved |

The Bank must determine product names, eligibility, ownership, segregation, account
identifiers, mandates, limits, fees, set-off and insolvency treatment.

## 3. Current internal account evidence

Primary source SHA-256: `546E64E2EBB3E0D8141E67EF11B753D7EDE532EE8802548F5BD27CEA11BBCC33`

No bank-matching row was found in the 26 August internal nostro/vostro export. A Fidelity-confirmed custody, account and cash-balance register is required.


No estimate is added where the source does not provide a value. Fidelity- or settlement-bank-confirmed balances
cannot be determined until authenticated Fidelity/custodian statements or authenticated API responses are supplied.

## 4. Connectivity and topology


| Coordinate | Current evidence |
| --- | --- |
| Proposed gateway | `fidelity.bank.korenet.cloud` |
| Dedicated production IPv4 | Pending a verified dedicated public-IP resource and Fidelity/settlement-bank allowlist reference. |
| Target namespace | Pending a Fidelity-specific reviewed deployment design |
| Shared UAT egress candidates | `48.216.145.180`, `48.216.137.226`, `13.92.69.153`, `135.237.67.215`, `4.156.232.176`, `128.203.68.11` |
| Entra tenant | `c44685be-fd01-4433-a3b6-c46d3e11b82c` |
| Target region | United States region to be selected after data-residency and Fidelity review |

Shared IPs may be used only when expressly approved for temporary UAT. Production should
use a dedicated egress, mTLS, immutable image digest, transactionally published DNS and a
Fidelity- or settlement-bank-issued allowlist reference.


### Proposed per-Bank topology

`Fidelity or confirmed settlement-bank channel → dedicated allowlisted mTLS edge → read-only Bank adapter → KoreNation policy → rail router → settlement/ledger → vault/subledger → ACK ingestor → reconciliation → audit`

Target design for edge-rollout banks: edge observer, read-only BIC-scoped Bank server and
mTLS gateway, minimum two replicas each, EndpointSlice readiness, immutable ACR digests,
PostgreSQL Entra principal, TLS/client-CA bindings and scoped API-token reference.

## 5. Channels, connector and endpoints

| Field | Current proposal/evidence |
| --- | --- |
| Channels | Fidelity institutional portal, API or managed file transfer where approved, ACH, Fedwire, SWIFT through confirmed settlement bank, DTC/NSCC custody and securities processing where eligible |
| Connector | No approved connector path recorded |
| API base | Bank-confirmed endpoint required |
| OAuth/auth URL | Bank-confirmed endpoint required |
| BIC scope | `PENDING FIDELITY AND SETTLEMENT-BANK CONFIRMATION` |

Configured endpoint values are integration defaults, not proof that the Bank issued or
approved them. The Bank must return authoritative UAT and production coordinates.

## 6. Credential and certificate requests

- Fidelity-issued institutional client and organization identifiers
- Approved API, file-transfer or portal credentials
- mTLS certificate and OAuth/private-key authentication profile where supported
- Account, custody, entitlement and settlement-bank identifiers
- SSH and PGP registrations where managed file transfer is approved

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

KCPL asks Fidelity Institutional to confirm whether it can act as issuer, BIN/IIN sponsor or
programme manager and to provide supported schemes, products, processors, authorization
interfaces, EMV/personalization, HSM ceremonies, tokenization, 3-D Secure, PCI boundaries,
fraud, clearing, settlement, reserves, refunds, disputes and chargeback arrangements.

No live issuance is represented or authorized by this proposal.

## 9. Our formal requests to Fidelity Institutional

### Business and legal

- Nominate relationship, product, legal, technical, security, operations and incident owners.
- Confirm contracting entity, branch, regulator and approved product structure.
- Supply KYC/CIP, beneficial ownership, sanctions and tax-residency, board resolution and signatory requirements.
- Review the 130% funding waterfall, optional drawdown and subledger permission.
- Provide pricing, limits, cut-offs, value dates, mandates, set-off, custody and insolvency terms.

### Technical and security

- Supply UAT/production API, OAuth, SFTP, callback and DR endpoints.
- Provide Fidelity and settlement-bank source CIDRs and requirements for allowlisting the selected KoreNet egress.
- Issue allowlist and mTLS onboarding references.
- Supply OpenAPI, ISO 20022/file schemas, test data and certification cases.
- Issue separate UAT and production credentials through the secure channel.

### Statements and operations

- Provide custodian and settlement-bank statements for all in-scope assets and cash, including BAI2, MT940 or camt messages where supported.
- Define status/reason codes, duplicate, correction, return, reversal and timeout rules.
- Certify non-value UAT and exact statement reconciliation.
- Name the UAT and production approvers and incident escalation contacts.

## 10. Delivery and UAT roadmap

| Phase | Deliverable | Exit evidence |
| --- | --- | --- |
| Business/legal | KYC, term sheet, product/account design | Named owners and review mandate |
| Technical design | IPs, endpoints, credentials, schemas, DR | Approved design |
| UAT | Positive/negative transport, ACK and statement tests | Fidelity/custodian-signed UAT certificate |
| Production prep | Dedicated edge, production credentials, monitoring | Fidelity/custodian/KCPL approvals |
| Controlled pilot | Statements first, limited non-value/value scope as authorized | Exact reconciliation |
| Scale | Additional currencies, cards, subledger, drawdown | Separate approvals |

## 11. Runbooks and operational boundary

Applicable repository controls include the applicable shadow-only edge-observer rollout controls, database infrastructure/bootstrap runbooks,
mTLS rotation, credential identity provisioning where available, statement/reconciliation
procedures and counterparty-specific H2H validation where registered.

Runbook presence grants no execution authority. Live state changes require the registered
executor, exact human confirmation, PNR preflight, clear kill switch, signed approval
envelope, audit and rollback. Financial actions additionally require the Bank mandate and
authenticated human maker-checker controls.

## 12. Sample permission: vault under common account

Subject to definitive account, custody, data and operating agreements, Fidelity Investments / Fidelity Institutional contracting entity to be confirmed
permits vault **[vault ID]** to be represented as a segregated memorandum subledger under
common account **[Bank-issued masked identifier]** solely for attribution,
reconciliation, reporting, custody administration and audit.

The parties agree:

- The Fidelity books and records plus custodian or settlement-bank statements remain authoritative.
- The subledger cannot create or alter a deposit, balance, availability or proof of funds.
- It is not a separate account unless the Bank expressly confirms otherwise.
- Legal/beneficial owners, KCPL capacity, custody, restrictions and risk bearer are recorded.
- Administrative segregation is not represented as legal segregation without counsel approval.
- No amount is double counted across account, vault, treasury, collateral or settlement.
- No debit, payment, beneficiary, settlement or standing-instruction authority is granted.
- authenticated custodian or settlement-bank reporting controls end-of-day reconciliation; unresolved entries are quarantined.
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

**Certificate:** `KRN-FIDELITY-US-INTEGRATION-ASSESSMENT-20260902-001`  
**Issuer:** Kore Collective (Pty) Ltd / KoreNet  
**Subject:** Fidelity Institutional proposal and integration evidence surface  
**Classification:** KoreNet evidence assessment; not Bank-issued

KoreNet certifies only that the examined repository contains this proposal, the disclosed repository identity references and their unverified status, the disclosed internal account rows (if any), the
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
- Applicable edge-observer, identity, credential and deployment controls; no Fidelity production rollout runbook is asserted
- `deliverables/nostro-vostro/2026-08-26/korenet-nostro-vostro-accounts-20260826.csv`
- Legacy Fidelity onboarding and ingress declarations, treated as unverified integration inputs
- Bank-specific connector and onboarding documents where listed

The proposal is ready for Fidelity Institutional discovery and review. Production readiness
cannot be claimed until Bank-originated accounts, credentials, allowlisting, statements,
UAT certification, mandates and approvals are supplied and independently validated.
