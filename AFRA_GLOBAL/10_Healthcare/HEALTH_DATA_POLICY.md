# Health Data Policy

| Field | Value |
|---|---|
| **Title** | AFRA Global / KoreNation Health Data Policy |
| **Document ID** | AFRA-10-HEALTH-DATA-POLICY |
| **Version** | 1.0.0 |
| **Status** | DRAFT - proposed data-handling design; no processing authorised |
| **Purpose** | Define lawful, minimal, locally accountable health-data handling and evidence-controlled reporting. |
| **Scope** | Programme coordination, provider assurance, incidents, research interfaces and aggregate publication; excludes provision of care and ownership of provider clinical judgement. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.8, 5, 6.2, 7 and 9.3 |
| **Owner** | Data Protection Officer with Health Director; named appointments require evidence |
| **Assurance** | Local counsel, Clinical Governance Committee and independent Audit Branch |
| **Prepared** | 2026-09-08 |
| **Author** | GitHub Copilot; documentation authorship only |
| **Classification** | Internal programme design; no personal health records |
| **Review** | Before any new purpose or transfer, monthly for operational exceptions, and on material legal or system change |
| **Effective** | Only after recorded adoption and approval of each country-specific processing activity |

## 1. Basis, Unknowns and Non-Authorisation

`INTERNAL`: Charter HLTH-04 requires confidentiality and national health-data law; P5 requires minimum necessary collection and prohibits sale; P6 gives access and correction rights; S4 requires a lawful basis for cross-border movement. The shared [DATA_PROTECTION_POLICY.md](../30_Policies/DATA_PROTECTION_POLICY.md) prohibits a central beneficiary register, requires sampled programme verification, and requires purpose limitation, encryption and logged need-based access.

`ASSUMPTION - proposed implementation`: the lifecycle below specifies controls for country adoption. It grants no access to a database and permits no collection, export, model training or publication by its existence. A pseudonymous record remains sensitive where re-identification is possible; replacing a name with a code is not proof of anonymity.

`UNSET for each processing dossier`: legal controller and processor identities, applicable law, ordinary and health-data processing bases, consent arrangements where appropriate, storage locations, retention periods, permissions, system controls, ethics approvals and usable health baselines require evidence. Their current real-world state cannot be determined from the available data examined here. Historical absence assertions in the shared policies and [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md) are not restated as current findings. The [data catalogue](../34_Data/DATA_CATALOGUE.md) and [licensing register](../34_Data/SOURCE_LICENSING.md) describe statistical sources; their existence does not establish a participant or provincial health baseline.

## 2. Data Boundaries and Custody

| Data class | Proposed custody and minimum programme use | Prohibited shortcut |
|---|---|---|
| Clinical record and patient identity | Qualified local provider under its lawful responsibilities; programme receives only necessary coordination status | Copying diagnoses, prescriptions, results or identity documents into a global register |
| Local coordination record | Country-controlled restricted workflow with local case reference, service state, safe contact and next-action owner where necessary | Treating a pseudonymous global case list as anonymous or unrestricted |
| Provider credential evidence | Restricted commissioning dossier containing necessary issuer references and scope checks | Publishing personnel documents or collecting patient histories as provider evidence |
| Incident and safeguarding record | Separate restricted case custody with lawful cross-references and approved disclosure | Including identifiable narratives in general minutes, dashboards or routine logs |
| Finance support | Minimum authorised service and invoice evidence under Finance controls | Using billing data as proof of health outcome or requesting full clinical files for reconciliation |
| Research data | Separately approved study environment and access list after written ethics and lawful-use decisions | Repurposing service data because the programme already holds it |
| Published aggregate | Disclosure-reviewed, source-linked measures and documented limitations | Assuming aggregate tables cannot identify a small or distinctive group |

Clinical patient matching and record retention remain provider responsibilities under local law, not the programme's sampled administrative verification process. The local coordination design must demonstrate why every field is necessary and avoid central aggregation of participant-level records. If an activity cannot operate within the shared policy, return it for authorised policy resolution before collection; do not quietly create a central beneficiary register.

## 3. Processing Request Intake and Approval

The requester submits a processing dossier before a new collection, linkage, transfer, analysis or reuse. It identifies purpose and benefit, affected groups, minimum fields, sources, recipients, legal entities and roles, jurisdiction, storage and support locations, retention, access, risks, participant notice, complaints, evidence licence or permission and intended outputs. State what cannot be done without the data and whether a less intrusive approach works.

| Review step | Responsible role | Pass evidence or exception |
|---|---|---|
| Purpose and necessity | Health Director and provider representative | Defined service need and field-level minimisation; speculative collection rejected |
| Law and processing roles | DPO and qualified local counsel | Named controllers/processors, applicable obligations and health-data basis; unknown basis holds processing |
| Participant safety | Safeguarding Lead | Risk assessment, safe contact and independent reporting route; serious unresolved risks hold activity |
| Technical readiness | Authorised system custodian and independent reviewer | Region, encryption, access, revocation, audit, recovery and deletion tests |
| Research classification | Research Lead and Independent Ethics Committee where applicable | Written determination and approvals before study collection or secondary use |
| Rights and release | DPO, Data Director and relevant clinical reviewer | Accessible notice, rights process, permitted-use and disclosure decision |
| Activation | Authorised accountable programme decision-maker | Approved exact purpose, scope, recipients, expiry, restrictions and next review |

The shared policy cautions against aid-dependent consent. Do not default to consent, legitimate interests or legal obligation as sufficient for health data. Local counsel must establish the applicable basis and any additional health-data condition from relevant instruments. Clinical consent for treatment, voluntary programme participation, lawful data processing, optional media permission and research consent are separate. Refusal of research or photography cannot reduce service access.

Unclear research classification must be resolved in writing before the proposed programme collection or reuse. Patient-reported experience surveys follow the ethics-approved requirement in [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md). Provider clinical care is not reclassified as research merely because it produces records, and clinical consent remains provider-governed. Children and capacity-related questions require competent local review; the research policy's guardian-consent and child-assent requirements must not be confused with a universal clinical-consent rule.

## 4. Access, Transfer and Retention Lifecycle

1. Collect only approved fields through tested local channels. Record source, purpose, notice version and event time zone. Do not silently change source values or infer identity from similar names, devices or addresses.
2. Validate structure and permitted scope at intake. Quarantine unexpected fields or malformed records for the authorised custodian; do not forward them into reporting while awaiting a decision.
3. Grant access to named roles for the minimum approved scope and duration. The requester cannot approve their own access. Log granting, use, changes and revocation without placing sensitive content in the audit entry.
4. Store identifiers separately from coordination or study records where necessary. Encrypt in transit and at rest, control keys, and test recovery. Do not put patient information, pseudonymous case histories or reversible identifiers in repository files, AI prompts, general collaboration channels or immutable public records.
5. Before transfer, verify destination, recipient authority, minimum fields, onward-transfer controls, lawful mechanism and receipt. Include remote support, cloud storage, backups, telemetry and subprocessors in the residency assessment. Uncertain destination or authority holds that transfer.
6. Retain under a country-approved schedule recording data class, purpose, legal authority, retention start, period, disposal owner and legal-hold exceptions. No fixed health-record period is invented here. Provider clinical records, finance evidence and safeguarding records may have different duties.
7. On expiry, revoke access and securely delete or de-identify as authorised, including derived copies and processor instructions. Record completion and limits such as backup expiry. A legal hold requires recorded authority and periodic review; never destroy safeguarding evidence merely to simplify closure.

No identifiable or pseudonymous health data is supplied to general AI services or training pipelines under this policy. A proposed future use requires a separate lawful-purpose, ethics, safeguarding and technical review; an analytics request or existing tool grant does not authorise it. No new AI governance permissions are established by this document.

## 5. Participant Rights and Corrections

Provide accessible routes to ask what is held, request correction, object or seek deletion, using proportionate identity verification that does not demand unnecessary documents. The receiving officer records the request reference and safe response method, then routes it to the correct controller. The DPO assigns the locally applicable deadline from an evidenced legal assessment, tracks acknowledgement and escalates overdue cases independently.

The provider reviews clinical-record corrections; programme staff do not rewrite diagnoses. Preserve the original record, correction reason, source, authorisation and timestamp as legally required. Propagate authorised corrections to recipients and affected reports, with a disclosed restatement rather than silent rebasing. A denied request needs a lawful reason, decision authority and accessible independent challenge route. Withdrawal from research or programme participation is not a promise that all legally retained clinical or safeguarding records can be erased.

## 6. Incident and Exception Handling

| Exception | Immediate proposed response | Resolution evidence |
|---|---|---|
| Wrong recipient or unexpected data | Stop further disclosure, contain access and notify DPO; retain minimal incident evidence | Recipient response, exposure assessment, lawful notifications and control retest |
| Loss of confidentiality creates safety risk | Escalate concurrently to Safeguarding Lead and responsible provider | Safe contact and protective-action records; disclosure limited by reviewed need |
| Unauthorised linkage or research reuse | Hold analysis and outputs, restrict access, inform DPO and ethics reviewer | Lawful disposition and new approval or termination; retrospective consent is not presumed valid |
| Expired licence or unclear reuse permission | Quarantine affected source and derived release | Rights review, provenance and documented permitted use before republication |
| Conflicting or duplicate records | Preserve sources; mark `DISPUTED` or unresolved and ask custodian to review | Evidenced identity or correction decision; no speculative merging |
| System outage or missing audit trail | Suspend affected non-essential processing; use only approved minimal local continuity route | Recovered records, access reconciliation and independent assurance |
| Participant request delayed or refused | Escalate to DPO and independent rights route | Lawful decision, notification and appeal information |

The shared data policy requires immediate containment and assessment of risk to people, DPO and Board notification within 24 hours, regulator notification where required and affected-person notification without undue delay where risk is high. Its reference to an often-applicable 72-hour deadline is not adopted as a universal legal deadline. The country dossier must identify the actual duties and clocks before processing begins; stricter applicable requirements prevail. Record every breach, including decisions not to notify and the supporting legal assessment.

Preserve event time, discovery time and notification time separately, with time zones. Track failed delivery and alternate approved routes; sending a message is not proof of receipt. A clinical adverse event, safeguarding concern and privacy breach may require separate notifications and closure decisions. Closing one case must not silently close the others. Existing care continuity remains provider-led during a system or data incident.

## 7. Source Licensing and Evidence Release

For each proposed statistical source, the Data Director verifies publisher, series, vintage, geography, population, coverage, licence version, additional obligations, permitted derivations and publication rights against supplied or approved records. Reachability is not permission. [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) records additional World Bank terms and an outstanding ratification item; their acceptance must be evidenced for the intended use, not assumed from a prior ingest.

National context data cannot be downscaled into a measured local health baseline or substituted for programme participant records. This draft imports no dataset, asserts no health figure and performs no clinical analysis. The historical catalogue and Charter gap descriptions have differing scopes and dates; any adoption assessment must inspect the intended source records and record unresolved conflicts rather than claim all baselines are present or absent.

Every release needs the metric contract from [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md), source snapshot, reproducible SQL or Python calculation, independent recheck, disclosure-risk decision and qualified interpretation where clinical meaning is involved. Report missingness, duplicate treatment, denominator, sample size, complete comparison periods and limitations. No research result is inferred from service attendance. No causal language is used without an approved design under the evaluation standard.

Small-cell thresholds must be set by a country-specific disclosure-risk assessment before publication; this policy does not invent a universally safe sample size. Review linked tables, repeated releases, complementary totals, precise geography and rare combinations. Suppress or broaden outputs when necessary, mark suppression distinctly from zero or missing data, and retain the reason. Adverse findings remain reportable in privacy-safe form, not suppressed for reputation.

## 8. Monitoring and Review

Proposed monthly DPO review covers new purposes, access grants and revocations, unexplained access, transfers, retention exceptions, rights requests, incidents, processor changes and unpublished outputs awaiting evidence. Clinical and safeguarding urgency and statutory deadlines are handled sooner. A record of no reported incidents is not proof that collection and detection worked.

Before activation and after material changes, independently test denied access, leaver revocation, wrong-destination transfer, correction propagation, rights routing, retention hold, recovery and small-cell suppression with labelled synthetic data. Record expected and actual results, defect owner and retest. Failed legal, privacy or safety prerequisites hold the affected processing and release. The clinical provider and Operations Lead maintain lawful care continuity while remediation proceeds. Approval expires or is reconsidered when purpose, population, recipient, jurisdiction or technology materially changes.

## DEPENDENCIES

| Dependency | Required contribution |
|---|---|
| [DATA_PROTECTION_POLICY.md](../30_Policies/DATA_PROTECTION_POLICY.md) | Shared minimisation, no-central-register, lawful-basis and rights controls |
| [SAFEGUARDING_POLICY.md](../30_Policies/SAFEGUARDING_POLICY.md) | Independent safety response and protection before contact |
| [SERVICE_MODEL.md](SERVICE_MODEL.md) | Defines necessary local coordination states and continuity |
| [CLINICAL_GOVERNANCE.md](CLINICAL_GOVERNANCE.md) | Provider-led clinical records, incident routes and interpretation |
| [RESEARCH_ETHICS.md](../33_Research/RESEARCH_ETHICS.md) | Written ethics decisions, consent and harm monitoring before research |
| [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) | Source-specific rights and outstanding obligations requiring verification |

## REFERENCES

| Source | Basis and limitation |
|---|---|
| [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) | `INTERNAL` Article 3, P5..7, S4..5, HLTH-04/06/08 and DOC-00; not a jurisdiction-specific legal opinion |
| [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md) | `INTERNAL` health-data and evidence requirements |
| [HEALTHCARE_STRATEGY.md](HEALTHCARE_STRATEGY.md) | `INTERNAL` local administration and role boundaries |
| [DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md) | `INTERNAL` source inventory examined, not a fresh health-data or coverage audit |
| [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md) | `INTERNAL` metric and publication rules; dated absence claims not adopted |
| [EVALUATION_STANDARD.md](../33_Research/EVALUATION_STANDARD.md) | `INTERNAL` ethics, reproducibility and inference constraints |

## APPROVALS

| Required role | Review decision | Name, evidence and date |
|---|---|---|
| DPO and qualified local counsel | PENDING - processing roles, national law, transfers and retention | Not recorded for this draft |
| Health Director and Provider Clinical Lead | PENDING - necessity, clinical custody and continuity | Not recorded for this draft |
| Safeguarding Lead and Clinical Governance Committee | PENDING - safety and disclosure boundaries | Not recorded for this draft |
| Data Director and independent Audit Branch | PENDING - provenance, validation and assurance | Not recorded for this draft |
| Programme Owner | PENDING - programme adoption | Not recorded for this draft |

Research approvals are separate, study-specific records, not implied by policy adoption. No claim of legal compliance, ethics approval or system readiness is made by this approvals table.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Initial proposed health-data lifecycle, rights, incident and evidence-release controls |

## CROSS REFERENCES

| Document | Interface |
|---|---|
| [PROVIDER_STANDARD.md](PROVIDER_STANDARD.md) | Commissioning and credential evidence with controlled access |
| [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md) | Owns metric definitions and outcome publication acceptance |
| [Compliance](../32_Compliance/README.md) | Receives legal and processing evidence references |
| [Dashboards](../35_Dashboards/README.md) | Consumes approved aggregate releases only |

## APPENDIX A - Processing and Release Evidence Record

Required restricted fields: request reference; purpose; controller and processor evidence; jurisdiction; affected groups; fields and necessity; source and licence; lawful health-data basis; notice and consent distinctions; research determination; ethics decision where required; storage and support regions; recipients and onward transfers; access roles and expiry; retention start and period with authority; legal holds; rights route; safeguarding review; technical tests; defects and retests; authorised decision; next review.

For each release add source snapshot identifier; record or field references; metric and counting unit; exact method; complete period and time zone; baseline applicability; missingness and duplicates; independent recomputation; disclosure-risk assessment; suppression rationale; clinical and ethics review where applicable; approval and released version; correction route. Complete Charter 3.4 for every material finding. Confidence describes the finding's support, not assumed implementation. If evidence or independent validation is insufficient, withhold the affected claim and state: "This cannot be determined from the available data."