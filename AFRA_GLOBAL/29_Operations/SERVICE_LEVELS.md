# Service Levels

| Field | Value |
|---|---|
| Document ID | AFRA-29-SERVICE-LEVELS |
| Version | 1.0.0 |
| Status | DRAFT - proposed service measurement and agreement procedure |
| Prepared | 2026-09-08 |
| Purpose | Define measurable service obligations, transparent reporting and breach handling without inventing commitments. |
| Scope | Development-programme intake, referral, delivery support, case response and operational availability; excludes clinical guarantees and payment execution. |
| Proposed accountable role | Chief Operating Officer; appointment not established here |
| Proposed custodian | Service performance owner, designated per service before activation |
| Evidence basis | INTERNAL source documents; proposed measurement design; service targets and observed performance UNSET |
| Review | Monthly reporting under REP-01; agreement review before adoption and after scope or dependency changes |

## DEPENDENCIES

| Dependency | Required input | Control if missing |
|---|---|---|
| Service definition | Approved scope, users, channels, locations and accountable delivery body | Do not publish a service promise |
| Staffed calendar | Time zone, coverage windows, holidays, emergency route and coverage evidence | Report calendar UNSET; do not calculate business-time compliance |
| Target authority | Evidence-based proposal and applicable Charter parameter/adoption decisions | Targets remain UNSET, not defaulted |
| Source records | Case events, monitoring intervals, original timestamps and audit history | Report metric unavailable with coverage limitation |
| Operational capacity | Staff competence, supplier obligations, tested continuity and finance-reviewed commitment basis | Hold new or expanded commitment pending review |
| Independent review | Separate reviewer able to reproduce the result | Mark report unvalidated and withhold performance conclusion |

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): Articles 3, 4 parameter control, REP-01..07, Article 6 and SUS-01..05.
- [Operations manual](OPERATIONS_MANUAL.md): service activation, source records and closure evidence.
- [Operations quality standard](QUALITY_STANDARD.md): source-system traceability and incident reporting.
- [Workforce policy](WORKFORCE_POLICY.md): staffing and protection considerations; its categorical status assertions require evidence review as set out in the manual.

## APPROVALS

| Decision | Proposed accountable reviewer | Recorded status | Required record |
|---|---|---|---|
| Measurement definition | Service owner and data owner | PENDING | Versioned definitions and source mapping |
| Capacity and dependency feasibility | Operations and relevant delivery directorate | PENDING | Workload, staffing and supplier evidence |
| Evidence review | Audit Branch | PENDING | Independent calculation and exceptions |
| New quantitative assumptions | Programme Owner through Charter process | PENDING | Parameter decision before commitment adoption |
| Agreement adoption | Human authority under applicable delegation | PENDING | Approved scope, target version and effective date |

No service promise or contract is approved by this document.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot, Operations documentation stream | Proposed agreement, measurement and breach-control procedure |

## CROSS REFERENCES

| Document | Relationship |
|---|---|
| [Operations manual](OPERATIONS_MANUAL.md) | Activation and delivery workboard |
| [Delegated authority matrix](../09_Governance/DELEGATED_AUTHORITY_MATRIX.md) | Source of human adoption authority, subject to evidence of applicability |
| [Data protection policy](../30_Policies/DATA_PROTECTION_POLICY.md) | Restricted source access and reporting disclosure |
| [Risk register](../30_Policies/RISK_REGISTER.md) | Persistent capacity and performance risks |
| [Safeguarding policy](../30_Policies/SAFEGUARDING_POLICY.md) | Protective handling takes priority over ordinary queue targets |

## 1. Status and Interpretation

The cited records establish programme design requirements, not live service
performance. Actual coverage, capacity, agreed targets and service-level attainment
cannot be determined from the available data. UNSET is not zero and is not failure
against a target that was never adopted. It does prevent representing the service
as committed or compliant without the required evidence.

The following measurement rules are proposed design decisions for review. Proposed
metric identifiers are local design references, not additions to the Charter.
No response threshold, availability percentage or compensation entitlement is set
here. Any new numeric target must pass the Charter parameter process and the
applicable human approval process before it is communicated as a commitment.

## 2. Establish or Change an Agreement

Trigger: a new service, proposed target, materially changed demand, repeated breach,
supplier change or participant-accessibility need affecting delivery.

1. The service owner completes Appendix A, distinguishing participant commitments
   from internal working objectives and supplier contracts.
2. The data owner identifies source systems, event fields, query versions and known
   coverage gaps. Run a labelled measurement rehearsal; do not treat it as live history.
3. Operations reviews staffing, lawful/competent delivery, peak-demand evidence,
   accessibility, supplier dependencies and tested recovery. Missing evidence stays
   UNSET; historic or future demand must not be invented.
4. Propose targets with evidence, method, assumptions and review dates. Obtain any
   required Charter parameter decision before adoption. Finance reviews the basis
   for commitments without Operations moving or approving money.
5. Audit Branch reviews definitions and reproducibility. Route legal questions on
   contractual obligations or participant terms to The Jurist / Lex; this is not a
   legal opinion or a determination of enforceability.
6. Record the human approval, effective date, scope and version. Publish accepted
   terms in accessible language and record how users were notified.
7. Keep the previous version for historic assessment. Do not apply relaxed targets
   retroactively to remove breaches. If scope spans a version change, report periods
   separately or disclose an exact, reproducible split.

Output: approved agreement or a held proposal listing unresolved inputs and owners.

## 3. Measurement Catalogue

| Proposed metric | Start and end evidence | Calculation basis | Target state |
|---|---|---|---|
| OPS-SL-ACK: acknowledgement | Source receipt to an attributable acknowledgement delivered through the agreed channel | Elapsed time; automated receipt shown separately from substantive response | UNSET |
| OPS-SL-RESP: substantive response | Receipt to a competent response addressing the request and next action | Elapsed time on the agreement's specified clock | UNSET |
| OPS-SL-RESOLVE: resolution | Receipt to verified fulfilment of acceptance criteria | Gross elapsed time plus any separately justified adjusted time | UNSET |
| OPS-SL-REF: referral acceptance | Referral dispatch to receiving provider's recorded acceptance | Elapsed time; dispatch alone is not acceptance or completed care | UNSET |
| OPS-SL-AVAIL: availability | Approved monitoring intervals covering the committed service window | Good, bad and unknown duration reported separately | UNSET |
| OPS-SL-REOPEN: reopened cases | Verified closure followed by reopening of the same underlying issue | Count linked reopened cases and disclose observation horizon | UNSET |
| OPS-SL-BACKLOG: overdue/open work | Receipt, due time if adopted, and current status at extraction | Open count and exact age; overdue only where an applicable due time exists | UNSET |

Service outcomes remain defined by the delivery directorate. A response-time metric
does not establish successful treatment, learning, housing habitability, payment or
beneficiary satisfaction. No financial balance or settlement status is inferred from
an operational case being closed.

## 4. Clock and Denominator Rules

Preserve source timestamps and time zones. For elapsed-time comparison, convert to
UTC using recorded offsets/time-zone rules and disclose the conversion. A local
timestamp ambiguous at a clock change is UNRESOLVED until its offset is verified;
never guess it. Keep the original received time when an offline case is uploaded.

For each measurable case, gross duration is end timestamp minus receipt timestamp.
If approved service hours apply, count only the intersection with the versioned
service calendar. The agreement must state which clock drives each commitment.
Show gross and adjusted duration separately; preserve every approved pause with
reason, start, end, authorisation and participant notice. Internal backlog and supplier
delay do not become pauses simply because they are inconvenient. Harm escalation is
never suspended by a measurement pause.

| Issue | Proposed reporting treatment |
|---|---|
| Duplicate messages | Link to canonical case; keep message count separate from unique-case count |
| Cancellation/withdrawal | Separate outcome category; never successful resolution |
| Open cases not yet due | Report age and pending state, separate from completed-duration statistics |
| Open cases already due | Include as missed commitments in the due-cohort metric |
| Missing end evidence | Unknown result, not successful completion |
| Reopening | Preserve original closure and add reopening event; no destructive clock reset |
| Missing calendar/target | Timing may be observed where possible; target compliance unavailable |
| Planned maintenance | Exclude only when the adopted agreement explicitly permits it; report gross interruption as well |
| Monitoring gaps | Unknown time, never good uptime by default |

For a due-cohort report, select unique cases whose approved due time falls within
the report period. Classify each as MET, MISSED or UNKNOWN against the target version
effective for that case. Report the case count and all three counts. Calculate
attainment as `MET / (MET + MISSED)` only with complete cohort coverage and no UNKNOWN
results. Otherwise withhold the overall attainment percentage and show unresolved
counts. If the denominator is zero, report NOT APPLICABLE, not full compliance.

For availability, construct non-overlapping approved service intervals. Within each,
classify monitoring evidence as GOOD, BAD or UNKNOWN. Require the durations to sum
to the observed committed window. Compute `GOOD / (GOOD + BAD)` only if UNKNOWN
duration is zero and the denominator is nonzero. Disclose approved exclusions and
partial periods. Coverage gaps cannot disappear through aggregation.

## 5. Reporting and Independent Verification

Prepare the monthly operational report under REP-01. The data owner preserves a
read-only extraction reference, query/script version, extraction time, selection
filters, source period, target/calendar version and evidence classification.

1. Reconcile the source event count to canonical cases and document duplicates,
   invalid timestamps, missing events and excluded records.
2. Execute calculations in SQL/Python with a reproducible query or script. No
   spreadsheet becomes an alternative operational source of record.
3. Have an independent reviewer recompute the same cohort and verify selected
   cases, including missed and unknown cases, against source history.
4. Test boundary cases: a case exactly due, overdue and still open, duplicate,
   reopened, cancelled, ambiguous timestamp, empty cohort and monitoring gap.
   A case resolved exactly at the approved deadline is MET; one after it is MISSED.
5. Withhold metrics that fail validation; publish the evidence limitation and
   remediation owner, not an unsupported service-performance conclusion.
6. Disclose restatements, original values and reasons; report adverse results as
   prominently as favourable ones. Avoid identifying participants in public reports.

## 6. Breach and Capacity Response

The duty lead records a suspected or confirmed breach as soon as identified, citing
the affected agreement, cases, observation and source. Safety concerns enter the
incident/safeguarding route immediately, without waiting for the monthly report.

The service owner assesses impact, protects affected participants and assigns
recovery actions. Communicate known facts, limitations, the next review time and
available alternatives through approved contacts. An expected recovery time is a
labelled estimate with a basis, not a guarantee.

For repeated or material breaches, open a corrective-action record and a linked
programme risk. Review demand, capability and dependencies before promising more
capacity. Where sustainability evidence fails, apply the Charter's intake and
commitment rules through the proper human authority. Do not conclude that funding
is absent merely because the supporting record is unavailable.

Closure requires verified restoration, assessment of affected cases, owner review
and independent confirmation of any corrected metric. Contractual remedies are
referred to procurement/counsel and Finance; this procedure creates no automatic
credit, payment or waiver.

## APPENDIX A - Service Agreement Form

| Field | Required entry |
|---|---|
| Identity | Service ID, version, users, location and accountable delivery body |
| Contact and access | Staffed hours/time zone, channels, language/accessibility support and verified urgent route |
| Commitments | Metric ID, target or UNSET, unit, clock, scope and funding/capacity evidence |
| Rules | Eligibility, exclusions, pause rules, due-time derivation and target-version application |
| Measurement | Source system/fields, query version, coverage checks and named record owner |
| Recovery | Dependency obligations, escalation, safe alternatives and tested recovery reference |
| Authority | Charter parameter decision, review evidence, adoption decision and effective date |
| Review | Review date, change triggers, participant notice and withdrawal process |

## APPENDIX B - Performance and Breach Record

| Field | Required entry |
|---|---|
| Period and provenance | Service, report period, time zone, extraction reference and preparation time |
| Cohort | Inclusion rules, unique cases, duplicate treatment and MET/MISSED/UNKNOWN counts |
| Availability | GOOD/BAD/UNKNOWN durations, approved exclusions and interval reconciliation |
| Calculation | Formula, reproducible script/query reference, denominator and output classification |
| Validation | Independent reviewer, recomputation result and unresolved discrepancy |
| Breach action | Incident reference, impact, accountable owner, action and next review time |
| Communication | Approved notice, audience, delivery evidence and privacy restriction |
| Closure | Verification evidence, decision, retained prior version and any restatement |