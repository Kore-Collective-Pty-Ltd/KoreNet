---
title: FNB BW Maiden ZAR 1.00 Bank Evidence Checklist
status: DRAFT_UNSIGNED_NON_EXECUTABLE
classification: BANK_AND_RECONCILIATION_REVIEW
proposalId: FNB-BW-MAIDEN-ZAR1-PROVING-20260806
lastReviewedUtc: 2026-08-06T00:00:00Z
---

# FNB BW Maiden ZAR 1.00 Bank Evidence Checklist

**DRAFT / UNSIGNED / NON-EXECUTABLE / NOT BANK-ISSUED**

## Purpose

This checklist defines the evidence needed to validate and reconcile the
proposed ZAR 1.00 proving transaction. It is not a payment instruction and does
not establish account ownership, submission, settlement, or credit.

## Controlled Beneficiary Reference

- Beneficiary display name: BW Maiden.
- Beneficiary bank: FNB.
- Beneficiary account: controlled record ending `6273`.
- Proposal ID: `FNB-BW-MAIDEN-ZAR1-PROVING-20260806`.
- Maximum amount: ZAR 1.00.
- Full account number: intentionally excluded; verify only in the bank's
  controlled channel.

## Before Submission

| Evidence | Required result | Reviewer outcome |
|---|---|---|
| Current FNB account verification | Name, account status, account type, and suffix match |  |
| Source-account authority | Operator and debit authority confirmed |  |
| Cleared balance | ZAR 1.00 plus fee available |  |
| KYC and sanctions review | Passed and current |  |
| Duplicate check | No prior submission for proposal/reference |  |
| Dual review | Beneficiary, amount, purpose, and source approved |  |

## Submission Evidence

| Evidence | Required fields | Received/reference |
|---|---|---|
| Source proposal | Standard or RMB proposal ID; exactly one source |  |
| Source bank | Standard Bank or RMB; independently verified |  |
| Source-bank receipt | Bank reference, amount, currency, timestamp, status |  |
| Bank status response | Accepted/rejected/pending and reason code |  |
| Debit confirmation | Exact debit, fee, value date, masked source |  |

## Beneficiary Credit Evidence

At least one item must originate from FNB or the beneficiary's authenticated FNB
channel and tie to the same amount, date, and reference:

- [ ] FNB credit advice.
- [ ] FNB statement line.
- [ ] Bank-originated transaction detail.
- [ ] Beneficiary confirmation independently matched to FNB evidence.

A screenshot or internal KoreNet record alone is insufficient. Source-bank
acceptance and source debit do not prove FNB credit.

## Reconciliation

| Comparison | Expected | Observed |
|---|---|---|
| Currency | ZAR |  |
| Principal | 1.00 |  |
| Source bank | Matches the selected proposal |  |
| Source proposal ID | Matches the selected proposal |  |
| Beneficiary suffix | 6273 |  |
| Source reference | Matches bank receipt |  |
| FNB reference | Matches credit evidence |  |
| Value date | Consistent across evidence |  |
| Timezone | Explicit on each timestamp |  |

## Exceptions

Record missing evidence, conflicting references, unexpected fees, rejection
codes, duplicate indicators, or timing discrepancies. Classify the result as
`UNKNOWN` until the conflict is resolved. Never infer credit from elapsed time
or an internal success response.

## Final Review

| Finding | Value |
|---|---|
| Final supported status |  |
| Source-bank reference |  |
| FNB evidence reference |  |
| Reviewed by |  |
| Reviewed at with timezone |  |
| Limitations or unresolved items |  |

This checklist authorizes no transaction and confirms no credit. At preparation
time, no payment was submitted and no funds moved.