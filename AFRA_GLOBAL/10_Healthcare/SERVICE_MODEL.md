# Healthcare Service Model

| Field | Value |
|---|---|
| **Title** | AFRA Global / KoreNation Healthcare Service Model |
| **Document ID** | AFRA-10-SERVICE-MODEL |
| **Version** | 1.0.0 |
| **Status** | DRAFT - proposed programme design; not approved for operation |
| **Purpose** | Specify accountable intake, access coordination, referral and continuity arrangements for commissioned care. |
| **Scope** | Administrative service delivery through qualified local providers; excludes diagnosis, clinical triage, prescribing and treatment guidance. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4-2.5, 3, 5, 6.2, 7, 8.2 and 9.3 |
| **Owner** | Health Director; named appointment and delegation require evidence |
| **Assurance** | Clinical Governance Committee and independent Audit Branch |
| **Prepared** | 2026-09-08 |
| **Author** | GitHub Copilot; documentation authorship only |
| **Classification** | Internal programme design; no patient information |
| **Review** | Before country adoption, monthly during delivery, and on material service change |
| **Effective** | Only after recorded programme approval and country-specific readiness verification |

## 1. Basis and Limits

`INTERNAL`: [HEALTHCARE_STRATEGY.md](HEALTHCARE_STRATEGY.md), sections 3-6, requires a defined funded package, lawful eligibility, verified providers and accepted handover. The [domain declaration](../_tooling/generate_structure.py), domain 10, assigns funding and coordination without medical practice. These are design authorities, not evidence of services delivered.

`ASSUMPTION - proposed implementation`: the workflow, role assignments and forms below translate those requirements into a reviewable operating design. They do not establish approved actions, appointments, contracts or capacity. Each country adoption review must accept or return the design with reasons; no text here creates a clinical mandate.

`UNSET for the adoption dossier`: service geography, cohort, needs baseline, lawful provider roster, capacity, funding, response-time parameters and local approvals need source records. Their present real-world state cannot be determined from the available data examined here. Missing evidence is not proof of absence. The dated status assertions in [STATUS.md](STATUS.md), [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md) and shared policies are not adopted as a fresh operational census. Those documents remain unchanged.

## 2. Service Package and Readiness

Before advertising enrolment or accepting commitments, the Health Director prepares a country service schedule. It identifies eligible geography and population rules; expressly covered episodes and follow-up; exclusions; provider sites and access channels; language and disability accommodations; after-hours and emergency interfaces; and the funded commitment horizon. Clinical suitability and clinical priority belong exclusively to qualified local providers.

| Readiness requirement | Evidence and reviewer | Failure response |
|---|---|---|
| Country and province eligibility | Separate CE-01..08 and PE-01..07 evidence decisions; counsel and authorised programme reviewers | Hold the affected scope; no waiver or implied accession |
| Provider availability | Executed terms, verified practitioner scope, provider-confirmed capacity and accountable clinical lead | Do not promise an appointment or use an unverified substitute |
| Safeguarding before contact | Appointees, lawful vetting, trained personnel and tested independent reporting routes | No programme beneficiary contact until evidenced |
| Lawful administration | Data-flow assessment, minimum fields, local custody, access tests and accessible notices | Do not collect participant information on an unevidenced basis |
| Full commitment funding | Finance-reviewed permitted funding, full costs, horizon, accessible delivery and transition provision | Pause new commitments; do not charge participants |
| Continuity | Receiving-provider acceptance process, cover roster, failed-transfer rehearsal and escalation route | Hold launch until the route works |

Covered care is free at the point of delivery under HLTH-07. No deposit, membership fee, recruitment requirement or research participation may be a condition. Any proposed uncovered option needs a clear administrative explanation and professional referral where appropriate; it must not be presented as covered, guaranteed or clinically recommended by programme staff.

## 3. Intake and Referral Lifecycle

The country Service Operations Lead maintains a locally controlled coordination queue under the shared data policy, not a central population-wide beneficiary register. Clinical records and patient identity verification stay with providers. Programme verification follows the shared policy's sampled administrative approach; a proposed population-wide identity requirement must be returned for policy and legal review, not silently introduced.

Intake channels should include assisted in-person and telephone access alongside digital access where locally supportable. Before first contact, publish tested contacts and opening hours, safe alternatives, the coverage notice and independent complaint route. Do not invent contact details. A contact channel which has not passed a rehearsal is not described as available.

| State | Entry and required evidence | Accountable next action | Exit criterion |
|---|---|---|---|
| Enquiry | Request received; safe contact preference and only necessary administrative details | Intake Coordinator explains voluntary participation, privacy and coverage | Participant requests assessment or declines; reason recorded without penalty |
| Administrative assessment | Eligibility evidence reference and unresolved questions | Eligibility Officer applies published rules; an independent officer hears appeals | Approved eligibility decision or reasoned return; no clinical judgement |
| Coordination authorised | Eligibility decision, service-package version and funding-scope confirmation | Coordinator checks provider scope and capacity | Referral sent with permitted minimum information |
| Referral sent | Destination, dispatch time, accountable sender and requested acknowledgement | Coordinator follows up until provider acknowledgement | Explicit provider acceptance, rejection or unresolved escalation |
| Accepted | Receiving provider acknowledges responsibility and appointment arrangement | Provider owns clinical prioritisation; Coordinator supports access | Attendance confirmation, cancellation, transfer or unknown status |
| Follow-up open | Provider indicates further coordination required, without unnecessary diagnosis disclosure | Named Coordinator tracks the next administrative action and due date | Provider confirms completed handover or no further coordination needed |
| Administratively closed | Closure reason and provider confirmation where relevant | Operations Lead checks no unassigned action remains | Closure review recorded; reopening remains possible |

Cancellation, declined service, loss of contact, provider rejection and completed coordination are different outcomes. None is relabelled treatment success. A referral is not closed solely because a message was sent, an invoice arrived or a waiting-time target expired. Clinical discharge is a provider decision, not an administrative queue action.

Every open item needs a local case reference, current state, event timestamp with time zone, responsible appointee, next action, due time and evidence reference. Country reviewers must approve response and escalation times before intake; those operational values are unknown here. Clinical urgency and emergency response times are set by qualified providers, not this document. Programme eligibility checking must not obstruct local emergency access.

## 4. Responsibilities and Separation

The Health Director owns package scope and service continuity. The Operations Lead owns queue reconciliation and staff cover. Intake staff explain the service without interpreting symptoms. The Eligibility Officer records administrative decisions and appeal reasons. The Provider Clinical Lead owns care decisions, clinical escalation and receiving-provider handover. Finance verifies funding and invoice evidence without deciding clinical need. The Data Protection Officer reviews processing and disclosure; the Safeguarding Lead owns independent protection routes. Audit reviews evidence outside the delivery line.

Each role requires a named appointment, competence record, delegation, conflict declaration, deputy and acceptance. These are requirements, not confirmed personnel. No proposer approves their own financial commitment; human approvals use existing RBAC and maker-checker controls. This model creates no payment execution or automation authority.

## 5. Exceptions and Continuity

| Exception | Immediate administrative response | Escalation and closure evidence |
|---|---|---|
| Eligibility evidence incomplete or disputed | Mark unresolved; explain accessible appeal and emergency-access boundary | Independent administrative reviewer records evidence and decision; no fraud inference |
| Provider cannot accept or becomes unavailable | Keep referral open; ask qualified provider to own clinical continuity | Health Director seeks an evidenced alternative; receiving-provider acknowledgement required |
| Missed contact or appointment | Use agreed safe contact method; do not disclose service details to others | Provider reviews any clinical concern; attempts and unresolved status recorded without punitive closure |
| Participant charged for covered care | Record allegation and preserve receipt reference securely; no repayment promise without authority | Health Director and Finance investigate independently; safeguarding referral if coercion alleged |
| Clinical concern or reported adverse event | Route promptly to responsible qualified provider; do not diagnose or investigate clinical facts at intake | Provider, national regulator and Audit Branch routes under HLTH-08; linked evidence of notifications |
| Safeguarding concern | Record what was said without probing; protect safe contact preferences | Shared safeguarding times and independent channels apply; alleged subject cannot control response |
| Funding interruption | Stop new commitments before reducing existing ones | Finance and Health Director arrange lawful funded continuity; clinical handover remains provider-owned |
| System or data-access failure | Use only a pre-approved minimal local downtime process | Operations Lead and DPO reconcile records and access on recovery; no export to personal devices |

Country continuity plans must cover provider withdrawal, site closure and participant withdrawal. The coordinator records open referrals, provider-approved next steps, permitted record transfer, receiving acceptance, participant communication and the financial owner. A transfer without acceptance remains unresolved. Withdrawal from programme participation must not be confused with withdrawal of clinical consent or erasure of legally retained records; the provider and DPO explain each separately.

## 6. Evidence, Monitoring and Review

Operations reviews open referrals at a proposed daily working-day cadence, with escalation sooner where the locally approved deadline or provider direction requires it. This cadence is a design parameter for adoption, not a measured performance claim. Monthly review follows REP-01 and covers access barriers, unaccepted referrals, unresolved follow-up, charges, complaints, credential changes and funding continuity.

The Monitoring Lead implements metric contracts under [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md): source, unique counting unit, cohort, reporting period, denominator, exclusions, missingness and accountable reviewer. Report enquiries, referrals, acceptances, attendance confirmations and closure reasons separately. Do not add these states together as distinct people. Do not deduplicate across providers by names or assumed identity links. Report unknown attendance as unknown, not non-attendance.

For any reported calculation retain a reproducible SQL or Python method, source snapshot and independent reconciliation. An independent reviewer checks state transitions and denominators against authorised source records. Patient-reported surveys require the ethics review specified by the outcome framework; service access cannot depend on answering them. Outcomes, adverse findings and null findings receive equal scrutiny and prominence. No clinical efficacy or causal claim arises from queue activity.

## DEPENDENCIES

| Dependency | Required use before adoption |
|---|---|
| [HEALTHCARE_STRATEGY.md](HEALTHCARE_STRATEGY.md) | Approved country scope, funding horizon and continuity decisions |
| [SAFEGUARDING_POLICY.md](../30_Policies/SAFEGUARDING_POLICY.md) | Implemented protection, training and tested independent route before contact |
| [DATA_PROTECTION_POLICY.md](../30_Policies/DATA_PROTECTION_POLICY.md) | Lawful local minimum-data coordination and no central beneficiary register |
| [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md) | Indicator definitions, evidence and publication controls |
| Country adoption evidence | Verified provider, legal, funding and readiness records; unresolved records block only the dependent commitment |

## REFERENCES

| Source | Basis and limitation |
|---|---|
| [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) | `INTERNAL` normative rules: P1..8, S1..5, HLTH-01..08, CE/PE, SUS and DOC-00; not evidence of operation |
| [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md) | `INTERNAL` domain boundaries and acceptance criteria |
| [HEALTHCARE_STRATEGY.md](HEALTHCARE_STRATEGY.md) | `INTERNAL` proposed commissioning stages and responsibilities |
| [RESEARCH_ETHICS.md](../33_Research/RESEARCH_ETHICS.md) | `INTERNAL` approval and voluntary research requirements; dated status statements require revalidation |

## APPROVALS

| Required reviewer | Decision required | Name, evidence and date |
|---|---|---|
| Health Director and Operations Lead | PENDING - scope and workable lifecycle | Not recorded for this draft |
| Provider Clinical Lead and Clinical Governance Committee | PENDING - clinical boundary and safe handover | Not recorded for this draft |
| DPO, Safeguarding Lead and local counsel | PENDING - lawful, accessible participant protection | Not recorded for this draft |
| Finance Lead and independent Audit Branch | PENDING - funding evidence and control rehearsal | Not recorded for this draft |
| Programme Owner | PENDING - programme adoption | Not recorded for this draft |

Documentation authorship is not approval. Country launch requires its own evidence decision; approval of prose does not establish provider licences or funded capacity.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Initial proposed intake, referral, exception and continuity model |

## CROSS REFERENCES

| Document | Interface |
|---|---|
| [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md) | Owns measurement; preserved unchanged |
| [EVALUATION_STANDARD.md](../33_Research/EVALUATION_STANDARD.md) | Separates descriptive performance from causal evaluation |
| [Country proposals](../26_Country_Proposals/README.md) | Receives country adoption evidence |
| [Provincial models](../27_Provincial_Models/README.md) | Receives local coverage and continuity decisions |
| [Dashboards](../35_Dashboards/README.md) | Receives only approved disclosure-reviewed aggregates |

## APPENDIX A - Intake and Closure Acceptance Record

Use a restricted local record, not this Markdown estate: case reference; package version; eligibility decision reference; safe contact method; provider reference; state history with time zones; next-action owner and deadline; failed acknowledgements; participant communication; outstanding follow-up; closure reason; source evidence; independent reviewer; reopening route. Clinical narratives and direct identifiers are not copied into programme reporting.

Before opening a cohort, rehearse with labelled synthetic cases: unaccepted referral, inaccessible appointment, disputed eligibility, provider loss, charge complaint and downtime. Record expected transition, observed transition, responsible role, protection check, defect and retest. The Clinical Governance Committee reviews clinical interfaces; Operations and independent Audit verify no unresolved item disappears. Failed safety or handover checks hold intake until corrected and retested. Synthetic cases are excluded from operational metrics.