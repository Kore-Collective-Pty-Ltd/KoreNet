---
title: EMP001 Standard Bank and Card Issuer Banker Guide
status: DRAFT_UNSIGNED_NON_EXECUTABLE
classification: BANKER_REVIEW
employeeId: EMP-001
lastReviewedUtc: 2026-08-06T00:00:00Z
---

# EMP001 Standard Bank and Card Issuer Banker Guide

**DRAFT / UNSIGNED / NON-EXECUTABLE**

## Purpose

This guide describes the evidence expected from Standard Bank and the card issuer for a proposed EMP001 salary allocation. It is not an instruction to debit, credit, load, settle, or release funds.

## Beneficiary Reference

- Employee: EMP-001 / MR BRYAN BW MAIDEN.
- Bank: Standard Bank.
- Branch supplied by operator: SANDTON CITY.
- Branch code supplied by operator: `8105`.
- Account type: CURRENT.
- BIC: SBZAZAJJ.
- Account number: controlled record ending `5279`; full number intentionally excluded.
- Card: EMP001 KoreCard/card-vault lane; live issuer reference must be supplied through a controlled channel.

## Required Bank Evidence

- Account ownership/validation evidence current for the execution date.
- Bank-owned receipt with stable payment identifier and timestamps.
- pain.002 or equivalent status with rejection reason where applicable.
- Bank-originated MT940, camt.054, credit advice, or statement line confirming actual credit.
- Value date, amount, currency, bank reference, and source timezone.

## Required Card-Issuer Evidence

- Current cardholder binding and non-provisional card identifier.
- Card status, vault pairing, currency, load limits, and issuer readiness.
- Issuer-owned load receipt with stable identifier and timestamps.
- Post-load balance or availability evidence from the issuer.
- Rejection or reversal reason where applicable.

## Allocation and Reconciliation

The approved allocation must satisfy:

$$
\text{bankAmount} + \text{cardAmount} = \text{approvedNetSalary}
$$

The bank and card lanes reconcile independently. A confirmation from one lane cannot be used as evidence for the other. Customer-visible status is limited to the independently confirmed amount for each lane.

## Submission Status Language

Use only the status supported by source evidence:

- `SUBMITTED`: bank received an instruction.
- `LOAD_REQUESTED`: card issuer received a load request.
- `UNKNOWN`: response was ambiguous and status inquiry is required.
- `CREDIT_CONFIRMED`: bank-originated evidence confirms credit.
- `LOAD_CONFIRMED`: issuer-originated evidence confirms card load.

Do not use `SETTLED`, `SPENDABLE`, or `AVAILABLE` without the corresponding external evidence.

## Concise Conclusion

This guide defines evidence requirements only. It authorizes no transaction and confirms no credit or card load.
