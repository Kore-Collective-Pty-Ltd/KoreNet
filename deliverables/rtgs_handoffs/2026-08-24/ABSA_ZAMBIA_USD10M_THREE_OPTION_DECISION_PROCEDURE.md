# ABSA Zambia USD 10 Million - Three-Option Decision and Operating Procedure

**Document reference:** `KRN-ABSA-ZM-USD10M-OPTIONS-20260824-001`  
**Version:** 1.0  
**Date:** 2026-08-24  
**Classification:** Confidential - transaction planning  
**Status:** DECISION PROCEDURE - NOT A PAYMENT INSTRUCTION OR PROOF OF PAYMENT

## 1. Purpose

This document defines three mutually exclusive routes for a proposed payment of USD 10,000,000.00 from Kore Collective (Pty) Ltd, originated by the KoreNet platform, to Teodoro Limited at ABSA Bank Zambia PLC.

The purpose is to let Kore Collective and ABSA Zambia select one route, complete every prerequisite, lock the route, and execute without ambiguity. This document does not itself authorize, transmit, settle, or credit a payment.

## 2. Evidence Basis and Limitations

### Verified or supplied transaction facts

| Field | Fixed value | Evidence classification |
|---|---|---|
| Ordering customer | Kore Collective (Pty) Ltd | Repository and supplied quotation |
| Originating platform | KoreNet | Operator instruction |
| Beneficiary | Teodoro Limited | Supplied quotation and bank-details image |
| Beneficiary bank | ABSA Bank Zambia PLC | Supplied records |
| BIC | `BARCZMLX` | Supplied records and BIC directory |
| Account | `2028934`; quotation also prints `017-2028934` | CONFLICT - ABSA must confirm canonical format |
| Currency | USD | Operator states account supports USD or EUR only |
| Gross amount | USD 10,000,000.00 | Operator instruction and quotation total |
| Purpose | Copper concentrate purchase | Quotation QUT `029-06/8`, dated 2026-08-06 |
| Charges | BEN requested | Operator instruction; ABSA acceptance pending |
| RTGS USD capability | ABSA banker states receiving RTGS supports USD | OPERATOR-REPORTED; written bank confirmation required |
| ABSA sponsorship | ABSA Zambia will sponsor the route | OPERATOR-REPORTED; authenticated bank confirmation required |

### Data-quality issue that must not be silently corrected

The quotation states 4,500 tons at USD 2,222.22 per ton and a total of USD 10,000,000.00. Exact decimal multiplication gives USD 9,999,990.00, a USD 10.00 difference. Before execution, Teodoro Limited or ABSA must provide either a corrected quotation or signed commercial acceptance that expressly confirms USD 10,000,000.00 as the payable amount.

### Current platform limitation

KoreNet has an implemented ISO 20022 `pacs.008`/`pacs.002` private-RTGS contract, but bilateral production peering is not evidenced as complete. A bank-provided endpoint, participant/client ID, authenticated transport, certificate/allowlist coordinates, message profile, funded settlement mechanism, and test ACK remain required.

## 3. Immutable Transaction Envelope

Before selecting any route, create one transaction envelope containing all fields below. After route lock, these fields cannot be edited in place.

| Field | Required locked value |
|---|---|
| Transaction reference | Bank and KoreNet agreed unique reference |
| UETR | Bank-agreed UETR format and value |
| Route option | Exactly `OPTION-1-RTGS`, `OPTION-2-MX`, or `OPTION-3-ABSA-VAULT` |
| Amount/currency | USD 10,000,000.00 |
| Ordering customer | Kore Collective (Pty) Ltd |
| Originating platform | KoreNet |
| Beneficiary | Teodoro Limited |
| Beneficiary account | Canonical value confirmed by ABSA |
| Beneficiary BIC | `BARCZMLX` |
| Purpose/reference | Copper concentrate purchase; corrected quotation/acceptance reference |
| Charges | BEN only after ABSA confirms it; otherwise return for new approval |
| Value date | Explicit date and time zone |
| Bank sponsor | ABSA Bank Zambia PLC |
| Approvals | Kore Collective maker and checker; ABSA authorized acceptance |
| Evidence hashes | Commercial documents, final instruction, and route-lock certificate |

### No-change rule

1. Selection is effective only when Kore Collective and ABSA sign the Route Selection Certificate in section 9.
2. After selection, never switch route, currency, amount, beneficiary, account, charge option, value date, or UETR inside the same transaction.
3. If any locked field must change, mark the original transaction `CANCELLED_BEFORE_SUBMISSION` or obtain the bank's formal cancellation status if already submitted.
4. Create a new transaction reference, new UETR, new hashes, new approvals, and a new Route Selection Certificate.
5. Never reuse an ACK, POP, statement entry, message ID, or rail reference from the cancelled transaction.

## 4. Shared Preconditions for All Options

| Requirement | Who supplies it | Why it is required | Blocking evidence |
|---|---|---|---|
| Canonical beneficiary account format | ABSA Zambia | Resolves `2028934` versus `017-2028934` | Bank-authenticated account confirmation |
| USD account capability | ABSA Zambia | Confirms the account may receive and retain USD | Written currency confirmation |
| USD 10 million amount acceptance | Teodoro and ABSA Zambia | Resolves the quotation arithmetic conflict and bank limit | Corrected quotation or signed acceptance; bank limit confirmation |
| Beneficiary KYC and account-name match | ABSA Zambia | Prevents routing to an unverified account | Bank validation status |
| Ordering-customer authority | Kore Collective | Establishes maker/checker authority | Mandate and two authorized approvals |
| Source of funds and purpose evidence | Kore Collective/customer | Required for transaction-specific AML and exchange-control review | Approved source-of-funds pack and commercial documents |
| AML, sanctions, PEP and regulatory clearance | ABSA Zambia and relevant reviewers | High-value cross-border payment control | Dated clearance/reference; no unresolved hit |
| Fees and BEN treatment | ABSA Zambia | Determines net beneficiary credit | Written fee treatment and net-credit method |
| Value date and cut-off | ABSA Zambia | Determines execution window | Bank-confirmed value date, time zone and cut-off |
| Reconciliation contract | ABSA Zambia | Enables objective finality evidence | `pacs.002`, `camt.054`, `camt.053` or MT940 specification |

No route may proceed while any shared precondition remains unresolved.

## 5. Option 1 - Bank-Sponsored USD RTGS

### Route definition

`KoreNet originator -> ABSA Zambia sponsored RTGS intake -> bank-confirmed USD-capable RTGS system -> Teodoro Limited USD account`

Do not assume the scheme is SADC-RTGS. ABSA must name the exact RTGS scheme and confirm in writing that the selected scheme, ABSA participant profile, and beneficiary account can receive USD 10,000,000.00. If ABSA names SADC-RTGS, the bank must explicitly confirm the USD settlement profile because KoreNet's current generic SADC configuration lists regional local currencies, not USD.

### Information required from ABSA Zambia

1. Legal statement that ABSA Zambia sponsors KoreNet's instruction into the named RTGS scheme.
2. Exact RTGS scheme name, operator, ABSA participant code, environment, and USD capability.
3. Maximum single-payment and daily limits and confirmation that USD 10 million is admitted.
4. Funding/debit model: the bank-issued settlement account, prefunding process, nostro arrangement, or other lawful mechanism that makes funds available for RTGS settlement.
5. Production submission channel: HTTPS API, SWIFT service, managed file transfer, bank portal, or another bank-approved channel.
6. For API: production URL, mTLS profile, client/participant ID, OAuth/API authentication, source-IP allowlist, certificate chains, headers, idempotency key and timeout rules.
7. For file/SWIFT: service name, destination, file/message profile, signing/encryption, acknowledgements, sequence and duplicate rules.
8. Accepted instruction schema and version, including whether ABSA requires `pacs.008`, a local RTGS message, or both.
9. `pacs.002` or equivalent ACK/NACK profile, status meanings, callback channel and retry rules.
10. UETR, message ID, end-to-end ID and remittance-reference rules.
11. Value date, operating window, cut-off, holidays and maintenance windows.
12. Charges, BEN treatment, net-credit reporting and return/reversal treatment.
13. Test cases, certification acceptance and production activation confirmation.

### Step-by-step procedure

1. **Receive authenticated sponsorship pack.** ABSA sends the information above through an authenticated institutional channel. Reason: a phone call or ordinary email identifies intent but does not establish technical authority.
2. **Validate identities and transport.** KoreNet verifies ABSA hostname, certificates, source IPs, participant code and callback signature. ABSA verifies KoreNet identity, source IP and client certificate. Reason: prevents submission to or acceptance from an impersonated endpoint.
3. **Confirm funded USD settlement mechanism.** ABSA identifies the exact USD position/account that will be debited and confirms sufficient cleared funds or the prefunding requirement. Reason: an RTGS message without funded settlement capacity cannot settle.
4. **Complete compliance gate.** ABSA and Kore Collective clear the shared preconditions and record immutable approval references. Reason: route readiness does not replace AML, sanctions, mandate or commercial-purpose controls.
5. **Complete non-value certification.** Exchange a zero-value or bank-prescribed test message; verify transport ACK, business ACK, duplicate rejection and status callback. Reason: proves bilateral peering without moving the USD 10 million.
6. **Lock Option 1.** Sign the Route Selection Certificate, assign the final transaction reference/UETR, and hash the final inputs. Reason: prevents route or field drift after approval.
7. **Build the final instruction.** KoreNet creates the bank-prescribed RTGS payload with exact amount, currency, parties, account, purpose, charges, value date and identifiers. Reason: the bank must receive one canonical instruction.
8. **Run maker-checker approval.** Two authorized Kore Collective humans approve the exact payload hash. ABSA applies its own acceptance controls. Reason: separates creation from release.
9. **Submit once.** KoreNet submits through the authenticated production channel using the locked idempotency key. Reason: prevents duplicate USD 10 million instructions.
10. **Record transport receipt.** Preserve HTTP/file/SWIFT receipt and timestamp. Do not call this settlement. Reason: delivery only proves transport.
11. **Record business/rail ACK.** ABSA returns the actual bank reference, rail reference, UETR and precise status such as received, accepted or rejected. Reason: proves bank processing state.
12. **Handle ambiguity safely.** On timeout or unknown state, query status using the same identifiers; do not resend automatically. Reason: avoids duplicate settlement.
13. **Obtain settlement evidence.** ABSA returns bank/rail evidence explicitly meaning settled/final under the named RTGS rules. Reason: acceptance is not finality.
14. **Obtain beneficiary-credit evidence.** ABSA confirms gross amount, charges, net credit, account, value date and timestamp. Reason: settlement and customer credit can be separate states.
15. **Reconcile.** Match `pacs.002` status and `camt.054` credit advice, then `camt.053` or MT940 statement entry. Reason: independently verifies identifiers, amount and final account posting.
16. **Close transaction.** Mark complete only when the locked identifiers match settlement and statement evidence. Store all hashes and evidence. Reason: creates an auditable final record.

### Option 1 stop conditions

- ABSA does not name the actual USD-capable RTGS scheme.
- Sponsorship, participant code, endpoint or funded settlement mechanism is absent.
- USD 10 million exceeds the bank-confirmed limit.
- Beneficiary/account, amount, quotation, compliance or approval conflict remains.
- Test handshake, message validation or ACK correlation fails.
- Outcome is ambiguous and status cannot be independently retrieved.

## 6. Option 2 - ISO 20022 MX Delivery to ABSA Zambia

### Route definition

`KoreNet -> bank-approved MX channel -> ABSA Zambia -> ABSA-selected settlement rail -> Teodoro Limited USD account`

MX is the message standard, not the settlement asset or rail. A `pacs.008` can carry the payment instruction, but ABSA must state how an accepted MX message becomes funded settlement. Option 2 is valid only if ABSA provides an MX intake that includes or is bound to payment execution.

### Information required from ABSA Zambia

1. MX service/channel: SWIFTNet InterAct, FileAct, API, managed file transfer, or another authenticated channel.
2. ABSA destination identifier, service name, request type, routing and environment.
3. Business Application Header version and required sender/receiver identifiers.
4. Accepted `pacs.008` version and ABSA usage guidelines, mandatory/forbidden fields and validation schema.
5. Debtor agent, creditor agent, intermediary/correspondent and settlement-method requirements.
6. Funding account or settlement position that ABSA will debit when accepting the MX instruction.
7. Digital-signature, mTLS, PKI, encryption, source-IP and non-repudiation requirements.
8. Message ID, UETR, end-to-end ID and idempotency/duplicate rules.
9. `pacs.002` status profile and exact meaning of `ACTC`, `ACCP`, `ACSP`, `ACSC`, rejection and pending codes where used.
10. Return, investigation, cancellation and reversal messages, including `pacs.004`, `camt.056` or bank alternatives.
11. Charges, BEN handling, value date, limits and settlement cut-offs.
12. Statement and advice delivery: `camt.052`, `camt.053`, `camt.054`, MT940/MT942/MT910 where supported.
13. Certification tests and written production activation.

### Step-by-step procedure

1. **Receive ABSA MX implementation pack.** Reason: KoreNet must implement ABSA's exact profile, not generic ISO 20022.
2. **Confirm settlement binding.** ABSA documents which account/position is debited and which settlement rail executes an accepted MX message. Reason: MX generation alone does not move funds.
3. **Establish authenticated transport.** Exchange certificates, identifiers, allowlists and signatures; complete connectivity tests. Reason: protects message integrity and sender identity.
4. **Map the immutable transaction.** Map every fixed envelope field into the Business Application Header and `pacs.008`; resolve the beneficiary account conflict. Reason: prevents semantic drift between document and message.
5. **Validate XML and business rules.** Validate schema, ABSA usage rules, currency, amount, agents, purpose, charges and identifiers. Reason: schema-valid XML can still be bank-invalid.
6. **Complete compliance and funding gates.** Reason: a valid message is not authority or liquidity.
7. **Complete non-value/UAT certification.** Verify accepted, rejected, duplicate, timeout, return and statement cases. Reason: proves end-to-end behavior.
8. **Lock Option 2.** Sign the Route Selection Certificate and hash the final BAH plus `pacs.008`. Reason: makes the approved message immutable.
9. **Apply maker-checker approval.** Approvers sign the exact message hash. Reason: prevents post-approval edits.
10. **Deliver once.** Send over ABSA's production MX channel using the locked identifiers. Reason: avoids duplicates.
11. **Preserve transport evidence.** Record network/file receipt separately from business status. Reason: transport acceptance is not payment acceptance.
12. **Process `pacs.002`.** Match original message ID, UETR, amount and status; reject mismatched or unsigned responses. Reason: correlates bank processing to the exact instruction.
13. **Do not infer finality.** Treat only the ABSA-defined final status plus settlement evidence as final. Reason: status codes are bank/profile dependent.
14. **Obtain credit advice and statement.** Reconcile `camt.054`, then `camt.053` or MT940. Reason: proves customer-account posting.
15. **Close or investigate.** Close only on complete identifier parity; otherwise open an investigation without resubmission. Reason: avoids duplicate payment under uncertainty.

### Option 2 stop conditions

- ABSA provides no production MX intake or no settlement binding.
- KoreNet can generate XML but cannot authenticate or submit it.
- ABSA's profile, BAH, identifiers, status semantics or duplicate rules are unknown.
- Funding, compliance, approval or beneficiary validation is incomplete.
- `pacs.002` or statement evidence does not correlate to the locked message.

## 7. Option 3 - ABSA Zambia Bank-Issued USD/EUR Vault or Settlement Account

### Route definition

`Kore Collective/KoreNet -> funded bank-issued custody or settlement account at ABSA Zambia -> authenticated ABSA internal transfer -> Teodoro Limited USD account`

For this option, “vault” means a real ABSA-issued, legally documented custody, settlement, escrow, nostro-like, or segregated bank account. A KoreNet ledger vault, generated certificate, database record or dashboard balance is not bank money and cannot substitute for ABSA's account record.

This option does not eliminate the first funding movement. The ABSA vault/account must be funded through a separate bank-accepted route before an internal transfer can occur.

### Information required from ABSA Zambia

1. Available legal product: custody, settlement, escrow, segregated client-money, corporate treasury or another bank-defined account.
2. Account title, legal owner, beneficial owner, custodian, currency, account number/identifier, BIC/branch and regulatory treatment.
3. Confirmation that the account supports USD or EUR and may hold at least USD 10 million.
4. Account-opening agreement, KYC/UBO requirements, mandate, signatories and maker-checker model.
5. Deposit/funding instructions and accepted inbound rails, correspondents and references.
6. Source-of-funds requirements and conditions for cleared/available balance.
7. API, portal, host-to-host or managed-file channel for balance, statements and internal transfers.
8. Internal book-transfer instruction format, limits, cut-offs, fees and finality semantics.
9. Whether transfer to Teodoro account `2028934` is treated as an internal USD book transfer or requires another rail.
10. Balance and transaction reporting using `camt.052`, `camt.053`, `camt.054`, MT940 or bank-native statements.
11. Reconciliation identifiers linking funding receipt, vault balance, internal transfer and beneficiary credit.
12. Return, freeze, lien, insolvency, safeguarding, closure and dispute terms.
13. Production onboarding/certification and responsible bank operations contacts.

### Information required from Kore Collective/customer

1. Corporate registration, address, tax information, directors, UBOs and authorized signatories.
2. Board resolution or mandate approving the ABSA Zambia account and its purpose.
3. Source-of-funds/source-of-wealth evidence appropriate to the USD 10 million amount.
4. Corrected quotation or signed USD 10 million commercial acceptance, contract and trade evidence.
5. Expected transaction profile, counterparties, currencies, volumes and frequency.
6. Beneficiary acceptance, account confirmation and remittance details.
7. Any exchange-control, tax, import/export or regulatory documents requested by ABSA.

### Step-by-step procedure

1. **Select the bank product.** ABSA identifies the legally available vault/account type. Reason: KoreNet must not invent a banking product or its legal effect.
2. **Complete account opening and due diligence.** Submit bank-required corporate, UBO, mandate, purpose and compliance evidence. Reason: establishes lawful ownership and operating authority.
3. **Receive bank-issued coordinates.** ABSA issues the account title, number, currency, funding instructions and official confirmation through an authenticated channel. Reason: only ABSA can create the bank account.
4. **Establish digital access.** Configure named human users and, if available, a dedicated KoreNet service identity with least privilege, mTLS/OAuth, limits and maker-checker. Reason: separates viewing, instruction creation and approval.
5. **Certify read-only functions.** Verify account identity, balance, statement and transaction retrieval without moving funds. Reason: proves KoreNet sees the actual bank account.
6. **Certify non-value instruction flow.** Test validation, rejection, duplicate handling, callbacks and reconciliation with bank-approved test data. Reason: proves controls before funding.
7. **Lock the funding plan.** Identify the external source account/rail, amount, currency, fees, value date and funding reference as a separate transaction. Reason: the vault cannot fund itself.
8. **Fund the ABSA account.** Execute the separate funding transaction through its authorized bank route. Preserve authentic POP/rail evidence. Reason: establishes real bank liquidity.
9. **Reconcile cleared funds.** ABSA statement/advice must show USD 10 million or the agreed available amount in the vault/account. Do not rely on a KoreNet ledger mirror. Reason: only cleared bank balance is spendable.
10. **Lock Option 3 beneficiary transfer.** Create a new immutable internal-transfer envelope referencing the cleared funding entry and Teodoro account. Reason: separates funding from beneficiary payment.
11. **Run maker-checker approval.** Kore Collective and ABSA apply the agreed mandate and limits. Reason: controls release from custody.
12. **Submit the internal transfer once.** Use ABSA's authenticated channel and idempotency reference. Reason: prevents duplication.
13. **Receive bank ACK.** Record ABSA transfer reference, status, charges and timestamp. Reason: establishes processing state.
14. **Confirm beneficiary credit.** ABSA confirms Teodoro's USD account credit and net amount. Reason: internal acceptance is not necessarily account credit.
15. **Reconcile both legs.** Match funding statement, vault debit, beneficiary credit advice and end-of-day statement. Reason: proves conservation of value across both transactions.
16. **Retain or close the vault/account.** Follow the signed account agreement; never delete a KoreNet record as a substitute for bank closure. Reason: preserves legal and audit continuity.

### Option 3 stop conditions

- ABSA does not issue a real bank account/product or official coordinates.
- The product cannot hold USD/EUR or the required amount.
- Funding source and route are not independently available.
- KoreNet only has an internal ledger vault without matching ABSA statements.
- Internal transfer authority, limits, API/channel or statement contract is incomplete.
- Cleared bank balance is less than the approved transfer plus charges.

## 8. Decision Matrix

| Criterion | Option 1: USD RTGS | Option 2: MX delivery | Option 3: ABSA vault/account |
|---|---|---|---|
| What it is | Direct bank-sponsored RTGS settlement | ISO 20022 instruction delivery bound to ABSA settlement | Prefunded ABSA custody/settlement account plus internal transfer |
| Critical bank proof | Named USD RTGS scheme and sponsorship | Production MX intake and settlement binding | Bank-issued account/product and cleared balance |
| Can preserve USD? | Yes, only with ABSA written confirmation | Yes, if ABSA MX/settlement profile accepts USD | Yes, if account is USD-denominated |
| Requires initial external funding? | Requires funded RTGS settlement position | Requires funded MX settlement position | Yes, explicit separate funding transaction |
| Main advantage | Single payment path after peering | Structured ISO 20022 processing and status | Repeatable local liquidity once prefunded |
| Main risk | Assuming an RTGS scheme/currency without bank proof | Mistaking message generation for settlement | Mistaking a KoreNet ledger vault for bank funds |
| Final evidence | Rail finality plus ABSA credit and statement | Final bank status plus credit advice and statement | Funding statement plus internal debit/credit statements |

No cost or completion-time comparison can be determined until ABSA provides its fees, limits, cut-offs and onboarding requirements.

## 9. Route Selection Certificate

Complete exactly one selection. Cross out the other two. Blank or multiple selections are invalid.

| Selection field | Required entry |
|---|---|
| Selected option | OPTION-1-RTGS / OPTION-2-MX / OPTION-3-ABSA-VAULT |
| ABSA product/rail/service name | |
| ABSA sponsorship/participant reference | |
| Environment | PRODUCTION |
| Amount/currency | USD 10,000,000.00 |
| Beneficiary/account | Teodoro Limited / bank-confirmed canonical account |
| Charges | BEN if accepted by ABSA; otherwise new approval required |
| Value date/time zone | |
| Transaction reference | |
| UETR | |
| Final instruction hash | |
| Commercial evidence hash | |
| ABSA implementation/profile reference | |
| Kore Collective maker | Name, signature, date/time |
| Kore Collective checker | Name, signature, date/time |
| ABSA authorized officer | Name, role, signature/authentication, date/time |

By signing, the parties confirm that the selected option and all immutable-envelope fields are locked. Any later change requires cancellation and a new transaction reference, UETR, evidence set and approval ceremony.

## 10. Mandatory Status and Evidence Vocabulary

| Status | Meaning | Does it prove settlement? |
|---|---|---|
| `DOCUMENT_RECEIVED` | Bank received documents | No |
| `ROUTE_SPONSORSHIP_CONFIRMED` | Bank confirmed sponsorship and technical route | No |
| `TRANSPORT_ACCEPTED` | API/SWIFT/file channel accepted delivery | No |
| `INSTRUCTION_VALIDATED` | Bank validated instruction | No |
| `INSTRUCTION_ACCEPTED` | Bank accepted payment for processing | No |
| `RAIL_SUBMITTED` | Bank submitted to named settlement rail | No |
| `RAIL_SETTLED` | Named rail/bank evidence confirms final settlement | Yes, for interbank leg only |
| `BENEFICIARY_CREDITED` | ABSA account record confirms credit | Yes, for beneficiary posting |
| `RECONCILED` | Status, advice and statement independently match | Final KoreNet close state |
| `REJECTED` | Instruction not accepted/executed | No |
| `UNKNOWN` | Outcome cannot be determined | No; do not resend automatically |

## 11. Source Register

1. Supplied quotation: `C:/Users/BryanMaiden/OneDrive - Kore Collective Pty Ltd/Documents/Quotation Kore.pdf`; SHA-256 `30f150c935483c9f41401b24ecdf84691285e831c596a17c4b0abf2d14697611`.
2. Supplied bank-details image in the transaction session: Teodoro Limited, ABSA Bank Zambia, BIC `BARCZMLX`, account `2028934`, sort code `020017`.
3. `docs/partners/private-rtgs/KORENET_PRIVATE_RTGS_INITIAL_SETUP_KYC_20260818.md` - current RTGS peering and missing operator inputs.
4. `docs/partners/sandf/KORENET_RTGS_COORDINATES_CERTIFICATE_SANDF_20260818.md` - verified KoreNet coordinate and certificate model.
5. `docs/bank-onboarding/STANDARD_BANK_OPS_REQUIREMENTS_FOR_PHEMELO_2026-08-08.md` - reusable bank API, MX, callback, statement and reconciliation requirements.
6. `Scripts/generate_absa_zambia_rtgs_handoff.py` and generated manifest - transaction handoff evidence boundaries.

## 12. Decision

No option is represented as currently executable from the available evidence. ABSA Zambia must complete the selected option's bank-owned fields and authenticate the Route Selection Certificate. Human legal, compliance, treasury and bank review is mandatory before any value-bearing submission.