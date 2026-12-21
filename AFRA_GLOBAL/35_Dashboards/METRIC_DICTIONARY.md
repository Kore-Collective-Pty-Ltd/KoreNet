# Metric Dictionary

| Field | Value |
|---|---|
| Title | AFRA Global - Dashboard Metric Dictionary |
| Document ID | AFRA-35-METRIC-DICTIONARY |
| Version | 1.0.0 |
| Status | DRAFT - proposed metric contracts; no values or targets populated |
| Prepared | 2026-09-08 |
| Purpose | Define one meaning, owner, source, denominator and missing-data rule for every dashboard measure. |
| Scope | Executive, domain and public metric definitions; excludes actual data analysis, invented thresholds and causal claims. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.8, 6, 7 and 9.3 |
| Accountable role | Data Director; each metric has a proposed accountable domain role |
| Assurance | Audit Branch and qualified independent sector reviewers |
| Classification | INTERNAL source requirements; ASSUMPTION proposed metric contracts |
| Review | Before adoption/use; definition, source, cohort, calendar or disclosure change |

## DEPENDENCIES

| Input | Required evidence | Missing response |
|---|---|---|
| Authoritative source | Accepted schema, primary key, scope and access/rights | UNAVAILABLE, not zero |
| Reporting frame | Expected units, cohort and period/calendar | No valid denominator or completeness claim |
| Domain interpretation | Competent owner and outcome/source applicability review | No ad hoc substitute measure |
| Calculation/review | Frozen query version and independent SQL/Python rebuild | Hold published result |

## REFERENCES

- [Healthcare outcome framework](../10_Healthcare/OUTCOME_FRAMEWORK.md): outcome domains and clinical limits.
- [Education outcome framework](../11_Education/OUTCOME_FRAMEWORK.md): attendance denominator, cohort completion, matched change and attrition.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): source-system operational reports.
- [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md) and [Data catalogue](../34_Data/DATA_CATALOGUE.md): coverage, periods and non-null query caveat.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): one metric definition/owner and adverse visibility.

## APPROVALS

| Review | Proposed role | Status | Required record |
|---|---|---|---|
| Metric definitions | Data Director and listed domain owners | PENDING | Per-metric source mapping and interpretation |
| Independent arithmetic/privacy | Audit and competent privacy reviewer | PENDING | Rebuild and disclosure checks |
| Adoption | Programme Owner | PENDING | Version-specific decision |

Role ownership is proposed, not an appointment. This dictionary reports no operating counts, resources or outcomes.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Initial proposed definitions, denominator rules and metric registration form |

## CROSS REFERENCES

- [DASHBOARD_ARCHITECTURE.md](DASHBOARD_ARCHITECTURE.md): result and lineage schema.
- [DATA_FRESHNESS_STANDARD.md](DATA_FRESHNESS_STANDARD.md): freshness/completeness contract.
- [EXECUTIVE_DASHBOARD.md](EXECUTIVE_DASHBOARD.md): restricted metric use.
- [PUBLIC_TRANSPARENCY_DASHBOARD.md](PUBLIC_TRANSPARENCY_DASHBOARD.md): publication restrictions.
- [Provincial monitoring](../27_Provincial_Models/PROVINCIAL_MONITORING.md): local returns and comparison limits.

## APPENDICES

### A. Universal Calculation Rules

All definitions below are proposed ASSUMPTION until adopted; their basis is the cited domain requirements. `Count` means count of distinct valid logical records under the stated key, never raw callback count. A ratio is numerator divided by denominator; display as percent only where the approved sample/disclosure rules support interpretation. A zero or unknown denominator yields NOT_CALCULABLE with reason, never zero percent. No numerical target, minimum sample, suppression threshold or alert tolerance is set here.

Every computed result carries scope, period/calendar/time zone, source vintage, numerator/denominator where relevant, unit, expected and observed coverage, missingness, source classification, confidence/limitations, query version and independent validation. Counts use a defined frame even when they have no mathematical denominator. Monetary values use exact decimals with currency and accounting basis; no unsupported FX, netting, rounding or cross-currency total. Unknown is never a confirmed zero or failure.

Keep planned, committed, provider-reported, independently verified and observed outcomes separate. Do not reclassify INTERNAL source data as VERIFIED because a calculation or hash is correct. Causal findings require a separate supporting evaluation design, not a dashboard trend.

### B. Proposed Definition Registry

| ID / accountable owner | Measure and authoritative source contract | Numerator/value and denominator/frame | Null, exclusion and interpretation rules |
|---|---|---|---|
| GOV-CE / Regional Director | Country eligibility status counts; versioned country case/CE system | Distinct current cases by all-PASS, held-unknown, held-disputed and evidenced-fail; frame is in-scope assessed activity cases at cutoff | Count cases, not countries unless separately deduplicated; unknown source frame is unavailable; no average CE score |
| GOV-PE / Regional Director | Provincial eligibility status counts; PE system linked to parent CE | Distinct local cases by current PE/parent status; frame is defined local assessment cases | A stale parent prevents current all-PASS; status is not operational delivery |
| OPS-DUE / Operations lead | Accepted due-task ratio; authorised work-package system | Due tasks accepted by cutoff / all non-cancelled tasks due in period under frozen schedule | Unknown completion remains in denominator and makes result incomplete; cancellations separately counted with reasons; no silent rescheduling |
| OPS-OPEN / Operations lead | Open case age; source case lifecycle | Per-case cutoff minus original received time for cases not closed at cutoff; frame is open in-scope cases | Unknown timestamps yield unknown age; show oldest known and unknown count; no invented business-hours adjustment |
| FIN-RECEIPTS / Finance Director | Bank-confirmed funding receipts; Finance reconciled bank-source records | Sum confirmed qualifying receipts in period, separately per currency/source category; frame is approved receipt ledger with bank evidence | Exclude pledges/commitments, internal transfers and duplicate statement entries; show reversals separately; no claim of spendable balance |
| FIN-OBLIGATIONS / Finance Director | Committed distributions by horizon; approved obligation source | Sum outstanding approved obligations by due period/currency/cohort; frame includes unresolved obligation states | Planned amounts separate; unknown source completeness prevents total-commitment claim; no invented yield or corpus availability |
| FIN-RECON / Finance Director | Reconciliation completion ratio; instruction/reconciliation sources | Distinct due instructions independently reconciled to required evidence / all instructions due for reconciliation by cutoff | Due rule from approved rail contract; uncertain, partial and disputed remain denominator and separate buckets; matched does not universally mean beneficiary credited |
| FIN-BREAKS / Finance Director | Unresolved reconciliation breaks and age; break source | Distinct unresolved break IDs at cutoff; age from first detection; frame all in-scope breaks | Separate currency/value where evidenced; multiple breaks on one instruction are not multiple payments; unknown detection time disclosed |
| EDU-ATT / Education Director | Observed attendance ratio; required-session and attendance sources | Attended required learner-sessions / all required learner-sessions for active enrolment in period | Cancelled sessions excluded under recorded policy; unknown attendance remains denominator but not known absence; label incomplete and withhold complete-period comparison |
| EDU-FOLLOW / Education Director | Assessment follow-up coverage; baseline/follow-up source | Baseline-assessed learners with usable follow-up / baseline-assessed learners | Distinguish unmatched, invalid and missing follow-up; source unknown means unavailable; no inference of missing learners' attainment |
| EDU-CHANGE / Education Director | Matched learning change; validated assessment records | Mean of follow-up minus baseline scores across valid matched pairs; denominator is valid pair count | Comparable instrument/scale required; show baseline cohort, pairs and attrition; no pairs means not calculable; descriptive not causal |
| HLTH-REF / Health Director | Verified referral closure ratio; qualified provider referral records | Due referrals with source-confirmed closure by cutoff / all referrals due under approved clinical definition | Unknown outcome remains denominator; show closures by clinical disposition; administrative closure is not recovery |
| HLTH-ADVERSE / Health Director | Recorded adverse events; restricted clinical reporting source | Distinct in-scope recorded events in period; frame defined providers/services and reporting completeness | No generic rate without approved exposure denominator; zero needs independent channel/coverage review and does not prove safety or reporting failure |
| RIGHTS-CONCERNS / Protection lead | Concerns and referrals; restricted grievance/safeguarding sources | Distinct concerns received and referral events in period, separately; each has its own source frame | Categories are not additive; case closure is not harm prevented; public release only after privacy review |
| ACCESS-BARRIERS / Inclusion lead | Recorded access barriers and disposition; service journey source | Distinct barrier cases by stage/channel and unresolved/resolved/unknown disposition; frame in-scope recorded journeys | Same case changing channel counted once; no inferred sensitive traits; absence of complaints is not absence of barriers |
| DATA-COVERAGE / Data Director | Expected-return completeness; source manifest | Valid observed required reporting units / all expected required units for declared scope/period | Frame must be source/contract-derived; non-null-only query cannot prove completeness; missing, rejected and disputed units separate |
| DATA-FRESH / Data Director | Source freshness state and age; freshness contract/watermark | Per source age and deadline comparison under DATA_FRESHNESS_STANDARD; frame registered required sources | No approved timing/watermark means UNKNOWN, not fresh; no combined fleet-health average |
| ATLAS-COVERAGE / Data Director | Statistical observation coverage; licensed observation/reference store | Distinct eligible geographic units with valid observation for requested indicator/period / all units in approved reporting frame | Publisher aggregates excluded from country denominator; latest non-empty values with mixed years cannot represent one common-year coverage rate |

Financial measures distinguish corpus and distributable yield when presented, using Finance's separately evidenced accounting categories. No net asset value, funded-horizon ratio or coverage estimate is manufactured from this dictionary. Register any additional metric before display; an unavailable source is not permission to substitute another construct.

### C. Metric Registration Form

Required fields: metric_id/version; name; decision question; accountable named owner and reviewer; evidence class; permitted audiences; source system/fields and keys; lawful basis/licence; scope/cohort/geography/boundary; period/calendar/zone; numerator; denominator or explicit count frame; formula; inclusions/exclusions; deduplication and correction rules; null/zero states; units/precision/rounding; comparability constraints; expected frame; freshness contract; privacy/suppression rule; threshold parameter references; query/test/rebuild references; approval and review trigger.

An owner changing a denominator, eligibility rule, source basis or meaning creates a new semantic definition version and discloses comparability. A source correction without meaning change produces a new result version with restatement; retain the old output. No unreviewed metric name can be reused for a different denominator in a public view.

### D. Workflow and Exception Handling

1. Domain owner submits the registration form and source mapping. Data steward checks whether an equivalent definition already exists.
2. Analyst implements the definition against a frozen authorised extract in reproducible SQL/Python. Do not manually transcribe operational totals into a dashboard spreadsheet.
3. Independently rebuild totals, keys, denominators, missingness and scope. Reject denominator mismatch, duplicate logical events or unsupported unit conversion.
4. Domain reviewer approves interpretation; privacy reviewer approves the audience projection. Unset threshold means no red/green compliance verdict from that threshold.
5. Human release authority approves exact metric/result versions. Monitor source changes and trigger correction/review, with adverse findings retained visibly.

Unknown source coverage blocks claims of full programme totals. Conflicting sources remain DISPUTED; do not average them. Small/unsafe groups remain suppressed or coarsened under reviewed rules, with complementary suppression where needed. Human financial decisions remain in authenticated RBAC/maker-checker systems; metrics grant no execution authority or AI governance change.

### E. Verification Cases

For each metric test duplicate keys, known zero, unknown value, zero denominator, missing expected frame, late correction, changed period, out-of-scope geography and disclosure restriction. For rates verify numerator is a valid subset of its denominator where defined; impossible ratios are invalid, not clipped. For matched change test unmatched records and changed scales. For Finance test mixed currencies and internal transfers. Verification form records input fixture/source, expected/observed result and state, query/rebuild versions, independent reviewer, defects and retest. These are test requirements, not populated results.