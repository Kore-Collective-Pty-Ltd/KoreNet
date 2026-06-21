# Subject Employee Schedule - SYLVESTER C JEWELL

**Employee ID:** `EMP-451950`  
**Email (from PayPack):** sylvester.c.jewell@korenet.cloud  

---

## Employment & salary (repository)

| Field | Value | Source |
| --- | --- | --- |
| Name | SYLVESTER C JEWELL | `artifacts/emergency_payroll/roster-new-employees.json` |
| Salary amount | ZAR 823,240.00 | `salary-import-latest.json` / roster |
| Pay period | 2026-06 | MT950 PayPack field `/PERIOD/2026-06` |
| Employer of record | KORE COLLECTIVE (PTY) LTD | PayPack MT950 narrative |

---

## Banking & routing

| Field | Value |
| --- | --- |
| Destination bank | First National Bank (FNB) |
| BIC | FIRNZAJJ |
| Account number | 62232481979 |
| Branch code | 210717 |
| Rail | SAMOS_RTGS (PASA / SAMOS clearing) |
| Source treasury | The 4one7 Movement NPO via FNB_ZAR_NOMFC_PRIMARY (FIRNZAJJ) |

---

## Settlement chronology (repository evidence only)

| Runbook | Date (UTC) | Status | Bank ACK | Notes |
| --- | --- | --- | --- | --- |
| `EPR-RB-20260619004730-3DB4C69A` | 2026-06-19 | REJECTED | (empty) | `payment_proof_pack.txt`: ZAR 823,240.00 [REJECTED]; fail gate PAYSHAP_PRODUCTION_BACKEND_UNAVAILABLE |
| `EPR-RB-20260619172300-681E3449` | 2026-06-19 | REJECTED | (empty) | `payment_record.json` status REJECTED |
| `EPR-RB-20260619210550-FE9A2917` | 2026-06-19 | SETTLED | CNF-40E5DB8C19 | `evidence_pack.json`; runbook execution_status BLOCKED |

**Relief sought:** Order directing FNB and corridor participants to credit ZAR 823,240.00 to account 62232481979, or alternatively directing respondents to release blocked SAMOS_RTGS payroll submission `PAYROLL-RTGS-EMP-451950` with immediate T+0 settlement confirmation.

---

## Annex references

- `evidence/customer-visible-go-live/emergency_payroll/EPR-RB-20260619004730-3DB4C69A/payments/SYLVESTER_C_JEWELL_EMP-451950/payment_record.json`
- `evidence/customer-visible-go-live/emergency_payroll/EPR-RB-20260619004730-3DB4C69A/payments/SYLVESTER_C_JEWELL_EMP-451950/MT950_Payroll_Statement_STAMPED_SEALED.json`
- `evidence/customer-visible-go-live/emergency_payroll/EPR-RB-20260619004730-3DB4C69A/payments/SYLVESTER_C_JEWELL_EMP-451950/MT910_Payroll_Credit_Confirmation_STAMPED_SEALED.json`
- `evidence/customer-visible-go-live/emergency_payroll/EPR-RB-20260619004730-3DB4C69A/payments/SYLVESTER_C_JEWELL_EMP-451950/EFT_Confirmation.json`
- `evidence/customer-visible-go-live/emergency_payroll/EPR-RB-20260619210550-FE9A2917/dispatch-batch-8752db910ac3.json` (bank_ack `CNF-40E5DB8C19`)
- `artifacts/payroll-audit-pack/20260618_payrun_202606_full/` - full audit trail folder `SYLVESTER_C_JEWELL_EMP-451950`

---

DRAFT FOR LEGAL REVIEW ONLY - NOT LEGAL ADVICE. This pack was auto-generated from KoreNet repository evidence artifacts. Counsel must verify all facts, amounts, bank acknowledgements, and jurisdictional requirements before court submission.
