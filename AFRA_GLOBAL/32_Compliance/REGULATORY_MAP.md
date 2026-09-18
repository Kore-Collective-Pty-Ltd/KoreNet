# Regulatory Applicability Map

| Field | Value |
|---|---|
| Title | Regulatory Applicability Map |
| Document ID | AFRA-32-REGULATORY-MAP |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - mapping schema; no legal conclusions adopted |
| Prepared | 2026-09-08 |
| Owner | Chief Compliance Officer |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4, 3, 5.2 and 7.1 |

## PURPOSE

Specify an evidence-led map from a precise activity to its governing jurisdictions, authorities and obligations. It inherits the Charter and is not a list of assumed permissions or advice recalled from general knowledge.

## SCOPE

Legal entities, programme functions, counterparties, audiences, channels and data locations relevant to proposed activity. **No verified entries supplied.** Jurisdiction targets and applicability determinations remain UNSET. Schema/workflow choices are `ASSUMPTION - PROPOSED DESIGN`, pending adoption. No absence of regulation is inferred from absence of a map row.

## DEPENDENCIES

[COMPLIANCE_FRAMEWORK.md](COMPLIANCE_FRAMEWORK.md) sets control ownership. Require actual activity descriptions, verified legal identity/capacity, location evidence, primary legal sources with effective dates and qualified applicability review. Country accession and financial authority are separate questions; one cannot substitute for the other.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): L2 mandate separation, L3/L5, S1/S5/S6, CE-01..08. [OFFERING_RESTRICTIONS.md](../07_Prospectus/OFFERING_RESTRICTIONS.md): recipient/channel-specific distribution review. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): licensing evidence.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Chief Compliance Officer | Completeness and control mapping | PENDING |
| The Jurist / Lex | Actual applicable-law determinations | PENDING; no opinions supplied |
| Audit Branch | Independent source and scope check | PENDING |
| Programme Owner | Adopt mapping process | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Regulatory mapping procedure and schema | Draft |

## CROSS REFERENCES

[COMPLIANCE_FRAMEWORK.md](COMPLIANCE_FRAMEWORK.md) consumes approved applicability records. [PROSPECTUS.md](../07_Prospectus/PROSPECTUS.md) cannot turn a mapping draft into a regulated-status claim.

## APPENDICES

### A. Mapping Record Schema

| Field | Required evidence or validation |
|---|---|
| map_id; version; effective dates | Unique immutable mapping version |
| legal_entity_ref; capacity_ref | Original entity and authorised activity capacity |
| activity and function | Specific conduct; regulator/development/treasury/provider roles distinct |
| locations | Establishment, delivery, customer, distribution, data storage and processing locations |
| audience and channel | Participant/funder/provider and physical/digital/intermediated channel |
| jurisdiction and authority | Sourced jurisdiction and competent authority; not assumed from a regional label |
| legal_source | Exact primary instrument/rule/section, publication and effective date |
| applicability_opinion | Qualified reviewer, scope, assumptions, exceptions and original reference |
| required_permissions | Licence, registration, filing, exemption or not-required determination with rationale |
| conditions and prohibitions | Scope, limits, expiry, reporting and cross-border constraints |
| dependent_controls | Licensing, screening, data and reporting control IDs |
| status | UNASSESSED / UNDER_REVIEW / DETERMINED / DISPUTED / SUPERSEDED |
| owner; review_due; change_trigger | Named appointment and adopted review schedule |

No row may say not regulated merely because the activity is charitable, internal, technology-based or called sovereign. No country-wide conclusion is copied from one narrow product review.

### B. Mapping Method

1. Draw the actual activity/data/funds path by legal actor and location. Identify who contracts, receives information, holds assets, provides services and communicates with funders, without asserting those roles are already operational.
2. Obtain primary legal sources and scope-specific advice. Record source access and authenticity checks; a search snippet is not a legal basis.
3. Compare every activity/location against the opinion's assumptions. Uncovered locations, channels or new rights become open mapping items.
4. Identify licence/permission evidence, operational controls and reporting obligations. National law prevails over programme claims.
5. Have an independent reviewer test completeness against the original activity inventory, not only existing map rows. Resolve conflicting sources through qualified review and retain dissent.
6. Version the determination; bind downstream controls to its version and expiry. Changes in activity, law, entity, audience or territory trigger reassessment before reliance.

### C. Coverage and Reconciliation

Reconcile the complete proposed-activity inventory to mapping records: every activity has a determined record or an explicit open item. Do not report a coverage percentage without a verified complete denominator and reproducible count. Map one-to-many obligations without treating them as duplicate activities; legal sources reused across rows retain a single source identity and version.

Unknown jurisdiction or source validity yields BLOCKED for the affected permission assessment. A DISPUTED interpretation remains visible; no selection based solely on the most convenient outcome. A not-required determination requires qualified rationale and scope just as a required licence does.

### D. Applicability Review Form

Fields: activity inventory version; legal actors; locations and channels; source originals; counsel question; determination and assumptions; excluded matters; required evidence/controls; conflicts; independent completeness check; adoption/expiry; downstream notifications. No external advice is represented as obtained until an actual opinion is supplied and cited.