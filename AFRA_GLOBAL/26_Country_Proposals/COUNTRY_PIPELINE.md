# Country Pipeline

| Field | Value |
|---|---|
| Title | AFRA Global - Country Pipeline State and Record Contract |
| Document ID | AFRA-26-COUNTRY-PIPELINE |
| Version | 1.0.0 |
| Status | DRAFT - proposed unpopulated instrument; not a live country inventory |
| Prepared | 2026-09-08 |
| Purpose | Track evidence preparation, eligibility, proposal release and downstream handoffs without overstating progress. |
| Scope | Country/activity case lifecycle; excludes real country entries, automatic selection and operational execution. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 7.1, 8.2 and 9.3 |
| Accountable role | Regional Directors; a named case custodian is required |
| Assurance | The Jurist with independent Audit review |
| Classification | INTERNAL requirements; ASSUMPTION proposed state model |
| Review | Before adoption; each transition and monthly operational reconciliation |

## DEPENDENCIES

| Input | Required evidence | Unknown response |
|---|---|---|
| Case intake authority | Scoped human preparation mandate | No unsolicited commitment |
| Eligibility snapshot | Versioned current CE assessment | Hold presentation/entry |
| Proposal release | Reviewed content, authority and recipient manifest | Draft remains internal |
| Downstream activation | Separate Operations and Finance evidence | Presentation is not launch |

## REFERENCES

- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): pipeline and eligibility boundary.
- [Prioritisation framework](../02_Strategy/PRIORITISATION_FRAMEWORK.md): held preparation queue is not entry.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): separate service activation.
- [Data catalogue](../34_Data/DATA_CATALOGUE.md): source inventory does not establish country case status.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| State/record design | Regional Directors and The Jurist | PENDING | Transition review |
| Evidence integrity | Audit Branch | PENDING | Independent replay test |
| Adoption | Programme Owner | PENDING | Version-specific decision |

An unpopulated template says nothing about whether actual country engagements exist. Their state cannot be determined from this instrument.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed country lifecycle, record schema and reconciliation checks |

## CROSS REFERENCES

- [COUNTRY_ELIGIBILITY_ASSESSMENT.md](COUNTRY_ELIGIBILITY_ASSESSMENT.md): authoritative CE snapshot.
- [COUNTRY_PROPOSAL_TEMPLATE.md](COUNTRY_PROPOSAL_TEMPLATE.md): proposed case package.
- [GOVERNMENT_ENGAGEMENT_PROTOCOL.md](GOVERNMENT_ENGAGEMENT_PROTOCOL.md): communications classification.
- [COUNTRY_RISK_STANDARD.md](COUNTRY_RISK_STANDARD.md): risk references and review triggers.

## APPENDICES

### A. Lifecycle and Transition Table

All transition choices are PROPOSED / ASSUMPTION, based on Charter eligibility and evidence requirements. The pipeline records decisions; it cannot create authority, bind a government or transfer value. No real countries or default green states are seeded.

| From/to | Required input and deciding function | Output |
|---|---|---|
| New -> PREPARATION | Human mandate for bounded evidence work; country/activity scope | Case reference, owner and evidence questions |
| PREPARATION -> ASSESSING | Approved source access and competent assessors | CE and risk records, not a service offer |
| ASSESSING -> HELD | Any mandatory UNKNOWN, FAIL, DISPUTED or expired evidence | Specific reasons, owner and next review |
| ASSESSING -> ELIGIBLE_FOR_SCOPE | All eight CE criteria PASS with current evidence and human verdict | Version-bound eligibility snapshot |
| ELIGIBLE_FOR_SCOPE -> PRESENTATION_AUTHORISED | Reviewed proposal, Finance commitment checks where relevant, current CE and human content release | Recipient/version manifest |
| PRESENTATION_AUTHORISED -> PRESENTED | Actual communication delivery evidence | Sent/received state and response record, not acceptance |
| PRESENTED -> DECISION_RECORDED | Authenticated counterpart response and competent legal interpretation | Attributed decision and separate instrument references |
| DECISION_RECORDED -> DELIVERY_HANDOFF | Appropriate mandate, commitments and Operations acceptance record | Handoff reference; activation still separately evidenced |
| Any -> HELD / WITHDRAWN / CLOSED | Changed facts, withdrawal or competent closure decision | Preserved history and remaining-obligation record |

No transition bypasses CE checks. Reopening HELD requires new evidence, independent review and a fresh applicable verdict. CE-01's executed participation instrument precedes proposal presentation; later legal steps are recorded distinctly, not used to excuse a missing prerequisite. A lawful preliminary procedural enquiry remains preparation, not presentation.

### B. Pipeline Case and Transition Forms

| Field | Contract |
|---|---|
| case_id, country_ref, activity_scope | Unique canonical case and sourced country code; services, parties and period |
| case_owner, authority_ref | Named human custodian and current delegated preparation scope |
| source_record_refs | Approved evidence locations, issuer, version, classification and validity |
| eligibility_ref, criterion_states | Exact assessment version and all CE states; do not maintain a competing editable verdict |
| risk_refs, baseline_refs, finance_refs | Linked evidence with unresolved gaps; commitments not receipts |
| state, state_version | Controlled lifecycle state and optimistic concurrency version |
| transition | From/to, reason, actor, authority, timestamp, causation and accepted evidence snapshot |
| release_refs | Proposal version/hash, human decision, recipients and actual transmission evidence |
| holds | Criterion/reason, source conflict, accountable owner, next action/review and dependent provincial cases |
| closure | Decision, remaining obligations, participant/partner communication, record custody and reopening rule |
| audit | correlationId, causationId, timestampUtc, eventType, prior record reference |

Updates append transition records. A replayed transition uses its stable event ID and has no second effect. A stale writer must re-read the current version rather than overwrite a later hold. Geography is a reporting scope, not programme jurisdiction.

### C. Operating and Exception Workflow

At intake, check duplicates using country plus actual activity/party scope; do not merge distinct programmes merely because they share a country. The custodian reconciles state to evidence before each transition and during monthly operational review. Expiry and material change reopen eligibility and notify affected proposals/provinces. Unknown notification outcome remains a tracked task.

Keep response, instrument effectiveness, financial commitment and service activation as independent referenced dimensions. A country can have a presented proposal without an evidenced delivery launch. A meeting or favourable message never promotes all dimensions at once.

If the source system is unavailable, retain the last snapshot with age and UNAVAILABLE status; do not show an empty pipeline or default zero countries. If conflicting versions arrive, preserve both and hold affected reliance pending review. No manual spreadsheet becomes a competing dashboard source; forms are entered into the authorised case system with audit.

Human financial approvals stay under authenticated RBAC/maker-checker with distinct executor. AI governance is unchanged. Pipeline automation may surface evidence requirements but this document grants no autonomous commitment or execution capability.

### D. Reporting and Verification

Report case counts by exact state, scope and as-of time, plus data completeness and expired evidence. Distinguish distinct cases from distinct countries. Define the included case set before computing a denominator; an unqueried/unavailable case set is unknown, not zero. Do not publish success/conversion rates mixing newly opened cases and matured cohorts. A hold reflects the assessed evidence/activity, not a judgement of national merit.

Verification form: contract/version; input fixture or approved source snapshot; expected transitions; observed transitions; evidence links; reviewer; defects; retest and human adoption decision. Test skipped assessment, duplicate CE criteria, stale PASS, response without legal effect, replayed presentation event, concurrent hold, missing source snapshot and closed case with unresolved commitments. Expected outcome is rejection/hold or explicit incomplete reporting, not automatic progress. Tests and real pipeline records are separate and never aggregated together.