# KoreNation Prospective Bank Partnership Proposal and Technical Pack

> A generic, evidence-qualified proposal for a regulated bank considering a
> prefunded operational, card, payment, statement, and common-account subledger
> relationship with Kore Collective Pty Ltd and the KoreNation/KoreNet platform.

**Document reference:** KRN-PROSPECTIVE-BANK-PROPOSAL-20260826-001  
**Prepared:** 26 August 2026  
**Proponent:** Kore Collective (Pty) Ltd, registration 2020/118214/07  
**Brand:** KoreNation  
**Prospective bank:** [Bank legal name]  
**Status:** Confidential proposal and sample-document suite; subject to definitive agreements

This publication combines the commercial proposal, technical architecture, operating
model, evidence requirements, implementation roadmap, and sample bank documents in one
review pack. It is designed for a prospective regulated bank and contains blanks where
the bank must provide authoritative values.

Nothing in this pack opens an account, creates a deposit, proves funds, issues a
credential, approves a card programme, designates a common account, establishes a legal
subledger, or authorizes a payment, drawdown, settlement, vault placement, or other
movement of value.

---

## Part I — Executive Proposal

### 1. Partnership proposition

KoreNation proposes a controlled banking relationship in which KCPL provides prefunded
operational liquidity to a participating bank for approved payments, card-programme
costs, agreed banking fees, and the calling and honouring of authenticated KCPL
obligations. The bank supplies regulated account infrastructure, secure connectivity,
bank-originated statements and acknowledgements, maker-checker execution, reconciliation,
and, where separately approved, issuer or BIN-sponsor services.

The model is built around five principles:

- The Bank's core ledger remains the authoritative record of funds held.
- Benefits activate only against authenticated MT940 or camt statement evidence.
- Operational funds, Bank allocation, Kore allocation, card reserves, and Bank
  drawdowns are separately identified and reconciled.
- No technical receipt is misrepresented as settlement or available funds.
- Every binding action remains subject to human mandate, Bank controls, and definitive
  legal agreements.

### 2. Commercial funding model

Let **F** be the amount required to remain available for approved operational use.

| Component | Formula | Proposed treatment |
| --- | --- | --- |
| Operational funding | F | Available only for agreed KCPL payments, card costs, fees, and authenticated obligations |
| Bank allocation | 15% × F | Proposed commercial allocation, earned and released only as definitive agreements specify |
| Kore allocation | 15% × F | Proposed KCPL/Kore allocation, earned and released only as definitive agreements specify |
| Total initial funding | 130% × F | Operational amount plus both proposed allocations |

For every 100 units of required operational funding, the proposed initial transfer is
130 units: 100 operational, 15 allocated to the Bank, and 15 allocated to Kore. Each 15%
is calculated on F, not on the 130% total, unless the executed agreement expressly
provides another basis.

> No allocation is earned, released, withdrawn, or represented as available until the
> Bank has issued the required statement evidence and the parties have reconciled it.

### 3. Proposed uses and exclusions

Subject to signed mandates, approved limits, and maker-checker controls, operational
funds may support:

- Authenticated payments made by the Bank on KCPL's behalf.
- Card issuing, processing, production, token, 3-D Secure, scheme, settlement, refund,
  dispute, and chargeback costs approved under the card programme.
- Bank and third-party fees expressly listed in the product schedule.
- Calling and honouring authentic, legally binding, due KCPL bonds or obligations.
- Scheme-required returns, reversals, corrections, and refunds.

Operational funds may not be treated as Bank income, capital, unrestricted liquidity,
collateral, or set-off property unless a separate signed agreement states the amount and
its legal, accounting, prudential, and repayment treatment.

### 4. Optional Bank drawdown facility

The Bank may be offered a separately documented facility to draw funds for its own use.
The drawdown must never reduce required operational liquidity below F or be disguised as
a payment, allocation, fee, or operating expense.

If the agreed cost is a flat 15% of drawdown D, the illustrative repayment is 115% × D.
The definitive facility must state whether 15% is a flat fee, annual interest,
period-based return, participation return, or another calculation.

Each drawdown requires:

- Authenticated KCPL human approval under the executed facility.
- Drawdown amount, currency, purpose, maturity, repayment schedule, and pricing basis.
- Evidence that operational liquidity remains at or above F.
- Security, priority, set-off, default, cure, tax, and regulatory treatment.
- MT940 or camt evidence before drawdown, after drawdown, and after every repayment.

### 5. Proposed account structure

| Account or ledger | Proposed status | Purpose |
| --- | --- | --- |
| Primary corporate transactional | Required | KCPL receipts, payments, statements, and charges |
| Operational prefunding | Required | Holds F for approved uses |
| Bank allocation | Required | Separately identifies the Bank's proposed 15% allocation |
| Kore allocation | Required | Separately identifies Kore's proposed 15% allocation |
| Collections and reconciliation | Required | Top-ups, refunds, reversals, and referenced collections |
| Payroll and bulk disbursement | If required by Bank control | Maker-checker payroll and bulk payment operations |
| Card funding and scheme settlement | Required for card programme | Card settlement, fees, reserves, refunds, disputes, and chargebacks |
| Bank drawdown facility | Required before Bank self-use | Separately records every Bank drawdown and repayment |
| Foreign-currency transactional | Per approved currency | Approved cross-border receipts and payments |
| Treasury liquidity | Conditional | Agreed call, notice, or fixed-deposit placement |
| Common account with vault subledger | Conditional legal approval | Administrative attribution and reconciliation under the sample permission |
| Escrow, safeguarding, or trust | Conditional legal approval | Segregated third-party funds under a specific governing agreement |

The Bank must confirm exact product names, ownership, currencies, segregation,
beneficial-interest treatment, mandates, fees, minimum balances, set-off, insolvency
treatment, and whether each item is an account, subaccount, or memorandum ledger.

### 6. Value to the prospective Bank

- Prefunded operational relationship with contractually defined permitted uses.
- Transparent commercial participation subject to reconciled Bank evidence.
- Structured card, payment, statement, and reconciliation requirements.
- Phased UAT and production promotion with explicit negative tests.
- Clear incident, credential, certificate, and ambiguous-outcome procedures.
- Optional common-account subledger structure, subject to Bank legal approval.
- Evidence-led onboarding that distinguishes technical readiness from financial authority.

### 7. Decision requested from the Bank

KCPL requests an introductory review and the Bank's written indication of:

1. Corporate banking and account-product fit.
2. Willingness to evaluate the proposed prefunding and allocation model.
3. Available API, H2H, SFTP, callback, and statement channels.
4. Card issuer, BIN-sponsor, programme-manager, and processor capability.
5. Willingness to review a common-account vault subledger permission.
6. Secure onboarding channel and named business, technical, security, and operations owners.

---

## Part II — Generic Technical Architecture

### 8. Platform identity coordinates

The following are current KoreNet platform coordinates for technical evaluation. They
are identifiers, not credentials, approvals, or proof of entitlement.

| Field | Current value |
| --- | --- |
| Microsoft Entra tenant ID | `c44685be-fd01-4433-a3b6-c46d3e11b82c` |
| Azure subscription ID | `5ebb02ce-71f3-409b-91d3-e33bd7352b03` |
| Primary observed AKS cluster | `akskoreneet` |
| Primary Azure region | `eastus` |
| Shared public ingress IPv4 | `172.191.98.135` |
| AKS OIDC issuer | `https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/` |
| Workload authentication | Microsoft Entra Workload Identity and Key Vault references |

### 9. IP allowlisting proposal

For temporary shared-cluster UAT only, and only if expressly approved, the current AKS
effective outbound addresses are:

| IPv4 | Allocation | Use |
| --- | --- | --- |
| `48.216.145.180` | Static Standard | Shared AKS egress candidate |
| `48.216.137.226` | Static Standard | Shared AKS egress candidate |
| `13.92.69.153` | Static Standard | Shared AKS egress candidate |
| `135.237.67.215` | Static Standard | Shared AKS egress candidate |
| `4.156.232.176` | Static Standard | Shared AKS egress candidate |
| `128.203.68.11` | Static Standard | Shared AKS egress candidate |

The preferred production posture is a dedicated Bank edge with a single static egress,
separate DNS, immutable workloads, mTLS, and a Bank-issued allowlist reference. The final
address is selected and verified during onboarding; it is not presumed in this proposal.

The Bank must supply its own UAT/production source CIDRs, destinations, ports, VPN or
private-link requirements, WAF rules, TLS policy, DR coordinates, expiry, and named
network owner.

### 10. Generic edge and ingestion topology

The proposed per-Bank topology contains:

| Component | Function | Authority boundary |
| --- | --- | --- |
| Edge observer | Health, routing, and non-financial telemetry | Shadow/read-only; no payment authority |
| Read-only Bank MCP/API adapter | Scoped account, statement, and status visibility | Bank/BIC-scoped reads only |
| mTLS gateway | Authenticated inbound and outbound transport | Transport does not imply financial acceptance |
| SFTP adapter | Atomic file delivery and inbound ACK watcher | Upload receipt is transport evidence only |
| ACK and statement ingestor | Raw evidence preservation, validation, parsing, and deduplication | Cannot manufacture Bank acknowledgement |
| Reconciliation service | Instruction-to-ACK-to-statement lineage | Exact decimal comparison; no silent correction |
| Card adapter | Issuer/processor integration where certified | No issuance before Bank and scheme approval |
| Audit and incident plane | Correlation, immutable evidence, alerts, and escalation | Observability only |

No external credential-ingestion URL is certified by this proposal. The Bank must
nominate its secure exchange channel. KCPL returns CSRs, public certificates, public
keys, endpoints, and IP coordinates only through that mutually authenticated process.

### 11. Credential and certificate requirements

| Domain | Bank-provided information |
| --- | --- |
| OAuth | Client ID, client secret, token URL, API URL, scopes, audience, grant type, lifetime |
| API gateway | API key or channel/application ID if applicable |
| mTLS | Certificate profile, CSR route, signed client certificate, CA chain, SAN/EKU, revocation |
| SFTP | Host, port, username, auth method, SSH SHA-256 host-key fingerprint |
| PGP | Bank public encryption key/fingerprint and registration of KCPL signing key |
| Callback signatures | Public key/certificate, key ID, algorithm, replay window, rotation |
| Files | Directories, naming, encoding, schema, checksum, sequence, ACK and rejection formats |
| Operations | Credential owner, expiry notice, emergency revocation, support case reference |

Passwords, client secrets, API keys, bearer tokens, private keys, PFX files, token seeds,
and PGP private keys must never appear in this pack, email, chat, or ordinary file shares.
They must be delivered through the approved secure channel and resolved at runtime from
Key Vault through Workload Identity.

### 12. ACK, NACK, and statement contract

| Evidence | Minimum interpretation |
| --- | --- |
| HTTP 2xx | HTTP transport receipt only |
| SFTP presence or ACK file | File transport receipt under the agreed contract |
| pain.002 / pacs.002 | Status represented by the Bank or scheme code |
| camt.054 / MT910 | Individual debit or credit advice |
| camt.052 | Intraday account report |
| camt.053 / MT940 | Account statement and resulting balances |

Every Bank-originated ACK or statement must identify the masked account, legal owner,
amount, currency, debit/credit sign, booking and value date/time, time zone, immutable
Bank reference, statement-entry ID, UETR/end-to-end ID where applicable, status, reason,
holds, restrictions, charges, reversals, sequence, and integrity evidence.

> HTTP success, file delivery, UETR, KoreNet receipt, or local ledger row is not proof of
> funds held, cleared funds, unrestricted availability, beneficiary credit, or settlement.

### 13. Statement activation condition

The Bank is required to issue authenticated MT940 or camt.053 evidence for all in-scope
funds it holds. camt.052 and camt.054 supplement intraday and transaction-level evidence.

No affected benefit activates until required statements are authenticated and reconciled,
including:

- Bank and Kore allocation release or recognition.
- Operational payments and fees.
- Card issue, load, settlement, or reserve use.
- Bank drawdowns.
- Treasury placements.
- Common-account vault subledger reporting.

### 14. Security and data controls

- TLS 1.2 minimum where required; TLS 1.3 preferred; mTLS where mandated.
- Exact OAuth audience and least-privilege scopes.
- Pinned SSH host key and Bank-registered public-key authentication.
- PGP signing/encryption in the Bank-approved order.
- Correlation and idempotency keys with bounded retries and jitter.
- Immutable raw-message preservation before parsing.
- Exact decimal arithmetic without rounding or silent correction.
- Maker-checker approval for material mappings, adjustments, and releases.
- PAN tokenization, masking, PCI responsibility matrix, and no clear PAN in logs.
- Data minimisation, retention, privacy, sanctions, AML/KYC, and audit controls.

---

## Part III — Operating Model and Delivery Plan

### 15. Phased implementation

| Phase | Deliverables | Exit evidence |
| --- | --- | --- |
| 1. Business and legal | KYC, product fit, term sheet, account/custody/data agreements | Named owners and signed evaluation mandate |
| 2. Technical design | IPs, endpoints, schemas, certificates, credential plan, DR | Approved solution and security design |
| 3. UAT | Non-value API/file tests, negative tests, ACKs, statements, reconciliation | Bank-issued UAT certification |
| 4. Production preparation | Dedicated edge, production credentials, immutable images, monitoring | Bank and KCPL production approvals |
| 5. Controlled activation | Statements first, limited pilot, daily reconciliation | Reconciled Bank evidence and accepted pilot |
| 6. Scale | Volume, currencies, cards, optional subledger and drawdown | Separate approvals for each added capability |

### 16. UAT acceptance suite

1. Correct mTLS/SSH trust connects; wrong certificate or host key fails.
2. Missing, invalid, expired, or over-scoped credentials fail closed.
3. Plaintext fails where PGP is required.
4. Partial upload is never presented as completed delivery.
5. Duplicate submission does not overwrite or execute twice.
6. Timeout after dispatch remains UNKNOWN; no automatic resend occurs.
7. ACK, NACK, rejection, return, reversal, and correction correlate exactly.
8. MT940/camt sequence continuity, restart, backfill, and balance reconciliation pass.
9. Service Bus or callback outage preserves evidence and drains safely after recovery.
10. Maker-checker, access revocation, audit, incident, and DR tests pass.

### 17. Daily operating handbook

At opening of business:

- Verify prior statement sequence and closing-to-opening continuity.
- Check API, OAuth, SFTP, callback, statement, and reconciliation freshness.
- Review certificate, key, token, and entitlement expiry.
- Classify UNKNOWN, duplicate, rejected, returned, reversed, and corrected items.
- Confirm operational, allocation, reserve, subledger, and drawdown balances separately.

For an uncertain outcome:

1. Preserve request, file, hash, idempotency key, and timestamps.
2. Mark UNKNOWN rather than failed or successful.
3. Do not resend automatically.
4. Query the Bank endpoint or inbound ACK directory.
5. Correlate Bank reference, UETR, end-to-end ID, file ID, and hash.
6. Reconcile against MT940/camt evidence and escalate unresolved cases.

For credential compromise:

1. Suspend the affected identity or channel.
2. Notify named Bank and KCPL security owners.
3. Revoke at the authoritative issuer.
4. Rotate through the approved controlled process.
5. Prove old credentials fail and new credentials pass.
6. Reconcile the suspected exposure period.

### 18. Runbook governance

The solution uses controlled runbooks for infrastructure, identity, mTLS, statement,
reconciliation, card, and vault changes. Runbook presence does not authorize execution.

Any live state change requires the registered executor, exact human confirmation phrase,
passing PNR preflight, clear kill switch, signed approval envelope, immutable audit, and
rollback evidence. Financial instructions additionally require the Bank mandate and
authenticated human maker-checker controls.

---

## Part IV — Sample Document Suite

### Sample A — Prospective Bank Response Form

| Response item | Bank response |
| --- | --- |
| Bank legal name, registration, regulator, and branch | |
| Relationship executive | |
| Technical onboarding owner | |
| Security and PKI owner | |
| Operations and incident owner | |
| Product/account fit | |
| Prefunding model review disposition | Proceed / Amend / Decline |
| Card issuer/BIN sponsor capability | |
| Common-account subledger review disposition | Proceed / Amend / Decline |
| Secure exchange channel | |
| UAT approver | |
| Production approver | |

### Sample B — Network and Allowlisting Schedule

| Field | UAT | Production |
| --- | --- | --- |
| Bank source CIDRs | | |
| Approved KoreNet source IPv4 | | |
| Allowlist ticket/reference | | |
| API/OAuth FQDN and port | | |
| SFTP FQDN and port | | |
| Callback FQDN and path | | |
| VPN/private link | | |
| mTLS client CA/fingerprint | | |
| TLS server CA/fingerprint | | |
| SSH host-key fingerprint | | |
| PGP public-key fingerprint | | |
| DR endpoint | | |
| Expiry/review date | | |

### Sample C — Credential Handoff Register

No secret value is entered in this register.

| Credential object | Environment | Issuer | Secure-channel reference | Key Vault reference | Expiry | Status |
| --- | --- | --- | --- | --- | --- | --- |
| OAuth client ID | UAT | Bank | | | | |
| OAuth client secret | UAT | Bank | | | | |
| mTLS client certificate | UAT | Bank/approved CA | | | | |
| API/channel ID | UAT | Bank | | | | |
| SSH service identity | UAT | Bank | | | | |
| PGP Bank public key | UAT | Bank | | | | |
| Callback verification key | UAT | Bank | | | | |
| Production credential set | Production | Bank | | | | Pending separate issue |

### Sample D — ACK and Statement Certification

| Test | Bank evidence/reference | Result |
| --- | --- | --- |
| HTTP transport receipt correctly distinguished | | |
| SFTP delivery and ACK correlation | | |
| pain.002/pacs.002 status mapping | | |
| camt.054/MT910 advice mapping | | |
| camt.052 intraday sequence | | |
| camt.053/MT940 opening/closing continuity | | |
| Duplicate and replay handling | | |
| Reversal, return, charge, and correction | | |
| Timeout-after-dispatch/no-resend | | |
| Exact account-to-subledger reconciliation | | |

**Bank UAT approver:** ____________________  
**Title:** ____________________  
**Signature/date:** ____________________

### Sample E — Common-Account Vault Subledger Permission

**Bank:** [Bank legal name]  
**KCPL entity:** [Correct contracting entity]  
**Common account:** [Bank-issued masked identifier]  
**Vault ID:** [KoreNet/KCPL vault identifier]

Subject to definitive account, custody, data, and operating agreements, the Bank permits
the identified vault to be represented as a segregated memorandum subledger beneath the
identified common account solely for attribution, reconciliation, reporting, custody
administration, and audit.

The parties agree that:

- The Bank core ledger and Bank-issued records remain the authoritative system of record.
- The subledger cannot create or alter a deposit, balance, availability, or proof of funds.
- The subledger is not a separate account unless the Bank expressly confirms otherwise.
- Legal and beneficial ownership, KCPL capacity, custody, restrictions, and risk bearer
  must be recorded for every attributed amount.
- Administrative segregation is not represented as legal segregation without counsel approval.
- No amount is double counted across account, vault, treasury, custody, collateral, or settlement.
- No payment, debit, beneficiary, settlement, or standing-instruction authority is granted.
- MT940 or camt.053 is the end-of-day reconciliation source; camt.052 and camt.054 supplement it.
- Unmatched, duplicated, reversed, stale, or disputed items remain quarantined.
- Maker-checker applies to mappings, adjustments, reporting classifications, and releases.
- Set-off, lien, insolvency, depositor protection, custody, and termination are governed
  only by expressly executed schedules and applicable law.
- Suspension or termination does not itself move funds or determine ownership.

#### Sample E1 — Subledger Information Schedule

| Required information | Agreed value/reference |
| --- | --- |
| Common account legal holder | |
| Masked account/IBAN and currency | |
| Vault ID, purpose, and currencies | |
| Legal and beneficial owners | |
| KCPL legal capacity | |
| Custody provider and risk bearer | |
| Set-off/lien position | |
| Insolvency/depositor-protection analysis | |
| Statement format and delivery schedule | |
| Reconciliation and exception SLA | |
| Retention and audit period | |
| Suspension and termination notice | |
| Governing law and forum | |

#### Sample E2 — Permission Signatures

| Party | Authorized signatory | Title/authority | Signature | Date |
| --- | --- | --- | --- | --- |
| Bank | | | | |
| KCPL | | | | |
| Bank counsel/compliance, if required | | | | |
| KCPL external counsel, if required | | | | |

This sample permission is advisory and carries no execution authority until finalized,
approved, and executed by all required authorized humans.

### Sample F — Production Activation Checklist

| Gate | Evidence | Status |
| --- | --- | --- |
| Definitive commercial and account agreements | Executed documents | Pending |
| Legal, tax, accounting, and regulatory review | Written approvals | Pending |
| Account opening and mandates | Bank system-of-record confirmation | Pending |
| Secure exchange | Named authenticated channel | Pending |
| IP allowlisting | Bank-issued UAT/production references | Pending |
| Credentials and certificates | Secure issuance and installation evidence | Pending |
| ACK/statement certification | Signed Sample D | Pending |
| Initial funding evidence | MT940/camt.053 showing agreed waterfall | Pending |
| Exact reconciliation | No unresolved difference | Pending |
| Card certification | Issuer, scheme, processor, HSM, PCI, 3DS | Pending if applicable |
| Subledger permission | Executed Sample E and schedules | Pending if applicable |
| Production approval | Named Bank and KCPL human approvers | Pending |

No benefit or production capability is activated while an applicable gate is incomplete.

### Sample G — Proposal Acceptance and Next Step

The undersigned acknowledge receipt for evaluation only and select:

- [ ] Proceed to introductory business and legal review.
- [ ] Proceed to technical discovery and UAT design.
- [ ] Request amendments described below.
- [ ] Decline at this time.

**Bank comments:**  
____________________________________________________________________________  
____________________________________________________________________________

| Party | Name | Title | Signature | Date |
| --- | --- | --- | --- | --- |
| Prospective Bank | | | | |
| KCPL | | | | |

---

## Part V — Evidence, Assumptions, and Reservations

### 19. Evidence basis

The technical framework consolidates current KoreNet repository onboarding contracts and
read-only Azure/Kubernetes/DNS observations captured on 26 August 2026. Platform
identifiers and IPs must be revalidated immediately before exchange with a Bank.

### 20. Material unknowns

- Prospective Bank legal entity, products, accounts, credentials, endpoints, and approvals.
- Final dedicated production egress and ingress coordinates.
- Bank-approved commercial, accounting, prudential, tax, set-off, and insolvency treatment.
- Card scheme, issuer processor, BIN/IIN, HSM, PCI, 3DS, and chargeback certification.
- Common-account designation and legal effect of any subledger.

### 21. Legal and authority reservation

This proposal and its sample documents are not qualified legal, tax, accounting, banking,
or regulatory advice. The common-account sample reflects an advisory legal-control review
but requires Bank counsel and KCPL external counsel for the applicable jurisdictions.

Receipt, signature, or technical testing does not authorize an account, credential, card
programme, allocation, drawdown, subledger, payment, settlement, vault funding, or other
movement of value. Binding rights arise only from definitive agreements executed by
authorized humans and supported by Bank-issued system-of-record evidence.