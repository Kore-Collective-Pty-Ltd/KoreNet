# AML / Sanctions / PEP Screening Record

> **Controlled document.** One record per payment instruction. Retain for 7 years linked to Payment Instruction ID.

---

## 1. Payment Reference

| Field | Value |
| --- | --- |
| Payment Instruction ID | |
| Screening Record ID | SR- |
| Date of Screening | |
| Time of Screening (HH:MM, local + UTC offset) | |
| Screened By (Full Name) | |
| Screened By (Role Token — see DA policy) | |

---

## 2. Beneficiary Details Screened

| Field | Value |
| --- | --- |
| Beneficiary Full Legal Name | |
| Beneficiary ID / Registration Number | |
| Beneficiary Country of Residence / Incorporation | |
| Beneficiary Bank Name | |
| Beneficiary Bank Country | |
| Beneficiary Account Number | |
| Ultimate Beneficial Owner (if applicable) | |
| Ordering Party (if different from initiator) | |

---

## 3. Screening Engines Used

List every system or database consulted. At least one must be an approved enterprise AML/sanctions platform.

| # | System / Database | Version / Date | Query Reference / Run ID |
| --- | --- | --- | --- |
| 1 | | | |
| 2 | | | |
| 3 | | | |

---

## 4. Sanctions Screening Result

| Check | Result | Match Detail (if any) | Disposition |
| --- | --- | --- | --- |
| UN Consolidated Sanctions List | ☐ Clear  ☐ Match  ☐ Possible Match | | |
| OFAC SDN List | ☐ Clear  ☐ Match  ☐ Possible Match | | |
| EU Consolidated Sanctions | ☐ Clear  ☐ Match  ☐ Possible Match | | |
| HM Treasury UK Sanctions | ☐ Clear  ☐ Match  ☐ Possible Match | | |
| SARB / FIC (South Africa) | ☐ Clear  ☐ Match  ☐ Possible Match | | |
| Internal Watchlist | ☐ Clear  ☐ Match  ☐ Possible Match | | |

**Overall Sanctions Result:** ☐ Clear — proceed   ☐ HOLD — escalate to Compliance

---

## 5. AML Risk Assessment

| Field | Value |
| --- | --- |
| Transaction Risk Rating | ☐ Low   ☐ Medium   ☐ High |
| Basis for Rating | |
| Unusual Pattern Detected? | ☐ No   ☐ Yes — describe below |
| Unusual Pattern Description (if yes) | |
| Source of Funds Verified? | ☐ Yes   ☐ No   ☐ Not required for this band |
| Source of Funds Evidence Reference | |

**Overall AML Result:** ☐ Clear — proceed   ☐ HOLD — escalate to Compliance

---

## 6. PEP (Politically Exposed Person) Check

| Field | Value |
| --- | --- |
| Beneficiary is PEP or PEP-associated? | ☐ No   ☐ Yes   ☐ Uncertain |
| PEP Category (if yes) | ☐ Foreign PEP   ☐ Domestic PEP   ☐ International Organisation PEP   ☐ Family/Close Associate |
| Enhanced Due Diligence Performed? | ☐ Yes   ☐ No   ☐ N/A |
| EDD Evidence Reference | |

**Overall PEP Result:** ☐ Clear — proceed   ☐ HOLD — escalate to Compliance

---

## 7. Adverse Media Check

| Field | Value |
| --- | --- |
| Adverse Media Search Performed? | ☐ Yes   ☐ No (document waiver reason if no) |
| Adverse Media Source(s) | |
| Adverse Media Finding | ☐ None   ☐ Material finding — detail below |
| Material Finding Detail | |

---

## 8. Overall Screening Decision

> Complete only after all sections above are filled.

| Decision | Selected |
| --- | --- |
| ☐ ALL CLEAR — No matches, no holds, payment may proceed to approval chain | |
| ☐ HOLD — One or more checks require escalation to Chief Compliance Officer | |
| ☐ REJECT — Confirmed sanctions/AML match — payment must not proceed | |

**Decision Rationale:**

```
[Enter concise rationale — include all check results that informed this decision]
```

---

## 9. Escalation (complete only if HOLD or REJECT)

| Field | Value |
| --- | --- |
| Escalation Reference | ESC- |
| Escalated To (Name + Role) | |
| Date / Time of Escalation | |
| CCO Acknowledgement Reference | |
| CCO Decision | ☐ Proceed with conditions   ☐ Reject   ☐ Refer to FIC/regulator |
| CCO Decision Date / Time | |
| Conditions Imposed (if any) | |

---

## 10. Screening Officer Sign-Off

| Field | Value |
| --- | --- |
| Full Name | |
| Role Token | |
| Date | |
| Signature / Digital Approval Reference | |

---

## 11. Checker Review

> The Checker must independently verify that screening was performed, results are documented, and the decision is supported by the evidence recorded above.

| Field | Value |
| --- | --- |
| Checker Full Name | |
| Checker Role Token | |
| Checker Review Date / Time | |
| Checker Decision | ☐ Screening evidence accepted   ☐ Screening inadequate — return to screener |
| Checker Notes | |
| Checker Signature / Digital Approval Reference | |

---

## Related Documents

- [Delegated Authority Policy (Production)](Delegated-Authority-Policy-Production.md)
- [Approval Form (Locked)](High-Value-Payment-Approval-Form-Locked.md)
- [Callback Verification Log](Callback-Verification-Log.md)
- [Standard Operating Procedure](High-Value-Payment-SOP.md)
- [Quick Approver Checklist](High-Value-Payment-Quick-Checklist.md)
