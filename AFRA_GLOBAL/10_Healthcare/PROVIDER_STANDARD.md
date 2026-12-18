# Healthcare Provider Standard

| Field | Value |
|---|---|
| **Title** | AFRA Global / KoreNation Healthcare Provider Standard |
| **Document ID** | AFRA-10-PROVIDER-STANDARD |
| **Version** | 1.0.0 |
| **Status** | DRAFT - proposed commissioning standard; not operational approval |
| **Purpose** | Define evidence-led selection, credential verification, contracting and continuing assurance of healthcare providers. |
| **Scope** | Provider organisations, facilities, practitioners and subcontractors supporting commissioned care; excludes clinical practice and award of accreditation. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4-2.5, 3, 5, 6.2, 7, 8.2 and 9.3 |
| **Owner** | Health Director; named appointment and delegation require evidence |
| **Assurance** | Clinical Governance Committee, local counsel and independent Audit Branch |
| **Prepared** | 2026-09-08 |
| **Author** | GitHub Copilot; documentation authorship only |
| **Classification** | Internal programme design; no practitioner personal records or patient information |
| **Review** | Before contracting, at renewal, on credential or scope change, and through monthly assurance |
| **Effective** | Only on documented adoption and completion of the relevant country commissioning gates |

## 1. Evidence Basis and Decision Boundary

`INTERNAL`: the [domain declaration](../_tooling/generate_structure.py), domain 10, and [QUALITY_STANDARD.md](QUALITY_STANDARD.md) require current national practitioner registration to be verified, not asserted. Charter HLTH-01..08 requires lawful care, professional clinical accountability, privacy, no unsupported health claims, no participant charges for covered care and adverse-event reporting.

`ASSUMPTION - proposed controls`: this standard translates those obligations into a provider review process. Provider acceptance is a programme procurement decision limited to the approved service scope. It does not confer medical registration, accreditation, regulatory recognition or a clinical privilege. An enquiry, application, quotation or memorandum does not establish an accepted partnership.

`UNSET for each adoption dossier`: provider identity, authorised signatories, professional roster, registration status, facility permissions, service capacity, insurance where relevant, commercial terms and approvals require dated evidence. None is inferred from institutional branding or programme documents. Current personnel and provider availability cannot be determined from the available data examined here. Dated absence assertions in [STATUS.md](STATUS.md), [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md) and shared policies require revalidation and remain unchanged.

## 2. Application Intake and Qualification

The proposed Commissioning Officer receives an expression of interest through an approved secure route and records a local provider reference, proposed services, locations, jurisdiction, authorised contact and declared subcontracting. Do not request patient records for qualification. A published notice explains evaluation criteria, required evidence, conflicts, privacy, refusal reasons and the independent review route.

| Stage | Decision and responsible role | Required record |
|---|---|---|
| Received | Commissioning Officer acknowledges receipt without promising work | Application reference, scope, received date and missing items |
| Scope screened | Health Director checks fit with the approved country package and CE/PE conditions | In-scope services, exclusions and eligibility dependencies |
| Evidence pending | Credential Reviewer requests missing or unclear issuer evidence | Evidence request, accountable respondent and proposed review date |
| Independently verified | Reviewer checks relevant primary sources; separate clinical reviewer assesses scope | Source records and findings for every mandatory criterion |
| Commercially reviewed | Finance and counsel review full cost, no-charge terms and enforceable obligations | Cost basis, funding horizon, agreement and exceptions |
| Decision recorded | Authorised approver accepts only evidenced scope, returns or rejects | Reasons, conditions, conflicts, expiry and review route |
| Service activation | Operations and clinical assurance verify readiness rehearsal and named cover | Signed activation decision identifying sites, services and practitioners |

Evidence-pending is not rejected and does not imply dishonesty. An applicant may correct records or request review by someone uninvolved in the original decision. A commercial preference or service shortage cannot waive a mandatory legal, credential or safeguarding requirement. Conditional selection may support document completion but cannot permit patient contact or service activation before those requirements are met.

## 3. Verification Matrix

| Verification area | Required evidence and check | Recheck trigger |
|---|---|---|
| Legal provider identity and contracting capacity | Applicable registry or constituting record and signatory authority, reviewed by local counsel | Legal entity, ownership or signatory change |
| Practitioner registration | Relevant national register or direct issuer confirmation; identity, profession, number, current standing, scope and restrictions matched | Before roster activation, renewal, expiry, restriction or notification of change |
| Facility and service permissions | Jurisdiction-required facility and service permissions, checked against location and proposed service | Site, modality or service change; expiry or regulator action |
| Competence and clinical leadership | Provider-issued role and competence records; clinical reviewer verifies fit with proposed scope and supervision | Practitioner substitution or expanded responsibility |
| Safeguarding | Lawful vetting, verified references, completed training, assessed policy and tested independent reporting route | New personnel, subcontracting, annual training or concern |
| Operational capacity | Provider-confirmed sessions, access accommodations, clinical cover, referral and continuity arrangements | Capacity reduction, failed referral or disruption |
| Data handling | Processing roles, lawful basis, secure transfer, access controls and incident rehearsal | New processor, software, location or processing purpose |
| Liability and financial terms | Evidence of any legally or contractually required cover, exclusions and validity; full fee and continuity schedule | Cover expiry, altered exclusions, fees or commitment horizon |
| Conflicts and subcontracting | Declared interests, related parties, accountable primary provider and verified subcontractor scope | New conflict, downstream provider or ownership change |

Primary-source verification records include issuer, artefact or register reference, retrieval date, validity interval, matched identity and service scope, reviewer, limitations and next check. A supplied certificate image alone does not establish current standing. A credential record for one profession, site or jurisdiction does not validate another. If the primary source is unavailable, record the verification as unresolved and seek an authorised issuer-confirmation route; do not treat an unavailable website as evidence of invalid registration.

Clinical competence and national scope interpretation are assessed by qualified local professionals. Programme personnel cannot override a restriction or approve an intervention that lacks the applicable regulatory approval. HLTH-03 guideline alignment does not itself establish product or service authorisation under HLTH-05.

## 4. Contract and Activation Conditions

The country contract dossier must identify the exact parties and authority to sign, governing law, dispute and termination mechanisms, sites, authorised service scope and accountability for subcontractors. Counsel determines local enforceability; this document supplies requirements, not a legal opinion or executed agreement.

The proposed service schedule must specify covered episodes, follow-up and agreed access support; no-charge terms for eligible participants; source-backed fees and commitment horizon; capacity acknowledgements; professional clinical responsibility; adverse-event reporting to the national regulator and Audit Branch; independent safeguarding and grievance access; lawful data handling; audit access that respects confidentiality; and safe continuity on suspension or exit. An audit clause is not unrestricted access to patient files.

Before activation, test referral acknowledgement, rejection, after-hours escalation, complaint routing, credential expiry, privacy incident handling and provider unavailability with labelled synthetic records. Record defects and retests. Operations may activate only the approved scope once clinical, safeguarding, legal, data and funding reviewers have cleared their dependencies. No real care event, payment or regulatory submission is simulated as completed evidence.

## 5. Continuing Assurance and Exceptions

The Credential Reviewer maintains a controlled local provider and practitioner verification register, distinct from any participant register. Upcoming expiries must be visible before further appointments are commissioned. The review lead sets evidenced renewal lead times at country adoption, accounting for issuer processes; no universal duration is invented here. A current-looking certificate cannot override a later restriction notice.

| Trigger | Programme action | Professional continuity and closure |
|---|---|---|
| Expired, restricted or unverified registration | Hold new assignments in affected scope; immediately alert clinical lead and Health Director | Qualified provider arranges lawful continuity; independent verification required before reopening |
| Substitute practitioner or subcontractor | Apply the same checks before use; no automatic inheritance of approval | Primary provider remains accountable for accepted referrals |
| Conflicting issuer and provider records | Preserve both, classify `DISPUTED`, seek issuer clarification | Hold dependent scope; do not publicly allege misconduct without findings |
| Participant charge or access discrimination | Record concern securely, escalate to Health Director and independent complaints route | Resolve under approved contract and human financial authority; no denial of care as retaliation |
| Safeguarding allegation | Use independent protective route; alleged subject cannot control evidence | Shared policy reporting times apply; precautionary restriction is not a finding of guilt |
| Data breach or prohibited secondary use | Stop affected non-essential sharing and notify DPO | Clinical lead arranges safe lawful continuity; DPO verifies corrective actions |
| Failure to report adverse events | Escalate independently to Clinical Governance Committee and Audit Branch | Verify required regulator reporting; hold expansion until reporting controls are tested |
| Funding or provider exit | Pause new commitments; record all unaccepted transfers | Provider-led handover, receiving acceptance and participant communication precede administrative closure |

Suspension must identify the affected service, site or person, rationale, decision authority, protective arrangements and review date. It is not a programme decision to discontinue treatment. Reinstatement requires independent evidence that the underlying issue is resolved, a successful control retest and authorised scope-specific approval. The same officer must not propose suspension, independently verify their own remediation and approve reinstatement.

## 6. Monitoring and Review

Monthly provider assurance follows REP-01. Review verification due dates, roster changes, referral acceptance failures, access barriers, complaints, charge allegations, incident reporting and unresolved corrective actions. Finance reconciles invoices to commissioned scope and authorised attendance evidence without treating billing as proof of clinical outcome. Disputed charges remain separate from clinical safety decisions.

The Monitoring Lead defines each measure's unit and source: provider organisation, facility, practitioner, appointment or referral. Denominators must not mix them. Unknown credential evidence remains unknown and blocks relevant assignments; it is not reported as a verified lapse. A zero adverse-event return requires independent assurance of reporting completeness under [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md), not a claim that a provider is risk-free.

Any computed rate requires a reproducible SQL or Python calculation and independent reconciliation to the authorised roster or service records. Outcome comparisons require clinical interpretation and disclosure-risk review; unadjusted results alone must not drive exclusion of providers serving complex needs. Reviewers record findings, evidence, responsible appointee, corrective action, due date, retest and closure. Unresolved serious findings hold expansion regardless of commercial pressure.

## DEPENDENCIES

| Dependency | Required contribution |
|---|---|
| [HEALTHCARE_STRATEGY.md](HEALTHCARE_STRATEGY.md) | Country commissioning scope and funded horizon |
| [SERVICE_MODEL.md](SERVICE_MODEL.md) | Referral ownership, no-charge service and accepted handover |
| [CLINICAL_GOVERNANCE.md](CLINICAL_GOVERNANCE.md) | Qualified clinical assurance, incident review and continuity |
| [HEALTH_DATA_POLICY.md](HEALTH_DATA_POLICY.md) | Verification records, lawful audits and secure disclosures |
| [Shared safeguarding policy](../30_Policies/SAFEGUARDING_POLICY.md) | Protection and reporting routes evidenced before contact |

## REFERENCES

| Source | Specific basis and limitation |
|---|---|
| [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) | `INTERNAL` HLTH-01..08, L1..5, CE/PE, SUS and DOC-00; normative requirements, not licences |
| [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md) | `INTERNAL` provider contracting, credentialling and acceptance requirements |
| [HEALTHCARE_STRATEGY.md](HEALTHCARE_STRATEGY.md) | `INTERNAL` draft service selection, role and funding design |
| [DATA_PROTECTION_POLICY.md](../30_Policies/DATA_PROTECTION_POLICY.md) | `INTERNAL` minimisation and lawful access; no country-specific legal determination inferred |
| [OUTCOME_FRAMEWORK.md](OUTCOME_FRAMEWORK.md) | `INTERNAL` evidence, adverse-event and publication rules; historical status not reasserted |

## APPROVALS

| Required role | Review decision | Name, evidence and date |
|---|---|---|
| Health Director | PENDING - commissioning and accountability | Not recorded for this draft |
| Qualified local clinical reviewer and Clinical Governance Committee | PENDING - verification and clinical scope | Not recorded for this draft |
| Local counsel, DPO and Safeguarding Lead | PENDING - lawful contracts and protection | Not recorded for this draft |
| Finance Lead and independent Audit Branch | PENDING - commitment evidence and assurance | Not recorded for this draft |
| Programme Owner | PENDING - programme adoption | Not recorded for this draft |

Approving this standard does not approve any provider. Each provider needs a separately evidenced, scope-specific commissioning and activation decision.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Initial proposed provider intake, verification, contracting and continuing-assurance standard |

## CROSS REFERENCES

| Document | Interface |
|---|---|
| [CLINICAL_GOVERNANCE.md](CLINICAL_GOVERNANCE.md) | Owns clinical incident review, professional accountability and reopening evidence |
| [HEALTH_DATA_POLICY.md](HEALTH_DATA_POLICY.md) | Owns permitted evidence handling and disclosure |
| [Compliance](../32_Compliance/README.md) | Receives country-specific legal and registration evidence references |
| [Country proposals](../26_Country_Proposals/README.md) | Consumes provider readiness decisions, not an assumed partnership |

## APPENDIX A - Provider Decision Record

Required local fields: provider reference; legal entity and signatory evidence; country and subdivision codes; sites; service and practitioner scope; issuer verification references and dates; expiry and restrictions; competence reviewer; safeguarding route test; data-flow decision; capacity evidence; fees and funding evidence; conflicts and recusals; subcontractors; rehearsal results; decision with rationale; outstanding actions; independent reviewer; authorised approver; effective and next-review dates.

Every material finding uses Charter 3.4: finding, classification, supporting source and exact field, calculation or not applicable, confidence and limitations. A reviewer may have high confidence in what a register says while its service coverage remains uncertain; record both. Evidence pending cannot be presented as a completed verification or approval. Keep source corrections with their prior values and reasons, and restrict access to personnel evidence.