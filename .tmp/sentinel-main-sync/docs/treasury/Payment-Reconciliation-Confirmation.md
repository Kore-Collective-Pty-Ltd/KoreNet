# Payment Reconciliation Confirmation

> **Controlled document.** One record per released payment instruction. Complete after settlement confirmation is received. Retain for 7 years linked to Payment Instruction ID.

---

## 1. Payment Reference

| Field | Value |
| --- | --- |
| Payment Instruction ID | |
| Reconciliation Record ID | REC- |
| Reconciliation Date | |
| Reconciliation Performed By (Full Name) | |
| Reconciliation Performed By (Role Token) | |

---

## 2. Released Payment Details

| Field | Value as Approved on Form | Value on Bank Statement / Settlement Advice |
| --- | --- | --- |
| Beneficiary Full Legal Name | | |
| Beneficiary Account Number | | |
| Payment Amount (ZAR) | | |
| Value Date | | |
| Payment Reference / Description | | |
| Debit Account | | |
| Bank Transaction Reference | | |

**All fields match?** ☐ Yes — proceed to Section 3   ☐ No — complete mismatch log below

### Mismatch Log (complete if any field does not match)

| Field | Approved Value | Settled Value | Discrepancy Detail |
| --- | --- | --- | --- |
| | | | |
| | | | |

---

## 3. Settlement Confirmation

| Field | Value |
| --- | --- |
| Settlement Status | ☐ Settled   ☐ Pending   ☐ Returned   ☐ Failed |
| Settlement Timestamp | |
| Bank Settlement Reference | |
| Settlement Advice Attached? | ☐ Yes — reference: |
| Nostro / Interbank Confirmation Received? | ☐ Yes   ☐ No   ☐ N/A |

---

## 4. Ledger / Accounting Confirmation

| Field | Value |
| --- | --- |
| General Ledger Entry Reference | |
| GL Account Debited | |
| GL Account Credited | |
| Posting Date | |
| Posted By (Full Name) | |
| GL Reconciliation Status | ☐ Matched   ☐ Unmatched — escalate |

---

## 5. Outstanding Actions (complete if settlement is Returned, Failed, or GL is Unmatched)

| # | Action Required | Responsible Party | Due Date | Closed Date |
| --- | --- | --- | --- | --- |
| 1 | | | | |
| 2 | | | | |

**Escalation Required?** ☐ No   ☐ Yes — escalate to Treasury Operations Manager. Reference: ESC-

---

## 6. Control Evidence Summary

Confirm that all required control documents are linked to this payment instruction and retained:

| Document | Completed? | Record ID |
| --- | --- | --- |
| Approval Form (Locked) | ☐ Yes  ☐ No | |
| AML / Sanctions Screening Record | ☐ Yes  ☐ No | SR- |
| Callback Verification Log | ☐ Yes  ☐ No | CB- |
| Quick Approver Checklist | ☐ Yes  ☐ No | |
| Delegated Authority Band Applied | B1 / B2 / B3 / B3-X / B4 | |
| All Approver Sign-Offs Retained | ☐ Yes  ☐ No | |

---

## 7. Reconciliation Officer Sign-Off

| Field | Value |
| --- | --- |
| Full Name | |
| Role Token | |
| Reconciliation Outcome | ☐ Clean — all fields matched, settlement confirmed, GL posted   ☐ Exception raised — see Section 5 |
| Date | |
| Signature / Digital Approval Reference | |

---

## 8. Checker Review

> Checker must independently confirm that settlement advice matches the approved instruction and that all control documents are present.

| Field | Value |
| --- | --- |
| Checker Full Name | |
| Checker Role Token | |
| Checker Review Date | |
| Checker Decision | ☐ Reconciliation accepted   ☐ Exception — return for investigation |
| Checker Notes | |
| Checker Signature / Digital Approval Reference | |

---

## Related Documents

- [Approval Form (Locked)](High-Value-Payment-Approval-Form-Locked.md)
- [AML / Sanctions Screening Record](AML-Sanctions-Screening-Record.md)
- [Callback Verification Log](Callback-Verification-Log.md)
- [Quick Approver Checklist](High-Value-Payment-Quick-Checklist.md)
- [Delegated Authority Policy (Production)](Delegated-Authority-Policy-Production.md)
- [Standard Operating Procedure](High-Value-Payment-SOP.md)
- [Treasury Index](README.md)
