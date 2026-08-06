---
title: EMP001 Card and Bank Executive Overview
status: DRAFT_UNSIGNED_NON_EXECUTABLE
classification: EXECUTIVE_REVIEW
employeeId: EMP-001
lastReviewedUtc: 2026-08-06T00:00:00Z
---

# EMP001 Card and Bank Executive Overview

**DRAFT / UNSIGNED / NON-EXECUTABLE**

## Purpose

The requested design allocates one approved EMP001 net salary between two delivery lanes:

1. Standard Bank current account ending in `5279`.
2. A verified EMP001 KoreCard/card-vault account.

## Executive Control

The allocation must satisfy:

$$
\text{bankAmount} + \text{cardAmount} = \text{approvedNetSalary}
$$

This prevents duplicate full-salary credits. Each lane receives independent authorization, idempotency, submission evidence, and final confirmation.

## Current Readiness

| Control | Current evidence |
|---|---|
| EMP001 bank destination | Operator supplied; masked in this pack; matches gated definition after comparison normalization |
| Salary and split amounts | Not supplied |
| Bank execution dispatcher | Not implemented for the EMP001 definition |
| Bank transport | Must pass live readiness before execution |
| Card readiness | Historical provisional attestation only; live issuer verification required |
| PNR and approvals | Must be current at execution time |
| Customer-visible finality | Withheld until independent bank/card confirmations |

## Decision Required

Before any execution, authorized humans must approve the salary calculation, pay period, statutory deductions, exact lane split, source funds, and both destination-evidence hashes. A separate parameter-bound RS256 envelope and exact confirmation phrase are required.

## Risk Position

- No internal token, ledger entry, generated PDF, or submission receipt proves fiat credit.
- Partial success must remain partial.
- An ambiguous response must not be retried automatically.
- This pack is not a payslip, payment instruction, proof of payment, or bank confirmation.

## Concise Conclusion

The dual-lane governance model is defined. Execution readiness is not established and no value moved.
