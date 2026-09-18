# Provincial Model Template

| Field | Value |
|---|---|
| Title | AFRA Global - Provincial Delivery Model Instrument |
| Document ID | AFRA-27-PROVINCIAL-MODEL-TEMPLATE |
| Version | 1.0.0 |
| Status | DRAFT - reusable design instrument; not a populated provincial plan |
| Prepared | 2026-09-08 |
| Purpose | Bind a provincial service design to local baseline, parent eligibility, accountable capacity and funded horizon. |
| Scope | Provincial/district delivery model and acceptance; excludes invented local facts, financial model assumptions and operational launch. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.4, 5, 6, 7.2, 8.2 and 9.3 |
| Accountable role | Regional Director; named local model owner required before use |
| Assurance | Audit Branch, competent sector reviewers, Finance and counsel |
| Classification | INTERNAL requirements; ASSUMPTION proposed instrument |
| Review | Before adoption/population; parent eligibility, boundary, baseline, partner or horizon change |

## DEPENDENCIES

| Input | Required evidence | Held decision |
|---|---|---|
| Parent-country eligibility | Current all-PASS CE dossier for relevant activity | Provincial entry and release |
| Local baseline | Licensed measured provincial data and accepted geography/version | Populating a province-specific design under PE-03 |
| PE-01..07 | Complete scoped independent assessment | Entry/enrolment on a partial dossier |
| Sector and resources | Domain safeguards, accountable partner, actual capacity, funded horizon and maintenance | Delivery commitment |
| Lawful monitoring | Approved records, independent verification and participant rights | Unsupported outcome claim |

## REFERENCES

- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): local baseline before design and all PE criteria.
- [Country eligibility](../26_Country_Proposals/COUNTRY_ELIGIBILITY_ASSESSMENT.md): parent decision source.
- [Operating model](../02_Strategy/OPERATING_MODEL.md): shared core and local delivery responsibilities.
- [Data catalogue](../34_Data/DATA_CATALOGUE.md) and [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md): source-specific national coverage is not local measurement.
- [GIS quality standard](../19_GIS/QUALITY_STANDARD.md): boundary, coordinate and licensing controls.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| Instrument and local design | Regional Director and sector leads | PENDING | Versioned scope and technical review |
| Evidence, Finance and law | Audit Branch, Finance and competent counsel | PENDING | Independent findings and resolved conditions |
| Adoption | Programme Owner | PENDING | Recorded decision |
| Province activation/enrolment | Applicable authorised human | Not granted here | Separate complete readiness and commitment evidence |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed provincial design, work-package and verification instruments |

## CROSS REFERENCES

- [PROVINCIAL_ELIGIBILITY_ASSESSMENT.md](PROVINCIAL_ELIGIBILITY_ASSESSMENT.md): PE decision source.
- [LOCAL_BASELINE_STANDARD.md](LOCAL_BASELINE_STANDARD.md): local measurement acceptance.
- [DELIVERY_PARTNER_STANDARD.md](DELIVERY_PARTNER_STANDARD.md): accountable local capacity.
- [PROVINCIAL_MONITORING.md](PROVINCIAL_MONITORING.md): operational returns and independent outcome verification.

## APPENDICES

### A. Use Boundary

This instrument may be prepared without inventing a province. A province-specific design remains held until PE-03 local baseline evidence is accepted. Bounded, lawful evidence collection is preparation, not programme entry or a service pilot. All process choices are proposed ASSUMPTION and reviewed before adoption.

Do not allocate a national population, GDP, poverty rate or service count across provinces using area, assumed shares or population weights and call it measured. The supplied catalogue records national acquisition and local limitations; these are dated source records, not a current exhaustive survey or automatic Charter parameter amendment. No actual province, partner, funding, permission or operational state is established here.

### B. Complete Model Field Contract

| Component | Required structured fields | Acceptance rule |
|---|---|---|
| Model identity | model_id, version, country/subdivision code and source, local name, boundary version, period | Geographic codes are identifiers, not asserted programme jurisdiction |
| Parent/PE binding | CE assessment/version, PE assessment/version, each criterion validity and human decision | Parent and local all-PASS scope must cover the model |
| Local baseline | Baseline release ID, publisher/series/records, observed geography, cohort, unit, period, coverage, licence, limitations | Measured local evidence before populated design; no national disaggregation |
| Needs and alternatives | Source-supported service gap, existing provision evidence, options and trade-offs | Missing provider information is not proof of no services |
| Participant scope | Objective eligibility, enrollment basis, individual/household unit, consent, language and appeal | Population is not automatically the eligible cohort |
| Delivery network | Service sites/catchments, partner contracts, referral routes, capacity evidence, staffing and safe access | Site count or maps alone cannot prove delivery capability |
| Sector work packages | Health/education/economic/housing output, qualified accountable owner, safeguards and acceptance criteria | Sector permissions remain with competent domain reviewers |
| Financial/resource case | Finance model/version, parameter IDs, currency/basis, full horizon, restrictions, lifecycle cost, funding evidence | No invented return, budget or transfer; UBI yield only |
| Logistics/digital access | Transport/connectivity evidence, assisted channels, participant-controlled payment access and reconciliation reach | National or capital-city reach does not establish PE-05 |
| Monitoring/evaluation | Metric contract/version, baseline/follow-up, source owner, independent verification, privacy and missingness | Access/activity distinct from outcomes and causal impact |
| Risk/continuity/exit | Risk references, tested fallback, obligations surviving interruption, custody and participant communication | Unknown critical dependencies hold release |
| Decision manifest | Reviewers, conflicts, evidence versions, unresolved items, exact human adoption/release scope | Document approval is not enrolment or operational acceptance |

### C. Workflow and Resource Handoff

1. Regional lead confirms parent-country scope and registers local evidence needs. Data/GIS stewards accept baseline and boundaries before the local design is populated.
2. Sector leads define the specific service and necessary safeguarding, licensing, tenure or provider requirements. Do not substitute a generic provincial approval for sector acceptance.
3. Operations validates actual partner capacity and accountable contracts. Compare alternative catchments and referral paths only using evidenced data; unknown reach stays unknown.
4. Finance reviews costs, restrictions, liquidity and full committed horizon. Model parameters remain owned upstream; no per-capita allocation becomes a measured budget or approved commitment.
5. Independently assess PE-01..07 and sector prerequisites. Test last-mile service access, payment/reconciliation evidence and independent monitoring for the proposed scope.
6. Applicable human authority decides the exact model and separate activation/enrolment request. Human financial actions retain authenticated RBAC, distinct maker/approver/executor and audit; AI governance is unchanged.
7. Operations accepts work packages with owner, input, output, due date basis, receipt, verification and exception route. Review actuals monthly without silently rebasing the design.

### D. Work-Package and Exception Forms

Work-package form: package_id; model/version; objective; service/catchment; participant definition; accepted baseline; authorised scope; partner/contract; qualified staff; input resources; Finance decision reference; output/acceptance test; monitoring source; dependency owner; handoff receipt; human release; review trigger.

Exception form: issue_id; criterion/service affected; observed evidence and confidence; location/period; impact; safe interim response; responsible human; next review; corrective evidence; independent retest; dependent case notifications. Boundary changes require revalidation of coverage and cohort comparability. Partner failure or parent eligibility lapse holds affected new entry while Operations protects existing commitments through lawful continuity decisions. No blind payment retry or automatic scope expansion is allowed.

### E. Verification

Record expected/observed results for national data presented as local (reject), stale parent CE decision (hold), PE-07 unknown (no enrolment), capital-city rail test substituted for local reach (insufficient), overlapping catchments (deduplicate/review), missing provider return (incomplete, not zero) and uncertain payment outcome (Finance reconciliation). Test identity, source, boundary and period joins independently. The model acceptance record identifies reviewer, source versions, defects, retests and human decision. Actual local values, funding horizon, delivery capacity and legal permissions cannot be determined from this unpopulated instrument.