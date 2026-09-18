# Provincial Eligibility Assessment

| Field | Value |
|---|---|
| Title | AFRA Global - Provincial Eligibility Assessment Instrument |
| Document ID | AFRA-27-PROVINCIAL-ELIGIBILITY-ASSESSMENT |
| Version | 1.0.0 |
| Status | DRAFT - no province assessed or certified |
| Prepared | 2026-09-08 |
| Purpose | Require evidence for every PE criterion, including valid parent eligibility and actual local reach. |
| Scope | PE-01..07 assessment and reassessment; excludes country waivers, financial execution and jurisdictional assertions. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.4, 7.2, 8.2 and RISK-07 |
| Accountable role | Regional Director; named assessor required |
| Assurance | Audit Branch with competent legal, data, sector and Finance reviewers |
| Classification | INTERNAL criteria; ASSUMPTION proposed procedure |
| Review | Before adoption, design/entry/enrolment as applicable; changed parent, boundary, partner, rail or funding evidence |

## DEPENDENCIES

| Input | Required record | Unresolved response |
|---|---|---|
| Parent scope | Current country CE assessment and activity applicability | PE-01 not PASS |
| Local scope | Sourced subdivision identity/boundary, service and period | Hold geographic inference |
| Evidence and reviewers | Lawful source access, qualified independent review and version custody | UNKNOWN rather than presumed failure or success |
| Release authority | Named human delegation and sector acceptance | No autonomous entry/enrolment |

## REFERENCES

- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): exact PE-01..07 definitions.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): PE-03 baseline before local design and PE-07 before enrolment.
- [Country eligibility assessment](../26_Country_Proposals/COUNTRY_ELIGIBILITY_ASSESSMENT.md): country criteria and validity.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): activation and evidence-qualified holds.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| Method and criterion mapping | Regional Director and specialist reviewers | PENDING | Review findings |
| Independent evidence assurance | Audit Branch | PENDING | Reperformed assessment |
| Adoption | Programme Owner | PENDING | Version-specific decision |
| Actual province verdict | Applicable human authority | Not supplied here | Complete scoped dossier |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed PE matrix, evidence contract and review workflow |

## CROSS REFERENCES

- [PROVINCIAL_MODEL_TEMPLATE.md](PROVINCIAL_MODEL_TEMPLATE.md): consumes accepted PE scope.
- [LOCAL_BASELINE_STANDARD.md](LOCAL_BASELINE_STANDARD.md): PE-03 evidence.
- [DELIVERY_PARTNER_STANDARD.md](DELIVERY_PARTNER_STANDARD.md): PE-04 accountability.
- [PROVINCIAL_MONITORING.md](PROVINCIAL_MONITORING.md): PE-06 verification and ongoing reassessment.

## APPENDICES

### A. Complete Criterion Matrix

Requirements are INTERNAL from Article 7.2; proposed review methods are ASSUMPTION until adoption. No country/province verdict, actual partner, funds, legal consent or rail state is asserted.

| Criterion | Required evidence for PASS | Reviewer | Not sufficient |
|---|---|---|---|
| PE-01: parent country eligible | Current all-PASS CE-01..08 dossier covering the same activity, parties and relevant period | Country lead and independent reviewer | Country name on a programme map |
| PE-02: required sub-national consent | Applicable-law determination plus authentic competent consent where required | Competent counsel and local lead | Informal support or assumed official capacity |
| PE-03: sourced licensed provincial baseline | Accepted local observation set, publisher/series, geography, vintage, licence and POP-02 suitability | Data/GIS stewards and independent reviewer | Allocated national figures or a geometry file alone |
| PE-04: contracted accountable partner | Executed scoped contract, competent parties, safeguards, resources and accountability evidence | Operations and counsel | Candidate list or national partnership without local scope |
| PE-05: payment and reconciliation reach | Regulated rail scope, accessible participant-controlled receiving arrangement, local end-to-end evidence and independent reconciliation | Finance and technical/Operations reviewers | Endpoint health or a test only in the capital |
| PE-06: monitoring and independent verification feasible | Lawful records, indicator contracts, access, reviewer independence and tested local verification method | Audit and monitoring leads | Provider self-report with no underlying access |
| PE-07: funded full committed horizon | Finance-reviewed source evidence, restrictions, liquidity, lifecycle obligations and UBI-08 horizon | Finance and independent assurance | Pledge, forecast yield or internal balance assertion |

Every PE criterion remains mandatory. For PE-02, where consent is not legally required, PASS requires counsel's evidenced applicability finding; this is satisfaction of the criterion, not an N/A waiver. No criterion may pass from an unsupported statement that a requirement does not exist.

### B. Assessment Form

| Field | Contract |
|---|---|
| assessment_id, version, parent_assessment_ref | Immutable local version linked to exact parent country assessment |
| scope | Country/subdivision code and source, boundary version, parties, activities, period and participant definition |
| criterion_id | Exactly one row for each PE-01..07 |
| result | PASS / FAIL / UNKNOWN / DISPUTED, with validity and review trigger |
| evidence | Issuer, record/field, version/hash, source date, use permission and restricted locator |
| applicability_reason | Explicit match of evidence geography, activity, party and period |
| classification_and_confidence | Charter evidence class, High/Moderate/Low confidence, limitations and conflicts |
| review | Named competent assessor, independent reviewer, conflict/recusal record and review date |
| decision | Authorised human, delegation, scoped verdict, conditions and next review |
| dependencies_and_audit | Affected model/service references; correlationId, causationId, timestampUtc, eventType |

Missing evidence is UNKNOWN, not a finding of no partner, no funds or no institution. A valid provider credential or local test establishes only its actual scope. Preserve restricted financial/person records outside public assessment summaries.

### C. Workflow and Hold Propagation

1. Define local scope and validate PE-01 against the current parent source, not a cached green flag. Stop entry assessment from being represented as approval while parent evidence is unresolved.
2. Obtain local legal, baseline, partner, rail, monitoring and funding evidence through authorised preparation work. Do not populate a provincial design before accepted PE-03 evidence.
3. Specialist reviewers assess each criterion. Independent assurance challenges authenticity, scope, completeness and validity, including last-mile access and funded horizon.
4. Verdict is ELIGIBLE_FOR_SCOPE only when all seven criteria PASS with current applicable evidence. Otherwise retain each reason and HOLD_UNKNOWN, HOLD_DISPUTED or evidenced NOT_ELIGIBLE_FOR_SCOPE.
5. Record human verdict; separate sector release and enrolment decisions still apply. PE-07 must cover the full commitment before enrolment; no reduced unstated horizon.
6. On parent lapse, local boundary change, partner failure, rail interruption or resource change, reassess affected criteria and notify all dependent service/model owners. Protect existing participants through lawful continuity review, not automatic harmful service termination.

Human financial actions use authenticated RBAC/maker-checker with distinct execution responsibility; this assessment neither imposes AI gates on humans nor changes AI governance.

### D. Verification and Appeal Instrument

Verification form: assessment/version; each criterion; supporting source and scope; expected/observed result; independent reviewer; conflicts; defects; correction/retest; decision and notification receipts. Test a valid local dossier with expired parent CE, missing province code, national-population allocation, unsigned partner agreement, nonlocal rail evidence, provider-only monitoring and partially funded horizon. None permits an eligible verdict.

Appeal form: challenged criterion/version; evidence supplied; independent unconflicted reviewer; interim scope hold; request/response dates; reasoned result; corrected version; affected downstream notices. Preserve prior decisions and disputed sources. Real legal consent requirements, POP-02, rail reach, funding and monitoring capacity remain evidence to obtain; their actual values cannot be determined here.