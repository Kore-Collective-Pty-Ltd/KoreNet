# Provincial Monitoring

| Field | Value |
|---|---|
| Title | AFRA Global - Provincial Monitoring and Independent Verification |
| Document ID | AFRA-27-PROVINCIAL-MONITORING |
| Version | 1.0.0 |
| Status | DRAFT - proposed monitoring instrument; no operational results |
| Prepared | 2026-09-08 |
| Purpose | Connect local delivery records to comparable measures, adverse findings and independent review. |
| Scope | Provincial operational/outcome monitoring and PE review triggers; excludes unsupported causal claims and invented programme data. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.8, 5, 6, 7.2 and 9.3 |
| Accountable role | Regional Director with proposed monitoring lead and source owners |
| Assurance | Audit Branch independent of delivery, with qualified sector reviewers |
| Classification | INTERNAL reporting requirements; ASSUMPTION proposed workflow |
| Review | Before adoption/release; monthly operational cycle, source/metric change or material incident |

## DEPENDENCIES

| Input | Required evidence | Unknown response |
|---|---|---|
| Local model and baseline | Accepted version, sourced geography/cohort and observation period | No unsupported before/after comparison |
| Metric contracts | Definition, unit, numerator/denominator, source and owner | No ad hoc KPI |
| Source-system returns | Lawful access, coverage, validity, correction and audit history | Incomplete/unavailable, not zero |
| Independent verification | Competent unconflicted reviewer, lawful evidence access and planned method | No verified outcome from self-report alone |
| Participant protection | Safe disclosure, grievance and safeguarding channels | Hold unsafe publication; urgent protection still proceeds lawfully |

## REFERENCES

- [Healthcare outcome framework](../10_Healthcare/OUTCOME_FRAMEWORK.md): access, quality, continuity and outcome domains; dated absence statements are not current evidence.
- [Education outcome framework](../11_Education/OUTCOME_FRAMEWORK.md): attendance, matched learning, attrition and safeguarding distinctions.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): monthly reporting and independent recalculation.
- [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md): source/period/geographic comparability.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| Local monitoring plan | Regional/sector/Data leads | PENDING | Source and indicator agreement |
| Independent verification/privacy | Audit Branch and competent privacy reviewer | PENDING | Review and disclosure findings |
| Adoption | Programme Owner | PENDING | Version-specific decision |
| Actual reporting release | Applicable human authority | Not supplied here | Source snapshot and independently validated report |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed monitoring contracts, exception routes and verification instruments |

## CROSS REFERENCES

- [LOCAL_BASELINE_STANDARD.md](LOCAL_BASELINE_STANDARD.md): geography and baseline comparability.
- [DELIVERY_PARTNER_STANDARD.md](DELIVERY_PARTNER_STANDARD.md): source returns and inspection rights.
- [PROVINCIAL_ELIGIBILITY_ASSESSMENT.md](PROVINCIAL_ELIGIBILITY_ASSESSMENT.md): PE-06 and change notifications.
- [PROVINCIAL_MODEL_TEMPLATE.md](PROVINCIAL_MODEL_TEMPLATE.md): service/cohort/horizon scope.

## APPENDICES

### A. Meaningful Monitoring Views

Proposed ASSUMPTION design: publish local service and evidence status together. Basis: REP-01..07, PE-06 and sector outcome frameworks. No delivered service, population, committee status or actual outcome is established here. Older categorical absence tables are not imported as facts.

| View | Required records and interpretation | Limitation |
|---|---|---|
| Delivery workboard | Due service tasks, accepted outputs, rework, unresolved and cancelled records | Tasks completed are not people served or impact |
| Access and continuity | Defined referrals, eligible due cohort, source-confirmed follow-up and access barriers | Nonresponse is not successful care or an absence of need |
| Education | Required learner-sessions, observed attendance, matched assessments, follow-up coverage and awards | Enrolment/attendance do not establish learning; awards need issuer evidence |
| Healthcare | Source-defined utilisation, protocol review, referrals and condition-specific outcomes | Qualified clinical definitions; no causal attribution from before/after alone |
| Protection and grievances | Restricted concerns/referrals and accessible channels; safe aggregates only | Zero recorded concerns does not prove safety or reporting failure |
| Resources and financial status | Finance-owned obligations, bank/provider evidence and reconciliation exceptions | Local delivery report does not establish funds or beneficiary credit |
| Eligibility and quality | Current PE/parent CE evidence, missing returns and stale sources | Paper readiness is not operating readiness |

### B. Return and Verification Schema

| Field | Contract |
|---|---|
| return_id, version, correction_of | Stable provider/source return with immutable correction history |
| service, partner, site, geography | Authorised references; boundary/catchment version and exclusions |
| period, calendar, zone, cutoff | Start/end and source calendar; do not compare unequal periods |
| metric_id, version, cohort_ref | Dictionary definition and fixed applicable cohort, not provider-specific reinterpretation |
| expected_units, observed_units | Expected reporting frame and actual covered units; null if frame unknown |
| numerator, denominator, value, unit | Reproducibly derived from named fields; zero denominator is not calculable |
| missingness | Unknown, not returned, suppressed, invalid and disputed separately; do not recode as zero |
| provenance | Publisher/source system, record/query, extract hash, observation/receipt time, classification and lawful-use reference |
| verification | Rebuild reference, source comparison, inspection method, reviewer independence, findings and scope |
| release | Privacy disposition, report version, human decision, limitations and next review |
| audit | correlationId, causationId, timestampUtc, eventType and prior version |

### C. Collection and Reporting Workflow

1. Monitoring lead registers each question and metric before the period, with the expected reporting units and approved source system. No manual spreadsheet feeds a parallel dashboard truth.
2. Partners validate source returns, retain originals and submit minimum necessary records lawfully. Keep personal records locally; aggregate or approved purpose-bound extracts do not by themselves permit cross-border sharing.
3. Data steward checks duplicate logical events, scope, periods, missing returns and revisions. Preserve raw and corrected versions. Provider self-reports retain INTERNAL attribution unless independent evidence supports a stronger claim.
4. Calculate in SQL/Python from the frozen extract and independently reperform. For rates, numerator and denominator describe the same cohort/unit/window. Missing outcomes remain in a fixed cohort where the metric requires it and cause incomplete status; they are not known failures.
5. Independent verification checks source-to-report traceability and actual delivery using a lawful predeclared sampling/census method, chosen from risk and evidence rather than an invented sample-size target. Record coverage and selection limitations; a sample does not certify unexamined sites.
6. Sector reviewers approve interpretation; privacy review protects small groups and linked releases. Release adverse and favourable findings with equal prominence, including null results and limitations.
7. At monthly operations review, assign exceptions and reassess affected PE criteria. Financial and annual audit reporting stay with their owners. Human actions retain applicable RBAC/maker-checker; AI governance is unchanged.

### D. Exceptions and Corrective Review

Missing partner return: show NOT_RETURNED, request the exact period/scope and retain owner/review date. Do not zero-fill. Boundary/cohort change: mark NOT_COMPARABLE and seek revised source/method review. Conflicting totals: hold the affected measure and preserve both versions; do not choose the larger favourable result. Safeguarding disclosure: use verified local protective/referral routes immediately and exclude identifiable details from general reporting.

Corrective-action form: finding_id; metric/source/version; observed issue and classification; affected scope/period; participant-safe interim response; owner; due date basis; evidence requested; proposed remedy; independent retest; human closure; restatement/notification references. Closure of a case is not proof of harm prevented or cause removed.

### E. Verification Scenarios

Test absent site returns, duplicate participant journeys, overlapping catchments, known zero with complete collection, unknown follow-up, mixed academic calendars, a changed assessment scale, alleged harm with no dashboard record, and provider settlement status without bank evidence. Expected outputs preserve missingness, independence and evidence limits. Health zero-adverse-event findings require independent reporting-channel/coverage review; do not claim safety or reporting failure from zero alone.

Verification form records scenario, metric version, expected/observed output, source snapshot, calculation/rebuild, reviewer, defects and retest. Actual reporting populations, outcomes, thresholds, verification access and legal permissions cannot be determined from these unpopulated designs.