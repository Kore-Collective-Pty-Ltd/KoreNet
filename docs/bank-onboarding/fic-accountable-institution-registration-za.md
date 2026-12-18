# FIC Accountable Institution Registration — South Africa

Registration package under the Financial Intelligence Centre Act 38 of 2001
(FICA), required before Kore Collective Pty Ltd may lawfully operate the
payment services described in `KORE-ZA-SAMOS-ISO20022-DLT-PROD-003`. The
manifest's `customerDueDiligencePolicy` presumes an approved RMCP and FIC
registration.

Regulatory tracking: `config/certification/regulatory/fic-registration.application.json`.

This document is **prepared, not submitted**. Registration is completed on the
FIC's goAML portal by an authorised signatory. Fields marked
`[REQUIRED — OWNER]` must be completed before dispatch.

---

## 1. Registration basis

| Item | Detail |
|---|---|
| Registering entity | Kore Collective Pty Ltd |
| Registration number | 2020/118214/07 |
| FICA Schedule 1 category | Item 12 — institution effecting money transfers |
| Business activity | Electronic payment origination, transmission and settlement for domestic and cross-border ZAR and regional payments |
| Registration channel | FIC goAML portal (https://goweb.fic.gov.za) |
| Accountable institution reference | `[PENDING — assigned by FIC on registration]` |

## 2. Statutory obligations accepted

1. **Customer due diligence** — identify and verify customers per section 21
   read with FIC guidance; risk-based approach permitting reliance on verified
   bank KYC evidence only where the approved RMCP expressly permits it.
2. **RMCP** — board-approved Risk Management and Compliance Programme per
   section 42, covering risk assessment, CDD, screening, monitoring, record
   keeping, reporting and training.
3. **Record keeping** — five-year retention of CDD and transaction records.
4. **Reporting** — suspicious/unusual transaction reports (STR/SAR, s29), cash
   threshold reports (CTR, s28 — where applicable), terrorist property reports
   (TPR, s28A) via goAML.
5. **Sanctions screening** — UN Security Council lists and targeted financial
   sanctions obligations under the Protection of Constitutional Democracy
   Against Terrorist and Related Activities Act.
6. **Compliance officer** — designated money laundering compliance officer
   with documented mandate.
7. **Training** — ongoing employee AML/CFT awareness and role training.

## 3. goAML registration data

| Field | Value |
|---|---|
| Legal name | Kore Collective Pty Ltd |
| Trading name | KoreNet |
| Registration number | 2020/118214/07 |
| Income tax reference | 9043142281 |
| VAT number | N/A |
| Registered address | 169 Trichardts Street, Parkrand, Boksburg, 1459 |
| Principal place of business | 169 Trichardts Street, Parkrand, Boksburg, 1459 |
| Telephone / email | +27738555959 / bryan@korecollective.co.za |
| Website | korenet.cloud |
| Number of branches | 12 |
| SARS tax status | Tax clearance submitted (per owner declaration 2026-12-06) |

## 4. Governance (mandatory for goAML registration)

| Role | Name / Reference |
|---|---|
| Compliance officer (MLCO) | Thabiso Morrison Mokoena — ID/passport as per attached certified copy; thabiso@korenet.cloud; phone per application documents |
| Alternate compliance officer | Francis van Heerden (ID 8202060151085) — francis@korecollective.co.za, +27 607430003 |
| Senior management approver (RMCP) | Bryan Wayne Maiden, CEO |
| Director(s) — certified ID copies required | Bryan Wayne Maiden (ID 7506255091083, CEO) — sole director per CIPC COR14.3 |

## 5. Documents to upload with registration

- `[REQUIRED — OWNER]` Certified company registration documents (CIPC CoR14.3 / CoR39)
- `[REQUIRED — OWNER]` Certified ID/passport copies — all directors, compliance officer
- `[REQUIRED — OWNER]` Board-approved RMCP document (see §6 mapping)
- `[REQUIRED — OWNER]` Proof of business address
- `[REQUIRED — OWNER]` Organogram and beneficial-ownership declaration
- `[REQUIRED — OWNER]` Compliance officer appointment letter and mandate

## 6. RMCP sections — mapped to platform controls

| RMCP section | Platform control reference |
|---|---|
| Customer risk classification | `customerDueDiligencePolicy.koreControlsStillRequiredWhereApplicable` — `CUSTOMER_RISK_CLASSIFICATION` |
| Beneficial ownership | `...BENEFICIAL_OWNERSHIP` |
| Sanctions screening | `paymentReleasePolicy.preSubmissionRequirements.sanctionsScreening: PASS` |
| PEP / prominent persons | `customerDueDiligencePolicy` — `PEP_OR_PROMINENT_PERSON_CHECKS` |
| Transaction monitoring | `securityAndCompliance.transactionMonitoringRequired` |
| Source of funds / wealth | `paymentReleasePolicy.preSubmissionRequirements.sourceOfFundsWhereRequired: VERIFIED` |
| Ongoing due diligence | `customerDueDiligencePolicy` — `ONGOING_DUE_DILIGENCE` |
| Regulatory reporting | `customerDueDiligencePolicy` — `REGULATORY_REPORTING` |
| Record retention | `customerDueDiligencePolicy` — `RECORD_RETENTION`; `securityAndCompliance.auditLogImmutable` |
| Bank-evidence reuse policy | `customerDueDiligencePolicy.bankKycReliance` — permitted only where RMCP supports it; never discharges residual obligations |

## 7. Submission record

| Field | Value |
|---|---|
| Prepared | 2026-11-21 |
| Prepared by | KoreNet engineering (config-level) |
| Submitted via | `[PENDING — goAML]` |
| Submitted at | `[PENDING]` |
| FIC registration number | `[PENDING]` |
| RMCP board approval reference | `[PENDING]` |
