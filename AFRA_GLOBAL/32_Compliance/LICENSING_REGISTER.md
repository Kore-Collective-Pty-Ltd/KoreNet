# Licensing and Permission Evidence Register

| Field | Value |
|---|---|
| Title | Licensing and Permission Evidence Register |
| Document ID | AFRA-32-LICENSING-REGISTER |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - register schema pending adoption |
| Prepared | 2026-09-08 |
| Owner | Chief Compliance Officer |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4, 3, 5.2, 7 and Appendix B |

## PURPOSE

Maintain the evidence necessary to establish the exact scope and validity of a licence, permission or independently reviewed exemption. This register inherits the Charter and itself grants no permission.

## SCOPE

Original instruments, validity checks, conditions, renewals and permitted disclosure wording. **No verified entries supplied.** This is not a finding that licences or entities do not exist. Licence numbers, regulators, dates and exemptions remain UNSET until sourced. Administrative design is `ASSUMPTION - PROPOSED DESIGN`, pending adoption.

## DEPENDENCIES

[REGULATORY_MAP.md](REGULATORY_MAP.md) determines activity-specific requirements. [COMPLIANCE_FRAMEWORK.md](COMPLIANCE_FRAMEWORK.md) governs assurance. Require issuing-authority originals or authentic registry evidence, named legal holder, covered activities/territory, conditions, effective/expiry dates and independent validation.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): L1/L4, S6, CE-02 and Appendix B item 1. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): no activity without required permission and no false licensed-status claim.

## APPROVALS

| Role | Responsibility | Status |
|---|---|---|
| Chief Compliance Officer | Permission evidence and condition tracking | PENDING |
| The Jurist / Lex | Scope and exemption review | PENDING |
| Audit Branch | Independent authenticity and validity check | PENDING |
| Programme Owner | Adopt register design | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Licensing evidence schema and renewal controls | Draft |

## CROSS REFERENCES

[OFFERING_RESTRICTIONS.md](../07_Prospectus/OFFERING_RESTRICTIONS.md) consumes only permissions covering the actual offering/distribution scope. [DISCLOSURE_STANDARD.md](../25_Investor_Relations/DISCLOSURE_STANDARD.md) limits public wording to evidence.

## APPENDICES

### A. Register Schema

| Field | Required validation |
|---|---|
| permission_id and version | Unique internal identifier, not an invented licence number |
| mapped_requirement_id | Actual regulatory-map activity/version |
| legal_holder and identity_ref | Exact holder matched to original entity evidence |
| issuer, instrument_number, original_ref | Issuing authority and authentic original/registry record |
| type | Licence / registration / consent / exemption determination / other reviewed permission |
| activity, audience, channel and territory | Exact scope; exclusions separately recorded |
| effective_at, expires_at | Sourced dates; unknown expiry remains unknown, not perpetual |
| conditions, limits, reporting_obligations | Exact source clause and control owner |
| status and source_date | APPLIED / EVIDENCE_PENDING / VERIFIED_IN_SCOPE / EXPIRED / SUSPENDED / REVOKED / DISPUTED |
| verification | Independent checker, method, date and retained evidence |
| renewal | Required submission date and source, owner, actual receipt and decision |
| disclosure_text | Narrow permitted claim and approval reference |

APPLIED is not authorised. A filing receipt proves receipt only. An exemption opinion is not a licence issued by a regulator and must never be described as one.

### B. Evidence Intake and Validity

Verify holder identity, original authenticity, active conditions and actual activity match. Preserve source version and verification timestamp. Where public-register and supplied-instrument records conflict, mark DISPUTED and request qualified resolution; do not select the more favourable source.

Proposed internal predicate: permission usable only when original evidence is independently verified, activity/entity/location/channel match, all conditions are satisfied and validity covers the proposed date. Any UNKNOWN input fails the predicate for reliance. This fail-closed assessment does not assert that an authority has legally revoked anything.

### C. Renewal and Change Procedure

Derive renewal milestones from the actual permission and applicable legal review. No universal notice period is supplied. Track preparation, submission, acknowledged receipt, decision and conditions separately. Submission does not extend expiry unless an independently supported legal basis says it does.

Scope changes, new legal holders, new countries or new products require renewed applicability review. A group company's licence cannot be treated as covering another entity without evidence. On expiry or adverse status, stop reliance on that permission, preserve affected obligations and route lawful containment/reporting review. Do not automatically terminate contracts, transfer assets or submit filings from this register.

### D. Reconciliation and Review Form

Compare required permissions from the full regulatory map to verified in-scope register records, explicit not-required determinations and unresolved gaps. Check every published licensing claim against the same original and valid date. Review access to sensitive originals and retain superseded records.

Review form: requirement/perimeter; legal holder; original scope; authenticity evidence; conditions; validity; renewal source/clock; unresolved conflicts; dependent activities/disclosures; independent checker; decision and next review. Register remains **no verified entries supplied** until actual evidence is entered.