# Callback Verification Log

> **Controlled document.** One record per payment instruction. Retain for 7 years linked to Payment Instruction ID. Callback must be completed BEFORE payment is released.

---

## 1. Payment Reference

| Field | Value |
| --- | --- |
| Payment Instruction ID | |
| Callback Log ID | CB- |
| Date of Callback | |
| Time of Callback (HH:MM, local + UTC offset) | |
| Callback Performed By (Full Name) | |
| Callback Performed By (Role Token — see DA policy) | |

---

## 2. Payment Details Being Verified

> The callback must confirm all fields below verbally with the beneficiary or authorised contact. Do NOT read the account number first — ask the contact to provide it independently.

| Field | Expected Value (from Payment Instruction) | Value Confirmed by Contact | Match? |
| --- | --- | --- | --- |
| Beneficiary Full Legal Name | | | ☐ Yes  ☐ No |
| Beneficiary Bank Name | | | ☐ Yes  ☐ No |
| Beneficiary Account Number | | | ☐ Yes  ☐ No |
| Payment Amount (ZAR) | | | ☐ Yes  ☐ No |
| Payment Reference / Description | | | ☐ Yes  ☐ No |
| Expected Value Date | | | ☐ Yes  ☐ No |

**Mismatch Detail (if any field is No):**

```
[Describe any mismatch — do not proceed if account number does not match]
```

---

## 3. Contact Used for Callback

> Must use a contact number or address sourced independently from the payment instruction (e.g., previously verified master file, public registry). Do NOT use a contact provided in the same communication as the payment request.

| Field | Value |
| --- | --- |
| Contact Full Name | |
| Contact Role / Relationship to Beneficiary | |
| Contact Source | ☐ Verified master file   ☐ Public registry   ☐ Prior authenticated correspondence   ☐ Other — document below |
| Contact Source Detail (if Other) | |
| Contact Phone / Email Used | |
| Date Contact Was Last Independently Verified | |
| Verified By (for contact source) | |

---

## 4. Callback Method

| Field | Value |
| --- | --- |
| Method Used | ☐ Phone call   ☐ Secure email   ☐ In-person   ☐ Authenticated portal message   ☐ Other |
| Method Detail (if Other) | |
| Call Recording Reference (if applicable) | |
| Duration of Callback (minutes) | |

---

## 5. Security Verification

> Confirm the contact's identity before disclosing or confirming any payment details.

| Check | Result |
| --- | --- |
| Pre-shared passphrase / code confirmed? | ☐ Yes   ☐ No   ☐ Not applicable — document reason |
| Identity confirmed via registered contact record? | ☐ Yes   ☐ No |
| Any unusual behaviour, pressure, or urgency noted? | ☐ No   ☐ Yes — describe below |

**Unusual Behaviour Detail (if yes):**

```
[Describe — consider escalating to Compliance if pressure or urgency is noted]
```

---

## 6. Callback Result

| Result | Selected |
| --- | --- |
| ☐ CONFIRMED — All payment details verified, no mismatches, no security concerns | |
| ☐ PARTIAL — One or more non-critical fields unconfirmed — document and escalate | |
| ☐ FAILED — Account number mismatch, identity not confirmed, or contact unavailable | |
| ☐ SUSPICIOUS — Pressure, script reading, refusal to confirm independently, or impersonation risk | |

**Result Notes:**

```
[Enter any supporting detail]
```

> **Rule:** A result of FAILED or SUSPICIOUS must immediately set the payment to HOLD. The payment must not be released. Escalate to Treasury Operations Manager and Chief Compliance Officer.

---

## 7. Escalation (complete only if PARTIAL, FAILED, or SUSPICIOUS)

| Field | Value |
| --- | --- |
| Escalation Reference | ESC- |
| Escalated To (Name + Role) | |
| Date / Time of Escalation | |
| Resolution | ☐ Payment cancelled   ☐ Payment held pending re-verification   ☐ Proceeded with documented conditions |
| Resolution Approved By (Name + Role) | |
| Resolution Date / Time | |

---

## 8. Callback Officer Sign-Off

| Field | Value |
| --- | --- |
| Full Name | |
| Role Token | |
| Date | |
| Signature / Digital Approval Reference | |

---

## 9. Checker Review

> Checker must confirm that callback was performed using an independently sourced contact, all critical fields matched, and the result supports release.

| Field | Value |
| --- | --- |
| Checker Full Name | |
| Checker Role Token | |
| Checker Review Date / Time | |
| Checker Decision | ☐ Callback evidence accepted   ☐ Callback inadequate — return for re-verification |
| Checker Notes | |
| Checker Signature / Digital Approval Reference | |

---

## Related Documents

- [AML / Sanctions Screening Record](AML-Sanctions-Screening-Record.md)
- [Delegated Authority Policy (Production)](Delegated-Authority-Policy-Production.md)
- [Approval Form (Locked)](High-Value-Payment-Approval-Form-Locked.md)
- [Standard Operating Procedure](High-Value-Payment-SOP.md)
- [Quick Approver Checklist](High-Value-Payment-Quick-Checklist.md)
