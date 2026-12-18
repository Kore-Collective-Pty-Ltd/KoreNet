# Asset Register Standard

| Field | Value |
|---|---|
| Title | AFRA Global / KoreNation - Asset Register Standard |
| Document ID | AFRA-13-ASSET-REGISTER-STANDARD |
| Version | 0.1.0 |
| Status | DRAFT - proposed record standard awaiting adoption; not an asset inventory |
| Prepared | 2026-09-08 |
| Owner | Infrastructure Director; Asset Custodian as proposed process role |
| Assurance | Independent technical reconciliation and Audit Branch; PENDING |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.5-4.8, 6.4 and 9.3 |
| Review trigger | Before adoption, asset acceptance, transfer, impairment review or retirement |

## PURPOSE

Maintain a traceable distinction between proposed assets, physical existence, lawful ownership, technical acceptance and financial recognition. `INTERNAL`: Charter HOUS-07 requires funded maintenance; ACC requires appropriate accounting and related-party disclosure. `ASSUMPTION`: the register design below awaits adoption. It records no actual asset, title, valuation or balance.

## SCOPE

### Record boundary and identity

Include physical assets and separately maintainable components from planning through retirement, with relationships to land, facilities, shared utilities and operating contracts. Choose component granularity according to maintenance, safety and replacement accountability, not an invented capitalisation threshold. Finance owns accounting recognition under the applicable framework; technical staff own condition and service records. A maintenance record cannot establish legal title or accounting value.

Assign immutable internal asset IDs and preserve aliases, manufacturer identifiers and predecessor/successor links. IDs are administrative identifiers, not ownership certificates. Different assets with similar names remain separate until evidence establishes a duplicate. A shared plant is not counted again as a wholly owned asset for every connected housing unit.

### Minimum record specification

| Record group | Required fields | Evidence owner |
|---|---|---|
| Identity and location | Asset/component ID, class, service, parent relation, location source and access sensitivity | Custodian; qualified survey reference where needed |
| Rights and control | Legal owner, operator, land reference, easements, restrictions, acquisition/transfer instrument | Counsel verifies exact instruments; each unknown remains explicit |
| Technical configuration | Design/as-built revision, manufacturer/model where evidenced, test/certificate scope, dependencies | Qualified technical owner |
| Acceptance and condition | Inspection date, method, competent inspector, condition finding, defects, restrictions and next review | Independent inspector and operator |
| Finance | Cost source, currency, accounting basis, recognition decision, funding restriction and valuation source/date | Finance; no inferred valuation |
| Lifecycle | Maintenance tasks/source, spares, warranty, renewal/closure obligations, funded horizon | Operator and finance reviewer |
| Governance | Record author/reviewer, evidence classification, source location, version, change reason and retention basis | Custodian and assurance |

Represent unknown, confirmed zero, not applicable with reason, disputed and not yet inspected separately. Restrict precise locations of vulnerable occupants, sensitive utilities and ecological sites. Public summaries use disclosure-reviewed service geography and omit credentials, personal files and security details.

### Registration and reconciliation workflow

At project initiation, create a proposed-asset record linked to the approved brief. Receipt of equipment adds delivery evidence but does not set accepted or operational status. Technical acceptance attaches inspection/test results and restrictions; operator acceptance attaches responsibility and training evidence. Counsel separately verifies rights; finance separately records recognition. Each decision retains its date, scope and evidence.

Use distinct status fields for project stage, physical verification, legal rights, technical acceptance, operational availability and financial recognition. A single green status conceals differences and is prohibited by this proposed design. An asset can physically exist while its ownership is disputed and service use is held.

Reconcile project completion schedules, accepted contract quantities, operator inventories and finance records at handover and on the adopted review schedule. Use lawful independent physical verification where appropriate. Investigate unmatched records rather than creating balancing assets. Verification sample design reflects asset consequence and coverage; no universal sample percentage is set. Report unverified populations explicitly.

Transfers require an instrument identifying both parties' capacity, asset scope, unresolved defects, funding obligations and acceptance. Preserve historical ownership/control and never overwrite it with the latest operator. Retirement requires safe closure, decommissioning/waste evidence, rights disposition and finance decision. Removing a record is not disposal; retain retired records and evidence under the lawful schedule.

### Change, defect and loss handling

The operator raises configuration changes with asset IDs and impact on permits, certificates, connected users and maintenance. Qualified reviewers decide whether inspection or consent must be renewed. Record new versions and keep previous values; a contractor upload cannot silently replace an accepted as-built drawing.

For a missing asset, record the observation, search/verification boundary and discrepancy; do not declare theft or write-off without investigation and authority. For duplicate identifiers, preserve both source records, quarantine aggregate counting and resolve through independently evidenced identity. For expired certification, keep the asset record but hold the relevant use pending competent assessment. For a title dispute, refer to counsel and the land policy; no register edit resolves the dispute.

A data breach triggers restricted access and privacy/legal response, preserving audit evidence and necessary safe operator access. Record correction requests and independent review. Retention periods, public-disclosure rules and cross-border data permission are UNSET until locally reviewed; no indefinite blanket retention is imposed.

### Measures and validation

Report assets awaiting physical verification, rights review, acceptance, funding evidence and operator acknowledgement separately. Calculate completeness as records satisfying the specified evidence requirement divided by the full defined in-scope register population, showing exclusions and unknowns. Serviceability uses technical evidence, not metadata completeness. Monetary totals require common currency/basis or explicit sourced conversion and exact decimal SQL/Python. No totals are calculated here.

Independent validation follows an asset from approved project through inspection, operator and finance records, then independently samples physical records back into the register to detect omissions. Test duplicate names, component replacements, partial acceptance and a shared utility to prevent double counting. A document link resolving is not proof its certificate is valid; issuer, scope and applicability still require review.

## DEPENDENCIES

[PROJECT_STANDARD.md](PROJECT_STANDARD.md) supplies accepted configuration and inspections. [LIFECYCLE_FUNDING.md](LIFECYCLE_FUNDING.md) supplies obligations and finance references. [LAND_AND_TITLE_POLICY.md](../14_Housing/LAND_AND_TITLE_POLICY.md) supplies rights evidence. Actual register platform, appointees, source permissions and records are UNSET here.

## REFERENCES

- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): INTERNAL Article 3, CUR, ACC, REP, HOUS-02/05/07 and DOC requirements.
- [SCOPE.md](SCOPE.md), [QUALITY_STANDARD.md](QUALITY_STANDARD.md): INTERNAL asset and lifecycle remit.
- [Local procurement policy](../12_Economic_Development/LOCAL_PROCUREMENT_POLICY.md): INTERNAL proposed accepted-quantity and invoice reconciliation boundary.

## APPROVALS

Asset Custodian, Infrastructure Director, qualified technical reviewer, counsel, Finance reviewer and Audit Branch must review before Programme Owner adoption. All reviews and adoption are PENDING; appointments, decisions and dates are UNSET. No asset is certified, valued or transferred by approval of this document.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1.0 | 2026-09-08 | GitHub Copilot | Proposed multi-state asset evidence and reconciliation standard |

## CROSS REFERENCES

[HABITABILITY_STANDARD.md](../14_Housing/HABITABILITY_STANDARD.md) consumes residential certificates and restrictions. [ENVIRONMENTAL_COMPLIANCE.md](../17_Climate/ENVIRONMENTAL_COMPLIANCE.md) tracks operating conditions. [Dashboards](../35_Dashboards/README.md) may receive approved aggregates, not sensitive asset evidence.

## APPENDIX A - ASSET CHANGE FORM

Capture change ID; asset/component IDs; previous value/source; proposed value/source; reason; physical/legal/technical/finance effects; duplicate and relationship checks; author; reviewer; authority; timestamp/time zone; resulting statuses; operator notice/acknowledgement; unresolved discrepancies; retention/legal hold; next review. A blank source blocks the asserted change, not preservation of the reported concern.