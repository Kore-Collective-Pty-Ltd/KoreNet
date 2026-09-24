# Delegated Authority Policy Template (High-Value Payments)

## Document Control
- Policy ID: DA-HVP-001
- Version:
- Effective Date:
- Approved By:
- Policy Owner:
- Next Review Date:

## Purpose
Define binding approval authority limits, segregation-of-duties requirements, and escalation controls for high-value payments.

## Scope
Applies to all outgoing treasury payments that require maker-checker-releaser controls.

## Role Definitions
- Maker: Captures and submits payment instructions.
- Checker: Independently verifies details and control evidence.
- Final Releaser: Approves release within delegated authority.
- Compliance Reviewer: Reviews escalations, exceptions, and overrides.
- Treasury Head: Accountable escalation authority for high-risk cases.

## Delegated Authority Register
Replace placeholder titles with your approved internal role titles.

| Band ID | Amount Range (ZAR) | Minimum Approvers | Mandatory Roles | Authorized Job Titles | Compliance Sign-Off |
| --- | --- | --- | --- | --- | --- |
| B1 | 0 to 1,000,000 | 2 | Maker, Checker | Title A, Title B | No |
| B2 | 1,000,001 to 10,000,000 | 3 | Maker, Checker, Final Releaser | Title C, Title D | No |
| B3 | 10,000,001 to 50,000,000 | 3 | Maker, Checker, Final Releaser | Title E, Title F | Conditional |
| B4 | Above 50,000,000 | 4 | Maker, Checker, Final Releaser, Compliance Reviewer | Title G, Title H | Yes |

## Segregation of Duties
1. One person may not hold more than one approval role on the same transaction.
2. Maker cannot act as checker, releaser, or compliance reviewer.
3. Checker cannot act as maker or releaser on the same transaction.
4. Final releaser must be independent of initiation and verification.

## Mandatory Hold Conditions
Set transaction status to HOLD immediately if any condition is true:
- AML, sanctions, or PEP check is failed or incomplete.
- Beneficiary details change on payment day without enhanced approval.
- Callback verification is failed, incomplete, or not performed via pre-registered contact.
- Authority mismatch between transaction band and releaser title.
- Open fraud alert, unresolved reconciliation block, or system control exception.

## Escalation Path
1. Checker raises HOLD with reason code.
2. Treasury Head reviews and determines proceed or cancel.
3. Compliance Reviewer must sign before any override decision.
4. Override decisions require written rationale and retained evidence.

## Override Governance
- Emergency overrides are allowed only under documented business continuity criteria.
- Every override must include:
  - Incident or business continuity reference
  - Named approving authority
  - Expiry time for override
  - Post-incident review owner and due date

## Record Retention
- Retain all approval, screening, callback, and reconciliation records per policy and regulatory minimums.
- Link records to payment ID and reconciliation entry ID.

## Policy Exceptions Log
- Exception ID:
- Date/Time:
- Transaction ID:
- Exception Type:
- Approved By:
- Expiry:
- Corrective Action Owner:
- Closure Date:
