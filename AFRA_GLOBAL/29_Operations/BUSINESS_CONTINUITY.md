# Business Continuity

| Field | Value |
|---|---|
| Document ID | AFRA-29-BUSINESS-CONTINUITY |
| Version | 1.0.0 |
| Status | DRAFT - proposed continuity procedure; operational readiness and exercises not evidenced |
| Prepared | 2026-09-08 |
| Purpose | Preserve participant and worker safety, maintain authorised minimum service and verify recovery after disruption. |
| Scope | Development-programme people, facilities, communications, records, suppliers and service dependencies; excludes financial execution and technical authority changes. |
| Proposed accountable role | Chief Operating Officer; no appointment made here |
| Proposed custodian | Continuity coordinator designated before service activation |
| Evidence basis | INTERNAL Charter and source documents; scenarios and procedures are proposed design decisions |
| Review | Before activation, after a material change or invocation, and through an approved exercise schedule |

## DEPENDENCIES

| Dependency | Evidence required | Consequence if unavailable |
|---|---|---|
| Business impact assessment | Service owner-approved essential outcomes, dependency map and impact over time | Recovery priority remains provisional; no readiness claim |
| Recovery objectives | Approved maximum tolerable disruption, recovery time and recovery point by service | Objectives UNSET; cannot claim objective attainment |
| Competent workforce | Named cover, engagement/competence evidence and safe working conditions | No unsafe reassignment or invented standby capacity |
| Alternate delivery route | Qualified provider/facility, authority, capacity, privacy and contractual evidence | Alternative NOT VERIFIED; choose authorised safe suspension where needed |
| Data recovery | Restorable source records, controlled backups, access and tested reconciliation | Restrict affected processing; do not recreate facts from memory |
| Resources | Finance-reviewed evidence for continuity commitments and operating cost | Hold unsupported new commitments; missing evidence is not proof of absent funding |
| Contact and incident arrangements | Verified primary/alternate routes and competent decision makers | Escalate the coverage gap; no assumption that an unanswered message was received |

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): Articles 2.5, 3, RISK-06..07, REP-01..07, Articles 5-8 and sector service safeguards.
- [Operations quality standard](QUALITY_STANDARD.md): continuity plans must be tested, not merely written.
- [Operations manual](OPERATIONS_MANUAL.md): service activation and controlled operational records.
- [Service levels](SERVICE_LEVELS.md): calendars, service commitments and measured interruption.
- [Incident management](INCIDENT_MANAGEMENT.md): severity, incident command and evidence-led closure.
- [Workforce policy](WORKFORCE_POLICY.md): worker safeguards and field-readiness considerations, subject to evidence review of categorical status assertions.

## APPROVALS

| Decision | Proposed role | Recorded status | Evidence required |
|---|---|---|---|
| Impact assessment and service priorities | Operations and relevant delivery directorates | PENDING | Signed service-specific assessment |
| New quantitative objectives | Programme Owner through Charter parameter process | PENDING | Parameter decision before operational adoption |
| Strategy and safe fallback | Service owner with competent safety/data/technical reviewers | PENDING | Feasibility, resource and control evidence |
| Test assurance | Audit Branch | PENDING; no exercise claimed performed | Independent test report and defect disposition |
| Plan adoption | Programme Owner | PENDING | Version, effective date and invocation authority |

These are proposed functions, not evidence of actual appointments or approvals.
Activation of a continuity plan does not authorise payments, infrastructure changes
or changes to AI governance outside their existing controls.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot, Operations documentation stream | Proposed impact assessment, continuity lifecycle, recovery tests and forms |

## CROSS REFERENCES

| Document | Relationship |
|---|---|
| [Incident management](INCIDENT_MANAGEMENT.md) | Incident manager coordinates disruption and protective response |
| [Service levels](SERVICE_LEVELS.md) | Availability, participant commitments and breach reporting |
| [Workforce policy](WORKFORCE_POLICY.md) | Competence, field safety and safe working limits |
| [Data protection policy](../30_Policies/DATA_PROTECTION_POLICY.md) | Access restrictions, residency, retention and recovery disclosure |
| [Safeguarding policy](../30_Policies/SAFEGUARDING_POLICY.md) | Safe alternative care/contact arrangements |
| [Risk register](../30_Policies/RISK_REGISTER.md) | Shared dependency and residual continuity risks |

## 1. Design Status and Objective Control

This document supplies a procedure and forms, not evidence that continuity
capabilities, providers, backups, funding or facilities exist or do not exist.
Their actual availability and suitability cannot be determined from the records
examined here. Before reliance, obtain current service-specific evidence and test it.

All new recovery objectives remain UNSET. The local identifiers below identify
proposals to prepare; they do not amend the Charter's parameter registers.

| Proposed local reference | Definition | Required basis and owner |
|---|---|---|
| OPS-BC-MTD | Maximum tolerable disruption before unacceptable impact | Service owner assessment with participant-safety and domain review |
| OPS-BC-RTO | Target elapsed time from disruption to verified minimum service | Demonstrated recovery capability, capacity and MTD assessment |
| OPS-BC-RPO | Maximum tolerable age of the latest recoverable source record at disruption | Record owner assessment of loss, lawful retention and reconciliation requirements |
| OPS-BC-MIN | Minimum safe service output and capacity | Competent delivery owner, evidenced resources and approved participant commitments |
| OPS-BC-OBS | Observation period and conditions before full return | Risk-based service owner proposal and independent test review |
| OPS-BC-EX | Exercise frequency and coverage | Risk-based assurance proposal plus material-change triggers |

Quantitative proposals require evidence, units, source, scope, review date and the
Charter amendment/parameter process before adoption. An RTO must fit within the
accepted tolerable-disruption boundary; conflicting objectives block approval.
Neither 'zero loss' nor continuous availability is assumed. Safety-critical
requirements belong to competent domain owners, not generic IT recovery targets.

## 2. Business Impact Assessment

Trigger: proposed activation or a change to service, location, records, workforce,
supplier or commitments. The service owner completes Appendix A with the continuity
coordinator, record owner and relevant delivery specialist.

1. Identify essential participant outcomes and existing approved commitments; keep
   development delivery separate from AFRA's regulatory role.
2. Map each activity to people, facilities, systems, records, utilities, suppliers
   and upstream/downstream services. Record common dependencies and concentration.
3. Assess consequences as disruption persists: safety, access, safeguarding,
   privacy, commitments and operational backlog. State evidence and uncertainties;
   do not invent affected populations, loss estimates or demand forecasts.
4. Identify a minimum safe service, permitted deferrals and activities that must
   stop when required controls are unavailable. Do not redefine eligibility or
   deprioritise participants on political, religious or ethnic grounds.
5. Propose objectives and recovery order using actual dependencies and impact.
   A shared identity/record dependency may need restoration before several services.
6. Check strategy feasibility, resource evidence, people cover and alternate routes.
   Counsel determines jurisdiction-specific legal questions; this is not an opinion.
7. Obtain service-specific approval and retain the evidence and open risks. UNKNOWN
   mandatory controls mean NOT READY for the affected activity.

Output: a versioned assessment and dependency-led recovery sequence, or an explicit
held readiness decision with the evidence required to proceed.

## 3. Proposed Disruption Strategies

| Scenario, not a historical event | Initial protective action | Conditional continuity option | Required recovery evidence |
|---|---|---|---|
| Primary site inaccessible | Account for staff through safe contacts; restrict unsafe access | Verified alternate site/provider or authorised safe suspension | Competent site-safety acceptance and service checks |
| Key staff unavailable | Identify uncovered competent functions and safe workload | Verified trained deputy; defer activity with no qualified cover | Coverage acknowledgement, competence and safe-rest checks |
| Communications interruption | Use verified alternate route and restricted local records | Approved alternative channel with identity/privacy checks | Bidirectional contact test and missed-message reconciliation |
| Case system unavailable | Preserve received requests and original times securely | Authorised minimal offline intake; no entitlement/payment decisions from unverified data | Restore test, upload receipts and duplicate reconciliation |
| Corrupted records or suspected compromise | Preserve originals; isolate affected processing through authorised technical responders | Known acceptable recovery point after security review | Integrity checks, access tests and reconciliation against authoritative sources |
| Supplier or utility disruption | Assess affected service and participant safety | Pre-assessed alternate with current capacity evidence | Accepted output and dependency function verified |
| Finance confirms unsustainable commitment basis | Refer to authorised governance/Finance and protect transparent communication | Apply Charter intake/commitment rules; no substitute funding assumptions | Approved disposition and renewed sustainability evidence |

No substitute provider, channel, site or backup is assumed ready merely because it
is listed. Never transfer personal records to an unapproved location or remove
privacy/safeguarding controls to regain availability. Clinical triage and care
continuity are directed by licensed practitioners under applicable national rules.

## 4. Invocation, Command and Communication

The incident manager proposes invocation when disruption threatens the approved
minimum safe service or objectives, or a mandatory control fails. Serious safety
concerns use emergency routes without waiting for an objective to be breached.

The designated human invocation authority records scope, reason, current evidence,
incident link, strategy version, decision time and next review. If no competent
authority can be reached, record failed escalation and use already authorised
protective measures only; do not assume emergency powers or fabricate approval.

The continuity coordinator maintains the recovery workboard. Service owners accept
domain recovery; authorised technical teams manage systems within existing change
controls; the record owner controls reconciliation; the communications lead sends
reviewed updates; Audit Branch independently assesses evidence. These assignments
must be named and acknowledged before they are relied upon.

Inform affected people of actual service limits, safe alternatives, contact route
and next update checkpoint. Identify forecasts as forecasts with evidence and
uncertainty. Unverified restoration times are not promises. Keep confidential
case details out of general notices and preserve accessible language/support routes.

## 5. Controlled Offline Work and Recovery

1. Where approved, open a restricted offline register with unique temporary
   references, receipt time/zone, minimum necessary content and accountable owner.
2. Record every custody transfer and protect access. No general-purpose shared
   spreadsheet becomes the authoritative service-performance source.
3. Preserve source records and logs before recovery. Authorised technical personnel
   restore into an appropriate controlled environment and record actual recovery
   point, observed results and changes made.
4. Compare recovered records to the authoritative source/checkpoint. Check identity,
   permissions, consent, record counts, version history and representative content;
   count agreement alone does not prove record integrity.
5. Reconcile offline entries individually, mapping each temporary ID to a source
   case and preserving original time. Link duplicates; retain rejection reasons.
   Compare entries received, accepted, linked and unresolved with no silent loss.
6. Resolve uncertain financial states through Finance's authoritative reconciliation.
   Do not replay payment instructions or use restored operational records as proof
   of bank settlement. Automated recovery does not bypass its own execution gate.
7. Test end-to-end minimum service, protective reporting, upstream dependencies and
   participant access with controlled test cases. Do not call the programme recovered
   from a server health response alone.
8. Hold return if mandatory controls fail, records remain materially unreconciled or
   safe capacity is not evidenced. Use the authorised safe fallback and escalate.

## 6. Return to Normal Service

The service owner recommends staged return after acceptance criteria pass. The
human authority reviews incident impact, domain acceptance, data reconciliation,
safe staffing, supplier availability, monitoring and remaining risks. Mandatory
failed controls cannot be waived as residual risks.

Record the approved scope and observation period, keep the fallback available
where lawful and safe, and monitor against the agreed criteria. Revert to the
approved fallback if criteria fail; any technical rollback uses its existing
authorisation process. Close continuity invocation only after independent review
and participant communications; linked incident investigation may remain open.

## 7. Exercise and Verification Protocol

An untested plan is NOT TESTED, not ready. Proposed sequence: tabletop review of
impact and authority, contact exercise, controlled record-restoration exercise,
then end-to-end service recovery in an authorised test environment. Scope and
schedule require approval; do not infer they have occurred.

Use labelled test data and segregate it from production records and metrics. No
exercise moves money, alters AI authority or disrupts live delivery without its
separate authorisation. Define stop conditions for unsafe exposure, unexpected
live impact, loss of contact or breached exercise scope.

| Test | Pass evidence | Failure/unknown handling |
|---|---|---|
| Primary contact unavailable | Verified alternate acknowledges and accepts role | Fix coverage and repeat; unreceived dispatch is not success |
| Restore records | Recovered content/access verified against source and reconciled | Preserve defect evidence; no recovery-readiness claim |
| Lost/duplicate offline case | Every test case maps to a source record or explicit unresolved disposition | Correct reconciliation before acceptance |
| Essential service recovery | Competent owner witnesses end-to-end minimum service | Restrict readiness claim to tested scope |
| Timing and loss objectives | Actual elapsed time and recovered point compared to adopted objectives | If objective UNSET, record measurement only; attainment cannot be determined |
| Failed return criteria | Return is rejected and approved safe fallback retained | Repair control before adoption |

Capture actual start/end timestamps, source time zones, recovery-point evidence,
scripts/steps, witnesses and outputs. Recompute elapsed time in SQL/Python and have
an independent reviewer verify results. A declared backup schedule is not evidence
of a successful restore. Record PASS, FAIL, UNKNOWN or NOT TESTED by criterion.

## 8. Records and Maintenance

Maintain impact assessments, strategies, contact-test results, invocation logs,
exercise reports and remediation evidence in the controlled record system. Restrict
personal details and security-sensitive recovery instructions. Apply the approved
retention schedule and valid holds; the retention duration is UNSET here.

Review findings through monthly operational reporting under REP-01. Retest after
material dependency, staffing, location, access or recovery-method changes. Close
actions only on demonstrated correction and independent acceptance. Report missing
tests and failed objectives alongside successful results, with scope limitations.

## APPENDIX A - Impact Assessment and Strategy Form

| Field | Required entry |
|---|---|
| Service identity | Service/version, jurisdiction, owner and participant outcome |
| Impact | Consequence over time, evidence, affected scope and uncertainty |
| Dependencies | Activity, required resource, upstream/downstream dependency, owner and alternate |
| Objectives | MTD/RTO/RPO/minimum service or UNSET; units, basis and approved parameter reference |
| Strategy | Safe fallback, required people, controls, resources and stop conditions |
| Acceptance | Competent reviewer, test criteria, decision and unresolved risks |

## APPENDIX B - Invocation and Exercise Record

| Field | Required entry |
|---|---|
| Type and identity | LIVE INVOCATION or EXERCISE, record ID, incident link and plan version |
| Authority | Named decision maker, existing delegation reference and authorised scope |
| Timeline | Disruption/detection/invocation/recovery times, zones and evidence |
| Actions | Owner, approved action, actual result and next review |
| Reconciliation | Source checkpoint, temporary-to-source mappings and unresolved records |
| Verification | Objective version, measured result, PASS/FAIL/UNKNOWN/NOT TESTED and independent witness |
| Return | Acceptance or refusal, fallback, communication and observation requirements |
| Learning | Corrective action, owner, due date, retest evidence and closure decision |