---
title: EMP001 Standard Bank Salary Operations Runbook
status: DRAFT_UNSIGNED_NON_EXECUTABLE
classification: INTERNAL_OPERATIONS
employeeId: EMP-001
executionRunbook: RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001
verificationRunbook: RB-EMP001-JAN-PAYROLL-VERIFY-001
lastReviewedUtc: 2026-08-06T00:00:00Z
---

# EMP001 Standard Bank Salary Operations Runbook

**DRAFT / UNSIGNED / NON-EXECUTABLE**

## Scope and Data Examined

This runbook covers a proposed salary allocation for EMP-001, MR BRYAN BW MAIDEN, between a Standard Bank current account and a KoreCard/card-vault lane. Sources are the operator-supplied account details dated 2026-08-06, `config/runbooks/rb-emp001-january-payroll-stdbank-treasury-001.yaml`, `config/runbooks/rb-emergency-payrun-final-001.yaml`, and the historical virtual-card readiness attestation.

## Data Limitations and Quality Issues

- Salary amount, pay period, PAYE amount, approval ticket, KoreID, UETR, and execution date were not supplied.
- Bank/card allocation amounts were not supplied. The two lanes must never each receive the full salary.
- The full account number is intentionally omitted from this document. The supplied account ends in `5279`.
- The supplied branch code is `8105`. Any bank-required zero-padding must be independently confirmed; this document does not alter it.
- This document is not a pain.001 instruction, proof of payment, bank confirmation, payslip, or approval.

## Verified Findings

- Bank: Standard Bank.
- Branch: SANDTON CITY.
- Account holder: MR BRYAN BW MAIDEN.
- Account type: CURRENT.
- SWIFT/BIC: SBZAZAJJ.
- Supplied account number, after removing spaces solely for comparison, matches the EMP001 destination account in the existing gated definition.
- The execution runbook is registration-only and has no reviewed dispatcher. The verification runbook cannot move money.
- A historical EMP001 card-readiness record exists, but its references are provisional and must be revalidated against the live card issuer and vault before use.

## Operating Sequence

```mermaid
flowchart TD
    A[Receive payroll calculation and approvals] --> B[Validate EMP001 identity and compliance]
    B --> C[Validate Standard Bank account through approved bank evidence]
    C --> D[Confirm PNR armed and kill switch clear]
    D --> E[Human dual-control approval — mandatory: money movement, two signers]
    E --> F{Approved allocation}
    F -->|Bank amount| G[Submit once through reviewed bank adapter]
    F -->|Card amount| H[Load verified EMP001 card through reviewed card adapter]
    G --> I[Wait for independent bank credit confirmation — mandatory: external evidence, not a workaround]
    H --> J[Wait for issuer load confirmation — mandatory: external evidence, not a workaround]
    I --> K[Reconcile both lanes]
    J --> K
    K --> L[Release only independently confirmed amounts]
```

1. Obtain the signed payroll calculation and pay-period record. *(mandatory:
   signed source document — role: payroll approver; resume automation: never.)*
2. Confirm KYC is VERIFIED and sanctions screening is CLEAR.
3. Validate account ownership using current Standard Bank evidence through a controlled channel.
   *(mandatory: independent bank-channel evidence — role: operator via the
   controlled channel; resume automation: only on a verified bank feed.)*
4. Confirm source treasury settled funds without using internal token balances as fiat evidence.
5. Generate fresh RFC 4122 UETR, message ID, and end-to-end ID.
6. Record `approvedNetSalary`, `bankAmount`, and `cardAmount` as exact decimals. Require `bankAmount + cardAmount = approvedNetSalary`.
7. Revalidate the live EMP001 card, cardholder binding, vault pairing, limits, and issuer readiness. Provisional references are insufficient.
8. Obtain the parameter-bound RS256 approval envelope and exact human confirmation phrase.
   *(mandatory: AGENTS.md money-movement gate — dual-control + envelope + phrase;
   role: two authorized signers + operator; resume automation: never.)*
9. Run PNR preflight. Abort unless state is Armed and the kill switch is clear.
10. Submit each non-zero lane once. Never automatically retry an ambiguous timeout or 5xx.
11. Treat a bank receipt as SUBMITTED and a card request as REQUESTED until independent confirmations arrive.
12. Set customer-visible status per lane only for independently confirmed amounts.

## Fail-Closed Conditions

- Missing or conflicting salary amount, account evidence, payroll record, or approval.
- Execution runbook remains disabled or lacks a reviewed dispatcher.
- Standard Bank API or transport admission is unavailable.
- PNR is not Armed, kill switch is active, or approval envelope validation fails.
- Duplicate pay-period obligation or reused UETR/message identifiers.
- Bank and card allocations do not sum exactly to approved net salary, or either allocation is negative.
- Card/vault identity is provisional, stale, unpaired, over limit, or not issuer-confirmed.
- No independent Standard Bank credit confirmation.

## Evidence Checklist

- Payroll calculation and signed approval.
- Employee and beneficiary KYC/sanctions evidence.
- Controlled bank-account ownership evidence.
- Source-funds evidence.
- pain.001 hash and submission receipt, when available.
- pain.002 or equivalent bank status.
- MT940, camt.054, or bank credit advice confirming the actual credit.
- Honest reconciliation and immutable audit event correlation IDs.

## Concise Conclusion

EMP001 account routing is consistent with the existing gated definition, but execution is not authorized or technically enabled. No payment was sent.
