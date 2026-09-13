# Data Freshness Standard

| Field | Value |
|---|---|
| Title | AFRA Global - Data Freshness and Completeness Standard |
| Document ID | AFRA-35-DATA-FRESHNESS-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed timing/quality contract; no numerical service target adopted |
| Prepared | 2026-09-08 |
| Purpose | Distinguish source age, retrieval age, reporting completeness and fitness for a decision. |
| Scope | Source/result freshness, missingness, late corrections, alerts and verification; excludes live monitoring claims. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.8, RISK-07 and ATL-08 |
| Accountable role | Data Director; named source owners required |
| Assurance | Audit Branch independent of source preparation |
| Classification | INTERNAL evidence requirements; ASSUMPTION proposed freshness rules |
| Review | Before adoption/source onboarding; calendar, source cadence, decision horizon or incident change |

## DEPENDENCIES

| Input | Required evidence | Unknown response |
|---|---|---|
| Source clock/calendar | Source event/publication semantics, time zone, expected schedule and validity | No fresh/stale verdict from guessed timing |
| Adopted freshness budget | Owner, decision-use basis, threshold parameter, review date and approval | UNKNOWN_POLICY, not green |
| Expected reporting frame | Required units/periods from approved source contract | Completeness unknown |
| Watermark and collection evidence | Last complete source position, successful receipt, failures and correction history | Fresh retrieval cannot imply fresh records |
| Response ownership | Verified incident contacts and service agreement | Record notification uncertainty, not implied continuous cover |

## REFERENCES

- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): freshness and completeness on the dashboard itself.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): source-time reporting and independently checked releases.
- [Service levels](../29_Operations/SERVICE_LEVELS.md): agreed timing and breach method ownership.
- [Data catalogue](../34_Data/DATA_CATALOGUE.md): non-null-only extraction caveat.
- [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md): observation-year visibility and missing data.

## APPROVALS

| Review/decision | Proposed role | Status | Required record |
|---|---|---|---|
| Source timing contracts | Data Director and source owners | PENDING | Calendar, watermark and decision-use basis |
| Independent quality review | Audit Branch | PENDING | Boundary and failure-path test findings |
| Adoption | Programme Owner | PENDING | Version-specific decision |
| Numeric freshness/alert parameters | Applicable authorised process | UNSET here | Explicit basis, owner, review date and approval |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed freshness/completeness states, source contract and test instrument |

## CROSS REFERENCES

- [DASHBOARD_ARCHITECTURE.md](DASHBOARD_ARCHITECTURE.md): manifests and separate quality dimensions.
- [METRIC_DICTIONARY.md](METRIC_DICTIONARY.md): DATA-COVERAGE and DATA-FRESH.
- [EXECUTIVE_DASHBOARD.md](EXECUTIVE_DASHBOARD.md): degraded and decision-hold displays.
- [PUBLIC_TRANSPARENCY_DASHBOARD.md](PUBLIC_TRANSPARENCY_DASHBOARD.md): public as-of dates and correction notices.

## APPENDICES

### A. Source Timing Form

All timing design choices are proposed ASSUMPTION for adoption review. No numeric budget or local calendar is inferred. Report cadence under REP-01 is not automatically the source freshness budget.

| Field | Contract |
|---|---|
| source_id/version, owner | Authoritative source contract and named accountable human |
| decision_use | Exact operational, financial, statistical or public decision and permitted historical use |
| observation_time | Actual event/reference period and source time zone |
| publication_time | Publisher-issued release/correction time, distinct from observation date |
| watermark | Last complete source position/period and proof of completeness; latest event time alone is insufficient |
| retrieved_at, validated_at, released_at | Separate UTC instants; preserve source zone and conversion method |
| expected_schedule | Source calendar, holidays/cutoffs where evidenced, period closure and expected release rule |
| budget_ref | Adopted lag/age allowance, basis, owner, review date and parameter approval; no default value |
| expected_frame | Required sites/records/periods and inclusion rule/version |
| late_data_policy | Source-supported correction window and finality status; provisional versus closed period |
| failure_route | Verified owner/contact, service agreement and acknowledgement requirement |
| audit | correlationId, causationId, timestampUtc, eventType, source/result versions and evidence |

Historical statistics may be the most recently published release yet refer to an older observation year. Display both facts. “Latest available” never means “current year,” and a newly downloaded old file has fresh retrieval but old observations.

### B. Deterministic Freshness and Completeness Method

1. Validate timestamps, time zones, source semantics and adopted budget. A malformed timestamp or future watermark beyond an approved clock tolerance is INVALID; without a tolerance/basis, refer for review, not automatic correction.
2. For an event-fed source, calculate age as as-of time minus last complete watermark time. Compare it with the adopted maximum lag. Without completeness proof, watermark or policy, freshness is UNKNOWN.
3. For scheduled releases, derive the expected publication deadline from the approved calendar and allowance. Before that deadline, identify whether the last required release is present. After it, a missing required release is OVERDUE. Do not compare annual statistics with a minute-based operational budget.
4. Compute retrieval age separately as as-of minus last successful receipt. Track failed attempts without resetting successful-retrieval or source-freshness timestamps.
5. Compute completeness as valid observed required units (numerator) divided by all expected required units (denominator), using matching scope/period. Reject duplicates from the numerator; identify missing, invalid and disputed units separately. A zero or unknown denominator yields NOT_CALCULABLE completeness, not full coverage.
6. Independently validate timing and coverage from source manifests. Record the calculation in reproducible SQL/Python for actual releases, with a separate rebuild. No measured ages or ratios are supplied here.

| Dimension/state | Meaning | Display/decision behaviour |
|---|---|---|
| FRESH_FOR_CONTRACT | Required source position/release is within adopted policy | Display source period and exact policy scope; not universal real-time status |
| STALE / OVERDUE | Evidenced source age/deadline exceeds policy | Show last valid snapshot with explicit warning; block decisions requiring current evidence |
| UNKNOWN_POLICY / UNKNOWN_WATERMARK | Required timing basis/evidence missing | Show unknown and evidence request; no compliant verdict |
| UNAVAILABLE | Source cannot currently be retrieved | Preserve prior as-of state with outage indicator; never zero-fill |
| INVALID / DISPUTED | Timestamp/schema invalid or source records conflict | Quarantine affected result and hold claim |
| COMPLETE / INCOMPLETE / UNKNOWN completeness | Required frame fully covered, partially covered, or not determinable | Display separately from freshness and value |

A value can be OBSERVED_ZERO and STALE at once. A fresh source can be incomplete. Privacy SUPPRESSED is separate from both; it does not mean stale or no observations.

### C. Monitoring, Alert and Correction Workflow

At source onboarding, owner and Data steward agree timing semantics, frame, decision-use requirements and failure routes. At each extract, validate source progress, coverage and errors before publishing metric results. Join dependent sources by compatible cutoffs; never use the newest timestamp among inputs to label the whole result fresh.

For a derived result, retain per-input quality and expose any required-input failure. Withhold the affected numerical claim if inputs cannot support its meaning; a deliberately partial sum requires a separately defined partial-scope result with coverage, never a full total label. Record the last independently validated result as historical, not current.

On stale/unavailable/invalid status, open one deduplicated issue per source/version/failure episode, record correlation and impact, notify the verified owner and retain acknowledgement. Repeated failed notifications escalate through the adopted incident arrangement. No arbitrary alert threshold, staffing coverage or successful message delivery is assumed.

Late records or source corrections produce a new extract and dependent results. Record prior/new values or states, affected period, source reason, computation versions and independent validation. Notify consuming reports and public publisher. A successful transport retry does not close an evidence defect; closure requires validated progress/completeness or a reasoned change to the affected scope through its authority.

### D. Exceptions and Verification Form

Exception record: source/contract; failure type; detected_at; last complete watermark; last successful retrieval; expected deadline/frame; affected metric/release IDs; safe display; owner; actual notifications; corrective source/version; independent checks; closure and next review. Source clock correction retains original timestamps and method; do not silently rewrite history.

| Test case | Expected result |
|---|---|
| Fresh download of old records | Retrieval age changes; observation/watermark age does not |
| Empty non-null-only query | No completeness or zero-population inference |
| Unknown freshness budget | UNKNOWN_POLICY, not FRESH_FOR_CONTRACT |
| One source fresh, another required input stale | Derived result exposes dependency failure; no newest-time shortcut |
| Deadline boundary and source-zone conversion | Deterministic contract-based result with preserved original zone |
| Missing scheduled probe/return | Incomplete/unknown, not confirmed failure or success |
| Late correction of closed period | Versioned restatement and independent recalculation |
| Restart after outage without source progress | No false recovery based solely on HTTP success |

Verification form: source/metric versions; approved timing/frame basis; isolated fixture or authorised source snapshot; expected/observed states and ages; independent calculation reference; reviewer; defects and retest. Fixtures never enter live reporting. Actual source schedules, timing budgets, coverage and operational readiness cannot be determined from these documents alone. Human decision authority and existing AI governance remain unchanged.