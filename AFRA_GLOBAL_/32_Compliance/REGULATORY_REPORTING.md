# Regulatory Reporting and Inspection Procedure

| Field | Value |
|---|---|
| Title | Regulatory Reporting and Inspection Procedure |
| Document ID | AFRA-32-REGULATORY-REPORTING |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - no filing, submission or regulator approval |
| Prepared | 2026-09-08 |
| Owner | Chief Compliance Officer |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4, 3, 4.8, 5.2 and 7 |

## PURPOSE

Specify source-linked obligation discovery, preparation, independent checking, authorised submission evidence and correction for regulatory reports and inspections. This procedure inherits the Charter and submits nothing.

## SCOPE

Routine, event-driven, licensing-condition, AML/CFT and data-incident reporting where actual law requires it, plus inspection response. `UNSET`: applicable authorities, forms, deadlines, filings and acknowledgements have not been supplied. No filing is asserted overdue, missing or complete without a verified obligation inventory. Administrative design is `ASSUMPTION - PROPOSED DESIGN`, pending adoption.

## DEPENDENCIES

[REGULATORY_MAP.md](REGULATORY_MAP.md) identifies legal duties; [LICENSING_REGISTER.md](LICENSING_REGISTER.md) supplies permission conditions; [COMPLIANCE_FRAMEWORK.md](COMPLIANCE_FRAMEWORK.md) supplies owners and escalation. Require original legal-source deadlines, actual source data, qualified review and authorised human submission channels.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): Article 3 evidence, REP-02..04, L3/L5 and CE-07. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): compliance failures must not be managed solely internally. [AML_CFT_POLICY.md](AML_CFT_POLICY.md) and [DATA_PROTECTION_COMPLIANCE.md](DATA_PROTECTION_COMPLIANCE.md): confidential specialist reviews.

## APPROVALS

| Role | Responsibility | Status |
|---|---|---|
| Chief Compliance Officer | Obligations, calendar and authorised handoff | PENDING |
| The Jurist / Lex | Applicable filing duties and confidentiality | PENDING |
| Audit Branch | Independent data and completion evidence | PENDING |
| Programme Owner | Adopt procedure; no filing authorised by this draft | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Regulatory reporting lifecycle and inspection forms | Draft |

## CROSS REFERENCES

[MATERIAL_EVENT_PROCEDURE.md](../25_Investor_Relations/MATERIAL_EVENT_PROCEDURE.md) handles separate funder disclosures; neither audience's notice satisfies the other's obligations automatically. [DISCLOSURE_STANDARD.md](../25_Investor_Relations/DISCLOSURE_STANDARD.md) governs claim integrity.

## APPENDICES

### A. Obligation and Filing Schema

| Record | Required fields |
|---|---|
| Obligation | obligation_id/version; legal entity/activity/jurisdiction; authority; primary rule/condition; applicability opinion; form/schema version; period/event trigger; deadline formula and time zone; confidentiality; owner |
| Calendar occurrence | occurrence_id; obligation/version; period/trigger evidence; calculated due date; adopted calendar source; preparer/checker dates; open dependencies |
| Preparation | report_id/version; source snapshot; basis/currency; mapping of every field to source/calculation; validation findings; unresolved gaps |
| Submission evidence | authorised submitter/capacity; actual submitted version/hash; channel; submission time; receipt/reference; accepted/rejected/pending status and source |
| Correction | prior filing reference; reason; prior/new fields; independent recalculation; lawful amendment route; submission and acknowledgement evidence |

Register state: **no verified entries supplied**. An internal report hash is not regulator receipt. Receipt is not acceptance, substantive approval or audit.

### B. Deadline and Completeness Control

For a source-defined event T and applicable interval d, `Due=calendar_add(T,d,calendar_rule)` only after the rule specifies calendar/business days, time zone, holidays and any extensions. T, d and the calendar rule are sourced inputs; no deadline is invented here. Store original deadline separately from any evidenced lawful extension.

Reconcile complete activity inventory -> applicable obligations -> expected occurrences -> prepared reports -> actual submissions -> acknowledgements/rejections. Each arrow needs evidence. No filing-compliance percentage without complete denominator and reproducible calculation. Unknown obligation applicability is an open review item, not not-applicable.

### C. Preparation and Human Submission Handoff

1. Verify current obligation, form version, period and legal entity. Identify changed requirements since the previous cycle.
2. Collect original records with classifications; reconcile bank/custody/ledger measures as relevant, preserving local currency, accrual/cash and stock/flow distinctions.
3. Map each report field to source or exact formula. Missing required values remain exceptions; do not insert zeros, fabricated registrations or unverifiable balances.
4. Independently rebuild calculations and validate the schema. Record qualifications and resolve source conflicts through the accountable reviewer.
5. Obtain competent legal/compliance review and the applicable human authorisation. Hand off the exact approved version through the controlled submission process; this document performs no submission.
6. Preserve actual acknowledgement, rejection or pending status. Rejected submissions remain unresolved with the original clock unless an evidenced extension applies.
7. Escalate missed or at-risk duties to qualified compliance/legal leadership and assess required regulator contact. Internal reporting must not conceal a legally reportable failure.

### D. Inspection and Correction Forms

Inspection form: request ID; authority/capacity verification; lawful scope; received time and deadline basis; requested records; preservation/hold instructions; privilege/confidentiality review; production index with source versions; authorised response; actual delivery evidence; follow-up questions; findings and independent closure. Do not fabricate requested evidence or obstruct lawful inspection; route scope uncertainty to counsel.

Correction form: original report/reference; discovered error; affected fields/periods; source evidence; old/new calculation; cause and control remedy; legal correction route/deadline; reviewer; authorised submission evidence; acknowledgement. Preserve originals and disclose restatements rather than overwriting history.

### E. Assurance and Limits

Test an expired form, missing source field, duplicate occurrence, deadline-calendar mismatch, rejected submission and absent acknowledgement. Each must remain visible and prevent an unsupported complete status. Reviewers sign only the work performed. No regulatory filing, inspection result, statutory compliance or external advice is claimed as completed by this authored procedure.