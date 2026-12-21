# Delegated Authority Policy — High-Value Payments (Production)

## Document Control

| Field | Value |
| --- | --- |
| Policy ID | DA-HVP-001-PROD |
| Version | 1.0 |
| Effective Date | 2026-04-27 |
| Approved By | Chief Financial Officer |
| Policy Owner | Head of Treasury Operations |
| Next Review Date | 2027-04-27 |

---

## Purpose

Define binding approval authority limits, segregation-of-duties requirements, and escalation controls for all outgoing high-value treasury payments. No payment above R 500,000 may be released without the approval chain specified in this document.

---

## Scope

Applies to all outgoing treasury payments requiring maker-checker-releaser controls, regardless of currency or settlement rail, initiated through any system or manual channel.

---

## Role Definitions

| Role Token | Role Title | Responsibility |
| --- | --- | --- |
| MAKER | Treasury Payments Officer | Captures, validates, and submits payment instructions. Cannot approve own submissions. |
| CHECKER | Senior Treasury Analyst | Independently verifies beneficiary details, AML/sanctions status, callback evidence, and control documentation. |
| RELEASER-1 | Treasury Operations Manager | First-level release authority. Approves transactions in bands B1–B2 as final releaser. |
| RELEASER-2 | Head of Treasury Operations | Senior release authority. Required as final releaser for bands B3–B4. |
| COMPLIANCE | Chief Compliance Officer (or delegate) | Mandatory sign-off on B3 conditional cases and all B4 transactions. Sole authority to approve overrides. |
| CFO | Chief Financial Officer | Ultimate escalation authority. Required co-approver on all transactions above R 50,000,000. |

---

## Delegated Authority Register

| Band ID | Amount Range (ZAR) | Min. Approvers | Mandatory Roles | Authorized Releasers | Compliance Sign-Off |
| --- | --- | --- | --- | --- | --- |
| B1 | R 0 – R 1,000,000 | 2 | MAKER + CHECKER | RELEASER-1 (Treasury Operations Manager) | Not required |
| B2 | R 1,000,001 – R 10,000,000 | 3 | MAKER + CHECKER + RELEASER-1 | RELEASER-1 (Treasury Operations Manager) | Not required |
| B3 | R 10,000,001 – R 25,000,000 | 3 | MAKER + CHECKER + RELEASER-2 | RELEASER-2 (Head of Treasury Operations) | Conditional — required if beneficiary is new, account changed within 30 days, or AML alert raised |
| B3-X | R 25,000,001 – R 50,000,000 | 4 | MAKER + CHECKER + RELEASER-2 + COMPLIANCE | RELEASER-2 + COMPLIANCE | Always required |
| B4 | Above R 50,000,000 | 4 | MAKER + CHECKER + RELEASER-2 + COMPLIANCE + CFO | RELEASER-2 + COMPLIANCE + CFO | Always required — CFO must co-sign |

> **Note:** A single individual may hold only one role token per transaction. No exceptions.

---

## Segregation of Duties Rules

1. MAKER may not act as CHECKER, RELEASER-1, RELEASER-2, COMPLIANCE, or CFO on the same transaction.
2. CHECKER may not act as MAKER, RELEASER-1, RELEASER-2, COMPLIANCE, or CFO on the same transaction.
3. RELEASER-1 and RELEASER-2 are mutually exclusive on a single approval chain — one individual cannot hold both titles.
4. COMPLIANCE and CFO must be organizationally independent from Treasury Operations.
5. If any required approver is absent or unavailable, authority does not automatically delegate downward — the next available named authority in the same role must be identified and documented.

---

## Mandatory Hold Conditions

Set the transaction status to **HOLD** immediately and do not release if any of the following is true:

| # | Condition | Action |
| --- | --- | --- |
| H1 | AML, sanctions, or PEP screening not completed or returned a match | HOLD — escalate to COMPLIANCE |
| H2 | Beneficiary bank account number changed within the last 30 calendar days | HOLD — callback required via pre-registered contact + RELEASER-2 approval |
| H3 | Callback verification not performed or failed | HOLD — do not release until callback confirmed and documented |
| H4 | Transaction band vs. releaser authority mismatch | HOLD — escalate to Head of Treasury Operations |
| H5 | Open fraud alert or unresolved reconciliation exception exists for payee | HOLD — escalate to COMPLIANCE |
| H6 | System control exception logged against the payment instruction | HOLD — escalate to Treasury Operations Manager |
| H7 | Approver appears on internal or external sanctions/conflict-of-interest register | HOLD — replace approver and re-approve from start |

---

## Escalation Path

```
HOLD raised
    └─ CHECKER documents reason code and notifies Treasury Operations Manager
           └─ Treasury Operations Manager reviews within 2 business hours
                  └─ If proceed: Head of Treasury Operations confirms override justification
                         └─ Chief Compliance Officer signs before any release
                                └─ CFO co-signs if transaction is B3-X or B4
```

All escalation decisions must be documented with:
- Named decision-maker and role token
- Timestamp
- Reason code reference
- Supporting evidence reference

---

## Override Governance

Emergency overrides are permitted **only** under documented business continuity criteria formally approved by the CFO.

Every override record must include:

| Field | Description |
| --- | --- |
| Override ID | System-generated reference |
| Incident / BCP Reference | Linked BCP or incident ticket ID |
| Transaction ID | Payment instruction ID |
| Approving Authority | Named individual + role token |
| Override Expiry | Date/time after which override is void |
| Post-Incident Review Owner | Named individual responsible for closure review |
| Review Due Date | Not later than 5 business days after override expiry |

---

## Record Retention

- All approval, screening, callback, and reconciliation records must be retained for **7 years** from transaction date, or as required by applicable regulation if longer.
- Records must be linked to the payment instruction ID and the reconciliation entry ID.
- Records must be stored in a tamper-evident audit log accessible to internal audit and the Chief Compliance Officer.

---

## Policy Exceptions Log Template

| Field | Value |
| --- | --- |
| Exception ID | |
| Date / Time | |
| Transaction ID | |
| Exception Type | |
| Approved By (Name + Role) | |
| Override Expiry | |
| Corrective Action Owner | |
| Closure Date | |
| Post-Closure Review Outcome | |

---

## Related Documents

- [Standard Operating Procedure — High-Value Payments](High-Value-Payment-SOP.md)
- [Approval Form (Production)](High-Value-Payment-Approval-Form-Locked.md)
- [Quick Approver Checklist](High-Value-Payment-Quick-Checklist.md)
- [Training Example](High-Value-Payment-Training-Example.md)
- [Treasury Index](README.md)
- [Sovereign Liquidity Pack](sovereign-liquidity/SYSTEM_OVERVIEW.md)
