# Risk Management and Compliance Programme (RMCP)

**Kore Collective Pty Ltd** (registration 2020/118214/07), trading as **KoreNet**
Document class: Board-approved RMCP per section 42 of the Financial Intelligence
Centre Act 38 of 2001 (FICA), as amended.
Version 1.0 — prepared 2026-12-05 for board approval.

---

## 1. Purpose and scope

This RMCP documents how Kore Collective Pty Ltd identifies, assesses, monitors,
mitigates and manages money laundering, terrorist financing and proliferation
financing risk across its business of electronic payment origination,
transmission and settlement for domestic and cross-border ZAR and regional
payments (FICA Schedule 1, Item 12 — institution effecting money transfers).

This programme applies to all directors, employees, contractors and platform
operations of the company.

## 2. Governance and responsibility

| Role | Holder | Responsibility |
|---|---|---|
| Board / senior management approver | Bryan Wayne Maiden, CEO | Approval, oversight and annual review of this RMCP |
| Money Laundering Compliance Officer (MLCO) | Thabiso Morrison Mokoena (SA ID 6307215612089, +27 83 874 8148) | Day-to-day compliance operation, reporting to FIC via goAML, training coordination, first-line decisions on STR/CTR/TPR filing |
| Alternate compliance officer | Francis Hendrika van Heerden (SA ID 8202060151085, +27 60 743 0003) | Full MLCO authority during absence or unavailability of the MLCO |

## 3. Risk assessment

The company assesses risk per customer, product, channel and geography:

- **Customer risk classification** — every customer assigned low / medium / high
  risk at onboarding using verified identity, beneficial-ownership structure,
  source of funds/wealth, PEP status and geographic exposure. High-risk
  customers require senior management approval and enhanced monitoring.
- **Product/channel risk** — electronic payment origination, instant payments
  (PayShap), EFT, cross-border settlement corridors; cross-border and
  non-face-to-face channels rated inherently higher risk.
- **Geographic risk** — corridors against FATF grey/black lists and UN sanctions.

Platform control mapping: `customerDueDiligencePolicy.koreControlsStillRequiredWhereApplicable`
— CUSTOMER_RISK_CLASSIFICATION; manifest `kore-za-samos-iso20022-dlt-prod-003`.

## 4. Customer due diligence (section 21)

1. Identify and verify every customer before effecting a transaction:
   natural persons — full name, SA identity number or passport, date of birth;
   juristic persons — registration number, registered name, address, directors.
2. Beneficial ownership — identify and verify natural persons owning or
   controlling 25%+ or exercising control. Platform control: BENEFICIAL_OWNERSHIP.
3. Purpose and intended nature of the business relationship recorded.
4. Source of funds/wealth verified where risk requires. Platform control:
   `paymentReleasePolicy.preSubmissionRequirements.sourceOfFundsWhereRequired: VERIFIED`.
5. Reliance on verified bank KYC evidence permitted ONLY where this RMCP
   expressly allows it and residual obligations are discharged; reliance never
   transfers accountability. Policy: `customerDueDiligencePolicy.bankKycReliance`.

## 5. Sanctions and PEP screening

- Screening against UN Security Council consolidated lists and targeted
  financial sanctions (POCDATARA) at onboarding, before payment release, and
  on list updates. Platform control:
  `paymentReleasePolicy.preSubmissionRequirements.sanctionsScreening: PASS`.
- PEP / prominent influential person identification at onboarding; senior
  approval + enhanced monitoring where positive. Control: PEP_OR_PROMINENT_PERSON_CHECKS.
- True matches: transaction frozen, MLCO notified, TPR filed where required.

## 6. Transaction monitoring

- Ongoing monitoring for unusual or suspicious patterns: structuring, round-trip
  flows, mismatched counterparties, velocity anomalies, dormancy spikes.
  Platform control: `securityAndCompliance.transactionMonitoringRequired`.
- Ongoing due diligence keeps customer information current. Control: ONGOING_DUE_DILIGENCE.
- Alerts reviewed by the MLCO within 2 business days; documented disposition.

## 7. Reporting obligations

The MLCO files via the FIC goAML portal (goweb.fic.gov.za):

| Report | Trigger | Statutory basis |
|---|---|---|
| STR/SAR | Suspicious or unusual transaction or activity, no minimum threshold | FICA s29 |
| CTR | Cash transactions above the prescribed threshold | FICA s28 |
| TPR | Terrorist property or sanctions match | FICA s28A |

Control: `customerDueDiligencePolicy` — REGULATORY_REPORTING.

## 8. Record keeping

- CDD records, transaction records and reports retained **five years** after
  relationship end or transaction completion. Control: RECORD_RETENTION.
- Immutable audit logging on all platform financial events.
  Control: `securityAndCompliance.auditLogImmutable`.

## 9. Training

- MLCO and all staff with customer or transaction contact receive AML/CFT
  induction and annual refresher training; completion recorded.

## 10. Review

- This RMCP is reviewed annually, or upon material regulatory, product or
  structural change. Reviewer: MLCO; approver: CEO/board.

---

## Board approval

Approved and adopted by the board of Kore Collective Pty Ltd:

| | Signature | Date |
|---|---|---|
| **Bryan Wayne Maiden**, Chief Executive Officer | ______________________ | ____________ |
| **Thabiso Morrison Mokoena**, MLCO (reviewed) | ______________________ | ____________ |

Board approval reference: RMCP-2026-12-v1.0
