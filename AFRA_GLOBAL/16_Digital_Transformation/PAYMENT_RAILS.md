# Payment Rails

| Field | Value |
|---|---|
| Title | AFRA Global - Payment Rails and Reconciliation Design |
| Document ID | AFRA-16-PAYMENT-RAILS |
| Version | 1.0.0 |
| Status | DRAFT - proposed interface; no payment instruction or rail certification |
| Prepared | 2026-09-08 |
| Purpose | Specify evidence-backed regulated rail selection, human financial handoffs and end-to-end reconciliation. |
| Scope | Interface and control design; excludes executing transactions, asserting balances or granting AI authority. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.5, 3, 4.5-4.8, 6.1, 7 and 8 |
| Accountable role | Chief Technology Officer for interface; Finance Director for financial decisions; appointments require evidence |
| Assurance | Security and Audit; counsel reviews lawful channel evidence |
| Classification | INTERNAL requirements; ASSUMPTION proposed workflow |
| Review | Before adoption; rail, counterparty, jurisdiction, account or obligation change |

## DEPENDENCIES

| Input | Required evidence | Missing/conflicting response |
|---|---|---|
| Lawful regulated channel | Applicable licence scope, provider-issued acceptance, contract and counsel assessment | Hold reliance on that channel; HTTP success is not acceptance |
| Funding and obligation | Finance-approved horizon, restrictions and source evidence; UBI yield basis | No commitment from a pledge, corpus or new contributions |
| Participant account | Lawful verification of participant control and permitted local payout arrangement | Refer for assisted review; membership is insufficient |
| Human authority | Valid delegated limits, distinct maker/approver/executor identities | Reject unauthorised or self-approved instruction |
| Rail completion evidence | Provider acknowledgements, status definitions and reconciliation records | Outcome UNKNOWN until resolved |

## REFERENCES

- [Digital strategy](DIGITAL_STRATEGY.md): architecture and human/AI separation.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): financial exception handoff.
- [Operating model](../02_Strategy/OPERATING_MODEL.md): accountable Finance and independent assurance.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): regulated rails and reconciliation.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| Financial state and reconciliation contract | Finance Director | PENDING | Reviewed accounting and obligation mapping |
| Lawful route and security | Competent counsel; Security and Audit | PENDING | Provider evidence and independent tests |
| Design adoption | Programme Owner | PENDING | Version-bound adoption |
| Individual transaction | Authenticated humans under applicable delegation | Not supplied by this document | Maker, approval and execution records |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed rail handoff, reconciliation, exception and acceptance contracts |

## CROSS REFERENCES

- [Digital identity](DIGITAL_IDENTITY.md): separate identity and account-control evidence.
- [Security standard](SECURITY_STANDARD.md): access, evidence and recovery.
- [Business continuity](../29_Operations/BUSINESS_CONTINUITY.md): outage recovery without duplicate financial action.

## APPENDICES

### A. Human Financial Workflow

PROPOSED / ASSUMPTION: preserve separate obligation, instruction, provider status and reconciliation records. The basis is Charter UBI-07 and Article 2.5; review before adoption. These are interface requirements, not executable instructions or evidence that any provider, credential, funds or rail is available.

1. Finance maker creates an obligation using current eligibility, funded horizon, currency, participant-controlled account reference and restriction evidence. For UBI, only distributable yield may fund the obligation; a sustainability failure routes to Finance under UBI-02/SUS-05.
2. A different authenticated human approver checks delegated amount/currency limits, purpose, recipient, evidence and conflicts. Approval binds an immutable payload version/hash, expiry and scope. Missing authority fails the protected decision.
3. A distinct authenticated human executor verifies the approved payload and current authority before using the authorised regulated channel. Any changed amount, currency, destination or purpose invalidates the approval and returns to review. This documentation performs none of those steps.
4. Record provider acceptance separately from execution and completion. A transport acknowledgement, local ledger entry, generated PDF or chain anchor does not prove bank settlement or beneficiary credit.
5. Reconciler compares the approved obligation, submitted instruction, provider-issued result and applicable bank/account evidence. Independent reviewer closes discrepancies; delivery cannot certify a paid benefit from its own status field.
6. Notify the participant only of the evidenced state, using a safe accessible channel. Link complaint, returned payment and correction records without hiding the original failure.

Human paths use RBAC, delegated authority and maker-checker separation, not AI/runbook/PNR phrases. Existing AI/automation governance remains unchanged and confers no permission through this document.

### B. Interface Schema

| Field group | Contract | Validation |
|---|---|---|
| obligation_id, instruction_id, attempt_id | Stable obligation, unique instruction, separately identified transport attempt | Retries retain the instruction identity; attempts are not extra benefits |
| tenant, geography, purpose, cohort_version | Scoped references, sourced geographic code and eligibility decision | No cross-tenant access or implied jurisdiction |
| amount, currency | Exact decimal string and ISO 4217 code; authorised precision rule | Reject invalid precision; no silent rounding |
| recipient_ref, account_control_ref | Restricted account token/reference and supporting evidence | Never include bank details in broad events |
| funding_ref, restriction_ref | Finance-reviewed evidence, source category and committed period | Commitments and bank-confirmed receipts remain separate |
| approval_binding | Payload version/hash, maker, approver, executor, delegation, expiry | Distinct humans; server-side checks at each protected step |
| rail_contract | Provider, service, schema version, status mapping, country/currency scope | Map each external state explicitly; unmapped becomes UNKNOWN |
| idempotency | Key, payload hash, provider support and retention contract | Same key/different payload rejected; no invented retention duration |
| evidence | Issuer, record ID, event time/zone, received time, restricted locator and hash | Integrity is not independent verification of content |
| reconciliation | Obligation amount, provider amount, credited evidence, fees, discrepancy reason, reviewer | Compare like currency/basis; disclose FX source/type/time |
| audit | correlationId, causationId, timestampUtc, eventType, actor, state version | Append corrections; no credentials or raw financial identifiers |

### C. State and Exception Handling

| State/trigger | Required behaviour | Resolution evidence |
|---|---|---|
| PREPARED / APPROVED | Not submitted; human approvals bound to version | Applicable human decision |
| SUBMITTED / PROVIDER_ACCEPTED | Submission or acknowledgement only, not PAID | Authoritative provider/account outcome |
| Timeout after submission | OUTCOME_UNKNOWN; no blind retry or alternate-rail resubmission | Query/reconciliation proves outcome or non-execution before authorised next action |
| Duplicate callback | Record receipt, apply once to the same instruction | Event ID/payload and prior applied version |
| Callback out of order | Preserve both events; do not regress final state by arrival time | Provider ordering/version rules and reconciliation |
| Partial amount, fees or FX difference | EXCEPTION; no automatic write-off or rounding | Explained difference and competent human disposition |
| RETURNED or REVERSED | New linked event, not deletion of original completion | Provider evidence and separate human decision for any new instruction |
| Evidence agrees | RECONCILED for the defined evidence scope | Independent review; credit claim only where beneficiary-credit evidence exists |

A new rail after an outage requires renewed lawful scope, duplicate exposure and recipient-control checks. Do not equate unavailable evidence with a failed transaction or missing funds.

### D. Rail Acceptance and Verification Form

One form per provider/service/country/currency/version: contract and licence evidence; receiving-account scope; local accessibility; settlement calendar and cut-off source; fee/FX disclosure; status mapping; idempotency semantics; recovery method; reconciliation source; named Finance/security reviewers; unresolved defects; human release decision. Timings and fee values are UNSET here.

Test unauthorised maker, self-approval, approver acting as executor, expired approval, payload change, duplicate instruction, timeout after acceptance, late return, amount mismatch, wrong currency, missing callback and unavailable statement. Record expected/observed outcome and independent replay/reconciliation evidence. Use isolated test records that cannot transmit value; any real transaction test belongs to the separately authorised human process. Acceptance needs provider-scoped evidence and completed tests, never a design document or screenshot alone.# Payment Rails

| Field | Value |
|---|---|
| Title | AFRA Global - Payment and Reconciliation Rails |
| Document ID | AFRA-16-PAYMENT-RAILS |
| Version | 1.0.0 |
| Status | DRAFT - proposed interface; no financial action authorised or performed |
| Prepared | 2026-09-08 |
| Purpose | Specify human-controlled payment handoffs and independently verifiable end-to-end reconciliation. |
| Scope | Rail qualification, instruction/evidence contracts and exception handling; excludes executable payment code, bank instructions and AI governance changes. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4-2.5, 3, 4.5-4.6, 6.1, 7 and 8 |
| Accountable role | Chief Technology Officer for interface design; Finance for financial decisions |
| Assurance | Security and Audit, Finance reconciliation and competent legal review |
| Classification | INTERNAL Charter controls; ASSUMPTION for proposed interface design |
| Review trigger | Before adoption; rail, destination, amount, currency, mandate or jurisdiction change |

## DEPENDENCIES

| Requirement | Evidence required before reliance |
|---|---|
| Lawful regulated channel | Provider-issued agreement, applicable licence/permission evidence, supported service and jurisdiction, counsel review |
| Participant-controlled destination | Proportionate provider/source evidence and validated destination reference; a membership ID alone is insufficient |
| Obligation and resources | Eligibility, lawful purpose, Finance-reviewed restriction checks and funded committed horizon |
| Human authority | Current RBAC/delegations for separate maker, approver and executor, conflict checks and authentication |
| Reconciliation | Source-system ledger, provider status and independent statement/confirmation access, tested exception process |

No provider, account, funds, credentials or rail readiness is established by these requirements. Missing evidence holds the affected action and is not proof of absence.

## REFERENCES

- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): UBI-01..08, CUR-01..06, ACC-04..07, CE-04 and PE-05.
- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): regulated rails and reconciliation.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): human financial handoffs and uncertain outcomes.
- [Operating model](../02_Strategy/OPERATING_MODEL.md): competent financial authority and independent assurance.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| Interface and reconciliation | Chief Technology Officer and Finance | PENDING | Contract tests and source-matching review |
| Lawfulness and separation | Competent counsel, Security and Audit | PENDING | Scoped review and resolved conditions |
| Document adoption | Programme Owner | PENDING | Version-specific decision |
| Individual payment | Separately authenticated authorised humans | Not granted here | Instruction-specific approvals under applicable delegation |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed rail qualification, human handoff and reconciliation contracts |

## CROSS REFERENCES

- [DIGITAL_IDENTITY.md](DIGITAL_IDENTITY.md): purpose-specific identity evidence.
- [SECURITY_STANDARD.md](SECURITY_STANDARD.md): access isolation and integrity.
- [DIGITAL_INCLUSION.md](DIGITAL_INCLUSION.md): assisted access without loss of entitlement.

## APPENDICES

### A. Financial Boundary and Rail Qualification

Financial paths are authenticated HUMAN workflows with RBAC, amount/currency/scope-based delegated authority, maker-checker and a distinct executor. No AI gate or runbook phrase is added to ordinary human actions. Existing AI/automation controls remain separate and unchanged. Technical staff, dashboard users and document authors gain no execution authority from this specification.

Finance distinguishes corpus, restricted funds, realised distributable yield, commitments and bank-confirmed receipts. UBI may use yield only, never corpus, borrowing or new participant contributions. Insufficient evidence of available lawful funding means hold and investigate, not a fabricated zero balance. No return, distribution amount or fee assumption is set here.

Qualification form: rail_id; provider legal identity/evidence; service and geographic scope; currency support; licence/permission reference and validity; executed contract; destination-control method; fees and payer; cutoff/time zone; status semantics; finality/reversal rules; statement source; idempotency capability; reconciliation identifiers; complaint/escalation route; offline access method; test results; reviewer and expiry. Every field needs a source or explicit UNKNOWN. An HTTP success, sandbox test or internal PDF cannot prove bank acceptance, funds or settlement.

### B. Instruction and Evidence Contracts

| Field | Contract |
|---|---|
| obligation_id, instruction_id, version | Stable distinct references; a revised instruction links to its predecessor |
| tenant_scope, service_ref, cohort_ref | Authorised scope; eligibility and obligation sources must resolve |
| participant_ref, destination_ref | Restricted purpose-bound references; no raw account details in general logs |
| amount, currency | Exact decimal string plus ISO 4217 code; validate source precision without silent rounding |
| funding_basis_refs | Finance evidence for yield, restrictions, liquidity and horizon; separate from projected returns |
| approval_binding | Hash of canonical instruction fields including destination, amount, currency, purpose and version |
| human_decisions | Maker, approver, executor identities, authentication context, delegation, decision time and reasons; pairwise distinct |
| idempotency_key | Stable per intended instruction; retry cannot create a new economic obligation |
| provider_evidence | Provider reference, raw status, authenticated origin, event time, receipt time, statement locator and evidence hash |
| reconciliation_record | Obligation/instruction/ledger/provider/statement references, matched fields, exceptions, reviewer and decision |
| audit | correlationId, causationId, timestampUtc, eventType, source, version; protected evidence stored separately |

An FX conversion additionally carries both original and reporting amounts, rate direction/type/source/time, calculation version and disclosed rounding. Fees remain explicit; do not reconcile a gross instruction to net receipt by silently subtracting an assumed fee.

### C. Human Workflow and State Semantics

1. Maker prepares a sourced obligation; Finance checks eligibility, funding horizon, restrictions, destination control and rail qualification. Invalid or unknown mandatory inputs hold the instruction.
2. A different authenticated approver checks the exact bound version under an applicable delegation. A changed destination, amount, currency or purpose invalidates the old approval and restarts review.
3. A third authorised human executor verifies the unchanged binding and approval before using the approved regulated channel. This document provides no invocation mechanism.
4. Retain submission receipt and raw provider status. SUBMITTED is not ACCEPTED; ACCEPTED is not SETTLED. A timeout is OUTCOME_UNKNOWN, not FAILED or safe to repeat.
5. Reconciler compares obligation, instruction, ledger and independent provider/statement evidence on identifiers, exact amount/currency, date semantics and fees. Define settlement finality from that rail's approved contract, not a generic status label.
6. Independent reviewer accepts MATCHED, or assigns a break with owner and next action. Beneficiary-facing confirmation uses only the scope supported by evidence, not a generated proof asserting more.

Transport states: PREPARED, HELD, HUMAN_APPROVED, SUBMITTED, ACKNOWLEDGED, OUTCOME_UNKNOWN, REJECTED, PROVIDER_CONFIRMED. Reconciliation states are separate: NOT_DUE, PENDING, MATCHED, BREAK, DISPUTED. A later reversal is a new linked event, not deletion of the earlier status. Provider finality and posting status remain distinct dimensions.

### D. Exception and Reconciliation Form

| Exception | Required action | Closure evidence |
|---|---|---|
| Timeout after submission | Query/reconcile using existing reference; no blind resend | Provider/statement evidence and human disposition |
| Duplicate acknowledgement | Deduplicate by authenticated provider event key; retain duplicate receipt history | One logical event, no duplicate ledger obligation |
| Amount, currency or fee mismatch | Hold reconciliation; investigate original records | Explained adjustment through separately authorised human process |
| Destination change or suspected compromise | Suspend affected instruction review and follow security incident process | Verified control, refreshed approvals and independent review |
| Reversal or returned funds | Link original transaction and new evidence; Finance reviews obligation status | Reconciled return and distinct human decision on any new payment |
| Statement unavailable | Keep PENDING/UNKNOWN; disclose age and coverage | Authenticated statement evidence, not a substitute internal receipt |

Break form: break_id; linked references; first_detected_at; expected/observed values in restricted store; classification; source references; owner; severity basis; investigation; next_review_at; corrective decision; reviewer; closure proof. Never auto-clear a break at period end or invent a balancing entry.

### E. Verification

Use a provider-authorised non-production environment and clearly labelled test fixtures. Test self-approval rejection, approver-as-executor rejection, changed-instruction approval invalidation, revoked authority, duplicate submission, timeout-after-acceptance, delayed callback, forged callback, partial posting, reversal, missing statement and gross/net mismatch. Expected results must preserve the distinction between submission, provider evidence and reconciliation.

The acceptance record contains scenario, expected/observed result, evidence, environment, human test roles, independent reviewer, unresolved defect and retest. No test transfers value or claims a production rail is proven here. Country/provincial operational acceptance needs its own lawful, scoped evidence. Real funds, counterparties, cutoffs, fees, finality terms and transaction states cannot be determined from these design documents.