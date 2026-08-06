---
title: EMP001 Card and Bank Technical Implementation Guide
status: DRAFT_UNSIGNED_NON_EXECUTABLE
classification: INTERNAL_TECHNICAL
employeeId: EMP-001
lastReviewedUtc: 2026-08-06T00:00:00Z
---

# EMP001 Card and Bank Technical Implementation Guide

**DRAFT / UNSIGNED / NON-EXECUTABLE**

## Scope and Data Examined

This guide defines the fail-closed integration contract for allocating one approved EMP001 net salary between a Standard Bank account lane and a KoreCard/card-vault lane.

## Data Limitations and Quality Issues

- No approved net salary, pay period, statutory calculation, or lane allocation was supplied.
- Full bank account data is excluded from this document. The operator supplied an account ending in `5279`.
- Card references in the historical readiness artifact are provisional and are not accepted as current issuer evidence.
- No reviewed payment dispatcher is bound to the EMP001 execution definition.

## Verified Interface Facts

- Existing payroll definition: `RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001`.
- Verification-only definition: `RB-EMP001-JAN-PAYROLL-VERIFY-001`.
- Emergency final payroll route choices include `KOREID` and `ACCOUNT`, funded from the cards vault, but its handler validates and plans only.
- Standard Bank BIC supplied by the operator: `SBZAZAJJ`.
- Bank account comparison matched the existing EMP001 destination after removing spaces only for comparison.

## Allocation Contract

All monetary values must be exact decimals:

$$
\text{bankAmount} + \text{cardAmount} = \text{approvedNetSalary}
$$

- `bankAmount >= 0`
- `cardAmount >= 0`
- At least one lane must be non-zero.
- Idempotency keys must include employee ID, pay period, lane, and obligation hash.
- A successful lane must not cause the other lane to replay.

## Integration Flow

```mermaid
sequenceDiagram
    participant O as Human Operator
    participant R as Runbook Executor
    participant P as PNR
    participant B as Standard Bank Adapter
    participant C as Card/Vault Adapter
    participant E as EventBus
    O->>R: Signed allocation + exact confirmation
    R->>P: Preflight
    P-->>R: Armed and kill switch clear
    par Bank lane when bankAmount > 0
      R->>B: Idempotent instruction
      B-->>R: Bank-owned receipt or error
    and Card lane when cardAmount > 0
      R->>C: Idempotent load request
      C-->>R: Issuer-owned receipt or error
    end
    R->>E: Correlated audit events
```

## Required Parameters

- `employeeId = EMP-001`
- `payPeriod`
- `approvedNetSalary`
- `bankAmount`
- `cardAmount`
- `currency = ZAR`
- `bankAccountEvidenceSha256`
- `cardIssuerEvidenceSha256`
- `payrollCalculationSha256`
- `approvalTicket`
- `executionIntentObject`
- fresh UETR/message identifiers for the bank lane
- independent idempotency key per lane

## Response Rules

- Bank HTTP acceptance is `SUBMITTED`, never credited or settled.
- Card adapter acceptance is `LOAD_REQUESTED`, never available or spent.
- Bank finality requires bank-originated credit advice or statement evidence.
- Card finality requires issuer-originated load confirmation and balance evidence.
- Partial success remains partial; never synthesize the failed lane.
- Ambiguous transport results are `UNKNOWN` and require status inquiry, never automatic resend.

## Event and Error Fan-Out

Every event must carry `correlationId`, `causationId`, `timestampUtc`, `eventType`, employee ID, pay period, lane, and execution mode. Payment errors route to `korenet-payment-errors`; settlement/reconciliation errors route to `korenet-settlement-errors`; infrastructure failures route to `korenet-infrastructure-errors`. Teams alerts are operational notifications, not approval evidence.

## Security and Deployment Gates

- Key Vault and Workload Identity only; no embedded credentials.
- PNR Armed and kill switch clear.
- Parameter-bound RS256 approval envelope.
- Reviewed executor dispatcher and tests for duplicate, partial, ambiguous, and rollback behavior.
- Live bank endpoint and transport admission.
- Live card issuer, cardholder binding, vault pairing, and limit verification.

## Concise Conclusion

The dual-lane contract is specified, but no executable adapter or approved allocation exists. No payment or card load was performed.
