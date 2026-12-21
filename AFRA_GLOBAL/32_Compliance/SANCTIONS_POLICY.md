# Sanctions Screening and Review Policy

| Field | Value |
|---|---|
| Title | Sanctions Screening and Review Policy |
| Document ID | AFRA-32-SANCTIONS-POLICY |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - proposed policy; no screening results |
| Prepared | 2026-09-08 |
| Owner | Chief Compliance Officer |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5.2, 7.1 and 4.7 |

## PURPOSE

Define source-controlled screening, match adjudication and permission review that prevents unknown sanctions controls being treated as clear. This policy inherits the Charter and does not designate parties, freeze assets or provide legal advice.

## SCOPE

Relevant parties, ownership/control, jurisdictions, products and channels as determined by actual applicable-law review. `UNSET`: no applicable list inventory, parties, thresholds or screening outcomes supplied. `ASSUMPTION - PROPOSED DESIGN`: workflow details await adoption. No nationality or regional label is itself a sanctions finding.

## DEPENDENCIES

[REGULATORY_MAP.md](REGULATORY_MAP.md) identifies applicable regimes; [AML_CFT_POLICY.md](AML_CFT_POLICY.md) supplies relationship review; [COMPLIANCE_FRAMEWORK.md](COMPLIANCE_FRAMEWORK.md) supplies independent oversight. Require authentic current lists, permitted data use, source freshness rules, ownership evidence and qualified adjudication.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): CE-03 and CE-04 admit no country-entry waiver; RISK-07 fails unknown controls; Article 3 prohibits unsupported allegations. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): screening before onboarding and continuously thereafter.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Chief Compliance Officer | List coverage and screening process | PENDING |
| The Jurist / Lex | Applicable regimes, ownership rules and reporting | PENDING |
| Audit Branch | Independent matching/control test | PENDING |
| Programme Owner | Adopt policy | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Screening source, adjudication and outage procedures | Draft |

## CROSS REFERENCES

[LICENSING_REGISTER.md](LICENSING_REGISTER.md) cannot substitute licensing evidence for sanctions review. [MATERIAL_EVENT_PROCEDURE.md](../25_Investor_Relations/MATERIAL_EVENT_PROCEDURE.md) handles any separately assessed funder disclosure without exposing protected case details.

## APPENDICES

### A. List and Screening Schema

| Record | Required fields |
|---|---|
| List source | source_id; issuing authority; applicable-regime opinion; official location; version; published/retrieved times; integrity check; licence/use rights; freshness policy; outage owner |
| Subject | controlled subject reference; verified identifiers; legal form; ownership/control links and sources; relevant activity/jurisdiction; minimum necessary data |
| Screening | screening_id; subject/version; list snapshots; matching algorithm/version; approved thresholds; timestamp; candidate matches; source-quality status |
| Adjudication | case_id; identifiers compared; corroborating/contradicting evidence; applicable restriction; reviewer; decision; validity/review trigger; rationale |

Register state: **no verified entries supplied**. No unsupported names, list entries or asserted sanctions hits are included. Thresholds and refresh intervals are UNSET pending adoption and actual legal-source requirements.

### B. Screening and Review Workflow

Screen before onboarding and before relevant activity where required by the adopted controls. Maintain continuing screening through list updates, subject/ownership changes and adopted periodic review. Event-driven refresh does not replace a defined freshness check; the cadence must be approved and monitored rather than implied by the word continuous.

Candidate matches enter REVIEW_REQUIRED, not confirmed designation. Compare independent identifiers, aliases, dates and ownership evidence where lawful. Name similarity alone does not establish identity. Record false-positive rationale and scope; a previous false-positive decision cannot permanently exempt a subject from changed lists or identifiers.

Qualified reviewers assess actual restrictions, ownership/control attribution and any lawful licence or exemption using source-specific rules. No universal ownership percentage or geographic prohibition is invented. A potential exception requires exact scope and original authority evidence; it is not an internal waiver of CE-03/04.

### C. Fail-Closed and Outage Behaviour

Proposed screening states: UNKNOWN_SOURCE / REVIEW_REQUIRED / CLEARED_FOR_SCOPE_AND_TIME / RESTRICTION_CONFIRMED. Cleared status is bounded to the screened subject, activity, snapshot and time; it is not an unlimited assurance. A missing list, stale snapshot, unavailable matching service or unresolved identity yields UNKNOWN/REVIEW and blocks reliance on clearance.

Preserve outstanding obligations and affected records when permission is blocked; do not automatically delete, pay, freeze, return or divert funds. Route appropriate lawful action and reporting to authorised human processes. This document performs none of those actions. A control outage is not proof that a subject is sanctioned.

### D. Tests and Reconciliation

Test exact and near-name matches, distinct persons sharing names, changed identifiers, updated ownership, expired clearances, missing list snapshots and repeated screening events. Verify idempotent case linkage and retained prior decisions. Independently reconcile required subjects and activities to current screening records, unresolved cases and source coverage gaps. Do not publish a clear percentage without complete denominators and reproducible calculations.

### E. Adjudication Form

Record subject/activity/jurisdiction, list original/version, candidate record, identity evidence, match and non-match factors, ownership/control determination source, legal restriction basis, reviewer independence, decision/rationale, expiry/change triggers, affected activity, notification/filing review and independent closure. Findings are classified under Article 3; allegations and unknowns remain labelled rather than converted into accusations.