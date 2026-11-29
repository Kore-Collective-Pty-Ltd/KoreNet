---
title: FNB BW Maiden ZAR 1.00 Proving Transaction Operator Handover
status: BLOCKED_PENDING_HUMAN_VERIFICATION
classification: OPERATOR_HANDOVER
proposalId: FNB-BW-MAIDEN-ZAR1-PROVING-20260806
lastReviewedUtc: 2026-08-06T00:00:00Z
---

# FNB BW Maiden ZAR 1.00 Proving Transaction Operator Handover

**DRAFT / UNSIGNED / NON-EXECUTABLE / NOT BANK-ISSUED**

This handover records two proposed low-value proving transactions: one sourced
from Standard Bank and one sourced from RMB. It does not authorize a debit,
submit a payment, move funds, or confirm receipt. No eligible KoreNet payment
runbook is registered for either proposal. An authorized human must perform any
bank-side submission through an independently verified FNB or source-bank
channel.

## Proposal Summary

| Field | Value |
|---|---|
| Proposal IDs | `FNB-BW-MAIDEN-ZAR1-STANDARD-PROVING-20260806`; `FNB-BW-MAIDEN-ZAR1-RMB-PROVING-20260806` |
| Beneficiary display name | BW Maiden |
| Beneficiary bank | FNB |
| Beneficiary account | Controlled record ending `6273` |
| Currency | ZAR |
| Maximum amount | `1.00` per source; `2.00` maximum across both proposals |
| Purpose | Verification-first proving transaction |
| Current status | `BLOCKED_PENDING_HUMAN_VERIFICATION` |
| System execution | Prohibited |
| Human bank submission | Required |
| Correlation ID | `FNB-BW-MAIDEN-ZAR1-PROVING-20260806` |

## Source Plan

| Sequence | Source bank | Controlled repository reference | Verification state |
|---|---|---|---|
| 1 | Standard Bank | `STD-TREASURY-ZAR` | Current bank evidence required |
| 2 | Rand Merchant Bank | `RMB_ZAR_CORRIDOR` | Current bank evidence required |

Each row is a separate transaction with a separate payment reference, review,
receipt, and reconciliation result. Do not split one payment across the sources,
automatically fall back from one bank to the other, or submit the second test
while the first has an ambiguous status.

The full beneficiary account number and source-account details must remain in
the bank's controlled channel. They must not be pasted into chat, logs, source
control, screenshots, or the KoreNet proposal artifact.

## Blocking Checks

All items must be independently completed before a human considers submission:

- [ ] Beneficiary account ownership and status are verified through FNB using
      current evidence.
- [ ] The authorized operator compares the controlled full account number with
      the verified FNB record and confirms suffix `6273`.
- [ ] The debit account is identified and the operator is authorized to use it.
- [ ] Standard Bank independently confirms the controlled Standard treasury
      source and its current debit eligibility.
- [ ] RMB independently confirms the controlled RMB treasury source and its
      current debit eligibility.
- [ ] Cleared, withdrawable funds cover the amount and any bank fee.
- [ ] KYC, sanctions, fraud, and duplicate-payment checks pass.
- [ ] The payment reference is unique and contains no sensitive account data.
- [ ] Two authorized humans review beneficiary, amount, source, and purpose.
- [ ] PNR state, kill-switch state, and approval evidence are checked where the
      governed KoreNet path is involved.
- [ ] The operator confirms no earlier transaction with this proposal ID or
      payment reference was submitted.

Failure or uncertainty on any item means **STOP / DO NOT SUBMIT**.

## Human Submission Boundary

*(mandatory: bank-channel submission — no registered KoreNet runbook exists for
this payment, so the bank's own channel and authorization controls are the only
legitimate path; role: two authorized humans under each bank's own controls;
resume automation: only when a registered, reviewed runbook exists for this
corridor.)*

This proposal cannot be passed to `runbooks_execute` and has no confirmation
phrase. The operator must not adapt an existing ZAR 3,000 PayShap script because
that artifact targets a different beneficiary account.

If the authorized humans elect to proceed, they must enter the controlled
beneficiary details directly in each source bank's official channel, confirm
each amount is no more than ZAR 1.00, review the bank's confirmation screen, and
submit under that bank's own authorization controls. KoreNet must remain
read-only until a registered, reviewed runbook exists.

## Post-Submission Evidence

Capture only bank-originated evidence:

- Bank receipt with stable transaction reference and source timestamp.
- Submission status and any rejection reason.
- Debit-side statement line or advice for exactly ZAR 1.00 plus disclosed fee.
- FNB credit advice, statement line, or beneficiary confirmation tied to the
  same reference.
- Value date, currency, amount, and timezone.

Mask account numbers to the final four digits in the evidence pack. A submitted
or accepted instruction is not proof that the beneficiary was credited.

## Reconciliation Status Language

Use only the status supported by external evidence:

- `NOT_SUBMITTED`: no bank-side instruction exists.
- `SUBMITTED_AWAITING_ACK`: the source bank received the instruction.
- `REJECTED`: the bank returned a rejection with a reason.
- `DEBIT_CONFIRMED_AWAITING_CREDIT`: source debit is evidenced, FNB credit is not.
- `CREDIT_CONFIRMED`: FNB-originated evidence confirms the exact credit.
- `UNKNOWN`: evidence is missing, contradictory, or ambiguous.

Do not use `SETTLED`, `SUCCESS`, `AVAILABLE`, or `SPENDABLE` without matching
bank-originated evidence.

## Escalation and Stop Conditions

Stop and escalate to Treasury, Compliance, and the bank if the beneficiary
details differ, the amount exceeds ZAR 1.00, the bank fee is unexpected, a
duplicate reference is found, the response is ambiguous, or debit occurs
without corresponding FNB credit evidence. Do not retry automatically.

## Handover Acknowledgement

| Role | Name | Decision | Date/time and timezone | Signature/reference |
|---|---|---|---|---|
| Requestor |  |  |  |  |
| Treasury reviewer |  |  |  |  |
| Compliance reviewer |  |  |  |  |
| Bank-channel operator |  |  |  |  |

This handover records intent and controls only. At preparation time, no payment
was submitted and no funds moved.