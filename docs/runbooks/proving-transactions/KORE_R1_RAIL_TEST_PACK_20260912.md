---
title: Kore R1 Rail Certification Test Preparation Pack
status: DRAFT_NOT_EXECUTABLE
classification: OPERATOR_HANDOVER
proposalId: KORE-R1-RAILS-20260912
---

# Kore R1 Rail Test Pack

**DRAFT / UNSIGNED / NOT SUBMITTED / NOT BANK-ISSUED**

## Scope and Decision

Owner-requested preparation for ZAR 1.00 tests on RTGS, PASA and PayShap,
using the two routes below. Capitec is excluded: no Capitec onboarding,
payment or account deletion is requested by this pack. No runbook is registered,
authority changed, payment submitted or certification awarded by this document.

Each matrix row is a separate proposed test, not permission to batch-submit.
Amount is exactly ZAR 1.00 per approved payment. Fees require an explicit
bank quote and operator approval; do not increase the principal or silently
substitute a different rail to meet a minimum amount.

## Account Resolution

| Alias | Holder and bank | Last four | Evidence and limitation |
|---|---|---|---|
| KC-FNB | Kore Collective Pty Ltd, FNB | 9155 | Session read of linked_bank_accounts joined to BankAccountPairings: ZAR, TREASURY, active matching pairing; is_reconciled=false |
| BWM-FNB | BW Maiden, FNB | 6273 | Same session read: ZAR, CHEQUE, active matching pairing; is_reconciled=false |
| BWM-STD-SIGNATURE | BW Maiden, Standard Bank Signature | 5279 | Repository payroll specification identifies this account as a destination; current source debit eligibility and live registry binding require verification |

Account aliases are document-local labels, NOT bank accountIds or beneficiaryIds.
Resolve controlled identifiers internally; do not ask the operator to invent IDs.
Compare full details inside the authorized account service/bank channel; retain
only masked details here. A suffix alone is not an ownership check.

FNB evidence source: read-only postgres tool, database korenet_fabric,
public.linked_bank_accounts joined on account_number and vault_id to
public.BankAccountPairings; correlationId
`fdb05b1a-5e6a-4c48-a6c5-6ae2c6b3b18e`, retrieved during this session on
2026-09-12. It is registry evidence, not a bank balance or certification.
Re-run the lookup and attach a timestamped, redacted receipt before execution.
Do not treat is_reconciled=false as proof of bank insolvency or missing funds.

Standard Bank source reference:
[Payroll specification](../../../config/runbooks/rb-emp001-january-payroll-stdbank-treasury-001.yaml).
Its use as a payroll destination does not establish debit authority.

## Proposed Test Matrix

| Test ID | Source | Destination | Requested rail/programme | Principal ZAR | Status |
|---|---|---|---|---|---|
| R1-FNB-RTGS | KC-FNB | BWM-FNB | RTGS | 1.00 | NOT_SUBMITTED |
| R1-FNB-PASA | KC-FNB | BWM-FNB | PASA: exact scheme unresolved | 1.00 | NOT_SUBMITTED |
| R1-FNB-PAYSHAP | KC-FNB | BWM-FNB | PayShap | 1.00 | NOT_SUBMITTED |
| R1-INTERBANK-RTGS | BWM-STD-SIGNATURE | KC-FNB | RTGS | 1.00 | NOT_SUBMITTED |
| R1-INTERBANK-PASA | BWM-STD-SIGNATURE | KC-FNB | PASA: exact scheme unresolved | 1.00 | NOT_SUBMITTED |
| R1-INTERBANK-PAYSHAP | BWM-STD-SIGNATURE | KC-FNB | PayShap | 1.00 | NOT_SUBMITTED |

These are requested coverage rows, not assertions that each route is eligible.
Execute sequentially only after per-row clearance. Stop on any ambiguous outcome.
Do not use an FNB internal book transfer as evidence of RTGS or interbank clearing.
No automatic fallback, retries, compensating transfers or automatic refunds.

## Rail-Specific Requirements

| Rail/programme | Required before selecting an adapter | Required evidence for a passing rail test |
|---|---|---|
| RTGS | Bank-confirmed RTGS product, permitted amount, route eligibility, environment, message contract, value date, cut-off and fees | Actual RTGS routing and finality evidence tied to the bank reference, plus matching debit and credit; HTTP health is insufficient |
| PASA | Name the specific payment scheme and sponsoring bank's certification programme, case IDs, contract and acceptance criteria; do not assume PASA is an independent interchangeable payment rail | Scheme-specific bank/operator acknowledgements and required result evidence for the named programme |
| PayShap | Bank-confirmed PayShap eligibility, addressing mode (account or supported proxy), exact API contract, permitted amount, fee and environment | PayShap-specific bank reference/status and correlated beneficiary credit; no EFT or internal-transfer substitution |

For every row, obtain the bank/operator-issued test plan, its version, test window,
environment and acceptance authority. An on-us row may be NOT_APPLICABLE to an
interbank certification requirement; record the bank's reason, not a PASS.
An R1 proving transfer alone is not a complete certification programme.

## Evidence Checklist

- [ ] E01: Current source and destination registry bindings and bank ownership evidence.
- [ ] E02: Source debit mandate and beneficiary receiving eligibility for this product.
- [ ] E03: Bank-issued certification plan, scenario IDs and acceptance criteria per rail.
- [ ] E04: Explicit sandbox/QA/live environment and bank-approved test accounts.
- [ ] E05: Exact endpoint/adapter/schema versions and authenticated connectivity evidence.
- [ ] E06: Cleared bank funds for principal plus approved fees, or bank-issued QA funding instructions; no vault balance substitution.
- [ ] E07: Value date, time zone, operating window, amount eligibility and fee quote.
- [ ] E08: Applicable compliance clearance and human payment approvals.
- [ ] E09: Unique reference, idempotency binding and inquiry confirming no prior submission.
- [ ] E10: Reviewed matching execution path, negative tests and deployed registration verification if agent execution is used.
- [ ] E11: Per-test signed approval and passing PNR/kill-switch preflight for agent execution.
- [ ] E12: Source-bank acknowledgement and stable bank reference after submission.
- [ ] E13: Source debit advice and destination-bank credit advice/statement, including amount, currency, fees and dates.
- [ ] E14: Rail-specific routing/finality evidence, reconciliation and independent reviewer decision.
- [ ] E15: Bank/operator certification acceptance or rejection, with scope and issuer.

E12-E15 are post-execution evidence slots. Leave them absent until actually received.
For QA, confirm the current bank-provided business date; never extrapolate an old
calendar or send real customer-account instructions to a QA endpoint without the
bank's test-account mapping. Never copy credentials into this pack.

## Execution and Approval Handover

The session's live runbooks_listRegistered result did not identify an executable
procedure matching these exact routes and principal. The existing
[Standard-to-FNB R1 specification](../../../config/runbooks/rb-standard-fnb-bw-maiden-zar1-proving-001.yaml)
targets Standard treasury to BW Maiden FNB, not BW Maiden Signature to Kore
Collective FNB. It is not a substitute. The catalog's routing-repair and
readiness-only runbooks do not submit certification payments.

For agent execution, an engineering owner must bind the approved bank contract to
a reviewed dispatcher through the existing executor, test it and verify its live
registration. The intent must bind source, destination, principal, currency,
rail, environment, fee approval, evidence hashes and unique reference. Do not
adapt another amount/beneficiary's fixed runbook or call a payment endpoint directly.

After that readiness review, present the actual registered runbookId and exact
parameters to the operator. Only then request its exact confirmation phrase and
obtain a short-lived RS256 approval envelope bound to the parameters and correlationId.
PNR preflight and the owner kill-switch remain mandatory for agent execution.
No executable approval payload or confirmation phrase is issued by this draft.

Ordinary authenticated human bank/dashboard actions use that channel's RBAC,
mandate and maker-checker requirements, not an invented AI approval requirement.
Choosing a human channel does not allow the assistant to bypass its own controls.

## Execution Procedure

1. Select one matrix row and attach E01-E10. Record unresolved items as BLOCKED.
2. Confirm the named programme accepts that row, route and ZAR 1.00 amount.
3. Have the authorized reviewer approve the exact instruction, fee and environment.
4. For agent execution, satisfy E11 using the actual reviewed executor. Otherwise
   the authorized human submits in the approved bank channel under its controls.
5. Submit at most once and capture E12. Timeout or uncertain response means UNKNOWN:
   inquire by the original reference before any further submission.
6. Collect E13-E14 and independently reconcile principal, currency, counterparties,
   reference, routing, value date and fees. Do not infer credit from a source debit.
7. Record the test result and bank/operator disposition E15 separately. Review
   unresolved exceptions before authorizing another row.

## Evidence Record Template

Copy one record per selected row into the controlled evidence store, not a bank API.
Null means not obtained, not zero or passed. The template is intentionally non-executable.

```json
{
  "packId": "KORE-R1-RAILS-20260912",
  "testId": null,
  "sourceAlias": null,
  "destinationAlias": null,
  "requestedRail": null,
  "actualRail": null,
  "schemeProgramme": null,
  "environment": null,
  "amount": "1.00",
  "currency": "ZAR",
  "feeQuote": null,
  "approvedFee": null,
  "bankTestPlanReference": null,
  "bankScenarioId": null,
  "correlationId": null,
  "causationId": null,
  "tenantId": null,
  "paymentReference": null,
  "idempotencyKey": null,
  "runbookId": null,
  "parametersSha256": null,
  "approvalEvidenceReference": null,
  "preflightEvidenceReference": null,
  "bankInstructionId": null,
  "bankAcknowledgementReference": null,
  "debitEvidenceReference": null,
  "creditEvidenceReference": null,
  "railFinalityEvidenceReference": null,
  "startedAtUtc": null,
  "completedAtUtc": null,
  "sourceTimezone": null,
  "paymentStatus": "NOT_SUBMITTED",
  "testResult": "NOT_RUN",
  "certificationStatus": "NOT_ESTABLISHED",
  "evidence": [],
  "independentReviewer": null,
  "certificationIssuer": null,
  "certificationDecisionReference": null
}
```

Each evidence entry must contain an evidence ID, issuing source, controlled URI,
SHA-256, retrieval UTC, original source timestamp/timezone and redaction status.
Capture real bank IDs only from bank responses; locally generated correlation IDs
are not bank receipts. Keep signed envelopes and unredacted statements in approved
restricted storage, not repository files.

## Result and Exception Rules

Payment states: NOT_SUBMITTED, SUBMITTED_AWAITING_ACK, REJECTED,
DEBIT_CONFIRMED_AWAITING_CREDIT, CREDIT_CONFIRMED, UNKNOWN.
Test results: NOT_RUN, BLOCKED, PASS, FAIL, NOT_APPLICABLE.
Certification states: NOT_ESTABLISHED, SUBMITTED_FOR_REVIEW, ACCEPTED, REJECTED.

PASS requires the named scenario's criteria and independent review of bank-originated
evidence. CREDIT_CONFIRMED does not alone prove the requested rail or certification.
ACCEPTED requires the bank/operator's explicit decision and exact certified scope.
Missing evidence cannot be converted to PASS by operator assertion or a local PDF.

On rejection, duplicates, wrong rail, unexpected fees, account mismatch or ambiguity,
stop and record the bank response without guessing. Route payment errors to
korenet-payment-errors, settlement errors to korenet-settlement-errors, compliance
failures to korenet-compliance-errors and infrastructure failures to
korenet-infrastructure-errors. Include correlationId, severity and sanitized context;
notify the responsible Ops/Treasury reviewers. Record notification failure explicitly.
No return/refund transfer is authorized by this pack.

## Sign-Off Record

| Role | Named reviewer | Decision | UTC timestamp | Controlled evidence/signature reference |
|---|---|---|---|---|
| Requestor | Bryan Maiden (requested; not a signature) | PENDING | | |
| Source-account authorized operator | | PENDING | | |
| Treasury/payment checker | | PENDING | | |
| Compliance reviewer where required | | PENDING | | |
| Independent evidence reviewer | | PENDING | | |
| Bank/operator certification authority | | PENDING | | |

## Ops Desk Handover

Subject: Kore R1 RTGS / PASA / PayShap Certification Tests - FNB and Standard Bank

Desk: Operations. Category: Support. Requested priority: P1 (map to the CRM's
supported priority only at submission). Requested owner: Bryan Maiden; actual
assignee must be resolved through the CRM directory. Status: preparation pending
bank test plan and execution-path review. Attach this pack and controlled evidence
references. This section is a ticket draft, not a created CRM issue or approval.

## Handler Implementation Status

The [R1 orchestration core](../../../Tools/runbook-executor/src/r1RailTestHandler.ts)
and [offline tests](../../../Tools/runbook-executor/src/r1RailTestHandler.test.ts)
are implemented. The core validates all six case identifiers, exact ZAR 1.00,
account aliases and bank direction, delegates evidence and authorization checks,
requires a submission claim before dispatch, records ambiguous responses as UNKNOWN,
and never retries. Accepted submission never becomes credit or certification.
The focused suite passes 28 tests; the executor typecheck also passed.

This is NOT a registered executable runbook or deployed bank adapter. Production
implementations of the dependency interfaces are required: tenant-scoped account
resolution, authoritative evidence verification, executor authorization, durable
atomic submission claims, bank transport, durable result recording, audit and alerts.
The injected test implementations are offline fixtures only.

Concrete integration blockers observed in the current repository:

- [Generic payment execution](../../../KoreNet.API/Controllers/PaymentExecutionController.cs)
   does not forward the requested rail into its vault-to-bank transfer request.
- [PayShap submission endpoint](../../../KoreNet.API/Controllers/PayShapSubmissionController.cs)
   generates a local reference in SubmitPayShap without a bank submission call.
- [Alternative PayShap connector](../../../KoreNet.API/Services/PayShapApiConnector.cs)
   now requires a transaction ID, matching UETR and explicit status for credit-transfer
   acknowledgements. Missing settlement status remains empty, not invented. Eight
   offline acknowledgement tests passed in an isolated test project referencing the API.
- [SARB client](../../../RTGSConnector.Module/Services/SarbRtgsClient.cs)
   now requires a single pacs.002.001.10 transaction, matching original UETR,
   account-servicer reference and supported status. Invalid acknowledgements persist UNKNOWN.
- [PASA client](../../../RTGSConnector.Module/Services/PasaSettlementClient.cs)
   uses the same strict acknowledgement parser and stops before polling or promotion
   on invalid evidence. Fourteen offline parser/client tests passed, including UNKNOWN
   persistence and no polling after malformed acknowledgements.

These local fixes are not deployed. They do not establish that the bank uses this
response contract; verify that contract before promotion. Other transport-error,
idempotency and downstream state consumers still require integration review.
The normal KoreNet.API.Tests build was blocked by unrelated
TreasuryReservationServiceTests references to the missing ComputeRequestHash member;
the isolated acknowledgement test run does not establish that the full suite passes.

These source observations do not establish the currently deployed bank configuration.
Do not connect the core to these endpoints as certification-ready adapters without
reviewing the bank-issued response contract and fixing their evidence semantics.
No live readiness, image build, deployment, signature or payment was performed as
part of this core implementation. Deployment remains blocked pending production
bindings and integration verification; the rollout must then use its own approved
runbook and must not submit any R1 payment.

## Completion Boundary

This pack supplies scope, account-resolution notes, test matrix, prerequisites,
execution procedure, evidence schema, exception handling, sign-off and Ops handover.
It does not supply bank-issued credentials, certification criteria, current bank
balances, source mandates, a newly deployed dispatcher, signatures or test results.
Those must be obtained from their actual owners. All tests remain NOT_RUN.